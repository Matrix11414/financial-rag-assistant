from src.infra.postgres_client import PostgresClient
c = PostgresClient('localhost', 5432, 'finance_rag', 'postgres', 'postgres')

with c.get_cursor() as cur:
    cur.execute('SELECT COUNT(*) as cnt FROM reports')
    print(f'reports 表总记录数: {cur.fetchone()["cnt"]}')

    print()
    cur.execute('SELECT code, name, workflow_name, workflow_code FROM reports LIMIT 10')
    print('reports 表前10条:')
    for row in cur.fetchall():
        print(f'  {row["code"]}: {row["name"]} | workflow: {row["workflow_code"]}')

    print()
    cur.execute('SELECT code, COUNT(*) as cnt FROM reports GROUP BY code HAVING cnt > 1')
    dup = cur.fetchall()
    if dup:
        print(f'重复的 report_id (code): {len(dup)} 个')
        for row in dup:
            print(f'  {row["code"]}: {row["cnt"]} 次')
    else:
        print('没有重复的 report_id')
