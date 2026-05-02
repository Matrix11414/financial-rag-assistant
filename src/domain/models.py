"""
领域模型 - 定义报表、SQL任务、解析列等核心数据结构
"""
from datetime import datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field


class ReportStatus(str, Enum):
    """报表状态枚举"""
    DRAFT = "draft"           # 草稿
    ACTIVE = "active"        # 生效中
    DEPRECATED = "deprecated" # 已废弃
    OFFLINE = "offline"      # 已下线


class SQLTaskType(str, Enum):
    """SQL任务类型枚举"""
    SELECT = "SELECT"
    INSERT = "INSERT"
    CREATE_TABLE = "CREATE_TABLE"
    OTHER = "OTHER"


class Report(BaseModel):
    """
    报表模型

    对应数据库 reports 表
    """
    id: int | None = None
    name: str = Field(..., description="报表名称")
    code: str = Field(..., description="报表编码")
    workflow_name: str = Field(..., description="所属工作流名称")
    workflow_code: str = Field(..., description="所属工作流编码")
    status: ReportStatus = Field(default=ReportStatus.DRAFT, description="报表状态")
    description: str | None = Field(default=None, description="报表描述")
    owner: str | None = Field(default=None, description="负责人")
    created_at: datetime | None = Field(default=None, description="创建时间")
    updated_at: datetime | None = Field(default=None, description="更新时间")

    class Config:
        from_attributes = True


class ParsedColumn(BaseModel):
    """
    解析后的列模型

    对应 SELECT 语句中的字段
    """
    column_name: str = Field(default="", description="列名（非Column类型时为空）")
    alias: str = Field(default="", description="列别名")
    expression: str = Field(..., description="完整表达式文本")
    column_type: str = Field(default="", description="列类型（Column/Func/Binary等）")
    table: str = Field(default="", description="所属表（仅Column类型）")
    func_name: str = Field(default="", description="函数名（仅Func类型）")
    is_expression: bool = Field(default=False, description="是否为表达式")


class ParsedTable(BaseModel):
    """
    解析后的表模型

    对应 FROM/JOIN 语句中的表
    """
    catalog: str | None = Field(default=None, description="目录")
    db: str | None = Field(default=None, description="数据库名")
    table: str = Field(..., description="表名")
    alias: str = Field(default="", description="表别名")
    join_type: str = Field(default="", description="JOIN类型（如LEFT/RIGHT/INNER）")
    raw: str = Field(default="", description="原始文本")


class SQLTask(BaseModel):
    """
    SQL任务模型

    对应数据库 sql_tasks 表
    """
    id: int | None = None
    report_id: int | None = Field(default=None, description="所属报表ID（单报表关联）")
    report_ids: list[str] = Field(default_factory=list, description="关联的报表ID列表（多报表关联）")
    task_name: str = Field(..., description="任务名称")
    task_code: str = Field(..., description="任务编码")
    workflow_name: str = Field(..., description="所属工作流名称")
    workflow_code: str = Field(..., description="所属工作流编码（转为字符串避免超限）")
    datasource: str | None = Field(default=None, description="数据源")
    sql_type: SQLTaskType = Field(default=SQLTaskType.OTHER, description="SQL类型")
    insert_table: str | None = Field(default=None, description="INSERT INTO 目标表")
    sql_text: str = Field(..., description="原始SQL文本")
    ctes: dict[str, str] = Field(default_factory=dict, description="CTE表达式")
    select_fields: list[ParsedColumn] = Field(default_factory=list, description="SELECT字段")
    tables: list[ParsedTable] = Field(default_factory=list, description="FROM/JOIN表")
    where_conditions: list[str] = Field(default_factory=list, description="WHERE条件")
    group_by: list[str] = Field(default_factory=list, description="GROUP BY维度")
    order_by: list[str] = Field(default_factory=list, description="ORDER BY排序")
    parsed_at: datetime | None = Field(default=None, description="解析时间")

    class Config:
        from_attributes = True


class BiModel(BaseModel):
    """
    BI模型 - 存储BI展示层的SQL解析结果

    对应数据库 bi_models 表
    连接报表展示层和ETL任务层
    """
    id: int | None = None
    report_id: str = Field(..., description="报表ID（来自markdown的report_id）")
    report_name: str | None = Field(default=None, description="报表名称")
    insert_table: str = Field(..., description="INSERT INTO 目标表")
    sql_text: str = Field(..., description="原始SQL文本")
    select_fields: list[ParsedColumn] = Field(default_factory=list, description="SELECT字段")
    tables: list[ParsedTable] = Field(default_factory=list, description="FROM/JOIN表")
    source_file: str | None = Field(default=None, description="来源文档路径")
    parsed_at: datetime | None = Field(default=None, description="解析时间")

    class Config:
        from_attributes = True


class WorkflowInfo(BaseModel):
    """
    工作流信息模型
    """
    code: int = Field(..., description="工作流编码")
    name: str = Field(..., description="工作流名称")
    version: int = Field(default=1, description="版本号")
    release_state: str = Field(default="", description="发布状态")
    sql_task_count: int = Field(default=0, description="SQL任务数量")
    sub_workflow_count: int = Field(default=0, description="子工作流数量")


class ExtractedSQLResult(BaseModel):
    """
    提取SQL结果的封装模型

    用于返回完整的提取+解析结果
    """
    workflows: list[WorkflowInfo] = Field(default_factory=list, description="工作流列表")
    sql_tasks: list[SQLTask] = Field(default_factory=list, description="SQL任务列表")
    loaded_files: list[str] = Field(default_factory=list, description="已加载的文件")
    extract_time: datetime = Field(default_factory=datetime.now, description="提取时间")


class BiReportSubReport(BaseModel):
    """
    BI报表子报表 - 每行Excel数据对应一条记录

    对应数据库 bi_report_sub_reports 表
    用于维护报表、子报表、数据模型的对应关系
    """
    id: int | None = None
    report_name: str = Field(..., description="报表名称")
    group_path: str = Field(..., description="报表分组路径")
    rank: int = Field(default=0, description="排序优先级")
    create_order: str = Field(default="", description="报表生成次序标识")
    sub_report_name: str = Field(..., description="子报表名称")
    bi_model_name: str = Field(..., description="数据模型名称(F_数据模型名称)")
    status: ReportStatus = Field(default=ReportStatus.ACTIVE, description="报表状态")
    created_at: datetime | None = Field(default=None, description="创建时间")
    updated_at: datetime | None = Field(default=None, description="更新时间")

    class Config:
        from_attributes = True


class BiModelMapping(BaseModel):
    """
    数据模型映射 - 记录数据模型到物理表的对应关系

    对应数据库 bi_model_mappings 表
    """
    id: int | None = None
    bi_model_name: str = Field(..., description="数据模型名称")
    physical_table: str = Field(..., description="物理表名称 (库名.表名)")
    catalog: str = Field(default="", description="数据库目录")
    db: str = Field(default="", description="数据库名")
    table_name: str = Field(..., description="表名")
    sql_text: str = Field(default="", description="模型查询SQL")
    source_file: str | None = Field(default=None, description="来源文件")
    created_at: datetime | None = Field(default=None, description="创建时间")

    class Config:
        from_attributes = True