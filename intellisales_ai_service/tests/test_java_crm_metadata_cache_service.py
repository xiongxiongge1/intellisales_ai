from typing import Any

import pytest
import redis

from app.core.config import RedisSettings
from app.integrations.java_crm.metadata_cache import MemoryMetadataCache, RedisMetadataCache
from app.services.java_crm_metadata_cache_service import JavaCrmMetadataCacheService


class FakeJavaCrmMetadataClient:
    """模拟 Java CRM 字典接口，避免单元测试依赖真实内网服务。"""

    async def list_param_items(self, param_id: str) -> dict[str, Any]:
        """返回参数字典项。"""
        return {
            "meta": {"success": True, "message": "ok"},
            "data": [
                {
                    "id": f"{param_id}-1",
                    "label": "市场活动",
                    "uniqueCode": f"{param_id}_1",
                    "idCode": "1",
                }
            ],
        }

    async def list_lead_types(self) -> dict[str, Any]:
        """返回线索类型。"""
        return {
            "meta": {"success": True, "message": "ok"},
            "data": [{"id": "type-1", "typeName": "默认类型", "uniqueCode": "default"}],
        }

    async def list_region_tree(self) -> dict[str, Any]:
        """返回地区树。"""
        return {
            "meta": {"success": True, "message": "ok"},
            "data": [{"id": "1", "name": "北京市", "children": []}],
        }

    async def list_lead_pools(self, current: int = 1, size: int = 200) -> dict[str, Any]:
        """返回线索公海池。"""
        assert current == 1
        assert size == 200
        return {
            "meta": {"success": True, "message": "ok"},
            "data": [{"id": "pool-1", "name": "测试线索组（勿动）"}],
        }

    async def list_org_page(self, current: int = 1, size: int = 200) -> dict[str, Any]:
        """返回组织部门分页。"""
        assert current == 1
        assert size == 200
        return {
            "meta": {"success": True, "message": "ok"},
            "data": {"records": [{"id": "org-1", "orgName": "成都四平软件有限公司"}]},
        }


@pytest.mark.asyncio
async def test_refresh_all_caches_normalized_lead_metadata() -> None:
    """刷新线索元数据时，应同时写入独立缓存和聚合缓存。"""
    cache = MemoryMetadataCache()
    service = JavaCrmMetadataCacheService(
        java_crm_client=FakeJavaCrmMetadataClient(),
        cache=cache,
        ttl_seconds=1800,
    )

    result = await service.refresh_all()

    source_cache = cache.get_json("intellisales:java_crm:lead_metadata:source")
    all_cache = cache.get_json("intellisales:java_crm:lead_metadata:all")
    assert result["totalGroups"] == 13
    assert source_cache["items"][0]["id"] == "thread_origin-1"
    assert source_cache["items"][0]["label"] == "市场活动"
    assert source_cache["items"][0]["value"] == "thread_origin-1"
    assert all_cache["groups"]["lead_type"]["items"][0]["label"] == "默认类型"
    assert all_cache["groups"]["pools"]["items"][0]["label"] == "测试线索组（勿动）"
    assert all_cache["groups"]["orgs"]["items"][0]["label"] == "成都四平软件有限公司"


def test_memory_metadata_cache_keeps_json_values() -> None:
    """内存缓存应保留 JSON 结构，方便测试服务读取。"""
    cache = MemoryMetadataCache()

    cache.set_json("demo", {"items": [{"id": "1"}]}, ttl_seconds=10)

    assert cache.get_json("demo") == {"items": [{"id": "1"}]}


def test_redis_metadata_cache_uses_persistent_set_when_ttl_is_zero(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ttl_seconds 为 0 时，Redis 字典缓存应永久保存。"""

    class FakeRedisClient:
        """记录 Redis 写入方式，避免测试连接真实 Redis。"""

        def __init__(self) -> None:
            self.set_calls: list[tuple[str, str]] = []
            self.setex_calls: list[tuple[str, int, str]] = []

        def set(self, key: str, value: str) -> None:
            """记录永久写入。"""
            self.set_calls.append((key, value))

        def setex(self, key: str, ttl_seconds: int, value: str) -> None:
            """记录带过期时间写入。"""
            self.setex_calls.append((key, ttl_seconds, value))

        def get(self, key: str) -> str | None:
            """本测试不需要读取 Redis。"""
            return None

    fake_client = FakeRedisClient()
    monkeypatch.setattr(redis.Redis, "from_url", lambda *args, **kwargs: fake_client)
    cache = RedisMetadataCache(RedisSettings())

    cache.set_json("demo", {"items": [{"id": "1"}]}, ttl_seconds=0)

    assert fake_client.set_calls
    assert not fake_client.setex_calls
