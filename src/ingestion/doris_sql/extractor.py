import json
from pathlib import Path
from typing import Any
from datetime import datetime


class DolphinWorkflowExtractor:
    def __init__(self, json_path: str, last_scan_date: str | None = None):
        self.json_path = Path(json_path)
        self.last_scan_date = last_scan_date
        self._workflow_map: dict[int, dict[str, Any]] = {}
        self._loaded_files: list[str] = []
        self._load()

    def _load(self) -> None:
        if self.json_path.is_file():
            json_files = [self.json_path]
        elif self.json_path.is_dir():
            json_files = list(self.json_path.glob('*.json'))
        else:
            raise ValueError(f"路径不存在: {self.json_path}")

        for json_file in json_files:
            if self.last_scan_date:
                file_mtime = datetime.fromtimestamp(json_file.stat().st_mtime)
                scan_date = datetime.strptime(self.last_scan_date, '%Y-%m-%d')
                if file_mtime.date() <= scan_date.date():
                    continue

            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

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
        if visited is None:
            visited = set()

        sql_tasks = []

        if workflow_code in visited or workflow_code not in self._workflow_map:
            return sql_tasks
        visited.add(workflow_code)

        item = self._workflow_map[workflow_code]
        pd = item['processDefinition']
        wf_name = pd['name']

        for task in item['taskDefinitionList']:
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
            elif task['taskType'] == 'SUB_PROCESS':
                sub_code = task['taskParams'].get('processDefinitionCode')
                if sub_code:
                    sql_tasks.extend(self.get_all_sql_tasks(sub_code, visited))

        return sql_tasks

    def extract_by_workflow_code(self, workflow_code: int) -> list[dict[str, Any]]:
        return self.get_all_sql_tasks(workflow_code)

    def extract_by_workflow_name(self, workflow_name: str) -> list[dict[str, Any]]:
        for code, item in self._workflow_map.items():
            if item['processDefinition']['name'] == workflow_name:
                return self.get_all_sql_tasks(code)
        return []

    def extract_all_workflows(self) -> dict[str, list[dict[str, Any]]]:
        result = {}
        for code, item in self._workflow_map.items():
            wf_name = item['processDefinition']['name']
            result[wf_name] = self.get_all_sql_tasks(code)
        return result

    def get_loaded_files(self) -> list[str]:
        return self._loaded_files


if __name__ == '__main__':
    import sys

    if len(sys.argv) > 1:
        json_path = sys.argv[1]
    else:
        json_path = r'E:\shsc\shsc_AI\finance\report_workflow'

    extractor = DolphinWorkflowExtractor(json_path)

    print("=" * 60)
    print("发现的工作流列表:")
    print("=" * 60)
    workflows = extractor.list_workflows()
    for wf in workflows:
        print(f"\n[{wf['code']}] {wf['name']}")
        print(f"  版本: {wf['version']} | 状态: {wf['release_state']}")
        print(f"  SQL任务: {wf['sql_task_count']} | 子工作流: {wf['sub_workflow_count']}")

    print("\n" + "=" * 60)
    print("按名称提取工作流SQL示例:")
    print("=" * 60)

    result = extractor.extract_all_workflows()
    for wf_name, sql_tasks in result.items():
        print(f"\n【{wf_name}】共 {len(sql_tasks)} 个SQL任务")