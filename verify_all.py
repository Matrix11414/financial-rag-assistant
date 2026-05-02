from src.infra.postgres_client import PostgresClient
c = PostgresClient('localhost', 5432, 'finance_rag', 'postgres', 'postgres')

with c.get_cursor() as cur:
    print('=== 数据统计 ===')
    for tbl in ['reports', 'sql_tasks', 'bi_models', 'bi_report_sub_reports', 'bi_model_mappings']:
        cur.execute(f'SELECT COUNT(*) as cnt FROM {tbl}')
        print(f'{tbl}: {cur.fetchone()["cnt"]} 条')

    print()
    print('=== 关联验证 ===')

    cur.execute('''
        SELECT s.id as task_id, s.task_name, s.insert_table,
               m.bi_model_name, r.report_name, r.sub_report_name,
               b.report_id as doc_report_id, b.report_name as doc_report_name,
               rp.name as report_name, rp.code as report_code
        FROM sql_tasks s
        LEFT JOIN bi_model_mappings m ON s.insert_table = m.physical_table
        LEFT JOIN bi_report_sub_reports r ON m.bi_model_name = r.bi_model_name
        LEFT JOIN bi_models b ON s.insert_table = b.insert_table
        LEFT JOIN reports rp ON b.report_id = rp.code
        WHERE s.id <= 5
    ''')

    print('sql_tasks 前5条的两路关联:')
    for row in cur.fetchall():
        print(f'\n任务 {row["task_id"]}: {row["task_name"]}')
        print(f'  insert_table: {row["insert_table"]}')
        print(f'  [一路] → bi_model_mappings: {row["bi_model_name"]} → bi_report_sub_reports: {row["report_name"]}/{row["sub_report_name"]}')
        print(f'  [另一路] → bi_models: {row["doc_report_id"]}:{row["doc_report_name"]} → reports: {row["report_code"]}/{row["report_name"]}')
