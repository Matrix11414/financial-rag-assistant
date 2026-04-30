"""
海豚工作流JSON提取模块 - 解析DolphinScheduler导出的JSON文件，提取SQL任务信息
"""
import json
from pathlib import Path
from typing import Any
from datetime import datetime


class DolphinWorkflowExtractor:
    def __init__(self, json_path: str, last_scan_date: str | None = None):
        """
        初始化海豚工作流提取器

        Args:
            json_path: JSON文件路径或包含JSON文件的目录路径
            last_scan_date: 上次扫描日期（YYYY-MM-DD格式），用于增量扫描
                           仅解析该日期之后修改的文件
        """
        self.json_path = Path(json_path)
        self.last_scan_date = last_scan_date
        self._workflow_map: dict[int, dict[str, Any]] = {}
        self._loaded_files: list[str] = []
        self._load()

    def _load(self) -> None:
        """加载JSON文件，支持单个文件、目录和增量扫描"""
        if self.json_path.is_file():
            json_files = [self.json_path]
        elif self.json_path.is_dir():
            json_files = list(self.json_path.glob('*.json'))
        else:
            raise ValueError(f"路径不存在: {self.json_path}")

        for json_file in json_files:
            # 增量扫描：跳过修改日期早于last_scan_date的文件
            if self.last_scan_date:
                file_mtime = datetime.fromtimestamp(json_file.stat().st_mtime)
                scan_date = datetime.strptime(self.last_scan_date, '%Y-%m-%d')
                if file_mtime.date() <= scan_date.date():
                    continue

            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # JSON可能是列表（多个工作流）或单个工作流对象
            if isinstance(data, list):
                for item in data:
                    code = item['processDefinition']['code']
                    self._workflow_map[code] = item
                    self._loaded_files.append(str(json_file))
            elif isinstance(data, dict):
                code = data['processDefinition']['code']
                self._workflow_map[code] = data
                self._loaded_files.append(str(json_file))

    def list_workflows(self) -> list[dict[str, Any]]:
        """
        列出所有已加载的工作流

        Returns:
            工作流列表，每项包含:
            - code: 工作流编码
            - name: 工作流名称
            - version: 版本号
            - release_state: 发布状态
            - sql_task_count: SQL任务数量
            - sub_workflow_count: 子工作流数量
        """
        workflows = []
        for code, item in self._workflow_map.items():
            pd = item['processDefinition']
            sql_count = sum(
                1 for t in item['taskDefinitionList']
                if t['taskType'] == 'SQL' and t['flag'] == 'YES'
            )
            sub_count = sum(
                1 for t in item['taskDefinitionList']
                if t['taskType'] == 'SUB_PROCESS'
            )
            workflows.append({
                'code': code,
                'name': pd['name'],
                'version': pd['version'],
                'release_state': pd['releaseState'],
                'sql_task_count': sql_count,
                'sub_workflow_count': sub_count,
            })
        return workflows

    def get_all_sql_tasks(
        self,
        workflow_code: int,
        visited: set[int] | None = None
    ) -> list[dict[str, Any]]:
        """
        递归获取工作流及其子工作流中的所有SQL任务

        Args:
            workflow_code: 工作流编码
            visited: 已访问的工作流编码集合（用于防止循环引用）

        Returns:
            SQL任务列表，每项包含:
            - name: 任务名称
            - code: 任务编码
            - sql: SQL语句文本
            - workflow_name: 所属工作流名称
            - workflow_code: 所属工作流编码
            - datasource: 数据源
            - sql_type: SQL类型
        """
        if visited is None:
            visited = set()

        sql_tasks = []

        # 防止循环引用
        if workflow_code in visited or workflow_code not in self._workflow_map:
            return sql_tasks
        visited.add(workflow_code)

        item = self._workflow_map[workflow_code]
        pd = item['processDefinition']
        wf_name = pd['name']

        for task in item['taskDefinitionList']:
            # 提取SQL任务（flag=YES表示上线状态）
            if task['taskType'] == 'SQL' and task['flag'] == 'YES':
                sql_tasks.append({
                    'name': task['name'],
                    'code': task['code'],
                    'sql': task['taskParams'].get('sql', ''),
                    'workflow_name': wf_name,
                    'workflow_code': workflow_code,
                    'datasource': task['taskParams'].get('datasource'),
                    'sql_type': task['taskParams'].get('sqlType'),
                })
            # 递归处理子工作流
            elif task['taskType'] == 'SUB_PROCESS':
                sub_code = task['taskParams'].get('processDefinitionCode')
                if sub_code:
                    sql_tasks.extend(self.get_all_sql_tasks(sub_code, visited))

        return sql_tasks

    def extract_by_workflow_code(self, workflow_code: int) -> list[dict[str, Any]]:
        """根据工作流编码提取SQL任务"""
        return self.get_all_sql_tasks(workflow_code)

    def extract_by_workflow_name(self, workflow_name: str) -> list[dict[str, Any]]:
        """根据工作流名称提取SQL任务"""
        for code, item in self._workflow_map.items():
            if item['processDefinition']['name'] == workflow_name:
                return self.get_all_sql_tasks(code)
        return []

    def extract_all_workflows(self) -> dict[str, list[dict[str, Any]]]:
        """提取所有工作流的SQL任务，返回以工作流名称为键的字典"""
        result = {}
        for code, item in self._workflow_map.items():
            wf_name = item['processDefinition']['name']
            result[wf_name] = self.get_all_sql_tasks(code)
        return result

    def get_loaded_files(self) -> list[str]:
        """获取已加载的文件路径列表"""
        return self._loaded_files