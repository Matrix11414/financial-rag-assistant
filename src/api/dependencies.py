"""
依赖注入 - 数据库连接池、LLM客户端等
"""
import os
from functools import lru_cache

from fastapi import Depends

from ..infra.postgres_client import PostgresClient
from ..knowledge_graph import Neo4jClient
from ..vector_store import ChromaClient, Embedder


_pg_client: PostgresClient | None = None
_neo4j_client: Neo4jClient | None = None
_chroma_client: ChromaClient | None = None
_embedder: Embedder | None = None


def get_postgres_client() -> PostgresClient:
    global _pg_client
    if _pg_client is None:
        _pg_client = PostgresClient(
            host="localhost",
            port=5432,
            database="finance_rag",
            user="postgres",
            password="postgres",
        )
    return _pg_client


def get_neo4j_client() -> Neo4jClient:
    global _neo4j_client
    if _neo4j_client is None:
        _neo4j_client = Neo4jClient(
            uri="bolt://localhost:7687",
            user="neo4j",
            password="password",
            database="neo4j",
        )
    return _neo4j_client


def get_chroma_client() -> ChromaClient | None:
    global _chroma_client
    if _chroma_client is None:
        try:
            _chroma_client = ChromaClient(
                persist_directory="./storage/chroma",
                collection_name="financial_documents"
            )
        except Exception:
            return None
    return _chroma_client


def get_embedder() -> Embedder | None:
    global _embedder
    if _embedder is None:
        backend = os.environ.get("EMBEDDING_BACKEND", "siliconflow")
        api_key = os.environ.get("SILICONFLOW_API_KEY", "")

        if backend == "deepseek":
            api_key = os.environ.get("DEEPSEEK_API_KEY", api_key)

        if not api_key:
            return None

        try:
            _embedder = Embedder(backend=backend, api_key=api_key)
        except Exception:
            return None

    return _embedder


@lru_cache()
def get_settings() -> dict:
    return {
        "embedding_api_url": "https://api.siliconflow.cn/v1/embeddings",
        "embedding_model": "BAAI/bge-large-zh-v1.5",
        "llm_api_url": "https://api.deepseek.com/v1",
        "llm_model": "deepseek-chat",
    }