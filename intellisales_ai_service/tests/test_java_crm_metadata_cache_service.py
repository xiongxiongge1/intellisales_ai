import asyncio
from typing import Any

import pytest
import redis

from app.core.config import RedisSettings
from app.integrations.java_crm.metadata_cache import MemoryMetadataCache, RedisMetadataCache
from app.services.java_crm_metadata_cache_service import JavaCrmMetadataCacheService


class FakeJavaCrmMetadataClient:
    def __init__(self) -> None:
        self.param_ids: list[str] = []
        self.common_api_calls: list[dict[str, Any]] = []

    async def list_param_items(self, param_id: str) -> dict[str, Any]:
        self.param_ids.append(param_id)
        return {
            "meta": {"success": True, "message": "ok"},
            "data": [{"id": f"{param_id}-1", "label": "OptionA", "uniqueCode": f"{param_id}_1"}],
        }

    async def list_lead_types(self) -> dict[str, Any]:
        return {"meta": {"success": True, "message": "ok"}, "data": [{"id": "type-1", "typeName": "TypeA"}]}

    async def list_customer_types(self) -> dict[str, Any]:
        return {"meta": {"success": True, "message": "ok"}, "data": [{"id": "customer-type-1", "typeName": "CustomerTypeA"}]}

    async def list_contact_types(self) -> dict[str, Any]:
        return {"meta": {"success": True, "message": "ok"}, "data": [{"id": "contact-type-1", "typeName": "ContactTypeA"}]}

    async def list_busi_states(self, table_name: str) -> dict[str, Any]:
        assert table_name == "crm_followup_records"
        return {
            "meta": {"success": True, "message": "ok"},
            "data": [{"id": "fallback-state-1", "stateName": "旧状态"}],
        }

    async def search_common_api(
        self,
        busi_unit_id: str,
        payload: dict[str, Any] | None = None,
        *,
        current: int = 1,
        size: int = 20,
    ) -> dict[str, Any]:
        self.common_api_calls.append(
            {
                "busi_unit_id": busi_unit_id,
                "payload": payload,
                "current": current,
                "size": size,
            }
        )
        return {
            "meta": {"success": True, "message": "ok"},
            "data": {"records": [{"id": "state-1", "stateName": "进行中"}]},
        }

    async def list_customer_categories(self) -> dict[str, Any]:
        return {"meta": {"success": True, "message": "ok"}, "data": [{"id": "category-1", "name": "Enterprise"}]}

    async def list_region_tree(self) -> dict[str, Any]:
        return {"meta": {"success": True, "message": "ok"}, "data": [{"id": "1", "name": "Beijing"}]}

    async def list_lead_pools(self, current: int = 1, size: int = 200) -> dict[str, Any]:
        assert current == 1
        assert size == 200
        return {"meta": {"success": True, "message": "ok"}, "data": [{"id": "pool-1", "name": "LeadPoolA"}]}

    async def list_customer_groups(self, current: int = 1, size: int = 200) -> dict[str, Any]:
        assert current == 1
        assert size == 200
        return {"meta": {"success": True, "message": "ok"}, "data": [{"id": "group-1", "name": "CustomerGroupA"}]}

    async def list_org_page(self, current: int = 1, size: int = 200) -> dict[str, Any]:
        assert current == 1
        assert size == 200
        return {
            "meta": {"success": True, "message": "ok"},
            "data": {
                "records": [
                    {"id": "org-1", "orgName": "OrgA", "parentId": "-1"},
                    {"id": "dept-1", "orgName": "DeptA", "parentId": "org-1"},
                ]
            },
        }

def test_refresh_all_caches_normalized_metadata() -> None:
    cache = MemoryMetadataCache()
    java_client = FakeJavaCrmMetadataClient()
    service = JavaCrmMetadataCacheService(
        java_crm_client=java_client,
        cache=cache,
        ttl_seconds=1800,
    )

    result = asyncio.run(service.refresh_all())

    assert result["totalGroups"] == 31
    all_cache = cache.get_json("intellisales:java_crm:lead_metadata:all")
    assert all_cache is not None
    assert all_cache["groups"]["source"]["items"][0]["id"] == "thread_origin-1"
    assert all_cache["groups"]["customer_type"]["items"][0]["id"] == "customer-type-1"
    assert all_cache["groups"]["contact_type"]["items"][0]["id"] == "contact-type-1"
    assert all_cache["groups"]["contact_org_role"]["items"][0]["id"] == "crm_org_role-1"
    assert all_cache["groups"]["followup_way"]["items"][0]["id"] == "crm_thread_followup_records-1"
    assert all_cache["groups"]["followup_relation_type"]["items"][0]["id"] == "crm_relation_type-1"
    assert all_cache["groups"]["followup_business_type"]["items"][0]["id"] == "crm_business_type-1"
    assert all_cache["groups"]["followup_priority"]["items"][0]["id"] == "crm_thread_followup_priority-1"
    assert all_cache["groups"]["followup_state"]["items"][0]["id"] == "state-1"
    assert all_cache["groups"]["followup_state"]["items"][0]["label"] == "进行中"
    assert java_client.common_api_calls == [
        {
            "busi_unit_id": "7b11c17da3903709bfe83e10e161ca77",
            "payload": None,
            "current": 1,
            "size": 200,
        }
    ]
    assert all_cache["groups"]["customer_category"]["items"][0]["id"] == "category-1"
    assert all_cache["groups"]["customer_groups"]["items"][0]["id"] == "group-1"
    assert all_cache["groups"]["customer_area"]["items"][0]["id"] == "customer_area-1"
    assert all_cache["groups"]["customer_positioning"]["items"][0]["id"] == "customer_positioning-1"
    assert all_cache["groups"]["lead_orgs"]["items"][0]["id"] == "org-1"
    assert all_cache["groups"]["org_departments"]["items"][0]["id"] == "dept-1"
    assert "crm_thread_followup_records" in java_client.param_ids
    assert "crm_thread_followup_priority" in java_client.param_ids


def test_memory_metadata_cache_keeps_json_values() -> None:
    cache = MemoryMetadataCache()
    cache.set_json("demo", {"items": [{"id": "1"}]}, ttl_seconds=10)
    assert cache.get_json("demo") == {"items": [{"id": "1"}]}


def test_redis_metadata_cache_uses_persistent_set_when_ttl_is_zero(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeRedisClient:
        def __init__(self) -> None:
            self.set_calls: list[tuple[str, str]] = []
            self.setex_calls: list[tuple[str, int, str]] = []

        def set(self, key: str, value: str) -> None:
            self.set_calls.append((key, value))

        def setex(self, key: str, ttl_seconds: int, value: str) -> None:
            self.setex_calls.append((key, ttl_seconds, value))

        def get(self, key: str) -> str | None:
            return None

    fake_client = FakeRedisClient()
    monkeypatch.setattr(redis.Redis, "from_url", lambda *args, **kwargs: fake_client)
    cache = RedisMetadataCache(RedisSettings())

    cache.set_json("demo", {"items": [{"id": "1"}]}, ttl_seconds=0)

    assert fake_client.set_calls
    assert not fake_client.setex_calls
