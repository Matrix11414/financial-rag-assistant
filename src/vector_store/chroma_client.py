"""
Chroma向量数据库客户端 - 支持本地持久化和远程切换
"""
from typing import Any

import chromadb
from chromadb.config import Settings


class ChromaClient:
    """
    Chroma向量数据库客户端

    支持本地持久化存储，未来可切换到Milvus
    """

    def __init__(
        self,
        persist_directory: str = "./storage/chroma",
        collection_name: str = "financial_documents"
    ):
        """
        初始化Chroma客户端

        Args:
            persist_directory: 本地持久化目录
            collection_name: Collection名称
        """
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        self._client: chromadb.Client | None = None
        self._collection: chromadb.Collection | None = None

    def _get_client(self) -> chromadb.Client:
        """获取Chroma客户端实例"""
        if self._client is None:
            self._client = chromadb.PersistentClient(
                path=self.persist_directory,
                settings=Settings(anonymized_telemetry=False)
            )
        return self._client

    def get_collection(self) -> chromadb.Collection:
        """
        获取或创建Collection

        Args:
            collection_name: Collection名称

        Returns:
            Collection对象
        """
        if self._collection is None:
            client = self._get_client()
            self._collection = client.get_or_create_collection(
                name=self.collection_name,
                metadata={"description": "财务文档向量库"}
            )
        return self._collection

    def add_documents(
        self,
        ids: list[str],
        documents: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict[str, Any]] | None = None
    ) -> None:
        """
        添加文档到向量库

        Args:
            ids: 文档ID列表
            documents: 文档内容列表
            embeddings: 向量列表
            metadatas: 元数据列表
        """
        collection = self.get_collection()
        collection.add(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas
        )

    def query(
        self,
        query_embedding: list[float],
        n_results: int = 5,
        where: dict[str, Any] | None = None,
        where_document: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """
        查询相似文档

        Args:
            query_embedding: 查询向量
            n_results: 返回数量
            where: 元数据过滤条件
            where_document: 文档内容过滤条件

        Returns:
            查询结果
        """
        collection = self.get_collection()
        return collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=where,
            where_document=where_document
        )

    def delete_collection(self) -> None:
        """删除Collection"""
        client = self._get_client()
        client.delete_collection(self.collection_name)
        self._collection = None

    def count(self) -> int:
        """返回Collection中的文档数量"""
        collection = self.get_collection()
        return collection.count()


class VectorStoreAdapter:
    """
    向量存储适配器 - 统一接口，支持切换后端

    当前支持: Chroma
    计划支持: Milvus
    """

    def __init__(self, backend: str = "chroma", **kwargs):
        self.backend = backend
        if backend == "chroma":
            persist_dir = kwargs.get("persist_directory", "./storage/chroma")
            collection = kwargs.get("collection_name", "financial_documents")
            self._client = ChromaClient(persist_dir, collection)
        elif backend == "milvus":
            from .milvus_client import MilvusClient
            self._client = MilvusClient(**kwargs)
        else:
            raise ValueError(f"不支持的后端: {backend}")

    def add_documents(self, ids, documents, embeddings, metadatas=None):
        return self._client.add_documents(ids, documents, embeddings, metadatas)

    def query(self, query_embedding, n_results=5, filters=None):
        return self._client.query(query_embedding, n_results, filters)

    def count(self):
        return self._client.count()