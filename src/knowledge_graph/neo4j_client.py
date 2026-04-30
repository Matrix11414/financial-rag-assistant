"""
Neo4j图数据库客户端 - 连接池管理
"""
from contextlib import contextmanager
from typing import Any, Generator

from neo4j import GraphDatabase, Driver


class Neo4jClient:
    """
    Neo4j数据库客户端

    提供连接池管理和Cypher查询封装
    """

    def __init__(
        self,
        uri: str = "bolt://localhost:7687",
        user: str = "neo4j",
        password: str = "password",
        database: str = "neo4j"
    ):
        """
        初始化Neo4j客户端

        Args:
            uri: Neo4j连接URI
            user: 用户名
            password: 密码
            database: 数据库名
        """
        self.uri = uri
        self.user = user
        self.password = password
        self.database = database
        self._driver: Driver | None = None

    def _get_driver(self) -> Driver:
        """获取驱动实例"""
        if self._driver is None:
            self._driver = GraphDatabase.driver(
                self.uri,
                auth=(self.user, self.password)
            )
        return self._driver

    @contextmanager
    def session(self, **kwargs) -> Generator:
        """
        获取会话的上下文管理器

        Args:
            **kwargs: 会话参数

        Yields:
            Session对象
        """
        driver = self._get_driver()
        session = driver.session(database=self.database, **kwargs)
        try:
            yield session
        finally:
            session.close()

    def run(self, query: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """
        执行Cypher查询

        Args:
            query: Cypher查询语句
            params: 查询参数

        Returns:
            查询结果列表
        """
        with self.session() as session:
            result = session.run(query, params)
            return [dict(record) for record in result]

    def run_single(self, query: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
        """
        执行Cypher查询，返回单条结果

        Args:
            query: Cypher查询语句
            params: 查询参数

        Returns:
            单条结果或None
        """
        results = self.run(query, params)
        return results[0] if results else None

    def execute(self, query: str, params: dict[str, Any] | None = None) -> int:
        """
        执行写操作，返回影响行数

        Args:
            query: Cypher查询语句
            params: 查询参数

        Returns:
            影响行数
        """
        with self.session() as session:
            result = session.run(query, params)
            summary = result.consume()
            return summary.counters.nodes_created + summary.counters.nodes_deleted

    def close(self) -> None:
        """关闭驱动"""
        if self._driver:
            self._driver.close()
            self._driver = None

    def verify_connectivity(self) -> bool:
        """
        验证连接是否正常

        Returns:
            是否连接正常
        """
        try:
            with self.session() as session:
                result = session.run("RETURN 1")
                return result.single()[0] == 1
        except Exception:
            return False

    def clear_all(self) -> int:
        """
        清空所有节点和关系（开发用）

        Returns:
            删除的节点数
        """
        with self.session() as session:
            result = session.run("MATCH (n) DETACH DELETE n")
            summary = result.consume()
            return summary.counters.nodes_deleted
