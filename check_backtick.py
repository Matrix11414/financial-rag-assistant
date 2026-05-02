from src.infra.postgres_client import PostgresClient
c = PostgresClient('localhost', 5432, 'finance_rag', 'postgres', 'postgres')

with c.get_cursor() as cur:
    cur.execute("SELECT DISTINCT insert_table FROM sql_tasks WHERE insert_table LIKE '%`%'")
    print('sql_tasks 中带反引号的 insert_table:')
    for row in cur.fetchall():
        print(f'  [{row["insert_table"]}]')

    print()
    cur.execute("SELECT DISTINCT physical_table FROM bi_model_mappings WHERE physical_table LIKE '%`%'")
    print('bi_model_mappings 中带反引号的 physical_table:')
    for row in cur.fetchall():
        print(f'  [{row["physical_table"]}]')

    print()
    cur.execute("SELECT DISTINCT insert_table FROM bi_models WHERE insert_table LIKE '%`%'")
    print('bi_models 中带反引号的 insert_table:')
    for row in cur.fetchall():
        print(f'  [{row["insert_table"]}]')
