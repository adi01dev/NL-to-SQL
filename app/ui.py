# app/ui.py
import streamlit as st
import db, llm, safety, utils
import pandas as pd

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

# Show sample rows for selected table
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

# Main UI
st.header("Ask a question in plain English")
question = st.text_area(
    "Natural language question",
    height=120,
    placeholder="e.g. Show top 5 most expensive products",
)

col1, col2 = st.columns([1, 1])
with col1:
    generate_btn = st.button("Generate SQL")
with col2:
    run_btn = st.button("Run (generate+execute)")

# area to display generated SQL and results
sql_holder = st.empty()
result_holder = st.empty()
insight_holder = st.empty()

# store state
if "generated_sql" not in st.session_state:
    st.session_state["generated_sql"] = ""
if "executed_sql" not in st.session_state:
    st.session_state["executed_sql"] = ""
if "last_result" not in st.session_state:
    st.session_state["last_result"] = []


def generate_and_show():
    if not question:
        st.warning("Please enter a natural language question.")
        return
    # columns names only for LLM prompt
    colnames = [c for c, _ in cols]
    try:
        gen_sql = llm.nl_to_sql(question, colnames)
    except Exception as e:
        st.error(f"LLM call failed: {e}")
        utils.log_interaction(question, selected_table, "", error=str(e))
        return
    st.session_state["generated_sql"] = gen_sql
    sql_holder.code(gen_sql, language="sql")


def run_and_execute(sql_to_run=None):
    # generate if not present
    if not sql_to_run:
        generate_and_show()
        sql_to_run = st.session_state.get("generated_sql") or ""
    if not sql_to_run:
        return
    # Validate & transform
    ok, transformed, msg = safety.validate_and_transform(sql_to_run)
    if not ok:
        st.error(f"Safety rejected query: {msg}")
        utils.log_interaction(
            question, selected_table, sql_to_run, error=msg
        )
        return
    st.session_state["executed_sql"] = transformed
    sql_holder.code(transformed, language="sql")
    try:
        cols_out, rows = db.execute_readonly_query(transformed)
        df = pd.DataFrame(rows, columns=cols_out)
        st.session_state["last_result"] = rows
        # display with simple pagination
        page_size = 10
        total = len(df)
        if total == 0:
            result_holder.info(
                "Query executed successfully but returned 0 rows."
            )
        else:
            pages = (total - 1) // page_size + 1
            page = st.selectbox(
                "Page", options=list(range(1, pages + 1)), index=0, key="page_select"
            )
            start = (page - 1) * page_size
            end = start + page_size
            result_holder.dataframe(df.iloc[start:end])
            # csv download
            csv = df.to_csv(index=False).encode("utf-8")
            st.download_button(
                "Download CSV",
                data=csv,
                file_name="results.csv",
                mime="text/csv",
            )
            # Visualization hint: if numeric columns exist, allow simple chart
            num_cols = df.select_dtypes(include=["number"]).columns.tolist()
            if len(num_cols) >= 1 and total > 1:
                chart_col = st.selectbox(
                    "Choose numeric column to chart (optional)", options=num_cols
                )
                st.line_chart(df[chart_col])
        # -------------------------------
        # Generate Insight (FIXED)
        # -------------------------------
        try:
            insight_text = llm.generate_insight(question, rows)
            insight_holder.info(insight_text)
        except Exception as e:
            insight_holder.info("Could not generate insight: " + str(e))

        # log success
        utils.log_interaction(
            question,
            selected_table,
            st.session_state.get("generated_sql", ""),
            executed_sql=transformed,
            result_count=total,
        )
    except Exception as e:
        st.error(f"Query execution failed: {e}")
        utils.log_interaction(
            question,
            selected_table,
            st.session_state.get("generated_sql", ""),
            error=str(e),
        )


# Trigger actions
if generate_btn:
    generate_and_show()

if run_btn:
    run_and_execute()

# Allow user to edit SQL and re-run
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

corrected_sql = st.text_area(
    "If the SQL is incorrect, paste a corrected SQL here and press Re-run:",
    height=100,
)
if st.button("Re-run corrected SQL"):
    if corrected_sql.strip() == "":
        st.warning("Please paste the corrected SQL to run.")
    else:
        # validate before running
        ok, transformed, msg = safety.validate_and_transform(corrected_sql)
        if not ok:
            st.error(f"Safety rejected corrected SQL: {msg}")
            utils.log_interaction(
                question,
                selected_table,
                st.session_state.get("generated_sql", ""),
                error=msg,
                feedback=feedback,
                corrected_sql=corrected_sql,
            )
        else:
            utils.log_interaction(
                question,
                selected_table,
                st.session_state.get("generated_sql", ""),
                feedback=feedback,
                corrected_sql=corrected_sql,
            )
            run_and_execute(corrected_sql)

# Allow user to submit simple feedback (text)
feedback_text = st.text_area("Additional feedback (optional)", height=80, key="feedback_text")
if st.button("Submit feedback"):
    utils.log_interaction(
        question,
        selected_table,
        st.session_state.get("generated_sql", ""),
        feedback=feedback
        + ("\n" + feedback_text if feedback_text else ""),
    )
    st.success("Thanks — feedback recorded.")
    st.session_state["feedback_text"] = ""
