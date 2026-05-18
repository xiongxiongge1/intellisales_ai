import asyncio
from typing import Any

from app.integrations.java_crm.metadata_cache import MemoryMetadataCache
from app.services.java_crm_user_service import JavaCrmCurrentUserService


class FakeJavaCrmUserClient:
    """Test double for Java CRM current-user APIs."""

    def __init__(self) -> None:
        self.personal_info_calls = 0
        self.user_detail_calls = 0

    async def get_access_token(self, force_refresh: bool = False) -> str:
        _ = force_refresh
        return "token-for-user-1"

    async def get_personal_info(self) -> dict[str, Any]:
        self.personal_info_calls += 1
        return {
            "data": {
                "userId": "user-100",
                "userName": "邓源",
                "orgId": "org-main",
                "orgName": "成都四平软件有限公司",
            }
        }

    async def get_user_detail(self, user_id: str) -> dict[str, Any]:
        self.user_detail_calls += 1
        return {
            "data": [
                {
                    "id": user_id,
                    "identityName": "邓源",
                    "deptId": "dept-main",
                    "deptName": "销售一部",
                    "orgId": "org-main",
                    "orgName": "成都四平软件有限公司",
                }
            ]
        }


def test_current_user_service_normalizes_detail_and_caches_profile() -> None:
    client = FakeJavaCrmUserClient()
    cache = MemoryMetadataCache()
    service = JavaCrmCurrentUserService(client, cache, ttl_seconds=1800)

    first = asyncio.run(service.get_current_user())
    second = asyncio.run(service.get_current_user())

    assert first["userId"] == "user-100"
    assert first["userName"] == "邓源"
    assert first["orgId"] == "org-main"
    assert first["orgName"] == "成都四平软件有限公司"
    assert first["deptId"] == "dept-main"
    assert first["deptName"] == "销售一部"
    assert second == first
    assert client.personal_info_calls == 1
    assert client.user_detail_calls == 1


def test_current_user_service_prefers_identity_name_over_login_name() -> None:
    client = FakeJavaCrmUserClient()
    cache = MemoryMetadataCache()
    service = JavaCrmCurrentUserService(client, cache, ttl_seconds=1800)

    profile = service._normalize_profile(
        {
            "data": {
                "userId": "1923203345848819712",
                "username": "dengyuan",
                "identityName": "邓媛",
                "orgId": "1111ok5499d5403f924249dbf035b188",
                "deptName": "西南片区",
            }
        }
    )

    assert profile["userName"] == "邓媛"
    assert profile["deptName"] == "西南片区"


def test_current_user_service_refreshes_legacy_cache_without_dept_id() -> None:
    client = FakeJavaCrmUserClient()
    cache = MemoryMetadataCache()
    service = JavaCrmCurrentUserService(client, cache, ttl_seconds=1800)

    cache_key = asyncio.run(service._cache_key())
    cache.set_json(
        cache_key,
        {
            "userId": "user-100",
            "userName": "邓源",
            "orgId": "org-main",
            "orgName": "成都四平软件有限公司",
            "deptId": "",
            "deptName": "销售一部",
        },
        1800,
    )

    profile = asyncio.run(service.get_current_user())

    assert profile["deptId"] == "dept-main"
    assert client.personal_info_calls == 1
    assert client.user_detail_calls == 1
