# app/utils.py
import sqlite3
import os
import json
from datetime import datetime
from typing import Optional, Any, Dict

LOG_DB = os.path.join(os.path.dirname(__file__), "logs.db")

def init_logs():
    conn = sqlite3.connect(LOG_DB)
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT,
        question TEXT,
        table_name TEXT,
        generated_sql TEXT,
        executed_sql TEXT,
        result_count INTEGER,
        error TEXT,
        feedback TEXT,
        corrected_sql TEXT
    );
    """)
    conn.commit()
    conn.close()

def log_interaction(question: str, table_name: str, generated_sql: str,
                    executed_sql: str = None, result_count: int = None,
                    error: str = None, feedback: str = None,
                    corrected_sql: str = None):
    init_logs()
    conn = sqlite3.connect(LOG_DB)
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO logs (timestamp, question, table_name, generated_sql, executed_sql, result_count, error, feedback, corrected_sql)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (datetime.utcnow().isoformat(), question, table_name, generated_sql, executed_sql, result_count, error, feedback, corrected_sql))
    conn.commit()
    conn.close()

def rows_preview(rows: list, max_rows: int = 50):
    # for sending to LLM later
    preview = rows[:max_rows]
    return json.dumps(preview, default=str, indent=2)
