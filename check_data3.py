from src.infra.postgres_client import PostgresClient
c = PostgresClient('localhost', 5432, 'finance_rag', 'postgres', 'postgres')

with c.get_cursor() as cur:
    print('=== 一路: sql_tasks → bi_model_mappings → bi_report_sub_reports ===')
    cur.execute('''
        SELECT s.insert_table, m.bi_model_name, r.report_name, r.sub_report_name
        FROM sql_tasks s
        INNER JOIN bi_model_mappings m ON s.insert_table = m.physical_table
        INNER JOIN bi_report_sub_reports r ON m.bi_model_name = r.bi_model_name
        LIMIT 5
    ''')
    print('sql_tasks.insert_table = bi_model_mappings.physical_table → bi_model_name → bi_report_sub_reports:')
    for row in cur.fetchall():
        print(f'  {row["insert_table"]}')
        print(f'    → {row["bi_model_name"]}')
        print(f'    → {row["report_name"]} / {row["sub_report_name"]}')

    print()
    print('=== 另一路: sql_tasks → bi_models → reports ===')

    cur.execute('''
        SELECT s.insert_table, s.task_name, b.report_id, b.report_name
        FROM sql_tasks s
        INNER JOIN bi_models b ON s.insert_table = b.insert_table
        LIMIT 5
    ''')
    print('sql_tasks.insert_table = bi_models.insert_table → report_id → reports:')
    for row in cur.fetchall():
        print(f'  {row["insert_table"]} ({row["task_name"]})')
        print(f'    → {row["report_id"]}: {row["report_name"]}')

    print()
    cur.execute('''
        SELECT COUNT(*) as cnt
        FROM sql_tasks s
        INNER JOIN bi_models b ON s.insert_table = b.insert_table
    ''')
    print(f'匹配bi_models数量: {cur.fetchone()["cnt"]}')
