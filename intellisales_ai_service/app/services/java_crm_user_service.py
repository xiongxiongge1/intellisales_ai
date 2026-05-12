from __future__ import annotations

import hashlib
from typing import Any, Protocol

from app.integrations.java_crm.metadata_cache import MetadataCache


class JavaCrmUserClient(Protocol):
    """Java CRM 当前用户接口协议。"""

    async def get_access_token(self, force_refresh: bool = False) -> str:
        """获取当前 Java CRM token。"""

    async def get_personal_info(self) -> dict[str, Any]:
        """获取当前 token 对应的用户基本信息。"""


class JavaCrmCurrentUserService:
    """Java CRM 当前用户信息服务。

    新增线索时需要默认填入所有人和所属组织，这个服务负责读取并缓存
    `/admin/user/personal/info` 的结果，避免每次语音解析都请求 Java 系统。
    """

    cache_prefix = "intellisales:java_crm:user_profile"

    def __init__(
        self,
        java_crm_client: JavaCrmUserClient,
        cache: MetadataCache,
        ttl_seconds: int = 1800,
    ) -> None:
        self.java_crm_client = java_crm_client
        self.cache = cache
        self.ttl_seconds = ttl_seconds

    async def get_current_user(self) -> dict[str, Any]:
        """读取当前 token 用户信息，并转换成 workflow 可直接使用的字段。"""
        cache_key = await self._cache_key()
        cached = self.cache.get_json(cache_key)
        if cached:
            return cached

        response = await self.java_crm_client.get_personal_info()
        profile = self._normalize_profile(response)
        self.cache.set_json(cache_key, profile, self.ttl_seconds)
        return profile

    async def _cache_key(self) -> str:
        """使用 token hash 隔离不同登录用户的缓存。"""
        token = await self.java_crm_client.get_access_token()
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]
        return f"{self.cache_prefix}:{token_hash}"

    def _normalize_profile(self, response: dict[str, Any]) -> dict[str, Any]:
        """从 Java CRM 不同响应结构中提取用户和组织字段。"""
        data = response.get("data")
        profile = data if isinstance(data, dict) else response
        nested_user = profile.get("user") if isinstance(profile.get("user"), dict) else {}
        user_id = (
            profile.get("userId")
            or profile.get("id")
            or profile.get("user_id")
            or nested_user.get("id")
        )
        user_name = (
            profile.get("userName")
            or profile.get("username")
            or profile.get("name")
            or profile.get("realName")
        )
        org_id = (
            profile.get("orgId")
            or profile.get("org_id")
            or profile.get("deptId")
            or profile.get("dept_id")
        )
        org_name = (
            profile.get("orgName")
            or profile.get("org_name")
            or profile.get("deptName")
            or profile.get("dept_name")
        )
        return {
            "userId": str(user_id or ""),
            "userName": str(user_name or ""),
            "orgId": str(org_id or ""),
            "orgName": str(org_name or ""),
            "raw": profile,
        }
