"""
问答路由 - POST /query 接口
"""
import time
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from ...rag_engine.retrieval.router import RetrievalRouter, RetrievalRoute
from ...rag_engine.retrieval.retriever import UnifiedRetriever, EvidenceList
from ..dependencies import get_postgres_client, get_neo4j_client, get_chroma_client, get_embedder


router = APIRouter()


class QueryRequest(BaseModel):
    question: str
    user_id: str | None = None
    session_id: str | None = None
    access_level: str = "external"


class SourceInfo(BaseModel):
    source: str
    content_preview: str
    score: float


class QueryResponse(BaseModel):
    answer: str
    route: str
    confidence: float
    sources: list[SourceInfo]
    query_time: datetime


_retrieval_router = RetrievalRouter()


@router.post("/query", response_model=QueryResponse)
async def query(
    request: QueryRequest,
    http_request: Request,
    pg_client=Depends(get_postgres_client),
    neo4j_client=Depends(get_neo4j_client),
    chroma_client=Depends(get_chroma_client),
    embedder=Depends(get_embedder),
) -> QueryResponse:
    start_time = time.time()

    route_decision = _retrieval_router.route(request.question)

    retriever = UnifiedRetriever(neo4j_client, pg_client, chroma_client, embedder)
    evidence_list = retriever.retrieve(
        question=request.question,
        route=route_decision.route,
        limit=5,
    )

    answer = _generate_answer(request.question, evidence_list)

    duration_ms = int((time.time() - start_time) * 1000)

    sources = [
        SourceInfo(
            source=e.source,
            content_preview=e.content[:100] + "..." if len(e.content) > 100 else e.content,
            score=e.score,
        )
        for e in evidence_list.evidences
    ]

    user_id = request.user_id or http_request.headers.get("X-User-ID", "anonymous")
    session_id = request.session_id or http_request.headers.get("X-Session-ID", "")
    client_ip = http_request.client.host if http_request.client else ""
    user_agent = http_request.headers.get("user-agent", "")

    try:
        pg_client.insert_audit_log(
            question=request.question,
            route=evidence_list.route.value,
            confidence=route_decision.confidence,
            sources_count=evidence_list.total,
            answer_preview=answer,
            duration_ms=duration_ms,
            user_id=user_id,
            session_id=session_id,
            ip_address=client_ip,
            user_agent=user_agent
        )
    except Exception as e:
        pass

    return QueryResponse(
        answer=answer,
        route=evidence_list.route.value,
        confidence=route_decision.confidence,
        sources=sources,
        query_time=datetime.now(),
    )


def _generate_answer(question: str, evidence_list: EvidenceList) -> str:
    if evidence_list.total == 0:
        return "抱歉，系统暂时没有找到与您问题相关的资料。请尝试换一种表述方式。"

    route_text = {
        RetrievalRoute.NEO4J: "知识图谱血缘检索",
        RetrievalRoute.MILVUS: "向量语义检索",
        RetrievalRoute.HYBRID: "混合检索",
    }.get(evidence_list.route, "未知检索")

    template = f"""根据{route_text}，找到以下相关信息：

"""
    for i, e in enumerate(evidence_list.evidences[:3], 1):
        template += f"{i}. 【{e.source}】{e.content[:150]}...\n\n"

    template += """请基于以上信息判断是否解答了您的问题。如果还需要进一步了解，请明确说明您想查看的具体报表或指标。"""

    return template