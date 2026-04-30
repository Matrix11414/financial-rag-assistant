"""
Neo4j图模型 - 定义节点和关系的类型

节点类型：
- Report: 报表
- SQLTask: SQL任务
- PhysicalTable: 物理表
- Field: 字段
- KPI: 指标

关系类型：
- HAS_SQL: 报表包含SQL任务
- WRITES_TO: SQL任务写入表
- READS_FROM: SQL任务读取表
- DEPENDS_ON: 表之间依赖关系
- HAS_FIELD: 表包含字段
- COMPUTES: KPI由什么计算
"""
from enum import Enum


class NodeLabel(str, Enum):
    """节点标签枚举"""
    REPORT = "Report"
    SQL_TASK = "SQLTask"
    PHYSICAL_TABLE = "PhysicalTable"
    FIELD = "Field"
    KPI = "KPI"


class RelType(str, Enum):
    """关系类型枚举"""
    HAS_SQL = "HAS_SQL"
    WRITES_TO = "WRITES_TO"
    READS_FROM = "READS_FROM"
    DEPENDS_ON = "DEPENDS_ON"
    HAS_FIELD = "HAS_FIELD"
    COMPUTES = "COMPUTES"


NODE_PROPERTIES = {
    NodeLabel.REPORT: ["id", "name", "code", "status", "description", "owner"],
    NodeLabel.SQL_TASK: ["id", "name", "code", "task_type", "sql_text"],
    NodeLabel.PHYSICAL_TABLE: ["id", "catalog", "db", "table", "alias"],
    NodeLabel.FIELD: ["id", "name", "type", "expression", "alias"],
    NodeLabel.KPI: ["id", "name", "code", "business_definition", "technical_definition"],
}

REL_PROPERTIES = {
    RelType.HAS_SQL: ["created_at"],
    RelType.WRITES_TO: ["created_at"],
    RelType.READS_FROM: ["created_at"],
    RelType.DEPENDS_ON: ["created_at"],
    RelType.HAS_FIELD: ["created_at"],
    RelType.COMPUTES: ["created_at"],
}
