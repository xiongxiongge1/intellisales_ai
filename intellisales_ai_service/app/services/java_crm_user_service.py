from __future__ import annotations

import hashlib
from typing import Any, Protocol

from app.integrations.java_crm.metadata_cache import MetadataCache


class JavaCrmUserClient(Protocol):
    """Minimal Java CRM current-user client contract."""

    async def get_access_token(self, force_refresh: bool = False) -> str:
        """Return the current Java CRM token."""

    async def get_personal_info(self) -> dict[str, Any]:
        """Return the Java CRM current-user profile response."""

    async def get_user_detail(self, user_id: str) -> dict[str, Any]:
        """Return a Java CRM user detail response."""


class JavaCrmCurrentUserService:
    """Caches the Java CRM current-user profile by token hash.

    Create/update workflows need operator, organization, and department fields.
    Those values must come from Java CRM rather than from the mini app or the LLM.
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
        """Read the token-scoped cached user profile, or fetch it from Java CRM."""
        cache_key = await self._cache_key()
        cached = self.cache.get_json(cache_key)
        if self._has_required_profile_fields(cached):
            return cached
        return await self.refresh_current_user()

    async def refresh_current_user(self) -> dict[str, Any]:
        """Fetch Java CRM personal info and overwrite the token-scoped cache."""
        cache_key = await self._cache_key()
        response = await self.java_crm_client.get_personal_info()
        profile = self._normalize_profile(response)
        if profile.get("userId"):
            detail_response = await self.java_crm_client.get_user_detail(str(profile["userId"]))
            profile = self._merge_profile(profile, self._normalize_profile(detail_response))
        self.cache.set_json(cache_key, profile, self.ttl_seconds)
        return profile

    async def _cache_key(self) -> str:
        """Build a cache key that isolates different Java CRM tokens."""
        token = await self.java_crm_client.get_access_token()
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()[:16]
        return f"{self.cache_prefix}:{token_hash}"

    def _normalize_profile(self, response: dict[str, Any]) -> dict[str, Any]:
        """Normalize possible Java CRM user profile response shapes."""
        data = response.get("data")
        if isinstance(data, list):
            profile = next((item for item in data if isinstance(item, dict)), {})
        else:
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
            or profile.get("identityName")
            or profile.get("realName")
            or profile.get("name")
            or profile.get("username")
            or nested_user.get("userName")
            or nested_user.get("identityName")
            or nested_user.get("realName")
            or nested_user.get("name")
            or nested_user.get("username")
        )
        org_id = (
            profile.get("orgId")
            or profile.get("org_id")
            or profile.get("mainOrgId")
            or nested_user.get("orgId")
        )
        org_name = (
            profile.get("orgName")
            or profile.get("org_name")
            or profile.get("mainOrgName")
            or nested_user.get("orgName")
        )
        dept_id = (
            profile.get("deptId")
            or profile.get("dept_id")
            or profile.get("departmentId")
            or nested_user.get("deptId")
        )
        dept_name = (
            profile.get("deptName")
            or profile.get("dept_name")
            or profile.get("departmentName")
            or nested_user.get("deptName")
        )

        return {
            "userId": str(user_id or ""),
            "userName": str(user_name or ""),
            "orgId": str(org_id or ""),
            "orgName": str(org_name or ""),
            "deptId": str(dept_id or ""),
            "deptName": str(dept_name or ""),
            "raw": profile,
        }

    def _merge_profile(
        self,
        base_profile: dict[str, Any],
        detail_profile: dict[str, Any],
    ) -> dict[str, Any]:
        """Fill missing current-user fields from the detail endpoint."""
        merged = dict(base_profile)
        for key in ["userId", "userName", "orgId", "orgName", "deptId", "deptName"]:
            if not str(merged.get(key) or "").strip() and str(detail_profile.get(key) or "").strip():
                merged[key] = detail_profile[key]
        merged["raw"] = {
            "personal": base_profile.get("raw", {}),
            "detail": detail_profile.get("raw", {}),
        }
        return merged

    def _has_required_profile_fields(self, profile: Any) -> bool:
        if not isinstance(profile, dict):
            return False
        return all(str(profile.get(key) or "").strip() for key in ["userId", "orgId", "deptId"])
