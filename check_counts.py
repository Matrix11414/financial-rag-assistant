from src.infra.postgres_client import PostgresClient
c = PostgresClient('localhost', 5432, 'finance_rag', 'postgres', 'postgres')

with c.get_cursor() as cur:
    cur.execute('SELECT COUNT(*) as cnt FROM bi_models')
    print(f'bi_models: {cur.fetchone()["cnt"]}')

    cur.execute('SELECT COUNT(*) as cnt FROM sql_tasks')
    print(f'sql_tasks: {cur.fetchone()["cnt"]}')

    cur.execute('SELECT COUNT(*) as cnt FROM reports')
    print(f'reports: {cur.fetchone()["cnt"]}')

    print()

    cur.execute('''
        SELECT COUNT(*) as cnt
        FROM bi_models b
        INNER JOIN sql_tasks s ON b.insert_table = s.insert_table
    ''')
    print(f'bi_models INNER JOIN sql_tasks: {cur.fetchone()["cnt"]}')

    print()
    print('bi_models insert_table samples:')
    cur.execute('SELECT DISTINCT insert_table FROM bi_models LIMIT 5')
    for row in cur.fetchall():
        print(f'  [{row["insert_table"]}]')

    print()
    print('sql_tasks insert_table samples:')
    cur.execute('SELECT DISTINCT insert_table FROM sql_tasks LIMIT 5')
    for row in cur.fetchall():
        print(f'  [{row["insert_table"]}]')
