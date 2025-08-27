

import os
import re
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.engine import Engine
from dotenv import load_dotenv
from typing import List, Dict, Any, Tuple

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL not set in environment. Copy .env.example -> .env and set DATABASE_URL")

# Create SQLAlchemy engine
engine: Engine = create_engine(DATABASE_URL, pool_pre_ping=True)

def introspect_tables() -> List[str]:
    """Return list of table names in public schema."""
    inspector = inspect(engine)
    tables = inspector.get_table_names(schema='public')
    return tables

def introspect_columns(table_name: str) -> List[Tuple[str,str]]:
    """Return list of (column_name, type) for a table."""
    inspector = inspect(engine)
    cols = inspector.get_columns(table_name)
    return [(c['name'], str(c.get('type'))) for c in cols]

def fetch_sample_rows(table_name: str, limit: int = 5) -> List[Dict[str,Any]]:
    with engine.connect() as conn:
        q = text(f"SELECT * FROM {table_name} LIMIT :limit")
        res = conn.execute(q, {"limit": limit})
        rows = [dict(r._mapping) for r in res.fetchall()]
    return rows

def execute_readonly_query(sql: str):
    """
    Execute a readonly SQL query. Caller must ensure safety.
    Returns (columns, rows_list)
    """
    with engine.connect() as conn:
        # Ensure the connection is used for SELECTs only by not committing
        result = conn.execute(text(sql))
        cols = result.keys()
        rows = [dict(r._mapping) for r in result.fetchall()]
    return list(cols), rows
