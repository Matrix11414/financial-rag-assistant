from src.infra.postgres_client import PostgresClient
c = PostgresClient('localhost', 5432, 'finance_rag', 'postgres', 'postgres')

with c.get_cursor() as cur:
    print('=== Current Table Counts ===')
    for tbl in ['reports', 'sql_tasks', 'bi_models', 'bi_report_sub_reports', 'bi_model_mappings']:
        cur.execute(f'SELECT COUNT(*) as cnt FROM {tbl}')
        print(f'{tbl}: {cur.fetchone()["cnt"]}')

    print()
    print('=== bi_models content ===')
    cur.execute('SELECT * FROM bi_models')
    for row in cur.fetchall():
        print(row)

    print()
    print('=== reports content ===')
    cur.execute('SELECT * FROM reports')
    for row in cur.fetchall():
        print(row)
