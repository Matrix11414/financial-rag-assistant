from src.infra.postgres_client import PostgresClient
from src.domain.models import Report, ReportStatus
from datetime import datetime

c = PostgresClient('localhost', 5432, 'finance_rag', 'postgres', 'postgres')

with c.get_cursor() as cur:
    cur.execute('''
        SELECT DISTINCT b.report_id, b.report_name, s.workflow_name, s.workflow_code
        FROM bi_models b
        INNER JOIN sql_tasks s ON b.insert_table = s.insert_table
        WHERE b.report_id IS NOT NULL AND b.report_id != ''
    ''')

    rows = cur.fetchall()
    print(f'找到 {len(rows)} 个唯一的 report 需要写入 reports 表')

    count = 0
    for row in rows:
        report_id = row['report_id']
        report_name = row['report_name']
        workflow_name = row['workflow_name'] or ''
        workflow_code = row['workflow_code'] or ''

        report = Report(
            name=report_name,
            code=report_id,
            workflow_name=workflow_name,
            workflow_code=workflow_code,
            status=ReportStatus.ACTIVE,
        )

        report_id = c.upsert_report(report)
        count += 1
        print(f'  [{count}] {report_id}: {report_name} ({workflow_code})')

print(f'\n完成: 共写入 {count} 条记录到 reports 表')
