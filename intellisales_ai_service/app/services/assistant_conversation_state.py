from __future__ import annotations

import json
from typing import Any

import redis

from app.core.config import RedisSettings


class RedisAssistantConversationState:
    """基于 Redis 的助手会话状态存储。

    当前主要保存“待补充/待确认”的 workflow 草稿，让用户后续短句可以继续修改上一张卡片。
    """

    cache_prefix = "intellisales:assistant:conversation"

    def __init__(self, settings: RedisSettings, ttl_seconds: int = 7200) -> None:
        self.ttl_seconds = ttl_seconds
        self._client = redis.Redis.from_url(
            settings.url,
            socket_timeout=settings.socket_timeout_seconds,
            decode_responses=True,
        )

    def get_pending_workflow(self, conversation_id: str) -> dict[str, Any] | None:
        """读取当前对话里的待处理 workflow。"""
        payload = self._read_payload(conversation_id)
        pending = payload.get("pendingWorkflow") if isinstance(payload, dict) else None
        return pending if isinstance(pending, dict) else None

    def set_pending_workflow(self, conversation_id: str, workflow: dict[str, Any]) -> None:
        """保存当前对话待处理 workflow。"""
        payload = self._read_payload(conversation_id)
        payload["pendingWorkflow"] = workflow
        self._write_payload(conversation_id, payload)

    def clear_pending_workflow(self, conversation_id: str) -> None:
        """清空当前对话待处理 workflow。"""
        payload = self._read_payload(conversation_id)
        payload.pop("pendingWorkflow", None)
        if payload:
            self._write_payload(conversation_id, payload)
            return
        self._client.delete(self._cache_key(conversation_id))

    def get_last_query_context(self, conversation_id: str) -> dict[str, Any] | None:
        """读取最近一次查询上下文。"""
        payload = self._read_payload(conversation_id)
        context = payload.get("lastQueryContext") if isinstance(payload, dict) else None
        return context if isinstance(context, dict) else None

    def set_last_query_context(self, conversation_id: str, context: dict[str, Any]) -> None:
        """保存最近一次查询上下文。"""
        payload = self._read_payload(conversation_id)
        payload["lastQueryContext"] = context
        self._write_payload(conversation_id, payload)

    def _read_payload(self, conversation_id: str) -> dict[str, Any]:
        """Read the whole conversation state payload from Redis."""
        raw_value = self._client.get(self._cache_key(conversation_id))
        if not raw_value:
            return {}
        payload = json.loads(str(raw_value))
        return payload if isinstance(payload, dict) else {}

    def _write_payload(self, conversation_id: str, payload: dict[str, Any]) -> None:
        """Write the whole conversation state payload to Redis."""
        serialized_value = json.dumps(payload, ensure_ascii=False)
        if self.ttl_seconds <= 0:
            self._client.set(self._cache_key(conversation_id), serialized_value)
            return
        self._client.setex(self._cache_key(conversation_id), self.ttl_seconds, serialized_value)

    def _cache_key(self, conversation_id: str) -> str:
        """生成 Redis 会话缓存键。"""
        return f"{self.cache_prefix}:{conversation_id}"
