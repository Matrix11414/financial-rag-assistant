"""
语义分块器 - 支持多种分块策略
"""
import re
from typing import Any


class TextChunker:
    """
    文本分块器

    支持策略：
    - 按标题分层（Heading-based）
    - 固定大小（Fixed-size）
    - 递归字符分割（Recursive character）
    """

    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
        min_chunk_size: int = 50
    ):
        """
        初始化分块器

        Args:
            chunk_size: 目标分块大小（字符数）
            chunk_overlap: 块间重叠大小
            min_chunk_size: 最小块大小
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_size = min_chunk_size

    def chunk_by_headings(self, content: str, metadata: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """
        按标题分块（适用于Markdown）

        Args:
            content: 文档内容
            metadata: 文档元数据

        Returns:
            分块列表
        """
        lines = content.split("\n")
        chunks = []
        current_chunk_lines = []
        current_heading = ""
        current_size = 0

        for line in lines:
            is_heading = re.match(r"^#{1,6}\s+", line) is not None

            if is_heading:
                if current_chunk_lines and current_size >= self.min_chunk_size:
                    chunk_text = "\n".join(current_chunk_lines).strip()
                    chunks.append({
                        "content": chunk_text,
                        "heading": current_heading,
                        "char_count": current_size,
                        "metadata": metadata or {}
                    })

                current_chunk_lines = [line]
                current_heading = re.sub(r"^#{1,6}\s+", "", line).strip()
                current_size = len(line)
            else:
                current_chunk_lines.append(line)
                current_size += len(line) + 1

                if current_size >= self.chunk_size:
                    if current_chunk_lines and current_size >= self.min_chunk_size:
                        chunk_text = "\n".join(current_chunk_lines).strip()
                        chunks.append({
                            "content": chunk_text,
                            "heading": current_heading,
                            "char_count": current_size,
                            "metadata": metadata or {}
                        })

                    overlap_lines = current_chunk_lines[-self._lines_for_chars(self.chunk_overlap):]
                    current_chunk_lines = overlap_lines
                    current_size = sum(len(l) + 1 for l in overlap_lines)

        if current_chunk_lines and current_size >= self.min_chunk_size:
            chunk_text = "\n".join(current_chunk_lines).strip()
            chunks.append({
                "content": chunk_text,
                "heading": current_heading,
                "char_count": current_size,
                "metadata": metadata or {}
            })

        return chunks

    def chunk_by_size(self, text: str, metadata: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """
        按固定大小分块

        Args:
            text: 文本内容
            metadata: 元数据

        Returns:
            分块列表
        """
        chunks = []
        start = 0
        text_len = len(text)

        while start < text_len:
            end = start + self.chunk_size
            chunk_text = text[start:end]

            if start > 0:
                chunk_text = text[start:start + self.chunk_overlap] + chunk_text

            chunks.append({
                "content": chunk_text.strip(),
                "char_count": len(chunk_text),
                "metadata": metadata or {}
            })

            start = end

        return [c for c in chunks if c["char_count"] >= self.min_chunk_size]

    def _lines_for_chars(self, chars: int) -> int:
        """估算指定字符数对应的行数"""
        return max(1, chars // 80)

    def prepare_for_embedding(self, chunks: list[dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
        """
        准备分块数据用于嵌入

        Args:
            chunks: 分块列表

        Returns:
            (文本, 元数据) 元组列表
        """
        results = []
        for i, chunk in enumerate(chunks):
            heading = chunk.get("heading", "")
            content = chunk.get("content", "")

            if heading:
                text = f"{heading}\n\n{content}"
            else:
                text = content

            metadata = chunk.get("metadata", {}).copy()
            metadata["chunk_index"] = i

            results.append((text, metadata))

        return results