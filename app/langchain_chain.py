# app/langchain_chain.py
from typing import List, Dict, Any
import os

from dotenv import load_dotenv
load_dotenv()

from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_community.utilities import SQLDatabase
from langchain_experimental.sql import SQLDatabaseChain  # explicit per your requirement
from langchain.prompts import PromptTemplate

from . import db, safety, utils
from .retriever import retrieve_similar_pairs

LLM_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# Build a LangChain SQLDatabase using the same DATABASE_URL
def _build_sqldb() -> SQLDatabase:
    engine = db.get_engine()  # your SQLAlchemy engine
    return SQLDatabase(engine)

BASE_SYSTEM = """You are a senior PostgreSQL expert.
Return ONLY a SQL query (no backticks, no commentary).
Rules:
- Only SELECT queries.
- Use provided schema and column names exactly.
- Prefer LIMIT 100 for non-aggregates.
- Never modify data."""

FEWSHOT_TMPL = """
Here are similar past Q→SQL examples. Use their patterns only if schema fits.

{fewshot}

Now, translate the user question to a single safe PostgreSQL SELECT:
Question: {question}
"""

prompt = PromptTemplate.from_template(FEWSHOT_TMPL)

def _format_fewshot(pairs: List[Dict[str, str]]) -> str:
    if not pairs:
        return "None"
    lines = []
    for p in pairs[:5]:
        lines.append(f"Q: {p['question']}\nSQL: {p['sql']}")
    return "\n\n".join(lines)

def generate_sql_with_langchain(question: str, selected_table: str | None = None) -> str:
    """Generate SQL via LangChain; does NOT execute here."""
    # Pull schema string (your function renders schema for prompts)
    schema_info = db.get_schema()
    schema_str = utils.schema_to_prompt(schema_info, selected_table)

    # Retrieve similar past pairs for few-shot
    pairs = retrieve_similar_pairs(question, k=5)
    fewshot = _format_fewshot(pairs)

    llm = ChatOpenAI(model=LLM_MODEL, temperature=0, streaming=False)

    # LangChain classic SQLDatabaseChain often auto-executes. We want "query only".
    # Strategy: Ask LLM for SQL string using our prompt, then run safety+execute ourselves.
    rendered = prompt.format(fewshot=fewshot, question=f"{question}\n\nSchema:\n{schema_str}\n")
    resp = llm.invoke([{"role": "system", "content": BASE_SYSTEM},
                       {"role": "user", "content": rendered}])
    sql = resp.content.strip()

    # Clean and enforce safety
    ok, transformed, msg = safety.validate_and_transform(sql)
    if not ok:
        raise ValueError(f"Safety rejected query: {msg}")
    return transformed

def run_sql_with_langchain(sql: str) -> tuple[list[str], list[tuple]]:
    """Execute SQL safely using your DB helper."""
    return db.execute_readonly_query(sql)
