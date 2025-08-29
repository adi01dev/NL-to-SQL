# app/ui.py
# app/ui.py (top section)
import streamlit as st
import pandas as pd

import db, llm, safety, utils, retriever  # ensure retriever.py also present

# LangChain imports (latest structure)
from langchain_experimental.sql import SQLDatabaseChain
from langchain_community.utilities import SQLDatabase
from langchain_community.chat_models import ChatOpenAI


# AutoGen imports
from autogen import AssistantAgent, UserProxyAgent


st.set_page_config(page_title="NL → SQL Agent", layout="wide")
st.title("Natural Language → SQL Agent")

# Initialize logging DB
utils.init_logs()

# Sidebar: show tables
st.sidebar.header("Database")
try:
    tables = db.introspect_tables()
except Exception as e:
    st.sidebar.error(f"Error connecting to DB: {e}")
    st.stop()

selected_table = st.sidebar.selectbox("Select table to query", options=tables)

# Show schema + sample
with st.sidebar.expander("Table schema & sample"):
    cols = db.introspect_columns(selected_table)
    st.write("Columns:")
    for c, t in cols:
        st.write(f"- **{c}** — {t}")
    sample = db.fetch_sample_rows(selected_table, limit=5)
    if sample:
        st.write("Sample rows:")
        st.dataframe(pd.DataFrame(sample))
    else:
        st.write("No sample rows.")

# ---------------------------
# Choose Engine
# ---------------------------
engine = st.sidebar.radio(
    "Choose engine",
    options=["Direct LLM", "LangChain", "AutoGen"],
    index=0,
)

# ---------------------------
# State
# ---------------------------
if "generated_sql" not in st.session_state:
    st.session_state["generated_sql"] = ""
if "executed_sql" not in st.session_state:
    st.session_state["executed_sql"] = ""
if "last_result" not in st.session_state:
    st.session_state["last_result"] = []

sql_holder = st.empty()
result_holder = st.empty()
insight_holder = st.empty()

# ---------------------------
# NL → SQL via selected engine
# ---------------------------
def generate_sql(question, colnames):
    if engine == "Direct LLM":
        return llm.nl_to_sql(question, colnames)

    elif engine == "LangChain":
        db_uri = utils.get_db_uri()
        lc_db = SQLDatabase.from_uri(db_uri)
        llm_model = ChatOpenAI(model="gpt-4o-mini", temperature=0)
        chain = SQLDatabaseChain.from_llm(llm_model, lc_db, verbose=True)
        return chain.run(question)

    elif engine == "AutoGen":
        # Agents setup
        query_agent = AssistantAgent("query_agent", llm_config={"model": "gpt-4o-mini"})
        validator_agent = AssistantAgent("validator_agent", llm_config={"model": "gpt-4o-mini"})
        execution_agent = UserProxyAgent("execution_agent", human_input_mode="NEVER")

        # Conversation
        query = question
        sql = query_agent.generate_reply(messages=[{"role":"user","content": query}])

        # Validator checks
        val = validator_agent.generate_reply(messages=[{"role":"user","content": f"Check safety of SQL: {sql}"}])
        if not safety.is_select_query(sql) or safety.contains_blacklisted(sql):
            raise Exception("Unsafe SQL proposed by AutoGen")

        return sql

    else:
        raise ValueError("Unknown engine")

# ---------------------------
# Execution
# ---------------------------
def run_and_execute(sql_to_run=None):
    if not sql_to_run:
        return
    ok, transformed, msg = safety.validate_and_transform(sql_to_run)
    if not ok:
        st.error(f"Safety rejected query: {msg}")
        utils.log_interaction(question, selected_table, sql_to_run, error=msg)
        return

    st.session_state["executed_sql"] = transformed
    sql_holder.code(transformed, language="sql")
    try:
        cols_out, rows = db.execute_readonly_query(transformed)
        df = pd.DataFrame(rows, columns=cols_out)
        st.session_state["last_result"] = rows

        # Display with pagination
        page_size = 10
        total = len(df)
        if total == 0:
            result_holder.info("Query executed successfully but returned 0 rows.")
        else:
            pages = (total - 1) // page_size + 1
            page = st.selectbox("Page", options=list(range(1, pages + 1)), index=0, key="page_select")
            start, end = (page - 1) * page_size, (page - 1) * page_size + page_size
            result_holder.dataframe(df.iloc[start:end])

            # CSV download
            csv = df.to_csv(index=False).encode("utf-8")
            st.download_button("Download CSV", data=csv, file_name="results.csv", mime="text/csv")

            # Optional chart
            num_cols = df.select_dtypes(include=["number"]).columns.tolist()
            if num_cols and total > 1:
                chart_col = st.selectbox("Choose numeric column to chart", options=num_cols)
                st.line_chart(df[chart_col])

        # Generate insight
        try:
            insight_text = llm.generate_insight(question, rows)
            insight_holder.info(insight_text)
        except Exception as e:
            insight_holder.info("Could not generate insight: " + str(e))

        # Log success
        utils.log_interaction(
            question,
            selected_table,
            st.session_state.get("generated_sql", ""),
            executed_sql=transformed,
            result_count=total,
        )
    except Exception as e:
        st.error(f"Query execution failed: {e}")
        utils.log_interaction(question, selected_table, st.session_state.get("generated_sql", ""), error=str(e))

# ---------------------------
# UI Controls
# ---------------------------
st.header("Ask a question in plain English")
question = st.text_area("Natural language question", height=120)

col1, col2 = st.columns([1, 1])
with col2:
    if st.button("Generate SQL"):
        if not question:
            st.warning("Please enter a question.")
        else:
            try:
                colnames = [c for c, _ in cols]
                sql = generate_sql(question, colnames)
                st.session_state["generated_sql"] = sql
                sql_holder.code(sql, language="sql")
            except Exception as e:
                st.error(f"Error generating SQL: {e}")

with col1:
    if st.button("Run (generate+execute)"):
        if not question:
            st.warning("Please enter a question.")
        else:
            try:
                colnames = [c for c, _ in cols]
                sql = generate_sql(question, colnames)
                st.session_state["generated_sql"] = sql
                run_and_execute(sql)
            except Exception as e:
                st.error(f"Error running query: {e}")

# ---------------------------
# Feedback & correction
# ---------------------------
st.markdown("---")
st.subheader("Feedback & correction")

feedback = st.radio(
    "Was the result helpful?",
    options=["", "👍 Yes", "👎 No"],
    index=0,
    horizontal=True,
    key="feedback",
)

if feedback == "👍 Yes" and "corrected_sql" in st.session_state and st.session_state["corrected_sql"]:
    st.session_state["corrected_sql"] = ""
    st.info("✅ Corrected SQL box cleared because you marked the result as helpful.")

corrected_sql = st.text_area("If the SQL is incorrect, paste a corrected SQL here and press Re-run:", height=100, key="corrected_sql")

if st.button("Re-run corrected SQL"):
    if not corrected_sql.strip():
        st.warning("Please paste the corrected SQL to run.")
    else:
        ok, transformed, msg = safety.validate_and_transform(corrected_sql)
        if not ok:
            st.error(f"Safety rejected corrected SQL: {msg}")
            utils.log_interaction(question, selected_table, st.session_state.get("generated_sql", ""), error=msg, feedback=feedback, corrected_sql=corrected_sql)
        else:
            utils.log_interaction(question, selected_table, st.session_state.get("generated_sql", ""), feedback=feedback, corrected_sql=corrected_sql)
            run_and_execute(corrected_sql)

feedback_text = st.text_area("Additional feedback (optional)", height=80, key="feedback_text")
if st.button("Submit feedback"):
    utils.log_interaction(question, selected_table, st.session_state.get("generated_sql", ""), feedback=feedback + ("\n" + feedback_text if feedback_text else ""))
    st.success("Thanks — feedback recorded.")
    st.session_state["feedback_text"] = ""
