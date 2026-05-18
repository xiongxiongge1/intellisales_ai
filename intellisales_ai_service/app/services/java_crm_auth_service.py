from __future__ import annotations

import logging
from typing import Any, Protocol

from app.integrations.java_crm.client import JavaCrmError
from app.services.java_crm_user_service import JavaCrmCurrentUserService

logger = logging.getLogger("intellisales.java_crm.auth")


class JavaCrmAuthClient(Protocol):
    """Minimal Java CRM client contract required by the auth service."""

    async def login(self) -> str:
        """Login to Java CRM and return the cached token."""

    async def get_access_token(self, force_refresh: bool = False) -> str:
        """Return a usable Java CRM token."""

    def clear_access_token(self) -> None:
        """Clear cached Java CRM token."""


class JavaCrmAuthService:
    """Coordinates Java CRM login state and current-user profile caching."""

    def __init__(
        self,
        java_crm_client: JavaCrmAuthClient,
        current_user_service: JavaCrmCurrentUserService,
    ) -> None:
        self.java_crm_client = java_crm_client
        self.current_user_service = current_user_service

    async def login(self) -> dict[str, Any]:
        """Login to Java CRM, then fetch and cache the operator profile."""
        token = await self.java_crm_client.login()
        user_profile = await self.current_user_service.refresh_current_user()
        logger.info(
            "Java CRM 登录并获取用户信息成功 java_user_id=%s java_user_name=%s",
            user_profile.get("userId"),
            user_profile.get("userName"),
        )
        return {
            "authenticated": True,
            "tokenCached": bool(token),
            "user": user_profile,
        }

    async def status(self) -> dict[str, Any]:
        """Return current Java CRM auth status and user profile."""
        try:
            token = await self.java_crm_client.get_access_token()
            user_profile = await self.current_user_service.get_current_user()
        except JavaCrmError as exc:
            logger.warning("Java CRM 登录状态检查失败 error=%s", exc)
            return {
                "authenticated": False,
                "reason": str(exc),
                "user": None,
            }
        return {
            "authenticated": True,
            "tokenCached": bool(token),
            "user": user_profile,
        }

    async def logout(self) -> dict[str, Any]:
        """Clear the cached Java CRM token."""
        self.java_crm_client.clear_access_token()
        return {"authenticated": False}
