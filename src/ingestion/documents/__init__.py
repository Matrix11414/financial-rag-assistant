"""
文档加载器 - 统一接口

支持:
- Markdown文件加载与分块
- Excel指标库加载
- 未来可扩展: PDF, Word等
"""
from .md_loader import MarkdownLoader
from .excel_loader import ExcelLoader


__all__ = ["MarkdownLoader", "ExcelLoader"]