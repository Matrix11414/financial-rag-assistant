"""
Report Linker - 建立物理表到报表的关联索引

扫描 storage/raw_documents/*/3_开发文档/*.md
从 frontmatter 提取 report_id，从 SQL 代码块提取 INSERT INTO 表
建立 table_name → [report_id] 的倒排索引
"""
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import sqlglot
from sqlglot import exp, parse

from ..domain.models import BiModel, ParsedColumn, ParsedTable
from ..infra.postgres_client import PostgresClient


class ReportLinker:
    """
    报表链接器

    通过物理表名建立 Dolphin SQL Task 到业务报表的关联
    """

    def __init__(self, docs_root: str):
        """
        初始化报表链接器

        Args:
            docs_root: 文档根目录，如 storage/raw_documents
        """
        self.docs_root = Path(docs_root)
        self.table_to_reports: dict[str, list[str]] = {}
        self._build_index()

    def _build_index(self) -> None:
        """扫描所有开发文档，建立表→报表倒排索引"""
        self.table_to_reports.clear()

        md_files = list(self.docs_root.glob("**/3_开发文档/*.md"))

        for md_file in md_files:
            report_ids = self._extract_report_ids(md_file)
            if not report_ids:
                continue

            insert_tables = self._extract_insert_tables(md_file)
            for table in insert_tables:
                if table not in self.table_to_reports:
                    self.table_to_reports[table] = []
                for report_id in report_ids:
                    if report_id not in self.table_to_reports[table]:
                        self.table_to_reports[table].append(report_id)

    def _extract_report_ids(self, md_file: Path) -> list[str]:
        """
        从 .md 文件 frontmatter 提取 report_id

        Args:
            md_file: .md 文件路径

        Returns:
            report_id 列表
        """
        content = md_file.read_text(encoding="utf-8")
        frontmatter_match = re.match(r"^\*{3,}\n(.*?)\n\-+", content, re.DOTALL)
        if not frontmatter_match:
            return []

        frontmatter = frontmatter_match.group(1)
        frontmatter = re.sub(r'\\([_\[\]])', r'\1', frontmatter)
        report_id_match = re.search(r"report_id:\s*[\"']?([\w_]+)[\"']?", frontmatter)
        if report_id_match:
            return [report_id_match.group(1)]
        return []

    def _extract_tables_from_sql(self, sql_text: str) -> list[str]:
        """
        从 SQL 文本提取物理表名（INSERT INTO 和 SELECT FROM）

        Args:
            sql_text: SQL 文本

        Returns:
            物理表名列表
        """
        tables = []
        sql_text = re.sub(r"`", "", sql_text)

        insert_matches = re.finditer(r"INSERT\s+INTO\s+([^\s\(]+)", sql_text, re.IGNORECASE)
        for m in insert_matches:
            table_name = m.group(1).strip()
            if table_name:
                tables.append(table_name)

        try:
            parsed = parse(sql_text, read="doris")
            for node in parsed:
                if isinstance(node, exp.Insert):
                    table_node = node.this
                    if isinstance(table_node, exp.Table):
                        table_sql = table_node.sql(dialect="doris")
                        if table_sql:
                            tables.append(table_sql)
                elif isinstance(node, exp.Select):
                    for table_node in node.find_all(exp.Table):
                        table_sql = table_node.sql(dialect="doris")
                        if table_sql:
                            tables.append(table_sql)
        except Exception:
            from_matches = re.finditer(r'FROM\s+([^\s\(;,\)]+)', sql_text, re.IGNORECASE)
            for m in from_matches:
                table_name = m.group(1).strip()
                if table_name:
                    tables.append(table_name)

        return tables

    def _extract_insert_tables(self, md_file: Path) -> list[str]:
        """
        从 .md 文件的 SQL 代码块提取物理表名

        Args:
            md_file: .md 文件路径

        Returns:
            物理表名列表
        """
        content = md_file.read_text(encoding="utf-8")
        sql_blocks = re.findall(r"```(?:sql)?\s*([\s\S]*?)```", content, re.IGNORECASE)

        all_tables = []
        for block in sql_blocks:
            tables = self._extract_tables_from_sql(block)
            all_tables.extend(tables)

        return list(set(all_tables))

    def get_report_ids_by_table(self, table_name: str) -> list[str]:
        """
        根据表名查找关联的报表 ID

        Args:
            table_name: 物理表名

        Returns:
            关联的 report_id 列表
        """
        return self.table_to_reports.get(table_name, [])

    def get_all_tables(self) -> list[str]:
        """
        获取所有已索引的表名

        Returns:
            表名列表
        """
        return list(self.table_to_reports.keys())

    def get_report_count(self) -> int:
        """获取已索引的报表数量"""
        unique_reports = set()
        for report_ids in self.table_to_reports.values():
            unique_reports.update(report_ids)
        return len(unique_reports)

    def get_table_count(self) -> int:
        """获取已索引的表数量"""
        return len(self.table_to_reports)

    def parse_bi_models(self, pg_client: PostgresClient) -> list[BiModel]:
        """
        解析所有开发文档中的 BI_MODEL SQL 并存入数据库

        Args:
            pg_client: PostgreSQL客户端

        Returns:
            解析成功的 BiModel 列表
        """
        bi_models = []
        md_files = list(self.docs_root.glob("**/3_开发文档/*.md"))

        for md_file in md_files:
            report_ids = self._extract_report_ids(md_file)
            report_name = self._extract_report_name(md_file)
            if not report_ids:
                continue

            bi_models_in_file = self._extract_bi_models(md_file, report_ids[0], report_name)
            for model in bi_models_in_file:
                model.source_file = str(md_file)
                model.parsed_at = datetime.now()
                model_id = pg_client.upsert_bi_model(model)
                model.id = model_id
                bi_models.append(model)

        return bi_models

    def _extract_report_name(self, md_file: Path) -> str | None:
        """从文件名提取报表名称"""
        content = md_file.read_text(encoding="utf-8")
        frontmatter_match = re.match(r"^\*{3,}\n(.*?)\n\-+", content, re.DOTALL)
        if not frontmatter_match:
            return None

        frontmatter = frontmatter_match.group(1)
        name_match = re.search(r"name:\s*[\"']?([^\"'\n]+)[\"']?", frontmatter)
        if name_match:
            return name_match.group(1).strip()
        return None

    def _extract_bi_models(self, md_file: Path, report_id: str, report_name: str | None) -> list[BiModel]:
        """
        从 .md 文件提取 BI_MODEL SQL 并解析

        Args:
            md_file: .md 文件路径
            report_id: 报表ID
            report_name: 报表名称

        Returns:
            BiModel 列表
        """
        content = md_file.read_text(encoding="utf-8")
        bi_models = []

        bi_model_blocks = re.findall(
            r"#\s*BI_MODEL\s*```(?:sql)?\s*([\s\S]*?)```",
            content,
            re.IGNORECASE
        )

        for block in bi_model_blocks:
            block = block.strip()
            if not block:
                continue

            tables = self._extract_tables_from_sql(block)
            for insert_table in tables:
                sqlglot_objects = self._parse_sql_object(block)
                bi_model = BiModel(
                    report_id=report_id,
                    report_name=report_name,
                    insert_table=insert_table,
                    sql_text=block,
                    select_fields=sqlglot_objects.get('select_fields', []),
                    tables=sqlglot_objects.get('tables', []),
                )
                bi_models.append(bi_model)

        return bi_models

    def _parse_sql_object(self, sql_text: str) -> dict[str, list]:
        """
        解析 SQL 文本获取字段和表信息

        Args:
            sql_text: SQL 文本

        Returns:
            包含 select_fields 和 tables 的字典
        """
        select_fields = []
        tables = []

        try:
            parsed = parse(sql_text, read="doris")
            for node in parsed:
                if isinstance(node, exp.Insert):
                    table_node = node.this
                    if isinstance(table_node, exp.Table):
                        tables.append(ParsedTable(
                            table=table_node.name,
                            alias=table_node.alias or "",
                            raw=table_node.sql(dialect="doris")
                        ))

                    select_node = node.find(exp.Select)
                    if select_node:
                        for col in select_node.find_all(exp.Column):
                            select_fields.append(ParsedColumn(
                                column_name=col.name,
                                table=col.table,
                                expression=col.sql(dialect="doris")
                            ))

                elif isinstance(node, exp.Select):
                    for table_node in node.find_all(exp.Table):
                        tables.append(ParsedTable(
                            table=table_node.name,
                            alias=table_node.alias or "",
                            raw=table_node.sql(dialect="doris")
                        ))

                    for col in node.find_all(exp.Column):
                        select_fields.append(ParsedColumn(
                            column_name=col.name,
                            table=col.table,
                            expression=col.sql(dialect="doris")
                        ))
        except Exception:
            pass

        return {'select_fields': select_fields, 'tables': tables}
