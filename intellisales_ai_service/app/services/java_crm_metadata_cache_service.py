from __future__ import annotations

from datetime import datetime
import logging
from typing import Any, Protocol

from app.integrations.java_crm.metadata_cache import MetadataCache

logger = logging.getLogger("intellisales.java_crm.metadata_cache")


class JavaCrmMetadataClient(Protocol):
    """Protocol used by metadata cache service."""

    async def list_param_items(self, param_id: str) -> dict[str, Any]:
        ...

    async def list_lead_types(self) -> dict[str, Any]:
        ...

    async def list_customer_types(self) -> dict[str, Any]:
        ...

    async def list_contact_types(self) -> dict[str, Any]:
        ...

    async def list_busi_states(self, table_name: str) -> dict[str, Any]:
        ...

    async def list_customer_categories(self) -> dict[str, Any]:
        ...

    async def list_region_tree(self) -> dict[str, Any]:
        ...

    async def list_lead_pools(self, current: int = 1, size: int = 200) -> dict[str, Any]:
        ...

    async def list_customer_groups(self, current: int = 1, size: int = 200) -> dict[str, Any]:
        ...

    async def list_org_page(self, current: int = 1, size: int = 200) -> dict[str, Any]:
        ...

    async def search_common_api(
        self,
        busi_unit_id: str,
        payload: dict[str, Any] | None = None,
        *,
        current: int = 1,
        size: int = 20,
    ) -> dict[str, Any]:
        ...


class JavaCrmMetadataCacheService:
    """Refresh and cache Java CRM option metadata in Redis/memory cache."""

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
        # Customer create form
        "customer_area": "customer_area",
        "customer_property": "customer_prop",
        "customer_level": "crm_customer_level",
        "customer_positioning": "customer_positioning",
        # Contact create form
        "contact_org_role": "crm_org_role",
        # Followup record form
        "followup_way": "crm_thread_followup_records",
        "followup_relation_type": "crm_relation_type",
        "followup_business_type": "crm_business_type",
        "followup_priority": "crm_thread_followup_priority",
        "followup_remind_time_yes": "crm_remind_time_yes",
        "followup_remind_time_no": "crm_remind_time_no",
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
        groups: dict[str, dict[str, Any]] = {}
        for key, param_id in self.param_sources.items():
            groups[key] = await self._safe_build_group(
                key=key,
                source=f"param:{param_id}",
                item_kind="param",
                fetcher=lambda param_id=param_id: self.java_crm_client.list_param_items(param_id),
            )

        groups["lead_type"] = await self._safe_build_group(
            key="lead_type",
            source="sys_busi_type",
            item_kind="type",
            fetcher=self.java_crm_client.list_lead_types,
        )
        groups["customer_type"] = await self._safe_build_group(
            key="customer_type",
            source="sys_busi_type:sys_customer",
            item_kind="type",
            fetcher=self.java_crm_client.list_customer_types,
        )
        groups["contact_type"] = await self._safe_build_group(
            key="contact_type",
            source="sys_busi_type:sys_customer_contacts",
            item_kind="type",
            fetcher=self.java_crm_client.list_contact_types,
        )
        groups["followup_state"] = await self._safe_build_group(
            key="followup_state",
            source="common:7b11c17da3903709bfe83e10e161ca77",
            item_kind="state",
            fetcher=self._fetch_followup_states,
        )
        groups["customer_category"] = await self._safe_build_group(
            key="customer_category",
            source="sys_customer_category",
            item_kind="name",
            fetcher=self.java_crm_client.list_customer_categories,
        )
        groups["region_tree"] = await self._safe_build_group(
            key="region_tree",
            source="region_tree",
            item_kind="tree",
            fetcher=self.java_crm_client.list_region_tree,
        )
        groups["pools"] = await self._safe_build_group(
            key="pools",
            source="crm_group_leads",
            item_kind="name",
            fetcher=lambda: self.java_crm_client.list_lead_pools(current=1, size=200),
        )
        groups["customer_groups"] = await self._safe_build_group(
            key="customer_groups",
            source="crm_group_customer",
            item_kind="name",
            fetcher=lambda: self.java_crm_client.list_customer_groups(current=1, size=200),
        )
        org_response = await self._safe_fetch(
            key="orgs",
            source="org_page",
            fetcher=lambda: self.java_crm_client.list_org_page(current=1, size=200),
        )
        groups["orgs"] = self._build_group(
            key="orgs",
            source="org_page",
            response=org_response,
            item_kind="org",
        )
        groups["lead_orgs"] = self._build_org_filtered_group(
            key="lead_orgs",
            source="org_page:root",
            response=org_response,
            root_only=True,
        )
        groups["org_departments"] = self._build_org_filtered_group(
            key="org_departments",
            source="org_page:department",
            response=org_response,
            root_only=False,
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

    async def _safe_build_group(
        self,
        *,
        key: str,
        source: str,
        item_kind: str,
        fetcher,
    ) -> dict[str, Any]:
        response = await self._safe_fetch(key=key, source=source, fetcher=fetcher)
        return self._build_group(
            key=key,
            source=source,
            response=response,
            item_kind=item_kind,
        )

    async def _safe_fetch(
        self,
        *,
        key: str,
        source: str,
        fetcher,
    ) -> dict[str, Any]:
        try:
            response = await fetcher()
            if isinstance(response, dict):
                return response
        except Exception as exc:  # pragma: no cover - defensive external API guard
            logger.warning("metadata_group_fetch_failed key=%s source=%s error=%s", key, source, exc)
        return {"meta": {"success": False, "message": "fetch_failed"}, "data": []}

    async def _fetch_followup_states(self) -> dict[str, Any]:
        try:
            response = await self.java_crm_client.search_common_api(
                "7b11c17da3903709bfe83e10e161ca77",
                None,
                current=1,
                size=200,
            )
            if self._extract_records(response):
                return response
        except Exception as exc:
            logger.warning("followup_state_common_api_failed fallback_to_busi_state error=%s", exc)
        return await self.java_crm_client.list_busi_states("crm_followup_records")

    def get_group(self, key: str) -> dict[str, Any] | None:
        return self.cache.get_json(self._cache_key(key))

    def get_all(self) -> dict[str, Any] | None:
        return self.cache.get_json(self._cache_key("all"))

    def _cache_key(self, key: str) -> str:
        return f"{self.cache_prefix}:{key}"

    def _build_group(
        self,
        key: str,
        source: str,
        response: dict[str, Any],
        item_kind: str,
    ) -> dict[str, Any]:
        records = self._extract_records(response)
        return {
            "key": key,
            "source": source,
            "count": len(records),
            "items": [self._normalize_item(item, item_kind) for item in records],
            "raw": records,
        }

    def _build_org_filtered_group(
        self,
        key: str,
        source: str,
        response: dict[str, Any],
        *,
        root_only: bool,
    ) -> dict[str, Any]:
        records = self._extract_records(response)
        filtered = [item for item in records if self._is_root_org(item) is root_only]
        return {
            "key": key,
            "source": source,
            "count": len(filtered),
            "items": [self._normalize_item(item, "org") for item in filtered],
            "raw": filtered,
        }

    def _extract_records(self, response: dict[str, Any]) -> list[dict[str, Any]]:
        data = response.get("data")
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        if isinstance(data, dict):
            records = data.get("records")
            if isinstance(records, list):
                return [item for item in records if isinstance(item, dict)]
        return []

    def _is_root_org(self, item: dict[str, Any]) -> bool:
        parent_id = str(
            item.get("parentId")
            or item.get("parent_id")
            or item.get("pid")
            or item.get("parentOrgId")
            or ""
        )
        return parent_id in {"", "-1", "0", "None", "null"}

    def _normalize_item(self, item: dict[str, Any], item_kind: str) -> dict[str, Any]:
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
        if item_kind == "type":
            return str(item.get("typeName") or item.get("name") or item.get("id") or "")
        if item_kind == "state":
            return str(
                item.get("stateName")
                or item.get("busiStateName")
                or item.get("name")
                or item.get("label")
                or item.get("id")
                or ""
            )
        if item_kind == "org":
            return str(item.get("orgName") or item.get("name") or item.get("id") or "")
        return str(item.get("label") or item.get("name") or item.get("id") or "")
