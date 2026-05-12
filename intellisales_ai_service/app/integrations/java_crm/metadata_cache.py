from __future__ import annotations

import json
from typing import Any, Protocol

import redis

from app.core.config import RedisSettings


class MetadataCache(Protocol):
    """线索元数据缓存接口。

    服务层只依赖这个协议，真实环境使用 Redis，单元测试使用内存实现。
    """

    def get_json(self, key: str) -> dict[str, Any] | None:
        """读取 JSON 缓存，缓存不存在时返回 None。"""

    def set_json(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None:
        """写入 JSON 缓存；ttl_seconds 小于等于 0 时不设置过期时间。"""


class RedisMetadataCache:
    """基于 Redis 的 JSON 元数据缓存。"""

    def __init__(self, settings: RedisSettings) -> None:
        self._client = redis.Redis.from_url(
            settings.url,
            socket_timeout=settings.socket_timeout_seconds,
            decode_responses=True,
        )

    def get_json(self, key: str) -> dict[str, Any] | None:
        """从 Redis 读取 JSON 字符串并反序列化。"""
        raw_value = self._client.get(key)
        if not raw_value:
            return None
        return json.loads(str(raw_value))

    def set_json(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None:
        """把 JSON 数据序列化后写入 Redis。"""
        serialized_value = json.dumps(value, ensure_ascii=False)
        if ttl_seconds <= 0:
            # 线索字典属于低频变更的系统配置，默认永久保存，避免半小时后录入流程失效。
            self._client.set(key, serialized_value)
            return
        self._client.setex(key, ttl_seconds, serialized_value)


class MemoryMetadataCache:
    """测试用内存 JSON 缓存。"""

    def __init__(self) -> None:
        self.values: dict[str, dict[str, Any]] = {}

    def get_json(self, key: str) -> dict[str, Any] | None:
        """从内存字典读取 JSON 数据。"""
        return self.values.get(key)

    def set_json(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None:
        """把 JSON 数据写入内存字典。"""
        self.values[key] = value
