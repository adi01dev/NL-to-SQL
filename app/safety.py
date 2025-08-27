import re

BLACKLIST = [
    "delete", "update", "insert", "alter", "drop", "truncate",
    "grant", "revoke", "create", "replace", "merge"
]

AGG_FUNCS = r"\b(count|sum|avg|min|max|stddev|variance)\s*\("


def clean_sql(sql: str) -> str:
    """
    Normalize SQL returned by the LLM:
    - Strip leading/trailing whitespace
    - Remove 'SQL:' prefix if present
    - Remove markdown code fences ```sql ... ```
    """
    cleaned = sql.strip()

    # Remove "SQL:" or "SQL -" prefixes
    if cleaned.upper().startswith("SQL"):
        cleaned = cleaned.split(":", 1)[-1].strip()

    # Remove code fences
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```[a-zA-Z]*", "", cleaned)  # remove leading ```sql
        cleaned = cleaned.strip("` \n")

    return cleaned


def contains_blacklisted(sql: str) -> bool:
    low = sql.lower()
    for kw in BLACKLIST:
        if re.search(r'\b' + re.escape(kw) + r'\b', low):
            return True
    return False


def is_select_query(sql: str) -> bool:
    s = sql.strip().lower()
    # Allow WITH ... SELECT or SELECT ...
    return bool(re.match(r'^(with\b.*select|select\b)', s, re.S))


def uses_aggregate(sql: str) -> bool:
    return bool(re.search(AGG_FUNCS, sql, re.I))


def ensure_limit(sql: str, default_limit: int = 100) -> str:
    """
    If query is not aggregate and lacks LIMIT, append LIMIT default_limit.
    Keeps trailing semicolon semantics.
    """
    if uses_aggregate(sql):
        return sql

    stripped = sql.strip()
    trailing_semicolon = stripped.endswith(';')
    if trailing_semicolon:
        stripped = stripped[:-1].rstrip()

    if re.search(r'\blimit\b\s+\d+', stripped, re.I):
        return sql

    new = f"{stripped} LIMIT {default_limit}"
    if trailing_semicolon:
        new = new + ';'
    return new


def validate_and_transform(sql: str) -> tuple[bool, str, str]:
    """
    Validate SQL and transform it (append LIMIT if needed).
    Returns (ok, transformed_sql, message)
    """
    cleaned = clean_sql(sql)

    if contains_blacklisted(cleaned):
        return False, "", "Query contains blacklisted keywords (potentially destructive)."

    if not is_select_query(cleaned):
        return False, "", "Only SELECT queries are allowed."

    transformed = ensure_limit(cleaned)
    return True, transformed, "Query is safe."
