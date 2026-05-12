from typing import Any

import pytest

from app.integrations.java_crm.metadata_cache import MemoryMetadataCache
from app.services.java_crm_user_service import JavaCrmCurrentUserService


class FakeJavaCrmUserClient:
    """测试用 Java CRM 用户客户端。"""

    def __init__(self) -> None:
        self.personal_info_calls = 0

    async def get_access_token(self, force_refresh: bool = False) -> str:
        """返回固定 token，用于验证缓存 key。"""
        _ = force_refresh
        return "token-for-user-1"

    async def get_personal_info(self) -> dict[str, Any]:
        """返回 Java CRM 当前用户信息。"""
        self.personal_info_calls += 1
        return {
            "data": {
                "userId": "user-100",
                "userName": "邓源",
                "orgId": "org-main",
                "orgName": "成都四平软件有限公司",
            }
        }


@pytest.mark.asyncio
async def test_current_user_service_normalizes_and_caches_profile() -> None:
    client = FakeJavaCrmUserClient()
    cache = MemoryMetadataCache()
    service = JavaCrmCurrentUserService(client, cache, ttl_seconds=1800)

    first = await service.get_current_user()
    second = await service.get_current_user()

    assert first["userId"] == "user-100"
    assert first["userName"] == "邓源"
    assert first["orgId"] == "org-main"
    assert first["orgName"] == "成都四平软件有限公司"
    assert second == first
    assert client.personal_info_calls == 1
