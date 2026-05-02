"""
检索路由器 - 根据意图决定查图/查向量/混合

规则：
- 含"为什么不同"、"差异"、"对比" → 路由到 Neo4j血缘检索
- 含"怎么算"、"定义"、"口径" → 路由到 Milvus文档检索
- 含"SQL"、"代码" → 路由到 Milvus代码检索
- 其他 → 混合检索
"""
import re
from enum import Enum

from pydantic import BaseModel


class RetrievalRoute(str, Enum):
    NEO4J = "neo4j"
    MILVUS = "milvus"
    HYBRID = "hybrid"


class RouteDecision(BaseModel):
    route: RetrievalRoute
    confidence: float
    keywords_matched: list[str]


class RetrievalRouter:
    NEO4J_PATTERNS = [
        r"为什么",
        r"差异",
        r"不一样",
        r"不对",
        r"对不上",
        r"比较",
        r"对比",
        r"区别",
    ]

    MILVUS_DOC_PATTERNS = [
        r"怎么算",
        r"如何计算",
        r"定义",
        r"口径",
        r"含义",
        r"是什么",
        r"什么是",
        r"意思",
    ]

    MILVUS_CODE_PATTERNS = [
        r"SQL",
        r"代码",
        r"语句",
        r"查询",
    ]

    def __init__(self):
        self.neo4j_re = [re.compile(p, re.IGNORECASE) for p in self.NEO4J_PATTERNS]
        self.milvus_doc_re = [re.compile(p, re.IGNORECASE) for p in self.MILVUS_DOC_PATTERNS]
        self.milvus_code_re = [re.compile(p, re.IGNORECASE) for p in self.MILVUS_CODE_PATTERNS]

    def route(self, question: str) -> RouteDecision:
        neo4j_score = 0
        milvus_doc_score = 0
        milvus_code_score = 0
        matched_keywords = []

        for pattern in self.neo4j_re:
            if pattern.search(question):
                neo4j_score += 1
                matched_keywords.append(pattern.pattern)

        for pattern in self.milvus_doc_re:
            if pattern.search(question):
                milvus_doc_score += 1
                matched_keywords.append(pattern.pattern)

        for pattern in self.milvus_code_re:
            if pattern.search(question):
                milvus_code_score += 1
                matched_keywords.append(pattern.pattern)

        if neo4j_score > 0 and neo4j_score >= milvus_doc_score and neo4j_score >= milvus_code_score:
            return RouteDecision(
                route=RetrievalRoute.NEO4J,
                confidence=min(neo4j_score * 0.4, 0.95),
                keywords_matched=matched_keywords,
            )
        elif milvus_code_score > 0 and milvus_code_score > milvus_doc_score:
            return RouteDecision(
                route=RetrievalRoute.MILVUS,
                confidence=min(milvus_code_score * 0.4, 0.95),
                keywords_matched=matched_keywords,
            )
        elif milvus_doc_score > 0:
            return RouteDecision(
                route=RetrievalRoute.MILVUS,
                confidence=min(milvus_doc_score * 0.4, 0.95),
                keywords_matched=matched_keywords,
            )
        else:
            return RouteDecision(
                route=RetrievalRoute.HYBRID,
                confidence=0.5,
                keywords_matched=matched_keywords,
            )