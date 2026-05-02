"""
测试Hybrid RAG检索 - 图谱+向量混合检索
"""
import os
from dotenv import load_dotenv
load_dotenv()

from src.rag_engine.retrieval.router import RetrievalRouter, RetrievalRoute
from src.rag_engine.retrieval.retriever import UnifiedRetriever
from src.infra.postgres_client import PostgresClient
from src.knowledge_graph import Neo4jClient
from src.vector_store import ChromaClient, Embedder

print("=== 初始化检索组件 ===")

print("1. 连接Neo4j...")
neo4j_client = Neo4jClient(
    os.environ.get("NEO4J_URI", "bolt://localhost:7687"),
    os.environ.get("NEO4J_USER", "neo4j"),
    os.environ.get("NEO4J_PASSWORD", "password")
)
print(f"   Neo4j连接: {'成功' if neo4j_client.verify_connectivity() else '失败'}")

print("2. 连接PostgreSQL...")
pg_client = PostgresClient(
    os.environ.get("POSTGRES_HOST", "localhost"),
    int(os.environ.get("POSTGRES_PORT", "5432")),
    os.environ.get("POSTGRES_DB", "financial_rag"),
    os.environ.get("POSTGRES_USER", "postgres"),
    os.environ.get("POSTGRES_PASSWORD", "postgres")
)
print(f"   PostgreSQL连接: 成功")

print("3. 初始化向量库...")
chroma_client = ChromaClient(persist_directory="./storage/chroma", collection_name="financial_documents")
print(f"   Chroma Collection: {chroma_client.count()} 文档")

print("4. 初始化Embedding...")
embedder = Embedder(backend="siliconflow", api_key=os.environ.get("SILICONFLOW_API_KEY"))
print(f"   Embedder: {embedder.model}")

print("\n5. 初始化检索器...")
retriever = UnifiedRetriever(neo4j_client, pg_client, chroma_client, embedder)
router = RetrievalRouter()
print("   检索器就绪")

test_questions = [
    "利润怎么算",
    "商贸业务组报表的数据源表有哪些",
    "毛利额的计算公式是什么"
]

for q in test_questions:
    print(f"\n{'='*60}")
    print(f"问题: {q}")
    print('='*60)

    route_decision = router.route(q)
    print(f"[路由] {route_decision.route} (置信度: {route_decision.confidence:.2f})")

    evidence_list = retriever.retrieve(question=q, route=route_decision.route, limit=3)
    print(f"[检索结果] {evidence_list.total} 条证据")

    if evidence_list.evidences:
        for i, ev in enumerate(evidence_list.evidences[:3], 1):
            print(f"\n--- 证据{i} [{ev.source}] (相似度: {ev.score:.3f}) ---")
            content = ev.content[:150] + "..." if len(ev.content) > 150 else ev.content
            print(content)
    else:
        print("\n没有找到相关证据")

print("\n\n=== 测试完成 ===")

neo4j_client.close()
pg_client.close()
