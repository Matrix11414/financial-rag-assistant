from src.infra.postgres_client import PostgresClient
c = PostgresClient('localhost', 5432, 'finance_rag', 'postgres', 'postgres')

with c.get_cursor() as cur:
    cur.execute('''
        SELECT DISTINCT s.insert_table
        FROM sql_tasks s
        INNER JOIN bi_model_mappings m ON s.insert_table = m.physical_table
        LIMIT 10
    ''')
    print('sql_tasks.insert_table = bi_model_mappings.physical_table:')
    for row in cur.fetchall():
        print(f'  {row["insert_table"]}')

    print()

    cur.execute('''
        SELECT COUNT(*) as cnt
        FROM sql_tasks s
        INNER JOIN bi_model_mappings m ON s.insert_table = m.physical_table
    ''')
    print(f'匹配数量: {cur.fetchone()["cnt"]}')
