"""
从Excel导入BI报表和数据模型映射到数据库
"""
import json
import re
from pathlib import Path

import click
import pandas as pd

from ..infra.postgres_client import PostgresClient
from ..domain.models import BiReportSubReport, BiModelMapping


def parse_physical_table(full_name: str) -> tuple[str, str, str]:
    """
    解析物理表全名

    Args:
        full_name: 库名.表名 格式的字符串

    Returns:
        (catalog, db, table_name)
    """
    if not full_name or pd.isna(full_name):
        return '', '', ''

    full_name = str(full_name).strip()
    if '.' in full_name:
        parts = full_name.split('.')
        if len(parts) >= 2:
            return '', parts[0], parts[-1]
    return '', '', full_name


def extract_bi_model_name(sql_text: str) -> str | None:
    """
    从SQL文本中提取数据模型名称

    Args:
        sql_text: SQL文本

    Returns:
        数据模型名称或None
    """
    if not sql_text or pd.isna(sql_text):
        return None

    sql_text = str(sql_text)
    patterns = [
        r'/\*=\s*(.+?)\s*=\*/',
        r'bi-model\s*=\s*([^\s*]+)',
        r'MODEL\s*=\s*([^\s*]+)',
    ]

    for pattern in patterns:
        match = re.search(pattern, sql_text, re.IGNORECASE)
        if match:
            return match.group(1).strip()

    return None


def import_bi_reports(pg_client: PostgresClient, excel_path: str) -> int:
    """
    从Excel导入BI报表子报表

    Args:
        pg_client: PostgreSQL客户端
        excel_path: bi_report_with_model.xlsx 路径

    Returns:
        导入的记录数量
    """
    df = pd.read_excel(excel_path)
    df = df.fillna('')

    col_group = '所属分组'
    col_report_name = '报表名称'
    col_sub_report = '报表内子报表名称'
    col_f_model = 'F_数据模型名称'

    count = 0
    for _, row in df.iterrows():
        group_path = row.get(col_group, '')
        report_name = row.get(col_report_name, '')
        sub_report_name = row.get(col_sub_report, '') or report_name
        bi_model_name = row.get(col_f_model, '')

        if not report_name or not bi_model_name:
            continue

        sub_report = BiReportSubReport(
            report_name=report_name,
            group_path=group_path,
            rank=int(row.get('RANK', 0)) if row.get('RANK', '') else 0,
            create_order=row.get('报表生成次序标识', ''),
            sub_report_name=sub_report_name,
            bi_model_name=bi_model_name,
        )
        pg_client.upsert_bi_report_sub_report(sub_report)
        count += 1

    return count


def import_bi_model_mappings(pg_client: PostgresClient, excel_path: str) -> int:
    """
    从Excel导入数据模型映射

    Args:
        pg_client: PostgreSQL客户端
        excel_path: model_mapping_table.xlsx 路径

    Returns:
        导入的映射数量
    """
    df = pd.read_excel(excel_path)
    df = df.fillna('')

    count = 0
    for _, row in df.iterrows():
        bi_model_name = row.get('数据模型名称', '')
        physical_table = row.get('物理表英文名称', '')

        if not bi_model_name:
            continue

        catalog, db, table_name = parse_physical_table(physical_table)

        sql_text = str(row.get('模型查询语句', '')) if not pd.isna(row.get('模型查询语句', '')) else ''

        mapping = BiModelMapping(
            bi_model_name=bi_model_name,
            physical_table=physical_table,
            catalog=catalog,
            db=db,
            table_name=table_name,
            sql_text=sql_text,
            source_file=excel_path,
        )
        pg_client.upsert_bi_model_mapping(mapping)
        count += 1

    return count


@click.command()
@click.option('--pg-host', default='localhost', help='PostgreSQL主机')
@click.option('--pg-port', default=5432, type=int, help='PostgreSQL端口')
@click.option('--pg-database', default='finance_rag', help='数据库名')
@click.option('--pg-user', default='postgres', help='数据库用户')
@click.option('--pg-password', default='postgres', help='数据库密码')
@click.option('--bi-report-file', 'bi_report_path', help='bi_report_with_model.xlsx路径')
@click.option('--model-mapping-file', 'model_mapping_path', help='model_mapping_table.xlsx路径')
def import_bi_data(
    pg_host: str,
    pg_port: int,
    pg_database: str,
    pg_user: str,
    pg_password: str,
    bi_report_path: str | None,
    model_mapping_path: str | None,
):
    """
    从Excel导入BI报表和数据模型映射到数据库
    """
    storage_dir = Path(__file__).parent.parent.parent / "storage" / "raw_documents"

    if bi_report_path is None:
        bi_report_path = str(storage_dir / "bi_report_with_model.xlsx")
    if model_mapping_path is None:
        model_mapping_path = str(storage_dir / "model_mapping_table.xlsx")

    click.echo("开始导入BI数据...")

    try:
        pg_client = PostgresClient(pg_host, pg_port, pg_database, pg_user, pg_password)
        pg_client.init_tables()
        click.echo("数据库表初始化完成")
    except Exception as e:
        click.echo(f"错误: 无法连接数据库: {e}", err=True)
        return

    try:
        if Path(bi_report_path).exists():
            click.echo(f"\n导入BI报表: {bi_report_path}")
            count = import_bi_reports(pg_client, bi_report_path)
            click.echo(f"  导入完成: {count} 个报表")
        else:
            click.echo(f"  文件不存在: {bi_report_path}")

        if Path(model_mapping_path).exists():
            click.echo(f"\n导入数据模型映射: {model_mapping_path}")
            count = import_bi_model_mappings(pg_client, model_mapping_path)
            click.echo(f"  导入完成: {count} 个映射")
        else:
            click.echo(f"  文件不存在: {model_mapping_path}")

        click.echo("\n导入完成!")

    except Exception as e:
        click.echo(f"错误: {e}", err=True)
        import traceback
        traceback.print_exc()
    finally:
        pg_client.close()


if __name__ == '__main__':
    import_bi_data()
