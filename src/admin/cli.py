"""
命令行工具 - 提供数据摄入和管理功能
"""
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
load_dotenv()

import click

from ..ingestion.doris_sql.extractor import DolphinWorkflowExtractor
from ..ingestion.doris_sql.parser import parse_sql
from ..ingestion.report_linker import ReportLinker
from ..domain.models import (
    Report,
    SQLTask,
    ParsedColumn,
    ParsedTable,
    SQLTaskType,
    ReportStatus,
)
from ..infra.postgres_client import PostgresClient
from ..knowledge_graph import Neo4jClient, Neo4jWriter
from ..vector_store import ChromaClient, Embedder


class AppContext:
    """全局应用上下文"""

    def __init__(self):
        self.pg_client: PostgresClient | None = None


pass_context = click.make_pass_decorator(AppContext, ensure=True)


@click.group()
def cli():
    """财务RAG助手 - 命令行工具"""
    pass


@cli.group()
def ingest():
    """数据摄入命令组"""
    pass


@cli.group()
def kg():
    """知识图谱命令组"""
    pass


@cli.group()
def vector():
    """向量存储命令组"""
    pass


@ingest.command()
@click.option('--file', '-f', 'json_path', required=True, help='海豚工作流JSON文件路径')
@click.option('--host', default='localhost', help='PostgreSQL主机地址')
@click.option('--port', default=5432, type=int, help='PostgreSQL端口')
@click.option('--database', default='finance_rag', help='数据库名')
@click.option('--user', default='postgres', help='数据库用户')
@click.option('--password', default='postgres', help='数据库密码')
@click.option('--workflow-name', 'workflow_name', help='指定工作流名称（不指定则处理所有）')
@pass_context
def json(ctx: AppContext, json_path: str, host: str, port: int, database: str, user: str, password: str, workflow_name: str | None):
    """
    解析海豚工作流JSON文件，将SQL任务解析后存入数据库

    流程：
    1. 解析JSON文件，提取工作流和SQL任务
    2. 使用SQLGlot解析每条SQL，提取字段、表、条件等
    3. 存储到PostgreSQL的reports和sql_tasks表
    """
    click.echo(f"开始摄入数据...")
    click.echo(f"JSON文件: {json_path}")
    click.echo(f"数据库: {host}:{port}/{database}")

    try:
        extractor = DolphinWorkflowExtractor(json_path)
    except Exception as e:
        click.echo(f"错误: 无法加载JSON文件: {e}", err=True)
        return

    docs_root = Path(__file__).parent.parent.parent / "storage" / "raw_documents"
    linker = ReportLinker(str(docs_root))
    click.echo(f"报表索引已加载: {linker.get_table_count()} 张表, {linker.get_report_count()} 个报表")

    workflows = extractor.list_workflows()
    if not workflows:
        click.echo("错误: 未找到任何工作流")
        return

    click.echo(f"\n发现 {len(workflows)} 个工作流:")
    for wf in workflows:
        click.echo(f"  - {wf['name']} (code={wf['code']}, SQL任务={wf['sql_task_count']})")

    try:
        pg_client = PostgresClient(host, port, database, user, password)
        pg_client.init_tables()
        click.echo("\n数据库表初始化完成")

        click.echo("\n解析 BI_MODEL SQL...")
        bi_models = linker.parse_bi_models(pg_client)
        click.echo(f"BI_MODEL 解析完成: {len(bi_models)} 个模型")
    except Exception as e:
        click.echo(f"错误: 无法连接数据库: {e}", err=True)
        return

    total_tasks = 0
    total_saved = 0

    for wf in workflows:
        wf_code = wf['code']
        wf_name = wf['name']

        if workflow_name and wf_name != workflow_name:
            continue

        click.echo(f"\n处理工作流: {wf_name}")

        sql_tasks = extractor.get_all_sql_tasks(wf_code)
        if not sql_tasks:
            click.echo(f"  无SQL任务")
            continue

        for task_info in sql_tasks:
            total_tasks += 1
            task_name = task_info['name']
            sql_text = task_info['sql']

            click.echo(f"  解析任务: {task_name}...", nl=False)

            if not sql_text or not sql_text.strip():
                click.echo(f"  跳过（空SQL）")
                continue

            try:
                parsed = parse_sql(sql_text, read_dialect='doris')
                insert_table = parsed.get('insert_table')
                report_ids = linker.get_report_ids_by_table(insert_table) if insert_table else []

                task = SQLTask(
                    task_name=task_name,
                    task_code=str(task_info['code']),
                    workflow_name=wf_name,
                    workflow_code=str(wf_code),
                    datasource=str(task_info.get('datasource')) if task_info.get('datasource') else None,
                    sql_type=_detect_sql_type(sql_text),
                    insert_table=insert_table,
                    report_ids=report_ids,
                    sql_text=sql_text,
                    ctes=parsed.get('ctes', {}),
                    select_fields=[ParsedColumn(**f) for f in parsed.get('select_fields', [])],
                    tables=[ParsedTable(**t) for t in parsed.get('tables', [])],
                    where_conditions=parsed.get('where_conditions', []),
                    group_by=parsed.get('group_by', []),
                    order_by=parsed.get('order_by', []),
                    parsed_at=datetime.now(),
                )

                task_id = pg_client.upsert_sql_task(task)
                total_saved += 1
                click.echo(f"  [OK] (id={task_id})")
            except Exception as e:
                click.echo(f"  [X] 解析失败: {e}")
                click.echo(f"      SQL前100字符: {sql_text[:100] if sql_text else 'empty'}")

    click.echo(f"\n{'='*50}")
    click.echo(f"摄入完成: 共处理 {total_tasks} 个任务，成功 {total_saved} 个")
    click.echo(f"数据已存储到数据库 {database} 的 reports、sql_tasks 和 bi_models 表")

    pg_client.close()


@cli.command()
@click.option('--host', default='localhost', help='PostgreSQL主机地址')
@click.option('--port', default=5432, type=int, help='PostgreSQL端口')
@click.option('--database', default='finance_rag', help='数据库名')
@click.option('--user', default='postgres', help='数据库用户')
@click.option('--password', default='postgres', help='数据库密码')
@click.option('--workflow-code', type=str, help='按工作流编码筛选')
def list_reports(host: str, port: int, database: str, user: str, password: str, workflow_code: str | None):
    """列出数据库中的报表和SQL任务"""
    try:
        pg_client = PostgresClient(host, port, database, user, password)
    except Exception as e:
        click.echo(f"错误: 无法连接数据库: {e}", err=True)
        return

    if workflow_code:
        tasks = pg_client.get_sql_tasks_by_workflow(workflow_code)
        click.echo(f"\n工作流 {workflow_code} 下的SQL任务 (共 {len(tasks)} 个):")
        for task in tasks:
            click.echo(f"\n  任务: {task.task_name} (code={task.task_code})")
            click.echo(f"  SQL类型: {task.sql_type.value}")
            click.echo(f"  数据源: {task.datasource}")
            click.echo(f"  表: {[t.table for t in task.tables]}")
            click.echo(f"  字段数: {len(task.select_fields)}")
            click.echo(f"  WHERE条件数: {len(task.where_conditions)}")
    else:
        reports = pg_client.get_all_reports()
        click.echo(f"\n报表列表 (共 {len(reports)} 个):")
        for report in reports:
            click.echo(f"  - {report.name} (code={report.code}, status={report.status.value})")

    pg_client.close()


@kg.command()
@click.option('--neo4j-uri', default='bolt://localhost:7687', help='Neo4j连接URI')
@click.option('--neo4j-user', default='neo4j', help='Neo4j用户名')
@click.option('--neo4j-password', default='password', help='Neo4j密码')
@click.option('--pg-host', default='localhost', help='PostgreSQL主机')
@click.option('--pg-port', default=5432, type=int, help='PostgreSQL端口')
@click.option('--pg-database', default='finance_rag', help='数据库名')
@click.option('--pg-user', default='postgres', help='数据库用户')
@click.option('--pg-password', default='postgres', help='数据库密码')
@click.option('--clear', is_flag=True, help='清空现有图数据后同步')
def sync(neo4j_uri: str, neo4j_user: str, neo4j_password: str, pg_host: str, pg_port: int, pg_database: str, pg_user: str, pg_password: str, clear: bool):
    """从PostgreSQL同步数据到Neo4j图数据库"""
    click.echo("开始同步数据到Neo4j...")

    try:
        neo4j_client = Neo4jClient(neo4j_uri, neo4j_user, neo4j_password)
        if not neo4j_client.verify_connectivity():
            click.echo("错误: 无法连接到Neo4j", err=True)
            return
        click.echo(f"Neo4j连接成功: {neo4j_uri}")

        if clear:
            deleted = neo4j_client.clear_all()
            click.echo(f"已清空现有数据，删除节点数: {deleted}")

        pg_client = PostgresClient(pg_host, pg_port, pg_database, pg_user, pg_password)
        click.echo(f"PostgreSQL连接成功: {pg_host}:{pg_port}/{pg_database}")

        writer = Neo4jWriter(neo4j_client)
        click.echo("开始同步...")

        stats = writer.sync_from_pg(pg_client)

        click.echo(f"\n同步完成:")
        click.echo(f"  - 物理表节点: {stats.get('tables', 0)}")
        click.echo(f"  - SQL任务节点: {stats.get('tasks', 0)}")
        click.echo(f"  - BI报表节点: {stats.get('bi_models', 0)}")

        pg_client.close()
        neo4j_client.close()

    except Exception as e:
        click.echo(f"错误: {e}", err=True)


@kg.command()
@click.option('--neo4j-uri', default='bolt://localhost:7687', help='Neo4j连接URI')
@click.option('--neo4j-user', default='neo4j', help='Neo4j用户名')
@click.option('--neo4j-password', default='password', help='Neo4j密码')
@click.option('--table', '-t', required=True, help='表名')
@click.option('--direction', '-d', default='upstream', type=click.Choice(['upstream', 'downstream']), help='血缘方向')
@click.option('--depth', default=3, type=int, help='追溯深度')
def lineage(neo4j_uri: str, neo4j_user: str, neo4j_password: str, table: str, direction: str, depth: int):
    """查询表的上下游血缘关系"""
    click.echo(f"查询血缘: {table} (方向={direction}, 深度={depth})")

    try:
        neo4j_client = Neo4jClient(neo4j_uri, neo4j_user, neo4j_password)
        if not neo4j_client.verify_connectivity():
            click.echo("错误: 无法连接到Neo4j", err=True)
            return

        writer = Neo4jWriter(neo4j_client)

        if direction == 'upstream':
            results = writer.get_lineage_upstream(table, depth)
        else:
            results = writer.get_lineage_downstream(table, depth)

        click.echo(f"\n找到 {len(results)} 条路径:")

        for i, row in enumerate(results, 1):
            nodes = row.get('nodes_list', [])
            click.echo(f"\n路径 {i}:")
            for j, node in enumerate(nodes):
                node_label = list(node.labels)[0] if hasattr(node, 'labels') else 'Unknown'
                props = dict(node)
                if node_label == 'PhysicalTable':
                    click.echo(f"  [{j+1}] PhysicalTable: {props.get('table', '?')}")
                elif node_label == 'SQLTask':
                    click.echo(f"  [{j+1}] SQLTask: {props.get('name', '?')} ({props.get('code', '?')})")
                elif node_label == 'Report':
                    click.echo(f"  [{j+1}] Report: {props.get('name', '?')} ({props.get('id', '?')})")

        neo4j_client.close()

    except Exception as e:
        click.echo(f"错误: {e}", err=True)


@kg.command()
@click.option('--neo4j-uri', default='bolt://localhost:7687', help='Neo4j连接URI')
@click.option('--neo4j-user', default='neo4j', help='Neo4j用户名')
@click.option('--neo4j-password', default='password', help='Neo4j密码')
def stats(neo4j_uri: str, neo4j_user: str, neo4j_password: str):
    """查看Neo4j图数据库统计信息"""
    try:
        neo4j_client = Neo4jClient(neo4j_uri, neo4j_user, neo4j_password)
        if not neo4j_client.verify_connectivity():
            click.echo("错误: 无法连接到Neo4j", err=True)
            return

        click.echo("图数据库统计:\n")

        for label in ['Report', 'SQLTask', 'PhysicalTable']:
            result = neo4j_client.run_single(f"MATCH (n:{label}) RETURN count(n) as count")
            count = result['count'] if result else 0
            click.echo(f"  {label}: {count}")

        for rel_type in ['READS_FROM', 'WRITES_TO', 'HAS_SQL']:
            result = neo4j_client.run_single(f"MATCH ()-[r:{rel_type}]->() RETURN count(r) as count")
            count = result['count'] if result else 0
            click.echo(f"  {rel_type}: {count}")

        neo4j_client.close()

    except Exception as e:
        click.echo(f"错误: {e}", err=True)


def _detect_sql_type(sql_text: str) -> SQLTaskType:
    """根据SQL文本内容检测SQL类型"""
    sql_upper = sql_text.strip().upper()
    if sql_upper.startswith('SELECT'):
        return SQLTaskType.SELECT
    elif sql_upper.startswith('INSERT'):
        return SQLTaskType.INSERT
    elif sql_upper.startswith('CREATE TABLE'):
        return SQLTaskType.CREATE_TABLE
    else:
        return SQLTaskType.OTHER


@vector.command()
@click.option('--persist-dir', default='./storage/chroma', help='Chroma持久化目录')
@click.option('--collection', default='financial_documents', help='Collection名称')
@click.option('--docs-root', default='./storage/raw_documents', help='文档根目录')
@click.option('--backend', default='jina', type=click.Choice(['jina', 'siliconflow', 'deepseek', 'local']), help='Embedding后端')
@click.option('--api-key', default=None, help='API密钥')
@click.option('--clear', is_flag=True, help='清空现有向量数据')
def embed(persist_dir: str, collection: str, docs_root: str, backend: str, api_key: str | None, clear: bool):
    """将文档向量化并存储到Chroma"""
    import os

    click.echo(f"开始向量化文档...")
    click.echo(f"后端: {backend}")
    click.echo(f"Collection: {collection}")

    if not api_key:
        api_key = os.environ.get(f"{backend.upper()}_API_KEY", "")

    try:
        embedder = Embedder(backend=backend, api_key=api_key)
        click.echo(f"Embedding模型: {embedder.model}")

        chroma_client = ChromaClient(persist_dir, collection)

        if clear:
            try:
                chroma_client.delete_collection()
                click.echo("已清空现有向量数据")
            except Exception:
                pass

        collection = chroma_client.get_collection()
        click.echo(f"Chroma Collection: {collection.name}, 当前文档数: {collection.count()}")

        from ..ingestion.documents import MarkdownLoader, ExcelLoader
        from ..ingestion.documents.chunker import TextChunker

        md_loader = MarkdownLoader(docs_root)
        excel_loader = ExcelLoader(docs_root)
        chunker = TextChunker(chunk_size=500, chunk_overlap=50)

        all_chunks = []

        click.echo("\n加载Markdown文档...")
        md_docs = md_loader.load_all()
        click.echo(f"  加载了 {len(md_docs)} 个Markdown文件")

        for doc in md_docs:
            metadata = doc.get("metadata", {})
            for chunk in doc.get("chunks", []):
                heading = chunk.get("heading", "")
                content = chunk.get("content", "")

                if heading and content:
                    text = f"{heading}\n\n{content}"
                else:
                    text = content

                if len(text) < 20:
                    continue

                chunk_metadata = {
                    "file_path": doc.get("file_path", ""),
                    "file_name": doc.get("file_name", ""),
                    "doc_type": metadata.get("doc_type", "unknown"),
                    "access_level": metadata.get("access_level", "internal"),
                    "report_id": metadata.get("report_id", ""),
                    "heading": heading,
                    "char_count": chunk.get("char_count", 0)
                }

                all_chunks.append((text, chunk_metadata))

        click.echo("\n加载Excel指标库...")
        excel_data = excel_loader.load_all()
        click.echo(f"  加载了 {len(excel_data)} 条指标数据")

        for item in excel_data:
            text = item.get("text", "")
            if len(text) < 20:
                continue

            chunk_metadata = {
                "source": item.get("source", ""),
                "doc_type": "kpi_library",
                "access_level": "external",
                "kpi_code": item.get("kpi_code", ""),
                "kpi_name": item.get("kpi_name", ""),
            }

            all_chunks.append((text, chunk_metadata))

        if not all_chunks:
            click.echo("错误: 没有找到可向量化文档", err=True)
            return

        click.echo(f"\n总计 {len(all_chunks)} 个文档块待向量化")

        batch_size = 10
        ids = []
        documents = []
        embeddings = []
        metadatas = []

        for i, (text, metadata) in enumerate(all_chunks):
            if i % batch_size == 0:
                click.echo(f"  处理进度: {i}/{len(all_chunks)}")

            try:
                embedding = embedder.embed_single(text)
            except Exception as e:
                click.echo(f"  [警告] 向量化失败: {text[:50]}... 错误: {e}")
                continue

            chunk_id = f"chunk_{i:05d}"
            ids.append(chunk_id)
            documents.append(text)
            embeddings.append(embedding)
            metadatas.append(metadata)

        if ids:
            click.echo(f"\n写入向量库 {len(ids)} 个文档块...")
            chroma_client.add_documents(ids, documents, embeddings, metadatas)

            final_count = chroma_client.count()
            click.echo(f"\n向量化完成!")
            click.echo(f"  Collection: {collection}")
            click.echo(f"  文档总数: {final_count}")
        else:
            click.echo("\n没有文档块成功向量化")

    except Exception as e:
        click.echo(f"错误: {e}", err=True)
        import traceback
        traceback.print_exc()


@vector.command()
@click.option('--persist-dir', default='./storage/chroma', help='Chroma持久化目录')
@click.option('--collection', default='financial_documents', help='Collection名称')
@click.option('--query', '-q', required=True, help='搜索查询')
@click.option('--n-results', default=5, type=int, help='返回结果数')
@click.option('--access-level', default=None, help='按access_level过滤')
@click.option('--backend', default='jina', type=click.Choice(['jina', 'siliconflow', 'deepseek', 'local']), help='Embedding后端')
@click.option('--api-key', default=None, help='API密钥')
def search(persist_dir: str, collection: str, query: str, n_results: int, access_level: str | None, backend: str, api_key: str | None):
    """语义搜索文档"""
    import os

    click.echo(f"搜索: {query}")

    if not api_key:
        api_key = os.environ.get(f"{backend.upper()}_API_KEY", "")

    try:
        embedder = Embedder(backend=backend, api_key=api_key)
        chroma_client = ChromaClient(persist_dir, collection)

        click.echo(f"生成查询向量...")
        query_embedding = embedder.embed_single(query)

        filters = {}
        if access_level:
            filters["access_level"] = access_level

        click.echo(f"执行向量搜索...")
        results = chroma_client.query(
            query_embedding=query_embedding,
            n_results=n_results,
            where=filters if filters else None
        )

        if not results or not results.get("ids"):
            click.echo("没有找到相关结果")
            return

        click.echo(f"\n找到 {len(results['ids'][0])} 条结果:\n")

        for i, (doc_id, doc, metadata, distance) in enumerate(zip(
            results["ids"][0],
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0]
        )):
            score = 1 - distance if distance is not None else 0
            click.echo(f"--- 结果 {i+1} (相似度: {score:.3f}) ---")

            if metadata.get("heading"):
                click.echo(f"标题: {metadata['heading']}")

            if metadata.get("file_name"):
                click.echo(f"来源: {metadata['file_name']}")

            if metadata.get("kpi_name"):
                click.echo(f"指标: {metadata['kpi_name']}")

            preview = doc[:200] + "..." if len(doc) > 200 else doc
            click.echo(f"内容: {preview}\n")

    except Exception as e:
        click.echo(f"错误: {e}", err=True)
        import traceback
        traceback.print_exc()


@vector.command()
@click.option('--persist-dir', default='./storage/chroma', help='Chroma持久化目录')
@click.option('--collection', default='financial_documents', help='Collection名称')
def stats(persist_dir: str, collection: str):
    """查看向量库统计信息"""
    try:
        chroma_client = ChromaClient(persist_dir, collection)
        collection = chroma_client.get_collection()

        click.echo(f"Chroma向量库统计:")
        click.echo(f"  Collection: {collection.name}")
        click.echo(f"  文档总数: {collection.count()}")

    except Exception as e:
        click.echo(f"错误: {e}", err=True)


if __name__ == '__main__':
    cli()
