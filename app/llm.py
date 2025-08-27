import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# Initialize OpenAI client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Few-shot examples
FEW_SHOTS = """
Translate natural language into safe PostgreSQL SELECT queries.
Rules:
- Only use SELECT (never INSERT/UPDATE/DELETE/ALTER/DROP/etc.)
- If not aggregate, always include LIMIT 100.
- Schema: customers(id, name, email, created_at), 
          products(id, name, category, price), 
          orders(id, customer_id, order_date, total), 
          order_items(id, order_id, product_id, quantity, unit_price).

Examples:
Q: Show all customers.
SQL: SELECT * FROM customers LIMIT 100;

Q: Get the total number of orders per customer.
SQL: SELECT customer_id, COUNT(*) AS order_count FROM orders GROUP BY customer_id;
"""


def nl_to_sql(question: str, schema: str = "") -> str:
    """
    Convert natural language question to SQL query using GPT.
    """
    prompt = f"{FEW_SHOTS}\n\nQ: {question}\nSQL:"
    response = client.chat.completions.create(
        model="gpt-4o-mini",  # fast + cheaper
        messages=[
            {"role": "system", "content": "You are an expert SQL translator."},
            {"role": "user", "content": prompt},
        ],
        temperature=0,
    )
    return response.choices[0].message.content.strip()


def generate_insight(question: str, results: list[dict]) -> str:
    """
    Generate a short (1–2 sentence) insight from SQL results.
    """
    if not results:
        return "The query returned no results."

    preview = str(results[:5])  # show only a few rows for context
    prompt = f"""
Question: {question}
Sample Results: {preview}

Write a brief 1–2 sentence insight summarizing the results in plain English.
"""
    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You are a helpful data analyst."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.5,
    )
    return response.choices[0].message.content.strip()
