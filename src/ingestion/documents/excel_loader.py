"""
Excel指标库加载器 - 读取kpi_library.xlsx等Excel文件
"""
import re
from pathlib import Path
from typing import Any

import pandas as pd


class ExcelLoader:
    """
    Excel指标库加载器

    功能：
    - 读取指标库Excel
    - 提取指标定义文本
    - 生成可向量化文本块
    """

    def __init__(self, docs_root: str = "./storage/raw_documents"):
        """
        初始化加载器

        Args:
            docs_root: 文档根目录
        """
        self.docs_root = Path(docs_root)

    def load_kpi_library(self, file_name: str = "kpi_library.csv") -> list[dict[str, Any]]:
        """
        加载KPI指标库

        Args:
            file_name: 文件名

        Returns:
            KPI列表
        """
        file_path = self.docs_root / file_name

        if file_path.suffix == ".csv":
            df = pd.read_csv(file_path, encoding="utf-8")
        else:
            df = pd.read_excel(file_path)

        kpis = []
        for _, row in df.iterrows():
            kpi_text = self._format_kpi_text(row)
            if kpi_text:
                kpis.append({
                    "kpi_code": str(row.get("指标ID", "")),
                    "kpi_name": str(row.get("指标名", "")),
                    "business_def": str(row.get("业务口径", "")),
                    "tech_def": str(row.get("技术口径", "")),
                    "text": kpi_text,
                    "source": str(file_name)
                })

        return kpis

    def _format_kpi_text(self, row: pd.Series) -> str:
        """
        格式化KPI文本

        Args:
            row: DataFrame行

        Returns:
            格式化后的文本
        """
        parts = []

        kpi_name = row.get("指标名", "")
        if pd.notna(kpi_name) and kpi_name:
            parts.append(f"指标名称: {kpi_name}")

        biz_def = row.get("业务口径", "")
        if pd.notna(biz_def) and biz_def:
            parts.append(f"业务口径: {biz_def}")

        tech_def = row.get("技术口径", "")
        if pd.notna(tech_def) and tech_def:
            parts.append(f"技术口径: {tech_def}")

        period = row.get("统计周期", "")
        if pd.notna(period) and period:
            parts.append(f"统计周期: {period}")

        domain = row.get("所属域", "")
        if pd.notna(domain) and domain:
            parts.append(f"所属域: {domain}")

        return "\n".join(parts) if parts else ""

    def load_bi_reports(self, file_name: str = "bi_report_with_model.xlsx") -> list[dict[str, Any]]:
        """
        加载BI报表结构

        Args:
            file_name: 文件名

        Returns:
            报表列表
        """
        file_path = self.docs_root / file_name
        if not file_path.exists():
            return []

        df = pd.read_excel(file_path)
        reports = []

        for _, row in df.iterrows():
            report_text = self._format_report_text(row)
            if report_text:
                reports.append({
                    "report_id": str(row.get("report_id", "")),
                    "report_name": str(row.get("report_name", "")),
                    "text": report_text,
                    "source": str(file_name)
                })

        return reports

    def _format_report_text(self, row: pd.Series) -> str:
        """格式化报表文本"""
        parts = []

        report_name = row.get("report_name", "") or row.get("报表名称", "")
        if pd.notna(report_name) and report_name:
            parts.append(f"报表名称: {report_name}")

        group_path = row.get("group_path", "") or row.get("所属分组", "")
        if pd.notna(group_path) and group_path:
            parts.append(f"所属分组: {group_path}")

        sub_report = row.get("sub_report_name", "") or row.get("子报表", "")
        if pd.notna(sub_report) and sub_report:
            parts.append(f"子报表: {sub_report}")

        model_name = row.get("model_name", "") or row.get("数据模型", "")
        if pd.notna(model_name) and model_name:
            parts.append(f"数据模型: {model_name}")

        return "\n".join(parts) if parts else ""

    def load_all(self) -> list[dict[str, Any]]:
        """
        加载所有Excel文件

        Returns:
        """
        all_data = []

        csv_files = list(self.docs_root.glob("*.csv"))
        for csv_file in csv_files:
            if "kpi" in csv_file.stem.lower():
                all_data.extend(self.load_kpi_library(csv_file.name))

        excel_files = list(self.docs_root.glob("*.xlsx"))
        for excel_file in excel_files:
            if "bi_report" in excel_file.stem.lower():
                try:
                    all_data.extend(self.load_bi_reports(excel_file.name))
                except PermissionError:
                    print(f"  跳过被锁定的文件: {excel_file.name}")

        return all_data