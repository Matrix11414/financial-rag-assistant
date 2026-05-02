"""
Embedding模型封装 - 支持多种后端

后端支持:
- Jina AI API (jina-embeddings-v3, 国内可访问)
- SiliconFlow API (BAAI/bge-large-zh-v1.5)
- DeepSeek API (deepseek-chat, 仅对话无Embedding)
- 本地模型 (sentence-transformers)
"""
from typing import Literal

import requests


class Embedder:
    """
    Embedding模型封装

    支持多种后端切换
    """

    def __init__(
        self,
        backend: Literal["jina", "siliconflow", "deepseek", "local"] = "jina",
        api_key: str | None = None,
        model: str | None = None,
        api_base: str | None = None
    ):
        """
        初始化Embedding模型

        Args:
            backend: 后端类型 (jina/siliconflow/deepseek/local)
            api_key: API密钥
            model: 模型名称
            api_base: API地址
        """
        self.backend = backend
        self.api_key = api_key
        self.model = model or self._default_model(backend)
        self.api_base = api_base or self._default_api_base(backend)

    def _default_model(self, backend: str) -> str:
        defaults = {
            "jina": "jina-embeddings-v3",
            "siliconflow": "BAAI/bge-large-zh-v1.5",
            "deepseek": "deepseek-chat",
            "local": "sentence-transformers/all-MiniLM-L6-v2"
        }
        return defaults.get(backend, "jina-embeddings-v3")

    def _default_api_base(self, backend: str) -> str:
        bases = {
            "jina": "https://api.jina.ai/v1",
            "siliconflow": "https://api.siliconflow.cn/v1",
            "deepseek": "https://api.deepseek.com/v1"
        }
        return bases.get(backend, "")

    def embed(self, texts: list[str]) -> list[list[float]]:
        """
        生成文本向量

        Args:
            texts: 文本列表

        Returns:
            向量列表
        """
        if self.backend == "jina":
            return self._embed_jina(texts)
        elif self.backend == "siliconflow":
            return self._embed_siliconflow(texts)
        elif self.backend == "deepseek":
            raise ValueError("DeepSeek不提供Embedding API，请使用jina或siliconflow后端")
        elif self.backend == "local":
            return self._embed_local(texts)
        else:
            raise ValueError(f"不支持的后端: {self.backend}")

    def _embed_jina(self, texts: list[str]) -> list[list[float]]:
        """Jina AI API嵌入 (推荐, 国内可访问)"""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model,
            "input": texts
        }

        response = requests.post(
            f"{self.api_base}/embeddings",
            headers=headers,
            json=payload,
            timeout=30
        )
        response.raise_for_status()

        result = response.json()
        return [item["embedding"] for item in result["data"]]

    def _embed_siliconflow(self, texts: list[str]) -> list[list[float]]:
        """SiliconFlow API嵌入"""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        all_embeddings = []
        for text in texts:
            payload = {
                "model": self.model,
                "input": text
            }
            response = requests.post(
                f"{self.api_base}/embeddings",
                headers=headers,
                json=payload,
                timeout=30
            )
            response.raise_for_status()
            result = response.json()
            all_embeddings.append(result["data"][0]["embedding"])

        return all_embeddings

    def _embed_local(self, texts: list[str]) -> list[list[float]]:
        """本地模型嵌入"""
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(self.model)
        return model.encode(texts).tolist()

    def embed_single(self, text: str) -> list[float]:
        """生成单个文本向量"""
        return self.embed([text])[0]