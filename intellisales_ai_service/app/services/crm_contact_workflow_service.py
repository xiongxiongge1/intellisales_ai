from __future__ import annotations

import logging
from inspect import isawaitable
from typing import Any, Protocol

from app.repositories.crm_resolution_repository import CustomerSearchHint
from app.schemas.crm_contact_workflow import (
    CrmContactCreateConfirmRequest,
    CrmContactCreateConfirmResponse,
)
from app.schemas.crm_workflow import CrmCandidate
from app.services.workflow_idempotency_store import WorkflowIdempotencyStore

logger = logging.getLogger("intellisales.crm_contact_workflow")


class JavaCrmContactClient(Protocol):
    """Java CRM contact write client protocol."""

    async def create_contact(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Create a customer contact through Java CRM."""


class ContactMetadataProvider(Protocol):
    """Metadata provider for validating contact form options."""

    def get_all(self) -> dict[str, Any] | None:
        """Read the aggregate CRM metadata cache."""


class ContactUserMetadataProvider(Protocol):
    """Database-backed provider for contact owner options."""

    def list_enabled_users(self, limit: int = 200) -> list[Any]:
        """List enabled CRM users available as contact owners."""


class ContactCustomerResolutionRepository(Protocol):
    """Provider for resolving selected customer names."""

    def resolve_customer(
        self,
        hint: CustomerSearchHint,
        limit: int = 10,
    ) -> list[CrmCandidate]:
        """Resolve a customer search hint to candidate CRM customers."""


class AsyncContactCustomerResolver(Protocol):
    """Async provider for permission-scoped customer resolution."""

    async def resolve_customer(
        self,
        hint: CustomerSearchHint,
        limit: int = 10,
    ) -> list[CrmCandidate]:
        """Resolve a customer search hint to candidate CRM customers."""


class CurrentUserProvider(Protocol):
    """Provider for the current Java CRM user context."""

    def get_current_user(self) -> Any:
        """Return the current Java CRM user context, synchronously or asynchronously."""


class CrmContactWorkflowService:
    """CRM 联系人写入 workflow 服务。"""

    required_fields = {
        "customerId": "客户",
        "type": "联系人类型",
        "name": "姓名",
        "phone": "手机",
        "role": "企业组织角色",
        "userId": "所有人",
        "deptId": "联系人所属部门",
        "orgId": "联系人所属组织",
    }
    option_fields = {
        "type": ("联系人类型", ("contact_type",)),
        "role": ("企业组织角色", ("contact_org_role",)),
        "userId": ("所有人", ("owners", "users", "sys_users")),
        "title": ("称谓", ("title",)),
        "area": ("地区", ("region_tree", "customer_area")),
        "deptId": ("联系人所属部门", ("org_departments",)),
        "orgId": ("联系人所属组织", ("lead_orgs", "orgs")),
    }

    def __init__(
        self,
        java_crm_client: JavaCrmContactClient,
        *,
        metadata_service: ContactMetadataProvider | None = None,
        user_metadata_repository: ContactUserMetadataProvider | None = None,
        customer_resolution_repository: ContactCustomerResolutionRepository | None = None,
        permission_customer_resolver: AsyncContactCustomerResolver | None = None,
        current_user_service: CurrentUserProvider | None = None,
        idempotency_store: WorkflowIdempotencyStore | None = None,
        idempotency_ttl_seconds: int = 86400,
    ) -> None:
        self.java_crm_client = java_crm_client
        self.metadata_service = metadata_service
        self.user_metadata_repository = user_metadata_repository
        self.customer_resolution_repository = customer_resolution_repository
        self.permission_customer_resolver = permission_customer_resolver
        self.current_user_service = current_user_service
        self.idempotency_store = idempotency_store
        self.idempotency_ttl_seconds = idempotency_ttl_seconds

    async def confirm_create_contact(
        self,
        payload: CrmContactCreateConfirmRequest,
    ) -> CrmContactCreateConfirmResponse:
        """确认新增联系人，校验通过后调用 Java CRM。"""
        idempotency_key = self._build_idempotency_key(payload)
        if idempotency_key and self.idempotency_store:
            cached = self.idempotency_store.get(idempotency_key)
            if cached:
                logger.info("新增联系人确认命中幂等缓存 key=%s", idempotency_key)
                return CrmContactCreateConfirmResponse.model_validate(cached)

        fields = dict(payload.fields)
        self._normalize_field_aliases(fields)
        self._validate_metadata_version(payload)
        await self._resolve_customer_fields(fields)
        self._validate_required_fields(fields)
        await self._validate_option_fields(fields)
        java_payload = self._build_java_payload(fields)
        java_response = await self.java_crm_client.create_contact(java_payload)
        result = CrmContactCreateConfirmResponse(
            contactId=self._extract_created_id(java_response),
            customerId=str(java_payload.get("customerId") or ""),
            customerName=str(java_payload.get("customerName") or ""),
            contactName=str(java_payload.get("name") or ""),
            javaResponse=java_response,
        )
        if idempotency_key and self.idempotency_store:
            self.idempotency_store.set(
                idempotency_key,
                result.model_dump(by_alias=True),
                self.idempotency_ttl_seconds,
            )
        return result

    def _validate_required_fields(self, fields: dict[str, Any]) -> None:
        missing = [
            label
            for key, label in self.required_fields.items()
            if not str(fields.get(key) or "").strip()
        ]
        if missing:
            raise ValueError(f"新增联系人缺少必填字段：{'、'.join(missing)}")

    async def _resolve_customer_fields(self, fields: dict[str, Any]) -> None:
        if str(fields.get("customerId") or "").strip():
            return
        customer_name = str(fields.get("customerName") or "").strip()
        if not customer_name:
            return
        hint = CustomerSearchHint(name=customer_name)
        candidates = await self._resolve_customer_candidates(hint, limit=10)
        if not candidates:
            raise ValueError(f"没找到客户“{customer_name}”，请先选择客户。")
        if len(candidates) > 1 or candidates[0].confidence < 0.85:
            raise ValueError("找到多个可能客户，请在确认卡中选择客户。")

        candidate = candidates[0]
        fields["customerId"] = candidate.id
        fields["customerName"] = candidate.name

    async def _resolve_customer_candidates(
        self,
        hint: CustomerSearchHint,
        limit: int = 10,
    ) -> list[CrmCandidate]:
        if self.permission_customer_resolver:
            return await self.permission_customer_resolver.resolve_customer(hint, limit=limit)
        if self.customer_resolution_repository:
            return self.customer_resolution_repository.resolve_customer(hint, limit=limit)
        return []

    def _normalize_field_aliases(self, fields: dict[str, Any]) -> None:
        alias_pairs = [
            ("cellphoneNo", "phone"),
            ("owner", "userId"),
            ("ownerName", "userName"),
            ("companyOrgRole", "role"),
            ("contactOrgId", "orgId"),
            ("contactOrgName", "orgName"),
            ("telephone", "tel"),
            ("emailAddr", "email"),
            ("position", "job"),
            ("detailAddress", "address"),
        ]
        for source_key, target_key in alias_pairs:
            if not str(fields.get(target_key) or "").strip() and str(
                fields.get(source_key) or ""
            ).strip():
                fields[target_key] = fields[source_key]

    def _validate_metadata_version(self, payload: CrmContactCreateConfirmRequest) -> None:
        metadata = self.metadata_service.get_all() if self.metadata_service else None
        if not isinstance(metadata, dict):
            return
        current_version = str(metadata.get("refreshedAt") or "")
        if not current_version:
            raise ValueError("联系人元数据缓存不可用，请先刷新元数据")
        if not payload.metadata_version:
            raise ValueError("缺少联系人元数据版本，请重新生成确认卡片")
        if payload.metadata_version != current_version:
            raise ValueError("联系人元数据已更新，请重新生成确认卡片后再提交")

    async def _validate_option_fields(self, fields: dict[str, Any]) -> None:
        metadata = self.metadata_service.get_all() if self.metadata_service else None
        groups = metadata.get("groups") if isinstance(metadata, dict) else None
        groups = dict(groups) if isinstance(groups, dict) else {}
        if "owners" not in groups:
            owner_items = self._owner_option_items()
            if owner_items:
                groups["owners"] = {"items": owner_items}
        current_user = await self._get_current_user_context()
        self._ensure_current_context_options(groups, current_user)
        if not groups:
            return
        for field_name, (label, group_keys) in self.option_fields.items():
            value = str(fields.get(field_name) or "").strip()
            if not value:
                continue
            option_state = self._option_exists(value, groups, group_keys)
            if option_state is False:
                raise ValueError(f"{label}必须从前端下拉选择，当前值不是有效选项。")

    def _option_exists(
        self,
        option_id: str,
        groups: dict[str, Any],
        group_keys: tuple[str, ...],
    ) -> bool | None:
        saw_options = False
        for group_key in group_keys:
            group = groups.get(group_key)
            items = group.get("items") if isinstance(group, dict) else None
            if not isinstance(items, list) or not items:
                continue
            saw_options = True
            for item in items:
                if not isinstance(item, dict):
                    continue
                item_id = str(item.get("id") or item.get("value") or "").strip()
                if item_id == option_id:
                    return True
        return False if saw_options else None

    def _owner_option_items(self) -> list[dict[str, Any]]:
        if not self.user_metadata_repository:
            return []
        return [
            {"id": str(option.id), "label": str(option.name), "value": str(option.id)}
            for option in self.user_metadata_repository.list_enabled_users(limit=200)
        ]

    async def _get_current_user_context(self) -> dict[str, Any]:
        if not self.current_user_service:
            return {}
        result = self.current_user_service.get_current_user()
        if isawaitable(result):
            result = await result
        return result if isinstance(result, dict) else {}

    def _ensure_current_context_options(
        self,
        groups: dict[str, Any],
        current_user: dict[str, Any],
    ) -> None:
        if not current_user:
            return
        self._prepend_group_item_if_missing(
            groups,
            "owners",
            current_user.get("userId"),
            current_user.get("userName"),
        )
        self._prepend_group_item_if_missing(
            groups,
            "org_departments",
            current_user.get("deptId"),
            current_user.get("deptName"),
        )
        self._prepend_group_item_if_missing(
            groups,
            "lead_orgs",
            current_user.get("orgId"),
            current_user.get("orgName"),
        )

    def _prepend_group_item_if_missing(
        self,
        groups: dict[str, Any],
        group_key: str,
        item_id: Any,
        item_label: Any,
    ) -> None:
        item_id = str(item_id or "").strip()
        item_label = str(item_label or "").strip()
        if not item_id or not item_label:
            return
        group = groups.get(group_key)
        if not isinstance(group, dict):
            group = {"items": []}
            groups[group_key] = group
        items = group.get("items")
        if not isinstance(items, list):
            items = []
            group["items"] = items
        if any(
            isinstance(item, dict)
            and str(item.get("id") or item.get("value") or "").strip() == item_id
            for item in items
        ):
            return
        items.insert(0, {"id": item_id, "label": item_label, "value": item_id})

    def _build_java_payload(self, fields: dict[str, Any]) -> dict[str, Any]:
        payload = {
            "area": fields.get("area"),
            "birthday": fields.get("birthday"),
            "customerId": fields.get("customerId", ""),
            "customerName": fields.get("customerName", ""),
            "type": fields.get("type", ""),
            "name": fields.get("name", ""),
            "cellphoneNo": fields.get("phone", ""),
            "companyName": fields.get("companyName"),
            "companyOrgRole": fields.get("role", ""),
            "role": fields.get("role", ""),
            "owner": fields.get("userId", ""),
            "ownerName": fields.get("userName", ""),
            "deptId": fields.get("deptId", ""),
            "deptName": fields.get("deptName", ""),
            "contactOrgId": fields.get("orgId", ""),
            "contactOrgName": fields.get("orgName", ""),
            "department": fields.get("department"),
            "detailAddress": fields.get("address"),
            "directSupervisor": fields.get("directSupervisor"),
            "education": fields.get("education"),
            "emailAddr": fields.get("email"),
            "expertiseArea": fields.get("expertiseArea"),
            "familySituation": fields.get("familySituation"),
            "graduationDate": fields.get("graduationDate"),
            "hobby": fields.get("hobby"),
            "implicitDemand": fields.get("implicitDemand"),
            "invisibleDemand": fields.get("invisibleDemand"),
            "marriage": fields.get("marriage"),
            "nativePlace": fields.get("nativePlace"),
            "position": fields.get("job"),
            "postalCode": fields.get("postalCode"),
            "previousResume": fields.get("previousResume"),
            "remark": fields.get("remark"),
            "school": fields.get("school"),
            "smoke": fields.get("smoke"),
            "socialRelation": fields.get("socialRelation"),
            "talkStyle": fields.get("talkStyle"),
            "telephone": fields.get("tel"),
            "title": fields.get("title"),
            "uniqueCode": fields.get("uniqueCode"),
            "wine": fields.get("wine"),
        }
        payload.update(
            {
                # Keep legacy aliases for older assistant clients while posting
                # the original CRM form field names above.
            "orgId": fields.get("orgId", ""),
            "orgName": fields.get("orgName", ""),
            "tel": fields.get("tel", ""),
            "email": fields.get("email", ""),
            "job": fields.get("job", ""),
            "address": fields.get("address", ""),
            }
        )
        return payload

    def _build_idempotency_key(self, payload: CrmContactCreateConfirmRequest) -> str | None:
        if not payload.workflow_id or not payload.idempotency_key:
            return None
        return f"create_contact:{payload.workflow_id}:{payload.idempotency_key}"

    def _extract_created_id(self, java_response: dict[str, Any]) -> str | None:
        for key in ["id", "contactId", "contactsId"]:
            value = java_response.get(key)
            if value:
                return str(value)
        data = java_response.get("data")
        if isinstance(data, str):
            return data
        if isinstance(data, dict):
            for key in ["id", "contactId", "contactsId"]:
                value = data.get(key)
                if value:
                    return str(value)
        return None
