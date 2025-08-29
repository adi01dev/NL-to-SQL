# app/autogen_agents.py
from __future__ import annotations
import os
from typing import Optional, Tuple

from dotenv import load_dotenv
load_dotenv()

from autogen import AssistantAgent, UserProxyAgent, GroupChat, GroupChatManager
from autogen import config_list_from_json

from . import safety, db, utils
from .retriever import retrieve_similar_pairs

OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Basic config list (OpenAI key from env). If you use Azure/OpenRouter, adjust here.
config_list = [{
    "model": OPENAI_MODEL,
    "api_key": OPENAI_API_KEY,
}]

# System roles
QUERY_SYS = """You are QueryAgent. Produce ONLY a single PostgreSQL SELECT statement from the user question.
No prose, no markdown, no code fences. Prefer LIMIT 100 for non-aggregates."""
VALIDATOR_SYS = """You are ValidatorAgent. Inspect the proposed SQL for safety and correctness.
- Reject any non-SELECT or destructive queries.
- Prefer LIMIT 100 if not aggregate.
- Ensure columns/tables exist per schema summary provided."""
EXEC_SYS = """You are ExecutionAgent. You will not propose SQL; you only run the validated SQL via the provided function and return status+rows count."""

def _schema_summary() -> str:
    info = db.get_schema()
    return utils.schema_to_prompt(info, None)

def _feedback_fewshot(question: str) -> str:
    pairs = retrieve_similar_pairs(question, k=3)
    if not pairs:
        return "None"
    lines = []
    for p in pairs:
        lines.append(f"Q: {p['question']}\nSQL: {p['sql']}")
    return "\n\n".join(lines)

def run_autogen_collab(user_question: str, max_turns: int = 5) -> Tuple[str, Optional[tuple[list[str], list[tuple]]]]:
    """
    Returns (final_sql, (cols, rows)) if executed, else raises.
    """

    sys_schema = _schema_summary()
    fewshot = _feedback_fewshot(user_question)

    query_agent = AssistantAgent(
        name="QueryAgent",
        system_message=QUERY_SYS + f"\nSchema:\n{sys_schema}\n\nSimilar examples:\n{fewshot}\n",
        llm_config={"config_list": config_list, "temperature": 0}
    )

    validator_agent = AssistantAgent(
        name="ValidatorAgent",
        system_message=VALIDATOR_SYS + f"\nSchema:\n{sys_schema}\n",
        llm_config={"config_list": config_list, "temperature": 0}
    )

    exec_agent = AssistantAgent(
        name="ExecutionAgent",
        system_message=EXEC_SYS,
        llm_config={"config_list": config_list, "temperature": 0}
    )

    user = UserProxyAgent(name="User", human_input_mode="NEVER")

    # Orchestrate a simple loop ourselves using messages
    proposed_sql = None
    execution_result = None

    for _ in range(max_turns):
        # 1) QueryAgent proposes SQL
        qa_msg = query_agent.generate_reply(messages=[{"role":"user","content": user_question}])
        proposed_sql = (qa_msg or "").strip()

        # 2) ValidatorAgent checks via local safety first (authoritative)
        ok, transformed, msg = safety.validate_and_transform(proposed_sql)
        if not ok:
            # provide feedback to QueryAgent to try again
            fb = f"ValidatorAgent: {msg}. Please propose a corrected single SELECT."
            query_agent.receive(fb)
            continue

        # 3) ExecutionAgent runs query
        try:
            cols, rows = db.execute_readonly_query(transformed)
            execution_result = (cols, rows)
            # If success, break
            break
        except Exception as e:
            # Send error back so QueryAgent can adjust (e.g., bad column)
            err_fb = f"Execution error: {e}. Please fix the SQL and resend."
            query_agent.receive(err_fb)
            continue

    if proposed_sql is None or execution_result is None:
        raise RuntimeError("Could not reach a valid, executable SQL within iteration limit.")

    # Return the transformed/validated SQL (with LIMIT normalization)
    ok, transformed, msg = safety.validate_and_transform(proposed_sql)
    if not ok:
        raise RuntimeError(f"Final SQL failed safety: {msg}")

    return transformed, execution_result
