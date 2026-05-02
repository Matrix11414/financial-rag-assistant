"""
SQL解析模块 - 使用SQLGlot解析SQL文本，提取表、字段、条件等元信息
"""
from typing import Any
import sqlglot
from sqlglot import exp, parse


class SQLParser:
    def __init__(self, sql_text: str, read_dialect: str = 'doris'):
        """
        初始化SQL解析器

        Args:
            sql_text: SQL文本
            read_dialect: SQL方言，默认doris
        """
        self.sql_text = sql_text
        self.read_dialect = read_dialect
        self._parsed = None
        self._ctes: dict[str, str] = {}
        self._parse()

    def _parse(self) -> None:
        """解析SQL文本，提取AST和CTE信息"""
        try:
            self._parsed = parse(self.sql_text, read=self.read_dialect)[0]
            self._extract_ctes()
        except Exception as e:
            raise ValueError(f"SQL解析失败: {e}")

    def _extract_ctes(self) -> None:
        """遍历AST，提取所有CTE(Common Table Expression)表达式"""
        self._ctes.clear()
        for node in self._parsed.walk():
            if isinstance(node, exp.CTE):
                cte_name = node.alias
                self._ctes[cte_name] = node.this.sql(dialect=self.read_dialect)

    def get_ctes(self) -> dict[str, str]:
        """获取所有CTE表达式"""
        return self._ctes.copy()

    def extract_select_fields(self) -> list[dict[str, Any]]:
        """
        提取SELECT字段及其别名

        Returns:
            字段列表，每项包含:
            - type: 表达式类型名
            - alias: 别名（如有）
            - expression: 表达式文本
            - raw: 原始文本
            - column_name: 列名（仅Column类型）
            - table: 表名（仅Column类型）
            - func_name: 函数名（仅Func类型）
            - is_expression: 是否为表达式（Binary/Unary）
        """
        fields = []
        for node in self._parsed.walk():
            if isinstance(node, exp.Select):
                for select_expr in node.expressions:
                    field_info = {
                        'type': type(select_expr).__name__,
                    }

                    # 处理带别名的表达式
                    if isinstance(select_expr, exp.Alias):
                        field_info['alias'] = select_expr.alias
                        field_info['expression'] = select_expr.this.sql(dialect=self.read_dialect)
                        field_info['raw'] = select_expr.this.sql(dialect=self.read_dialect)
                    else:
                        field_info['alias'] = ''
                        field_info['expression'] = select_expr.sql(dialect=self.read_dialect)
                        field_info['raw'] = select_expr.sql(dialect=self.read_dialect)

                    # 根据表达式类型添加额外信息
                    if isinstance(select_expr, exp.Column):
                        field_info['column_name'] = select_expr.name
                        field_info['table'] = select_expr.table
                    elif isinstance(select_expr, exp.Func):
                        field_info['func_name'] = type(select_expr).__name__
                    elif isinstance(select_expr, (exp.Binary, exp.Unary)):
                        field_info['is_expression'] = True

                    fields.append(field_info)
                break
        return fields

    def extract_tables(self) -> list[dict[str, Any]]:
        """
        提取FROM和JOIN的物理表（排除CTE）

        Returns:
            表列表，每项包含:
            - catalog: 目录（如有）
            - db: 数据库名（如有）
            - table: 表名
            - alias: 别名（如有）
            - raw: 原始文本
        """
        tables = []
        seen = set()
        cte_names = set(self._ctes.keys())

        for node in self._parsed.walk():
            if isinstance(node, exp.From):
                table_source = node.this
                table_info = self._extract_single_table(table_source)
                if table_info and table_info['table'] not in seen:
                    if table_info['table'] not in cte_names:
                        tables.append(table_info)
                        seen.add(table_info['table'])
            elif isinstance(node, exp.Join):
                table_source = node.this
                table_info = self._extract_single_table(table_source)
                if table_info and table_info['table'] not in seen:
                    if table_info['table'] not in cte_names:
                        tables.append(table_info)
                        seen.add(table_info['table'])

        return tables

    def _extract_single_table(self, node) -> dict[str, Any] | None:
        """
        从Table或Alias节点提取表信息

        Args:
            node: AST节点

        Returns:
            表信息字典，若不是表节点则返回None
        """
        if isinstance(node, exp.Table):
            return {
                'catalog': getattr(node, 'catalog', None),
                'db': getattr(node, 'db', None),
                'table': node.name,
                'alias': '',
                'raw': node.sql(dialect=self.read_dialect),
            }
        elif isinstance(node, exp.Alias):
            # 表可能有别名：table_name AS alias
            alias_name = node.alias
            actual_table = node.this
            if isinstance(actual_table, exp.Table):
                return {
                    'catalog': getattr(actual_table, 'catalog', None),
                    'db': getattr(actual_table, 'db', None),
                    'table': actual_table.name,
                    'alias': alias_name,
                    'raw': actual_table.sql(dialect=self.read_dialect),
                }
        return None

    def extract_where_conditions(self) -> list[str]:
        """
        提取WHERE过滤条件

        Returns:
            条件表达式列表
        """
        conditions = []

        for node in self._parsed.walk():
            if isinstance(node, exp.Where):
                where_expr = node.this
                conditions = self._extract_conditions_recursive(where_expr)
                break

        return conditions

    def _extract_conditions_recursive(self, node: exp.Expression) -> list[str]:
        """
        递归提取条件表达式

        Args:
            node: 条件表达式AST节点

        Returns:
            条件文本列表
        """
        conditions = []

        # AND条件：拆分为两个独立条件
        if isinstance(node, exp.And):
            conditions.extend(self._extract_conditions_recursive(node.left))
            conditions.extend(self._extract_conditions_recursive(node.right))
        # OR条件：保留括号形式
        elif isinstance(node, exp.Or):
            conditions.append(f"({node.sql(dialect=self.read_dialect)})")
        # 比较运算符
        elif isinstance(node, (exp.EQ, exp.NEQ, exp.GT, exp.LT, exp.GTE, exp.LTE)):
            conditions.append(node.sql(dialect=self.read_dialect))
        # BETWEEN条件
        elif isinstance(node, exp.Between):
            conditions.append(node.sql(dialect=self.read_dialect))
        # IN条件
        elif isinstance(node, exp.In):
            conditions.append(node.sql(dialect=self.read_dialect))
        # LIKE条件
        elif isinstance(node, exp.Like):
            conditions.append(node.sql(dialect=self.read_dialect))
        # IS NULL/IS NOT NULL
        elif isinstance(node, exp.Is):
            conditions.append(node.sql(dialect=self.read_dialect))
        # 列引用、字面量、NOT表达式
        elif isinstance(node, (exp.Column, exp.Literal, exp.Not)):
            conditions.append(node.sql(dialect=self.read_dialect))

        return conditions

    def extract_group_by(self) -> list[str]:
        """
        提取GROUP BY维度字段

        Returns:
            维度字段列表
        """
        group_by = []

        for node in self._parsed.walk():
            if isinstance(node, exp.Group):
                for expr in node.expressions:
                    group_by.append(expr.sql(dialect=self.read_dialect))
                break

        return group_by

    def extract_order_by(self) -> list[str]:
        """
        提取ORDER BY排序字段

        Returns:
            排序字段列表
        """
        order_by = []

        for node in self._parsed.walk():
            if isinstance(node, exp.Order):
                for expr in node.expressions:
                    order_by.append(expr.sql(dialect=self.read_dialect))
                break

        return order_by

    def extract_insert_table(self) -> str | None:
        """
        提取INSERT INTO目标表

        Returns:
            目标表名（如 bi_report_migrate.ads_finance_brief_report_1m），若无则返回None
        """
        for node in self._parsed.walk():
            if isinstance(node, exp.Insert):
                table_node = node.this
                if isinstance(table_node, exp.Table):
                    return table_node.sql(dialect=self.read_dialect)

        import re
        m = re.search(r"INSERT\s+INTO\s+([^\s\(]+)", self.sql_text, re.IGNORECASE)
        if m:
            return m.group(1).strip('`')

        return None

    def parse(self) -> dict[str, Any]:
        """
        解析SQL并返回完整结构

        Returns:
            包含以下键的字典:
            - ctes: CTE表达式
            - select_fields: SELECT字段
            - tables: FROM/JOIN表
            - insert_table: INSERT目标表
            - where_conditions: WHERE条件
            - group_by: GROUP BY维度
            - order_by: ORDER BY排序
        """
        return {
            'ctes': self.get_ctes(),
            'select_fields': self.extract_select_fields(),
            'tables': self.extract_tables(),
            'insert_table': self.extract_insert_table(),
            'where_conditions': self.extract_where_conditions(),
            'group_by': self.extract_group_by(),
            'order_by': self.extract_order_by(),
        }


def parse_sql(sql_text: str, read_dialect: str = 'doris') -> dict[str, Any]:
    """
    解析SQL文本的快捷函数

    Args:
        sql_text: SQL文本
        read_dialect: SQL方言，默认doris

    Returns:
        解析结果字典
    """
    parser = SQLParser(sql_text, read_dialect)
    return parser.parse()


if __name__ == '__main__':
    test_sqls = [
        """
        INSERT INTO bi_report_migrate.dwd_finance_t_bmbys_transform_level_summary
        SELECT
            cal_ymd,
            ymd,
            city_lable,
            data_source,
            company_matched,
            area,
            ifnull(fglf_value, 0) + ifnull(wxdb_value, 0) AS total_value
        FROM some_table
        WHERE cal_ymd = '2026-01'
        GROUP BY cal_ymd, ymd, city_lable, data_source, company_matched, area
        """,
        """
        WITH cte_base AS (
            SELECT id, name, value FROM source_table WHERE active = 1
        )
        SELECT
            t1.id,
            t1.name,
            t1.value + t2.value AS total,
            t1.value / NULLIF(t1.value + t2.value, 0) AS ratio
        FROM cte_base t1
        LEFT JOIN another_table t2 ON t1.id = t2.ref_id
        WHERE t1.value > 100
        GROUP BY t1.id, t1.name, t1.value, t2.value
        ORDER BY t1.id DESC
        """,
    ]

    for i, sql in enumerate(test_sqls, 1):
        print(f"\n{'='*60}")
        print(f"测试SQL {i}")
        print('='*60)

        result = parse_sql(sql)

        print("\n[CTEs]")
        for name, cte_sql in result['ctes'].items():
            print(f"  {name}: {cte_sql[:60]}...")

        print("\n[SELECT 字段]")
        for field in result['select_fields']:
            alias_info = f" AS {field['alias']}" if field['alias'] else ""
            print(f"  {field['expression']}{alias_info}")

        print("\n[FROM/JOIN 表]")
        for table in result['tables']:
            alias_info = f" AS {table['alias']}" if table['alias'] else ""
            full_name = f"{table['db']}.{table['table']}" if table['db'] else table['table']
            print(f"  {full_name}{alias_info}")

        print("\n[WHERE 条件]")
        for cond in result['where_conditions']:
            print(f"  {cond}")

        print("\n[GROUP BY]")
        for dim in result['group_by']:
            print(f"  {dim}")