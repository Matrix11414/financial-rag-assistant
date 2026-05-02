from src.infra.postgres_client import PostgresClient
c = PostgresClient('localhost', 5432, 'finance_rag', 'postgres', 'postgres')

with c.get_cursor() as cur:
    print('=== bi_models insert_table ===')
    cur.execute('SELECT report_id, report_name, insert_table FROM bi_models')
    for row in cur.fetchall():
        print(f'  {row["report_id"]}: {row["report_name"]} -> {row["insert_table"]}')

    print()
    print('=== sql_tasks insert_table (前10) ===')
    cur.execute('SELECT DISTINCT insert_table FROM sql_tasks LIMIT 10')
    for row in cur.fetchall():
        print(f'  {row["insert_table"]}')

    print()
    print('=== 匹配测试 ===')
    cur.execute('''
        SELECT b.insert_table as bi_insert, s.insert_table as sql_insert
        FROM bi_models b
        LEFT JOIN sql_tasks s ON b.insert_table = s.insert_table
    ''')
    for row in cur.fetchall():
        print(f'  bi_models: {row["bi_insert"]}')
        print(f'  sql_tasks: {row["sql_insert"]}')
        print()
