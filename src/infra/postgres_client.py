"""
PostgreSQL客户端 - 连接数据库并操作reports和sql_tasks表
"""
import json
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Generator

import psycopg2
from psycopg2 import sql
from psycopg2.extras import RealDictCursor, Json

from ..domain.models import Report, SQLTask, ReportStatus, BiModel


class PostgresClient:
    """
    PostgreSQL数据库客户端

    提供reports和sql_tasks表的基础CRUD操作
    """

    def __init__(self, host: str, port: int, database: str, user: str, password: str):
        """
        初始化PostgreSQL客户端

        Args:
            host: 数据库主机地址
            port: 数据库端口
            database: 数据库名
            user: 用户名
            password: 密码
        """
        self.conn_params = {
            'host': host,
            'port': port,
            'database': database,
            'user': user,
            'password': password,
        }
        self._conn = None

    def _get_connection(self):
        """获取数据库连接"""
        if self._conn is None or self._conn.closed:
            self._conn = psycopg2.connect(**self.conn_params)
        return self._conn

    @contextmanager
    def get_cursor(self, commit: bool = True) -> Generator:
        """
        获取数据库游标的上下文管理器

        Args:
            commit: 是否自动提交，默认True

        Yields:
            游标对象
        """
        conn = self._get_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        try:
            yield cursor
            if commit:
                conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            cursor.close()

    def init_tables(self) -> None:
        """
        初始化数据库表

        创建reports和sql_tasks表（如不存在）
        """
        create_reports_sql = """
        CREATE TABLE IF NOT EXISTS reports (
            id SERIAL PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            code VARCHAR(100) NOT NULL UNIQUE,
            workflow_name VARCHAR(255) NOT NULL,
            workflow_code VARCHAR(50) NOT NULL,
            status VARCHAR(50) NOT NULL DEFAULT 'draft',
            description TEXT,
            owner VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """

        create_sql_tasks_sql = """
        CREATE TABLE IF NOT EXISTS sql_tasks (
            id SERIAL PRIMARY KEY,
            report_id INTEGER REFERENCES reports(id) ON DELETE SET NULL,
            report_ids TEXT[] DEFAULT '{}',
            task_name VARCHAR(255) NOT NULL,
            task_code VARCHAR(100) NOT NULL,
            workflow_name VARCHAR(255) NOT NULL,
            workflow_code VARCHAR(50) NOT NULL,
            datasource VARCHAR(100),
            sql_type VARCHAR(50) NOT NULL DEFAULT 'OTHER',
            insert_table VARCHAR(255),
            sql_text TEXT NOT NULL,
            ctes JSONB DEFAULT '{}',
            select_fields JSONB DEFAULT '[]',
            tables JSONB DEFAULT '[]',
            where_conditions JSONB DEFAULT '[]',
            group_by JSONB DEFAULT '[]',
            order_by JSONB DEFAULT '[]',
            parsed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(task_code, workflow_code)
        );
        """

        create_bi_models_sql = """
        CREATE TABLE IF NOT EXISTS bi_models (
            id SERIAL PRIMARY KEY,
            report_id VARCHAR(100) NOT NULL,
            report_name VARCHAR(255),
            insert_table VARCHAR(255) NOT NULL,
            sql_text TEXT NOT NULL,
            select_fields JSONB DEFAULT '[]',
            tables JSONB DEFAULT '[]',
            source_file VARCHAR(500),
            parsed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(report_id, insert_table)
        );
        """

        create_bi_report_sub_reports_sql = """
        CREATE TABLE IF NOT EXISTS bi_report_sub_reports (
            id SERIAL PRIMARY KEY,
            report_name VARCHAR(255) NOT NULL,
            group_path VARCHAR(500) NOT NULL,
            rank INTEGER DEFAULT 0,
            create_order VARCHAR(100) DEFAULT '',
            sub_report_name VARCHAR(255) NOT NULL,
            bi_model_name VARCHAR(255) NOT NULL,
            status VARCHAR(50) DEFAULT 'active',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(report_name, sub_report_name, bi_model_name)
        );
        """

        create_bi_model_mappings_sql = """
        CREATE TABLE IF NOT EXISTS bi_model_mappings (
            id SERIAL PRIMARY KEY,
            bi_model_name VARCHAR(255) NOT NULL UNIQUE,
            physical_table VARCHAR(500) NOT NULL,
            catalog VARCHAR(100) DEFAULT '',
            db VARCHAR(100) DEFAULT '',
            table_name VARCHAR(255) NOT NULL,
            sql_text TEXT DEFAULT '',
            source_file VARCHAR(500),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """

        create_audit_logs_sql = """
        CREATE TABLE IF NOT EXISTS audit_logs (
            id SERIAL PRIMARY KEY,
            user_id VARCHAR(100) DEFAULT 'anonymous',
            session_id VARCHAR(100) DEFAULT '',
            question TEXT NOT NULL,
            route VARCHAR(50) NOT NULL,
            confidence FLOAT DEFAULT 0.0,
            sources_count INTEGER DEFAULT 0,
            answer_preview TEXT,
            duration_ms INTEGER DEFAULT 0,
            ip_address VARCHAR(50) DEFAULT '',
            user_agent TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """

        with self.get_cursor() as cursor:
            cursor.execute(create_reports_sql)
            cursor.execute(create_sql_tasks_sql)
            cursor.execute(create_bi_models_sql)
            cursor.execute(create_bi_report_sub_reports_sql)
            cursor.execute(create_bi_model_mappings_sql)
            cursor.execute(create_audit_logs_sql)

    def insert_report(self, report: Report) -> int:
        """
        插入报表记录

        Args:
            report: Report模型实例

        Returns:
            新记录的ID
        """
        sql = """
        INSERT INTO reports (name, code, workflow_name, workflow_code, status, description, owner, created_at, updated_at)
        VALUES (%(name)s, %(code)s, %(workflow_name)s, %(workflow_code)s, %(status)s, %(description)s, %(owner)s, %(created_at)s, %(updated_at)s)
        RETURNING id;
        """
        params = {
            'name': report.name,
            'code': report.code,
            'workflow_name': report.workflow_name,
            'workflow_code': report.workflow_code,
            'status': report.status.value if isinstance(report.status, ReportStatus) else report.status,
            'description': report.description,
            'owner': report.owner,
            'created_at': report.created_at or datetime.now(),
            'updated_at': report.updated_at or datetime.now(),
        }

        with self.get_cursor() as cursor:
            cursor.execute(sql, params)
            result = cursor.fetchone()
            return result['id']

    def upsert_report(self, report: Report) -> int:
        """
        插入或更新报表记录（基于code判断）

        Args:
            report: Report模型实例

        Returns:
            报表ID
        """
        sql = """
        INSERT INTO reports (name, code, workflow_name, workflow_code, status, description, owner, created_at, updated_at)
        VALUES (%(name)s, %(code)s, %(workflow_name)s, %(workflow_code)s, %(status)s, %(description)s, %(owner)s, %(created_at)s, %(updated_at)s)
        ON CONFLICT (code) DO UPDATE SET
            name = EXCLUDED.name,
            workflow_name = EXCLUDED.workflow_name,
            workflow_code = EXCLUDED.workflow_code,
            status = EXCLUDED.status,
            description = EXCLUDED.description,
            owner = EXCLUDED.owner,
            updated_at = CURRENT_TIMESTAMP
        RETURNING id;
        """
        params = {
            'name': report.name,
            'code': report.code,
            'workflow_name': report.workflow_name,
            'workflow_code': report.workflow_code,
            'status': report.status.value if isinstance(report.status, ReportStatus) else report.status,
            'description': report.description,
            'owner': report.owner,
            'created_at': report.created_at or datetime.now(),
            'updated_at': report.updated_at or datetime.now(),
        }

        with self.get_cursor() as cursor:
            cursor.execute(sql, params)
            result = cursor.fetchone()
            return result['id']

    def get_report_by_code(self, code: str) -> Report | None:
        """
        根据code获取报表

        Args:
            code: 报表code

        Returns:
            Report对象或None
        """
        sql = "SELECT * FROM reports WHERE code = %s;"

        with self.get_cursor(commit=False) as cursor:
            cursor.execute(sql, (code,))
            row = cursor.fetchone()
            if row:
                row['status'] = ReportStatus(row['status'])
                return Report(**dict(row))
            return None

    def get_all_reports(self, status: ReportStatus | None = None) -> list[Report]:
        """
        获取所有报表

        Args:
            status: 可选，按状态筛选

        Returns:
            Report列表
        """
        if status:
            sql = "SELECT * FROM reports WHERE status = %s ORDER BY updated_at DESC;"
            params = (status.value,)
        else:
            sql = "SELECT * FROM reports ORDER BY updated_at DESC;"
            params = None

        with self.get_cursor(commit=False) as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            return [Report(**dict(row), status=ReportStatus(row['status'])) for row in rows]

    def insert_sql_task(self, task: SQLTask) -> int:
        """
        插入SQL任务记录

        Args:
            task: SQLTask模型实例

        Returns:
            新记录的ID
        """
        sql = """
        INSERT INTO sql_tasks (
            report_id, report_ids, task_name, task_code, workflow_name, workflow_code,
            datasource, sql_type, insert_table, sql_text, ctes, select_fields,
            tables, where_conditions, group_by, order_by, parsed_at
        )
        VALUES (
            %(report_id)s, %(report_ids)s, %(task_name)s, %(task_code)s, %(workflow_name)s, %(workflow_code)s,
            %(datasource)s, %(sql_type)s, %(insert_table)s, %(sql_text)s, %(ctes)s, %(select_fields)s,
            %(tables)s, %(where_conditions)s, %(group_by)s, %(order_by)s, %(parsed_at)s
        )
        RETURNING id;
        """
        params = {
            'report_id': task.report_id,
            'report_ids': task.report_ids,
            'task_name': task.task_name,
            'task_code': task.task_code,
            'workflow_name': task.workflow_name,
            'workflow_code': task.workflow_code,
            'datasource': task.datasource,
            'sql_type': task.sql_type.value if hasattr(task.sql_type, 'value') else task.sql_type,
            'insert_table': task.insert_table,
            'sql_text': task.sql_text,
            'ctes': Json(task.ctes),
            'select_fields': Json([f.model_dump() if hasattr(f, 'model_dump') else f for f in task.select_fields]),
            'tables': Json([t.model_dump() if hasattr(t, 'model_dump') else t for t in task.tables]),
            'where_conditions': Json(task.where_conditions),
            'group_by': Json(task.group_by),
            'order_by': Json(task.order_by),
            'parsed_at': task.parsed_at or datetime.now(),
        }

        with self.get_cursor() as cursor:
            cursor.execute(sql, params)
            result = cursor.fetchone()
            return result['id']

    def upsert_sql_task(self, task: SQLTask) -> int:
        """
        插入或更新SQL任务记录（基于task_code和workflow_code判断）

        Args:
            task: SQLTask模型实例

        Returns:
            任务ID
        """
        sql = """
        INSERT INTO sql_tasks (
            report_id, report_ids, task_name, task_code, workflow_name, workflow_code,
            datasource, sql_type, insert_table, sql_text, ctes, select_fields,
            tables, where_conditions, group_by, order_by, parsed_at
        )
        VALUES (
            %(report_id)s, %(report_ids)s, %(task_name)s, %(task_code)s, %(workflow_name)s, %(workflow_code)s,
            %(datasource)s, %(sql_type)s, %(insert_table)s, %(sql_text)s, %(ctes)s, %(select_fields)s,
            %(tables)s, %(where_conditions)s, %(group_by)s, %(order_by)s, %(parsed_at)s
        )
        ON CONFLICT (task_code, workflow_code) DO UPDATE SET
            report_id = EXCLUDED.report_id,
            report_ids = EXCLUDED.report_ids,
            task_name = EXCLUDED.task_name,
            datasource = EXCLUDED.datasource,
            sql_type = EXCLUDED.sql_type,
            insert_table = EXCLUDED.insert_table,
            sql_text = EXCLUDED.sql_text,
            ctes = EXCLUDED.ctes,
            select_fields = EXCLUDED.select_fields,
            tables = EXCLUDED.tables,
            where_conditions = EXCLUDED.where_conditions,
            group_by = EXCLUDED.group_by,
            order_by = EXCLUDED.order_by,
            parsed_at = CURRENT_TIMESTAMP
        RETURNING id;
        """
        params = {
            'report_id': task.report_id,
            'report_ids': task.report_ids,
            'task_name': task.task_name,
            'task_code': task.task_code,
            'workflow_name': task.workflow_name,
            'workflow_code': task.workflow_code,
            'datasource': task.datasource,
            'sql_type': task.sql_type.value if hasattr(task.sql_type, 'value') else task.sql_type,
            'insert_table': task.insert_table,
            'sql_text': task.sql_text,
            'ctes': Json(task.ctes),
            'select_fields': Json([f.model_dump() if hasattr(f, 'model_dump') else f for f in task.select_fields]),
            'tables': Json([t.model_dump() if hasattr(t, 'model_dump') else t for t in task.tables]),
            'where_conditions': Json(task.where_conditions),
            'group_by': Json(task.group_by),
            'order_by': Json(task.order_by),
            'parsed_at': task.parsed_at or datetime.now(),
        }

        with self.get_cursor() as cursor:
            cursor.execute(sql, params)
            result = cursor.fetchone()
            return result['id']

    def get_sql_tasks_by_workflow(self, workflow_code: str) -> list[SQLTask]:
        """
        根据工作流编码获取SQL任务列表

        Args:
            workflow_code: 工作流编码

        Returns:
            SQLTask列表
        """
        sql = "SELECT * FROM sql_tasks WHERE workflow_code = %s ORDER BY id;"

        with self.get_cursor(commit=False) as cursor:
            cursor.execute(sql, (workflow_code,))
            rows = cursor.fetchall()
            return [self._row_to_sql_task(row) for row in rows]

    def get_all_sql_tasks(self) -> list[SQLTask]:
        """
        获取所有SQL任务

        Returns:
            SQLTask列表
        """
        sql = "SELECT * FROM sql_tasks ORDER BY id;"

        with self.get_cursor(commit=False) as cursor:
            cursor.execute(sql)
            rows = cursor.fetchall()
            return [self._row_to_sql_task(row) for row in rows]

    def get_sql_tasks_by_report(self, report_id: int) -> list[SQLTask]:
        """
        根据报表ID获取SQL任务列表

        Args:
            report_id: 报表ID

        Returns:
            SQLTask列表
        """
        sql = "SELECT * FROM sql_tasks WHERE report_id = %s ORDER BY id;"

        with self.get_cursor(commit=False) as cursor:
            cursor.execute(sql, (report_id,))
            rows = cursor.fetchall()
            return [self._row_to_sql_task(row) for row in rows]

    def _row_to_sql_task(self, row: dict) -> SQLTask:
        """将数据库行转换为SQLTask模型"""
        from ..domain.models import ParsedColumn, ParsedTable, SQLTaskType

        row_dict = dict(row)
        row_dict['sql_type'] = SQLTaskType(row_dict['sql_type'])

        row_dict['ctes'] = row_dict['ctes'] or {}
        row_dict['select_fields'] = [ParsedColumn(**f) for f in (row_dict['select_fields'] or [])]
        row_dict['tables'] = [ParsedTable(**t) for t in (row_dict['tables'] or [])]
        row_dict['where_conditions'] = row_dict['where_conditions'] or []
        row_dict['group_by'] = row_dict['group_by'] or []
        row_dict['order_by'] = row_dict['order_by'] or []

        return SQLTask(**row_dict)

    def upsert_bi_model(self, model: BiModel) -> int:
        """
        插入或更新BI模型记录

        Args:
            model: BiModel模型实例

        Returns:
            模型ID
        """
        sql = """
        INSERT INTO bi_models (
            report_id, report_name, insert_table, sql_text, select_fields,
            tables, source_file, parsed_at
        )
        VALUES (
            %(report_id)s, %(report_name)s, %(insert_table)s, %(sql_text)s, %(select_fields)s,
            %(tables)s, %(source_file)s, %(parsed_at)s
        )
        ON CONFLICT (report_id, insert_table) DO UPDATE SET
            report_name = EXCLUDED.report_name,
            sql_text = EXCLUDED.sql_text,
            select_fields = EXCLUDED.select_fields,
            tables = EXCLUDED.tables,
            source_file = EXCLUDED.source_file,
            parsed_at = CURRENT_TIMESTAMP
        RETURNING id;
        """
        params = {
            'report_id': model.report_id,
            'report_name': model.report_name,
            'insert_table': model.insert_table,
            'sql_text': model.sql_text,
            'select_fields': Json([f.model_dump() if hasattr(f, 'model_dump') else f for f in model.select_fields]),
            'tables': Json([t.model_dump() if hasattr(t, 'model_dump') else t for t in model.tables]),
            'source_file': model.source_file,
            'parsed_at': model.parsed_at or datetime.now(),
        }

        with self.get_cursor() as cursor:
            cursor.execute(sql, params)
            result = cursor.fetchone()
            return result['id']

    def get_bi_models_by_report(self, report_id: str) -> list[BiModel]:
        """
        根据报表ID获取BI模型列表

        Args:
            report_id: 报表ID

        Returns:
            BiModel列表
        """
        sql = "SELECT * FROM bi_models WHERE report_id = %s ORDER BY id;"

        with self.get_cursor(commit=False) as cursor:
            cursor.execute(sql, (report_id,))
            rows = cursor.fetchall()
            return [self._row_to_bi_model(row) for row in rows]

    def get_all_bi_models(self) -> list[BiModel]:
        """
        获取所有BI模型

        Returns:
            BiModel列表
        """
        sql = "SELECT * FROM bi_models ORDER BY report_id, id;"

        with self.get_cursor(commit=False) as cursor:
            cursor.execute(sql)
            rows = cursor.fetchall()
            return [self._row_to_bi_model(row) for row in rows]

    def _row_to_bi_model(self, row: dict) -> BiModel:
        """将数据库行转换为BiModel模型"""
        from ..domain.models import ParsedColumn, ParsedTable

        row_dict = dict(row)
        row_dict['select_fields'] = [ParsedColumn(**f) for f in (row_dict['select_fields'] or [])]
        row_dict['tables'] = [ParsedTable(**t) for t in (row_dict['tables'] or [])]

        return BiModel(**row_dict)

    def upsert_bi_report_sub_report(self, sub_report) -> int:
        """
        插入或更新BI报表子报表

        Args:
            sub_report: BiReportSubReport模型实例

        Returns:
            记录ID
        """
        sql = """
        INSERT INTO bi_report_sub_reports (report_name, group_path, rank, create_order, sub_report_name, bi_model_name, status)
        VALUES (%(report_name)s, %(group_path)s, %(rank)s, %(create_order)s, %(sub_report_name)s, %(bi_model_name)s, %(status)s)
        ON CONFLICT (report_name, sub_report_name, bi_model_name) DO UPDATE SET
            group_path = EXCLUDED.group_path,
            rank = EXCLUDED.rank,
            create_order = EXCLUDED.create_order,
            status = EXCLUDED.status,
            updated_at = CURRENT_TIMESTAMP
        RETURNING id;
        """
        params = {
            'report_name': sub_report.report_name,
            'group_path': sub_report.group_path,
            'rank': sub_report.rank,
            'create_order': sub_report.create_order,
            'sub_report_name': sub_report.sub_report_name,
            'bi_model_name': sub_report.bi_model_name,
            'status': sub_report.status.value if hasattr(sub_report.status, 'value') else sub_report.status,
        }
        with self.get_cursor() as cursor:
            cursor.execute(sql, params)
            result = cursor.fetchone()
            return result['id']

    def get_all_bi_report_sub_reports(self) -> list:
        """
        获取所有BI报表子报表

        Returns:
            BiReportSubReport列表
        """
        from ..domain.models import BiReportSubReport
        sql = "SELECT * FROM bi_report_sub_reports ORDER BY group_path, rank;"
        with self.get_cursor(commit=False) as cursor:
            cursor.execute(sql)
            rows = cursor.fetchall()
            return [self._row_to_bi_report_sub_report(row) for row in rows]

    def _row_to_bi_report_sub_report(self, row: dict):
        """将数据库行转换为BiReportSubReport模型"""
        from ..domain.models import BiReportSubReport, ReportStatus
        row_dict = dict(row)
        if isinstance(row_dict.get('status'), str):
            row_dict['status'] = ReportStatus(row_dict['status'])
        return BiReportSubReport(**row_dict)

    def upsert_bi_model_mapping(self, mapping) -> int:
        """
        插入或更新数据模型映射

        Args:
            mapping: BiModelMapping模型实例

        Returns:
            记录ID
        """
        sql = """
        INSERT INTO bi_model_mappings (bi_model_name, physical_table, catalog, db, table_name, sql_text, source_file)
        VALUES (%(bi_model_name)s, %(physical_table)s, %(catalog)s, %(db)s, %(table_name)s, %(sql_text)s, %(source_file)s)
        ON CONFLICT (bi_model_name) DO UPDATE SET
            physical_table = EXCLUDED.physical_table,
            catalog = EXCLUDED.catalog,
            db = EXCLUDED.db,
            table_name = EXCLUDED.table_name,
            sql_text = EXCLUDED.sql_text,
            source_file = EXCLUDED.source_file
        RETURNING id;
        """
        params = {
            'bi_model_name': mapping.bi_model_name,
            'physical_table': mapping.physical_table,
            'catalog': mapping.catalog,
            'db': mapping.db,
            'table_name': mapping.table_name,
            'sql_text': mapping.sql_text,
            'source_file': mapping.source_file,
        }
        with self.get_cursor() as cursor:
            cursor.execute(sql, params)
            result = cursor.fetchone()
            return result['id']

    def get_all_bi_model_mappings(self) -> list:
        """
        获取所有数据模型映射

        Returns:
            BiModelMapping列表
        """
        from ..domain.models import BiModelMapping
        sql = "SELECT * FROM bi_model_mappings ORDER BY bi_model_name;"
        with self.get_cursor(commit=False) as cursor:
            cursor.execute(sql)
            rows = cursor.fetchall()
            return [self._row_to_bi_model_mapping(row) for row in rows]

    def _row_to_bi_model_mapping(self, row: dict):
        """将数据库行转换为BiModelMapping模型"""
        from ..domain.models import BiModelMapping
        return BiModelMapping(**dict(row))

    def get_bi_model_mapping_by_name(self, bi_model_name: str):
        """根据数据模型名称获取映射"""
        from ..domain.models import BiModelMapping
        sql = "SELECT * FROM bi_model_mappings WHERE bi_model_name = %s;"
        with self.get_cursor(commit=False) as cursor:
            cursor.execute(sql, (bi_model_name,))
            row = cursor.fetchone()
            return self._row_to_bi_model_mapping(row) if row else None

    def insert_audit_log(
        self,
        question: str,
        route: str,
        confidence: float,
        sources_count: int,
        answer_preview: str | None,
        duration_ms: int,
        user_id: str = "anonymous",
        session_id: str = "",
        ip_address: str = "",
        user_agent: str = ""
    ) -> int:
        """
        插入审计日志记录

        Args:
            question: 用户问题
            route: 检索路由 (neo4j/milvus/hybrid)
            confidence: 路由置信度
            sources_count: 检索到的来源数量
            answer_preview: 回答预览（前200字符）
            duration_ms: 查询耗时（毫秒）
            user_id: 用户ID
            session_id: 会话ID
            ip_address: IP地址
            user_agent: User-Agent

        Returns:
            新记录的ID
        """
        sql = """
        INSERT INTO audit_logs (
            user_id, session_id, question, route, confidence,
            sources_count, answer_preview, duration_ms, ip_address, user_agent
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id;
        """
        params = (
            user_id,
            session_id,
            question,
            route,
            confidence,
            sources_count,
            answer_preview[:200] if answer_preview else None,
            duration_ms,
            ip_address,
            user_agent
        )

        with self.get_cursor() as cursor:
            cursor.execute(sql, params)
            result = cursor.fetchone()
            return result['id']

    def close(self) -> None:
        """关闭数据库连接"""
        if self._conn and not self._conn.closed:
            self._conn.close()
            self._conn = None