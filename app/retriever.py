# app/retriever.py
import os
from typing import List, Dict
from dotenv import load_dotenv
load_dotenv()

from langchain_openai import OpenAIEmbeddings
import chromadb

VECTOR_DIR = os.getenv("VECTOR_DIR", "./vectorstore")
COLLECTION = "nl_sql_pairs"

def _client():
    os.makedirs(VECTOR_DIR, exist_ok=True)
    return chromadb.PersistentClient(path=VECTOR_DIR)

def _collection():
    client = _client()
    try:
        return client.get_collection(COLLECTION, embedding_function=OpenAIEmbeddings(model="text-embedding-3-small"))
    except Exception:
        return client.create_collection(COLLECTION, embedding_function=OpenAIEmbeddings(model="text-embedding-3-small"))

def store_pair(question: str, sql: str):
    col = _collection()
    doc_id = f"id_{abs(hash(question + '||' + sql))}"
    col.add(documents=[question], metadatas=[{"sql": sql}], ids=[doc_id])

def retrieve_similar_pairs(question: str, k: int = 5) -> List[Dict[str, str]]:
    col = _collection()
    if col.count() == 0:
        return []
    res = col.query(query_texts=[question], n_results=k)
    pairs = []
    for meta in (res.get("metadatas") or [[]])[0]:
        if meta and "sql" in meta:
            pairs.append({"question": question, "sql": meta["sql"]})
    return pairs
