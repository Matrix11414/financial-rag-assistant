from src.infra.postgres_client import PostgresClient
c = PostgresClient('localhost', 5432, 'finance_rag', 'postgres', 'postgres')

with c.get_cursor() as cur:
    cur.execute('SELECT DISTINCT report_id, report_name FROM bi_models LIMIT 10')
    print('bi_models - report_id, report_name:')
    for row in cur.fetchall():
        print(f'  {row["report_id"]}: {row["report_name"]}')

    print()

    cur.execute('SELECT DISTINCT insert_table FROM sql_tasks LIMIT 10')
    print('sql_tasks - insert_table:')
    for row in cur.fetchall():
        print(f'  {row["insert_table"]}')

    print()

    cur.execute('SELECT bi_model_name, physical_table, db, table_name FROM bi_model_mappings LIMIT 5')
    print('bi_model_mappings sample:')
    for row in cur.fetchall():
        print(f'  {row["bi_model_name"]}: {row["physical_table"]} ({row["db"]}.{row["table_name"]})')
