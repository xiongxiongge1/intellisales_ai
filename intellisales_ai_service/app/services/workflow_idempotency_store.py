from __future__ import annotations

import json
from typing import Any, Protocol

import redis

from app.core.config import RedisSettings


class WorkflowIdempotencyStore(Protocol):
    """workflow 确认提交幂等缓存接口。"""

    def get(self, key: str) -> dict[str, Any] | None:
        """读取已完成提交的响应数据。"""

    def set(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None:
        """保存已完成提交的响应数据。"""


class RedisWorkflowIdempotencyStore:
    """基于 Redis 的 workflow 确认提交幂等缓存。"""

    def __init__(self, settings: RedisSettings) -> None:
        self._client = redis.Redis.from_url(
            settings.url,
            socket_timeout=settings.socket_timeout_seconds,
            decode_responses=True,
        )

    def get(self, key: str) -> dict[str, Any] | None:
        """从 Redis 读取幂等结果。"""
        raw_value = self._client.get(key)
        if not raw_value:
            return None
        return json.loads(str(raw_value))

    def set(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None:
        """写入幂等结果，默认保留一段时间避免用户重复点击。"""
        serialized_value = json.dumps(value, ensure_ascii=False)
        if ttl_seconds <= 0:
            self._client.set(key, serialized_value)
            return
        self._client.setex(key, ttl_seconds, serialized_value)


class MemoryWorkflowIdempotencyStore:
    """测试用内存幂等缓存。"""

    def __init__(self) -> None:
        self.values: dict[str, dict[str, Any]] = {}

    def get(self, key: str) -> dict[str, Any] | None:
        """从内存读取幂等结果。"""
        return self.values.get(key)

    def set(self, key: str, value: dict[str, Any], ttl_seconds: int) -> None:
        """写入内存幂等结果。"""
        self.values[key] = value
