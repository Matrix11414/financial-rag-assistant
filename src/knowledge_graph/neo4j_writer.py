"""
Neo4j图数据写入器 - 从PostgreSQL同步数据到Neo4j
"""
from datetime import datetime
from typing import Any

from .schema import NodeLabel, RelType
from .neo4j_client import Neo4jClient
from ..domain.models import BiModel


class Neo4jWriter:
    """
    Neo4j数据写入器

    负责将PostgreSQL中的结构化数据同步到Neo4j图数据库
    """

    def __init__(self, neo4j_client: Neo4jClient):
        """
        初始化写入器

        Args:
            neo4j_client: Neo4j客户端
        """
        self.neo4j = neo4j_client

    def sync_from_pg(self, pg_client) -> dict[str, int]:
        """
        从PostgreSQL同步所有数据到Neo4j

        Args:
            pg_client: PostgreSQL客户端

        Returns:
            同步统计 {节点类型: 数量}
        """
        stats = {}

        stats['tables'] = self.sync_tables(pg_client)
        stats['tasks'] = self.sync_sql_tasks(pg_client)
        stats['bi_models'] = self.sync_bi_models(pg_client)

        return stats

    def sync_tables(self, pg_client) -> int:
        """
        同步物理表节点

        从sql_tasks中提取所有物理表，建立PhysicalTable节点

        Args:
            pg_client: PostgreSQL客户端

        Returns:
            同步的表数量
        """
        sql_tasks = pg_client.get_all_sql_tasks()
        all_tables: set[tuple] = set()

        for task in sql_tasks:
            for table in task.tables:
                key = (table.catalog, table.db, table.table)
                all_tables.add(key)

        count = 0
        for catalog, db, table_name in all_tables:
            self.upsert_table(catalog, db, table_name)
            count += 1

        return count

    def upsert_table(self, catalog: str | None, db: str | None, table_name: str) -> None:
        """
        插入或更新表节点

        Args:
            catalog: 目录
            db: 数据库
            table_name: 表名
        """
        query = """
        MERGE (t:PhysicalTable {table: $table_name})
        ON CREATE SET
            t.catalog = $catalog,
            t.db = $db,
            t.created_at = $now
        ON MATCH SET
            t.catalog = $catalog,
            t.db = $db
        """
        self.neo4j.run(query, {
            'catalog': catalog or '',
            'db': db or '',
            'table_name': table_name,
            'now': datetime.now().isoformat()
        })

    def sync_sql_tasks(self, pg_client) -> int:
        """
        同步SQL任务节点及其关系

        Args:
            pg_client: PostgreSQL客户端

        Returns:
            同步的任务数量
        """
        sql_tasks = pg_client.get_all_sql_tasks()
        count = 0

        for task in sql_tasks:
            self.upsert_sql_task(task)

            for table in task.tables:
                self.upsert_table(table.catalog, table.db, table.table)

                self.create_relation(
                    from_node=(NodeLabel.SQL_TASK.value, 'code', task.task_code),
                    to_node=(NodeLabel.PHYSICAL_TABLE.value, 'table', table.table),
                    rel_type=RelType.READS_FROM.value
                )

            if task.insert_table:
                self.upsert_table(None, None, task.insert_table)
                self.create_relation(
                    from_node=(NodeLabel.SQL_TASK.value, 'code', task.task_code),
                    to_node=(NodeLabel.PHYSICAL_TABLE.value, 'table', task.insert_table),
                    rel_type=RelType.WRITES_TO.value
                )

            count += 1

        return count

    def upsert_sql_task(self, task) -> None:
        """
        插入或更新SQL任务节点

        Args:
            task: SQLTask对象
        """
        query = """
        MERGE (s:SQLTask {code: $code})
        ON CREATE SET
            s.name = $name,
            s.task_type = $task_type,
            s.workflow_name = $workflow_name,
            s.workflow_code = $workflow_code,
            s.sql_text = $sql_text,
            s.insert_table = $insert_table,
            s.created_at = $now
        ON MATCH SET
            s.name = $name,
            s.task_type = $task_type,
            s.workflow_name = $workflow_name,
            s.workflow_code = $workflow_code,
            s.sql_text = $sql_text,
            s.insert_table = $insert_table
        """
        self.neo4j.run(query, {
            'code': task.task_code,
            'name': task.task_name,
            'task_type': task.sql_type.value if hasattr(task.sql_type, 'value') else str(task.sql_type),
            'workflow_name': task.workflow_name,
            'workflow_code': str(task.workflow_code),
            'sql_text': task.sql_text[:1000] if task.sql_text else '',
            'insert_table': task.insert_table or '',
            'now': datetime.now().isoformat()
        })

    def sync_bi_models(self, pg_client) -> int:
        """
        同步BI模型节点

        Args:
            pg_client: PostgreSQL客户端

        Returns:
            同步的BI模型数量
        """
        bi_models = pg_client.get_all_bi_models()
        count = 0

        for model in bi_models:
            self.upsert_bi_model(model)
            count += 1

        return count

    def upsert_bi_model(self, model: BiModel) -> None:
        """
        插入或更新BI模型节点

        Args:
            model: BiModel对象
        """
        query = """
        MERGE (r:Report {id: $report_id})
        ON CREATE SET
            r.name = $report_name,
            r.insert_table = $insert_table,
            r.created_at = $now
        ON MATCH SET
            r.name = $report_name,
            r.insert_table = $insert_table
        """
        self.neo4j.run(query, {
            'report_id': model.report_id,
            'report_name': model.report_name or '',
            'insert_table': model.insert_table or '',
            'now': datetime.now().isoformat()
        })

        if model.insert_table:
            self.upsert_table(None, None, model.insert_table)
            self.create_relation(
                from_node=(NodeLabel.REPORT.value, 'id', model.report_id),
                to_node=(NodeLabel.PHYSICAL_TABLE.value, 'table', model.insert_table),
                rel_type=RelType.WRITES_TO.value
            )

    def create_relation(
        self,
        from_node: tuple[str, str, Any],
        to_node: tuple[str, str, Any],
        rel_type: str,
        properties: dict[str, Any] | None = None
    ) -> None:
        """
        创建关系

        Args:
            from_node: 源节点 (label, key, value)
            to_node: 目标节点 (label, key, value)
            rel_type: 关系类型
            properties: 关系属性
        """
        from_label, from_key, from_val = from_node
        to_label, to_key, to_val = to_node

        query = f"""
        MATCH (a:{from_label} {{{from_key}: $from_val}})
        MATCH (b:{to_label} {{{to_key}: $to_val}})
        MERGE (a)-[r:{rel_type}]->(b)
        ON CREATE SET r.created_at = $now
        """
        params = {
            'from_val': str(from_val),
            'to_val': str(to_val),
            'now': datetime.now().isoformat()
        }
        if properties:
            params.update(properties)

        self.neo4j.run(query, params)

    def get_lineage_upstream(self, table_name: str, depth: int = 3) -> list[dict]:
        """
        查询表的上游血缘

        Args:
            table_name: 表名
            depth: 追溯深度

        Returns:
            血缘路径列表
        """
        query = f"""
        MATCH path = (t:PhysicalTable {{table: $table_name}})<-[:READS_FROM*1..{depth}]-(s:SQLTask)
        RETURN path,
               nodes(path) as nodes_list,
               relationships(path) as rels_list
        """
        results = self.neo4j.run(query, {'table_name': table_name})
        return results

    def get_lineage_downstream(self, table_name: str, depth: int = 3) -> list[dict]:
        """
        查询表的下游影响

        Args:
            table_name: 表名
            depth: 追溯深度

        Returns:
            影响路径列表
        """
        query = f"""
        MATCH path = (t:PhysicalTable {{table: $table_name}})<-[:WRITES_TO*1..{depth}]-(r:Report)
        RETURN path,
               nodes(path) as nodes_list,
               relationships(path) as rels_list
        """
        results = self.neo4j.run(query, {'table_name': table_name})
        return results
