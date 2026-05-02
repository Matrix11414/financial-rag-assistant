"""
Markdown文档加载器 - 解析YAML Frontmatter，按标题分块
"""
import re
from pathlib import Path
from typing import Any

import yaml


class MarkdownLoader:
    """
    Markdown文档加载器

    功能：
    - 解析YAML Frontmatter
    - 按 ## 标题分块
    - 提取元数据
    """

    def __init__(self, docs_root: str = "./storage/raw_documents"):
        """
        初始化加载器

        Args:
            docs_root: 文档根目录
        """
        self.docs_root = Path(docs_root)

    def load_file(self, file_path: str) -> dict[str, Any]:
        """
        加载单个Markdown文件

        Args:
            file_path: 文件路径

        Returns:
            包含content, metadata, chunks的字典
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        content = path.read_text(encoding="utf-8")
        metadata = self._extract_frontmatter(content)
        chunks = self._split_by_headings(content)

        return {
            "file_path": str(path),
            "file_name": path.name,
            "metadata": metadata,
            "chunks": chunks
        }

    def _extract_frontmatter(self, content: str) -> dict[str, Any]:
        """
        提取YAML Frontmatter

        Args:
            content: 文件内容

        Returns:
            元数据字典
        """
        frontmatter_match = re.match(r"^\*{3,}\n(.*?)\n\-+", content, re.DOTALL)
        if not frontmatter_match:
            return {}

        frontmatter_text = frontmatter_match.group(1)
        frontmatter_text = re.sub(r'\\([_\[\]])', r'\1', frontmatter_text)

        try:
            metadata = yaml.safe_load(frontmatter_text)
            return metadata or {}
        except yaml.YAMLError:
            return {}

    def _split_by_headings(self, content: str) -> list[dict[str, Any]]:
        """
        按 ## 标题分块

        Args:
            content: 文件内容

        Returns:
            分块列表，每块包含 heading, content, level
        """
        lines = content.split("\n")
        chunks = []
        current_heading = ""
        current_level = 0
        current_content_lines = []
        in_code_block = False

        for line in lines:
            if line.strip().startswith("```"):
                in_code_block = not in_code_block
                current_content_lines.append(line)
                continue

            if in_code_block:
                current_content_lines.append(line)
                continue

            heading_match = re.match(r"^(#{1,6})\s+(.+)$", line)
            if heading_match:
                if current_content_lines:
                    chunk_text = "\n".join(current_content_lines).strip()
                    if chunk_text:
                        chunks.append({
                            "heading": current_heading,
                            "level": current_level,
                            "content": chunk_text,
                            "char_count": len(chunk_text)
                        })

                current_level = len(heading_match.group(1))
                current_heading = heading_match.group(2).strip()
                current_content_lines = [line]
            else:
                current_content_lines.append(line)

        if current_content_lines:
            chunk_text = "\n".join(current_content_lines).strip()
            if chunk_text:
                chunks.append({
                    "heading": current_heading,
                    "level": current_level,
                    "content": chunk_text,
                    "char_count": len(chunk_text)
                })

        return chunks

    def load_directory(self, pattern: str = "**/*.md") -> list[dict[str, Any]]:
        """
        加载目录下所有匹配的Markdown文件

        Args:
            pattern: 文件匹配模式

        Returns:
            文档列表
        """
        files = list(self.docs_root.glob(pattern))
        results = []

        for file_path in files:
            try:
                doc = self.load_file(str(file_path))
                results.append(doc)
            except Exception as e:
                print(f"加载失败 {file_path}: {e}")

        return results

    def load_dev_docs(self) -> list[dict[str, Any]]:
        """
        加载所有开发文档（3_开发文档目录）

        Returns:
            开发文档列表
        """
        return self.load_directory("**/3_开发文档/*.md")

    def load_all(self) -> list[dict[str, Any]]:
        """
        加载所有Markdown文档

        Returns:
            所有文档列表
        """
        return self.load_directory("**/*.md")