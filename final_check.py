from src.infra.postgres_client import PostgresClient
c = PostgresClient('localhost', 5432, 'finance_rag', 'postgres', 'postgres')

with c.get_cursor() as cur:
    print('=== 数据统计 ===')
    for tbl in ['reports', 'sql_tasks', 'bi_models', 'bi_report_sub_reports', 'bi_model_mappings']:
        cur.execute(f'SELECT COUNT(*) as cnt FROM {tbl}')
        print(f'{tbl}: {cur.fetchone()["cnt"]} 条')

    print()
    print('=== reports 表 ===')
    cur.execute('SELECT code, name, workflow_name, workflow_code FROM reports')
    for row in cur.fetchall():
        print(f'  {row["code"]}: {row["name"]} | {row["workflow_code"]}')

    print()
    print('=== bi_models 表 ===')
    cur.execute('SELECT report_id, report_name, insert_table FROM bi_models')
    for row in cur.fetchall():
        print(f'  {row["report_id"]}: {row["report_name"]} -> {row["insert_table"]}')
