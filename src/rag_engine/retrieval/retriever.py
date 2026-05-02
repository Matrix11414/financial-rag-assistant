"""
统一检索器 - 封装Neo4j和向量库检索，输出带权证据列表
"""
from typing import Any

from pydantic import BaseModel

from .router import RetrievalRoute


class Evidence(BaseModel):
    source: str
    content: str
    score: float
    metadata: dict[str, Any] = {}


class EvidenceList(BaseModel):
    route: RetrievalRoute
    evidences: list[Evidence]
    total: int


class UnifiedRetriever:
    def __init__(self, neo4j_client, pg_client, chroma_client=None, embedder=None):
        self.neo4j = neo4j_client
        self.pg = pg_client
        self.chroma = chroma_client
        self.embedder = embedder

    def retrieve(self, question: str, route: RetrievalRoute, limit: int = 5) -> EvidenceList:
        if route == RetrievalRoute.NEO4J:
            return self._retrieve_from_neo4j(question, limit)
        elif route == RetrievalRoute.MILVUS:
            return self._retrieve_from_milvus(question, limit)
        else:
            return self._retrieve_hybrid(question, limit)

    def _retrieve_from_neo4j(self, question: str, limit: int) -> EvidenceList:
        entities = self._extract_entities(question)
        evidences = []

        if "表" in question or "报表" in question:
            table_name = self._find_table_in_question(question)
            if table_name:
                paths = self._get_lineage_paths(table_name)
                for path in paths[:limit]:
                    evidences.append(Evidence(
                        source="neo4j:lineage",
                        content=str(path),
                        score=0.9,
                        metadata={"type": "lineage_path"},
                    ))

        if not evidences:
            sql_tasks = self.pg.get_all_sql_tasks()
            for task in sql_tasks[:limit]:
                evidences.append(Evidence(
                    source="neo4j:sql_task",
                    content=f"{task.task_name}: {task.sql_text[:200]}...",
                    score=0.7,
                    metadata={"task_code": task.task_code},
                ))

        return EvidenceList(
            route=RetrievalRoute.NEO4J,
            evidences=evidences,
            total=len(evidences),
        )

    def _retrieve_from_milvus(self, question: str, limit: int) -> EvidenceList:
        if self.chroma is None or self.embedder is None:
            return EvidenceList(
                route=RetrievalRoute.MILVUS,
                evidences=[
                    Evidence(
                        source="milvus:document",
                        content=f"[示例] 根据系统资料，{question}的答案是：此指标口径请参考指标库定义。",
                        score=0.8,
                        metadata={"note": "向量库暂未配置，返回示例数据"},
                    )
                ],
                total=1,
            )

        try:
            query_embedding = self.embedder.embed_single(question)
            results = self.chroma.query(
                query_embedding=query_embedding,
                n_results=limit,
                where=None
            )

            evidences = []
            if results and results.get("ids"):
                for i, (doc_id, doc, metadata, distance) in enumerate(zip(
                    results["ids"][0],
                    results["documents"][0],
                    results["metadatas"][0],
                    results["distances"][0]
                )):
                    score = 1 - distance if distance is not None else 0.8
                    evidences.append(Evidence(
                        source="chroma:document",
                        content=doc,
                        score=score,
                        metadata=metadata or {},
                    ))

            if not evidences:
                return EvidenceList(
                    route=RetrievalRoute.MILVUS,
                    evidences=[
                        Evidence(
                            source="chroma:document",
                            content=f"未找到与'{question}'相关的文档",
                            score=0,
                            metadata={"note": "向量库无相关结果"},
                        )
                    ],
                    total=0,
                )

            return EvidenceList(
                route=RetrievalRoute.MILVUS,
                evidences=evidences,
                total=len(evidences),
            )

        except Exception as e:
            return EvidenceList(
                route=RetrievalRoute.MILVUS,
                evidences=[
                    Evidence(
                        source="chroma:error",
                        content=f"向量检索出错: {str(e)}",
                        score=0,
                        metadata={"error": str(e)},
                    )
                ],
                total=0,
            )

    def _retrieve_hybrid(self, question: str, limit: int) -> EvidenceList:
        neo4j_results = self._retrieve_from_neo4j(question, limit // 3)
        milvus_results = self._retrieve_from_milvus(question, limit // 3)
        sql_results = self._retrieve_from_sql_tasks(question, limit // 3)

        combined = neo4j_results.evidences + milvus_results.evidences + sql_results.evidences
        combined.sort(key=lambda x: x.score, reverse=True)

        return EvidenceList(
            route=RetrievalRoute.HYBRID,
            evidences=combined[:limit],
            total=len(combined),
        )

    def _retrieve_from_sql_tasks(self, question: str, limit: int) -> EvidenceList:
        """
        从PostgreSQL的SQL任务中检索相关内容

        通过关键词匹配查找相关的SQL任务
        """
        import re

        keywords = self._extract_keywords_from_question(question)
        if not keywords:
            return EvidenceList(
                route=RetrievalRoute.HYBRID,
                evidences=[],
                total=0,
            )

        financial_terms = {'利润', '毛利', '收入', '成本', '销售额', '净利润', '毛利率', '纯利润', '盈利'}
        is_financial_question = any(kw in financial_terms for kw in keywords)

        all_tasks = self.pg.get_all_sql_tasks()
        matched_tasks = []

        for task in all_tasks:
            score = 0.0
            matched_content = []
            keyword_hits = set()

            task_name_lower = task.task_name.lower()
            for kw in keywords:
                if kw.lower() in task_name_lower:
                    score += 0.4
                    keyword_hits.add(kw)

            if task.insert_table:
                table_lower = task.insert_table.lower()
                for kw in keywords:
                    if kw.lower() in table_lower:
                        score += 0.25
                        matched_content.append(f"输出表: {task.insert_table}")
                        keyword_hits.add(kw)

            sql_text_lower = task.sql_text.lower() if task.sql_text else ""
            for kw in keywords:
                if kw.lower() in sql_text_lower:
                    score += 0.2
                    keyword_hits.add(kw)

            for field in task.select_fields:
                field_text = (field.column_name + field.alias + field.expression).lower()
                for kw in keywords:
                    if kw.lower() in field_text:
                        score += 0.15
                        keyword_hits.add(kw)
                        if field.alias:
                            matched_content.append(f"{field.alias}: {field.expression}")
                        elif field.column_name:
                            matched_content.append(f"{field.column_name}: {field.expression}")

            for table in task.tables:
                table_text = (table.table + table.alias).lower()
                for kw in keywords:
                    if kw.lower() in table_text:
                        score += 0.1
                        keyword_hits.add(kw)

            for cond in task.where_conditions:
                cond_lower = cond.lower() if isinstance(cond, str) else str(cond).lower()
                for kw in keywords:
                    if kw.lower() in cond_lower:
                        score += 0.05
                        keyword_hits.add(kw)

            if len(keyword_hits) >= 2:
                score *= 1.5
            elif len(keyword_hits) >= 1 and is_financial_question:
                score *= 1.3

            if score > 0:
                content_parts = [f"任务: {task.task_name}"]
                if task.insert_table:
                    content_parts.append(f"输出表: {task.insert_table}")
                if matched_content:
                    content_parts.append("相关字段: " + "; ".join(matched_content[:5]))
                content_parts.append(f"SQL类型: {task.sql_type.value}")
                content_parts.append(f"来源工作流: {task.workflow_name}")
                if sql_text_lower:
                    preview = task.sql_text[:200].replace('\n', ' ')
                    content_parts.append(f"SQL片段: {preview}...")

                matched_tasks.append(Evidence(
                    source="postgresql:sql_task",
                    content="\n".join(content_parts),
                    score=min(score, 0.9),
                    metadata={
                        "task_code": task.task_code,
                        "task_name": task.task_name,
                        "insert_table": task.insert_table,
                        "keyword_hits": list(keyword_hits),
                    },
                ))

        matched_tasks.sort(key=lambda x: x.score, reverse=True)

        return EvidenceList(
            route=RetrievalRoute.HYBRID,
            evidences=matched_tasks[:limit],
            total=len(matched_tasks),
        )

    def _extract_keywords_from_question(self, question: str) -> list[str]:
        """
        从问题中提取关键词

        匹配中英文、包含"利润"、"收入"等财务术语
        """
        import re

        keywords = []

        chinese_pattern = re.compile(r'[\u4e00-\u9fa5]{2,}')
        keywords.extend(chinese_pattern.findall(question))

        english_pattern = re.compile(r'[a-zA-Z]{3,}')
        keywords.extend(english_pattern.findall(question))

        stopwords = {'什么', '怎么', '如何', '哪些', '哪个', '为什么', '因为', '所以', '这个', '那个', '请问', '我想', '要', '的', '吗', '呢', '吧', '啊'}
        keywords = [kw for kw in keywords if kw not in stopwords and len(kw) >= 2]

        return list(set(keywords))[:10]

    def _extract_entities(self, question: str) -> dict[str, list[str]]:
        entities = {}
        keywords = ["表", "报表", "指标", "字段", "SQL"]
        for kw in keywords:
            if kw in question:
                entities[kw] = [kw]
        return entities

    def _find_table_in_question(self, question: str) -> str | None:
        import re
        match = re.search(r"[\u4e00-\u9fa5a-zA-Z_]+(?:表|报表)", question)
        if match:
            return match.group(0)
        return None

    def _get_lineage_paths(self, table_name: str) -> list[dict]:
        query = """
        MATCH p=(t:PhysicalTable {table: $table_name})-[*..3]-(n)
        RETURN p
        LIMIT 10
        """
        try:
            results = self.neo4j.run(query, {"table_name": table_name})
            return [dict(r) for r in results]
        except Exception:
            return []