from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol

from app.integrations.java_crm.metadata_cache import MetadataCache


class JavaCrmMetadataClient(Protocol):
    """Java CRM 元数据客户端协议。"""

    async def list_param_items(self, param_id: str) -> dict[str, Any]:
        """查询参数字典。"""

    async def list_lead_types(self) -> dict[str, Any]:
        """查询线索类型。"""

    async def list_region_tree(self) -> dict[str, Any]:
        """查询地区树。"""

    async def list_lead_pools(self, current: int = 1, size: int = 200) -> dict[str, Any]:
        """查询线索公海池。"""

    async def list_org_page(self, current: int = 1, size: int = 200) -> dict[str, Any]:
        """查询组织部门分页。"""


class JavaCrmMetadataCacheService:
    """Java CRM 线索元数据缓存服务。

    负责把 Java CRM 的参数字典、业务类型、公海池、组织和地区树统一刷新到 Redis。
    """

    cache_prefix = "intellisales:java_crm:lead_metadata"
    param_sources = {
        "industry": "industry",
        "classification": "poten_cust_class",
        "source": "thread_origin",
        "market_activity_type": "crm_leads_market_activity_type",
        "online_channel": "crm_leads_online_channel",
        "level": "crm_leads_level",
        "busi_type": "crm_leads_busi_type",
        "busi_line": "crm_leads_busi_line",
        "title": "crm_thread_followup_title",
    }

    def __init__(
        self,
        java_crm_client: JavaCrmMetadataClient,
        cache: MetadataCache,
        ttl_seconds: int,
    ) -> None:
        self.java_crm_client = java_crm_client
        self.cache = cache
        self.ttl_seconds = ttl_seconds

    async def refresh_all(self) -> dict[str, Any]:
        """刷新全部线索元数据到缓存。"""
        groups: dict[str, dict[str, Any]] = {}
        for key, param_id in self.param_sources.items():
            response = await self.java_crm_client.list_param_items(param_id)
            groups[key] = self._build_group(
                key=key,
                source=f"param:{param_id}",
                response=response,
                item_kind="param",
            )

        groups["lead_type"] = self._build_group(
            key="lead_type",
            source="sys_busi_type",
            response=await self.java_crm_client.list_lead_types(),
            item_kind="type",
        )
        groups["region_tree"] = self._build_group(
            key="region_tree",
            source="region_tree",
            response=await self.java_crm_client.list_region_tree(),
            item_kind="tree",
        )
        groups["pools"] = self._build_group(
            key="pools",
            source="crm_group_leads",
            response=await self.java_crm_client.list_lead_pools(current=1, size=200),
            item_kind="name",
        )
        groups["orgs"] = self._build_group(
            key="orgs",
            source="org_page",
            response=await self.java_crm_client.list_org_page(current=1, size=200),
            item_kind="org",
        )

        refreshed_at = datetime.now().isoformat(timespec="seconds")
        for key, group in groups.items():
            group["refreshedAt"] = refreshed_at
            self.cache.set_json(self._cache_key(key), group, self.ttl_seconds)

        aggregate = {
            "refreshedAt": refreshed_at,
            "ttlSeconds": self.ttl_seconds,
            "groups": groups,
        }
        self.cache.set_json(self._cache_key("all"), aggregate, self.ttl_seconds)
        return {
            "refreshedAt": refreshed_at,
            "totalGroups": len(groups),
            "keys": list(groups.keys()),
        }

    def get_group(self, key: str) -> dict[str, Any] | None:
        """读取单个线索元数据缓存。"""
        return self.cache.get_json(self._cache_key(key))

    def get_all(self) -> dict[str, Any] | None:
        """读取全部线索元数据聚合缓存。"""
        return self.cache.get_json(self._cache_key("all"))

    def _cache_key(self, key: str) -> str:
        """生成 Redis 缓存键。"""
        return f"{self.cache_prefix}:{key}"

    def _build_group(
        self,
        key: str,
        source: str,
        response: dict[str, Any],
        item_kind: str,
    ) -> dict[str, Any]:
        """把 Java CRM 响应转换成前端和大模型都容易使用的统一结构。"""
        records = self._extract_records(response)
        return {
            "key": key,
            "source": source,
            "count": len(records),
            "items": [self._normalize_item(item, item_kind) for item in records],
            "raw": records,
        }

    def _extract_records(self, response: dict[str, Any]) -> list[dict[str, Any]]:
        """从 Java CRM 不同响应结构中提取列表数据。"""
        data = response.get("data")
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        if isinstance(data, dict):
            records = data.get("records")
            if isinstance(records, list):
                return [item for item in records if isinstance(item, dict)]
        return []

    def _normalize_item(self, item: dict[str, Any], item_kind: str) -> dict[str, Any]:
        """规范化单个选项，统一使用 id、label、value 字段。"""
        label = self._extract_label(item, item_kind)
        item_id = str(item.get("id") or item.get("value") or label)
        return {
            "id": item_id,
            "value": item_id,
            "label": label,
            "code": item.get("uniqueCode") or item.get("idCode") or item.get("unique_code"),
            "raw": item,
        }

    def _extract_label(self, item: dict[str, Any], item_kind: str) -> str:
        """根据不同接口字段名提取展示名称。"""
        if item_kind == "type":
            return str(item.get("typeName") or item.get("name") or item.get("id") or "")
        if item_kind == "org":
            return str(item.get("orgName") or item.get("name") or item.get("id") or "")
        return str(item.get("label") or item.get("name") or item.get("id") or "")
