from __future__ import annotations

import logging
from typing import Any, Protocol

from app.schemas.crm_lead_assignment_workflow import (
    CrmLeadAssignmentConfirmResponse,
    CrmLeadAssignmentPrepareResponse,
    CrmLeadAssignConfirmRequest,
    CrmLeadAssignPrepareRequest,
    CrmLeadClaimConfirmRequest,
    CrmLeadClaimPrepareRequest,
)
from app.services.crm_lead_conversion_guard import CrmLeadConversionGuard
from app.services.workflow_idempotency_store import WorkflowIdempotencyStore

logger = logging.getLogger("intellisales.crm_lead_assignment_workflow")


class JavaCrmLeadAssignmentClient(Protocol):
    """Java CRM client methods required by lead claim/assignment workflows."""

    async def get_lead_pool_detail(self, lead_id: str) -> dict[str, Any]:
        """Read one public-pool lead from Java CRM."""

    async def receive_lead_pool(self, lead_ids: list[str]) -> dict[str, Any]:
        """Claim public-pool leads."""

    async def allot_lead_pool(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Assign public-pool leads to a selected user."""


class CrmLeadAssignmentWorkflowService:
    """Lead public-pool claim and assignment workflow service.

    The frontend only exposes claim/assign when a lead is pending allocation.
    We mirror that rule here and keep all real writes behind confirm endpoints.
    """

    pending_allocation_state_code = "2"

    def __init__(
        self,
        java_crm_client: JavaCrmLeadAssignmentClient,
        idempotency_store: WorkflowIdempotencyStore | None = None,
        idempotency_ttl_seconds: int = 86400,
        conversion_guard: CrmLeadConversionGuard | None = None,
    ) -> None:
        self.java_crm_client = java_crm_client
        self.idempotency_store = idempotency_store
        self.idempotency_ttl_seconds = idempotency_ttl_seconds
        self.conversion_guard = conversion_guard or CrmLeadConversionGuard()

    async def prepare_claim(
        self,
        payload: CrmLeadClaimPrepareRequest,
    ) -> CrmLeadAssignmentPrepareResponse:
        """Validate claiming leads without writing Java CRM."""
        lead_ids = self._normalize_lead_ids(payload.lead_ids)
        if not lead_ids:
            return self._blocked_response(
                action="claim",
                lead_ids=[],
                reason_code="missing_lead_ids",
                reason="缺少线索ID，无法领取。",
                missing_fields=[{"field": "leadIds", "label": "线索ID"}],
            )
        lead_details = await self._get_lead_details(lead_ids)
        blocked = self._first_state_block(action="claim", lead_details=lead_details)
        if blocked:
            return blocked
        return CrmLeadAssignmentPrepareResponse(
            action="claim",
            leadIds=lead_ids,
            allowed=True,
            reasonCode="ready",
            reason="线索处于待分配状态，可以领取。领取后线索会进入跟进中。",
            preview={
                "leadIds": lead_ids,
                "leadNames": self._lead_names(lead_details),
                "javaPayload": lead_ids,
            },
        )

    async def confirm_claim(
        self,
        payload: CrmLeadClaimConfirmRequest,
    ) -> CrmLeadAssignmentConfirmResponse:
        """Revalidate and claim public-pool leads in Java CRM."""
        idempotency_key = self._build_idempotency_key("claim", payload)
        if idempotency_key and self.idempotency_store:
            cached = self.idempotency_store.get(idempotency_key)
            if cached:
                logger.info("Lead claim confirm hit idempotency cache key=%s", idempotency_key)
                return CrmLeadAssignmentConfirmResponse.model_validate(cached)

        prepared = await self.prepare_claim(payload)
        self._raise_if_blocked(prepared)
        java_response = await self.java_crm_client.receive_lead_pool(prepared.lead_ids)
        result = CrmLeadAssignmentConfirmResponse(
            action="claim",
            leadIds=prepared.lead_ids,
            javaResponse=java_response,
        )
        self._cache_result(idempotency_key, result)
        return result

    async def prepare_assign(
        self,
        payload: CrmLeadAssignPrepareRequest,
    ) -> CrmLeadAssignmentPrepareResponse:
        """Validate assigning leads without writing Java CRM."""
        lead_ids = self._normalize_lead_ids(payload.lead_ids)
        missing_fields = []
        if not lead_ids:
            missing_fields.append({"field": "leadIds", "label": "线索ID"})
        user_id = str(payload.user_id or "").strip()
        if not user_id:
            missing_fields.append({"field": "userId", "label": "所有人"})
        if missing_fields:
            return self._blocked_response(
                action="assign",
                lead_ids=lead_ids,
                reason_code="missing_required_fields",
                reason="分配线索缺少必填字段：" + "、".join(item["label"] for item in missing_fields),
                missing_fields=missing_fields,
            )

        lead_details = await self._get_lead_details(lead_ids)
        blocked = self._first_state_block(action="assign", lead_details=lead_details)
        if blocked:
            return blocked
        group_ids = {group_id for group_id in self._lead_group_ids(lead_details) if group_id}
        if len(group_ids) > 1:
            return self._blocked_response(
                action="assign",
                lead_ids=lead_ids,
                reason_code="different_lead_groups",
                reason="所选线索不在同一个公海/分组下，前端分配弹窗按当前分组过滤所有人，请分批分配。",
                missing_fields=[],
            )

        java_payload = {"ids": lead_ids, "userId": user_id}
        user_name = str(payload.user_name or "").strip()
        if user_name:
            java_payload["userName"] = user_name
        return CrmLeadAssignmentPrepareResponse(
            action="assign",
            leadIds=lead_ids,
            allowed=True,
            reasonCode="ready",
            reason="线索处于待分配状态，可以分配给指定所有人。分配后线索会进入跟进中。",
            preview={
                "leadIds": lead_ids,
                "leadNames": self._lead_names(lead_details),
                "theirPool": next(iter(group_ids), ""),
                "userId": user_id,
                "userName": user_name,
                "javaPayload": java_payload,
            },
        )

    async def confirm_assign(
        self,
        payload: CrmLeadAssignConfirmRequest,
    ) -> CrmLeadAssignmentConfirmResponse:
        """Revalidate and assign public-pool leads in Java CRM."""
        idempotency_key = self._build_idempotency_key("assign", payload)
        if idempotency_key and self.idempotency_store:
            cached = self.idempotency_store.get(idempotency_key)
            if cached:
                logger.info("Lead assign confirm hit idempotency cache key=%s", idempotency_key)
                return CrmLeadAssignmentConfirmResponse.model_validate(cached)

        prepared = await self.prepare_assign(payload)
        self._raise_if_blocked(prepared)
        java_payload = dict(prepared.preview.get("javaPayload") or {})
        java_response = await self.java_crm_client.allot_lead_pool(java_payload)
        result = CrmLeadAssignmentConfirmResponse(
            action="assign",
            leadIds=prepared.lead_ids,
            javaResponse=java_response,
        )
        self._cache_result(idempotency_key, result)
        return result

    async def _get_lead_details(self, lead_ids: list[str]) -> list[dict[str, Any]]:
        details = []
        for lead_id in lead_ids:
            response = await self.java_crm_client.get_lead_pool_detail(lead_id)
            data = response.get("data")
            if isinstance(data, dict):
                details.append(data)
            else:
                details.append(response)
        return details

    def _first_state_block(
        self,
        action: str,
        lead_details: list[dict[str, Any]],
    ) -> CrmLeadAssignmentPrepareResponse | None:
        for lead_detail in lead_details:
            state_code = self.conversion_guard.normalize_state_code(lead_detail)
            if state_code != self.pending_allocation_state_code:
                lead_id = self._lead_id(lead_detail)
                state_name = self.conversion_guard.normalize_state_name(lead_detail, state_code)
                display_state = state_name or state_code or "未知"
                return self._blocked_response(
                    action=action,
                    lead_ids=[lead_id] if lead_id else [],
                    reason_code="state_not_pending_allocation",
                    reason=f"线索{lead_id or ''}当前状态为{display_state}，只有待分配状态才能领取或分配。",
                    missing_fields=[],
                    preview={
                        "blockedLeadId": lead_id,
                        "stateCode": state_code,
                        "stateName": state_name,
                    },
                )
        return None

    def _normalize_lead_ids(self, lead_ids: list[str]) -> list[str]:
        normalized = []
        for lead_id in lead_ids:
            text = str(lead_id or "").strip()
            if text and text not in normalized:
                normalized.append(text)
        return normalized

    def _lead_id(self, lead_detail: dict[str, Any]) -> str:
        return str(lead_detail.get("id") or lead_detail.get("leadId") or "").strip()

    def _lead_names(self, lead_details: list[dict[str, Any]]) -> list[str]:
        names = []
        for lead_detail in lead_details:
            name = str(
                lead_detail.get("company")
                or lead_detail.get("customerName")
                or lead_detail.get("leadName")
                or lead_detail.get("name")
                or ""
            ).strip()
            if name:
                names.append(name)
        return names

    def _lead_group_ids(self, lead_details: list[dict[str, Any]]) -> list[str]:
        group_ids = []
        for lead_detail in lead_details:
            group_ids.append(
                str(
                    lead_detail.get("theirPool")
                    or lead_detail.get("theirPoolId")
                    or lead_detail.get("groupId")
                    or lead_detail.get("poolId")
                    or ""
                ).strip()
            )
        return group_ids

    def _blocked_response(
        self,
        action: str,
        lead_ids: list[str],
        reason_code: str,
        reason: str,
        missing_fields: list[dict[str, str]],
        preview: dict[str, Any] | None = None,
    ) -> CrmLeadAssignmentPrepareResponse:
        return CrmLeadAssignmentPrepareResponse(
            action=action,
            leadIds=lead_ids,
            allowed=False,
            reasonCode=reason_code,
            reason=reason,
            missingFields=missing_fields,
            preview=preview or {},
        )

    def _raise_if_blocked(self, prepared: CrmLeadAssignmentPrepareResponse) -> None:
        if not prepared.allowed:
            raise ValueError(prepared.reason)

    def _build_idempotency_key(self, action: str, payload: Any) -> str | None:
        workflow_id = getattr(payload, "workflow_id", None)
        idempotency_key = getattr(payload, "idempotency_key", None)
        if not workflow_id or not idempotency_key:
            return None
        return f"lead_assignment:{action}:{workflow_id}:{idempotency_key}"

    def _cache_result(
        self,
        idempotency_key: str | None,
        result: CrmLeadAssignmentConfirmResponse,
    ) -> None:
        if idempotency_key and self.idempotency_store:
            self.idempotency_store.set(
                idempotency_key,
                result.model_dump(by_alias=True),
                self.idempotency_ttl_seconds,
            )
