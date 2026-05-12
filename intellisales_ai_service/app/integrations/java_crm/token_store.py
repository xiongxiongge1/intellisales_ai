from __future__ import annotations

from typing import Protocol

import redis

from app.core.config import RedisSettings


class TokenStore(Protocol):
    """Java CRM token 缓存接口。

    业务代码只依赖这个协议，测试时可以替换成内存实现，生产环境使用 Redis。
    """

    def get(self, key: str) -> str | None:
        """读取 token，缓存不存在时返回 None。"""

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        """写入 token，并设置过期时间。"""

    def delete(self, key: str) -> None:
        """删除 token，用于 401 之后强制重新登录。"""


class RedisTokenStore:
    """基于 Redis 的 token 缓存实现。"""

    def __init__(self, settings: RedisSettings) -> None:
        self._client = redis.Redis.from_url(
            settings.url,
            socket_timeout=settings.socket_timeout_seconds,
            decode_responses=True,
        )

    def get(self, key: str) -> str | None:
        """从 Redis 获取 token。"""
        value = self._client.get(key)
        return str(value) if value else None

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        """把 token 写入 Redis，并使用 Java CRM token 周期控制失效时间。"""
        self._client.setex(key, ttl_seconds, value)

    def delete(self, key: str) -> None:
        """删除 Redis 里的 token。"""
        self._client.delete(key)


class MemoryTokenStore:
    """测试用内存 token 缓存。

    这个实现不处理真实时间过期，只用于单元测试验证登录和复用 token 的流程。
    """

    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        """从内存字典获取 token。"""
        return self.values.get(key)

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        """把 token 写入内存字典。"""
        self.values[key] = value

    def delete(self, key: str) -> None:
        """删除内存字典里的 token。"""
        self.values.pop(key, None)
