from src.infra.postgres_client import PostgresClient
c = PostgresClient('localhost', 5432, 'finance_rag', 'postgres', 'postgres')

with c.get_cursor() as cur:
    cur.execute('''
        SELECT DISTINCT r.report_name, r.sub_report_name, m.bi_model_name, s.insert_table
        FROM sql_tasks s
        INNER JOIN bi_model_mappings m ON s.insert_table = m.physical_table
        INNER JOIN bi_report_sub_reports r ON m.bi_model_name = r.bi_model_name
        ORDER BY r.report_name, r.sub_report_name
    ''')

    print('sql_tasks 通过 bi_model_mappings 关联到 bi_report_sub_reports 的报表:')
    print()

    current_report = None
    for row in cur.fetchall():
        if row['report_name'] != current_report:
            current_report = row['report_name']
            print(f'【{row["report_name"]}】')

        print(f'  - sub_report: {row["sub_report_name"]}')
        print(f'    bi_model: {row["bi_model_name"]}')
        print(f'    insert_table: {row["insert_table"]}')
        print()

    print('=' * 50)
    cur.execute('''
        SELECT COUNT(DISTINCT r.report_name) as report_count,
               COUNT(DISTINCT r.sub_report_name) as sub_report_count
        FROM sql_tasks s
        INNER JOIN bi_model_mappings m ON s.insert_table = m.physical_table
        INNER JOIN bi_report_sub_reports r ON m.bi_model_name = r.bi_model_name
    ''')
    row = cur.fetchone()
    print(f'共 {row["report_count"]} 个报表, {row["sub_report_count"]} 个子报表')
