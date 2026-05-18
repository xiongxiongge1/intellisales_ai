from __future__ import annotations

import logging
from typing import Any, Protocol

from app.schemas.crm_lead_transition_workflow import (
    CrmLeadConversionPrepareRequest,
    CrmLeadConversionPrepareResponse,
    CrmLeadConversionStatusResponse,
    CrmLeadTransitionConfirmRequest,
    CrmLeadTransitionConfirmResponse,
)
from app.services.crm_lead_conversion_guard import CrmLeadConversionGuard
from app.services.workflow_idempotency_store import WorkflowIdempotencyStore

logger = logging.getLogger("intellisales.crm_lead_transition_workflow")


class JavaCrmLeadTransitionClient(Protocol):
    """Java CRM client methods required by lead conversion workflows."""

    async def get_lead_pool_detail(self, lead_id: str) -> dict[str, Any]:
        """Read one lead from Java CRM."""

    async def get_personal_info(self) -> dict[str, Any]:
        """Read current Java CRM user profile."""

    async def check_similar_customer(self, name: str) -> dict[str, Any]:
        """Check similar customers in Java CRM."""

    async def check_similar_contact(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Check similar contacts in Java CRM."""

    async def transition_lead_pool(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Call Java CRM lead conversion API."""


class CrmLeadTransitionWorkflowService:
    """Lead conversion workflow service.

    The service mirrors Java CRM rules: only following leads can be converted,
    pending allocation leads are not claimed automatically, and writes happen
    only from the confirm endpoint.
    """

    customer_contact_target = "customer_contact"
    required_customer_contact_fields = [
        ("company", "客户名称"),
        ("contactsName", "联系人姓名"),
        ("phone", "手机号"),
        ("contactsType", "联系人类型"),
    ]

    def __init__(
        self,
        java_crm_client: JavaCrmLeadTransitionClient,
        idempotency_store: WorkflowIdempotencyStore | None = None,
        idempotency_ttl_seconds: int = 86400,
        conversion_guard: CrmLeadConversionGuard | None = None,
    ) -> None:
        self.java_crm_client = java_crm_client
        self.idempotency_store = idempotency_store
        self.idempotency_ttl_seconds = idempotency_ttl_seconds
        self.conversion_guard = conversion_guard or CrmLeadConversionGuard()

    async def get_conversion_status(
        self,
        lead_id: str,
        operator_id: str | None = None,
    ) -> CrmLeadConversionStatusResponse:
        """Return whether the current lead can be converted."""
        lead_detail = await self._get_lead_detail(lead_id)
        current_user = await self._get_current_user()
        guard_result = self.conversion_guard.evaluate(
            lead_detail,
            current_user=current_user,
            operator_id=operator_id,
        )
        return CrmLeadConversionStatusResponse(
            leadId=guard_result.lead_id or lead_id,
            stateCode=guard_result.state_code,
            stateName=guard_result.state_name,
            canConvert=guard_result.can_convert,
            reasonCode=guard_result.reason_code,
            reason=guard_result.reason,
            nextActions=guard_result.next_actions,
        )

    async def prepare_conversion(
        self,
        payload: CrmLeadConversionPrepareRequest,
    ) -> CrmLeadConversionPrepareResponse:
        """Validate and preview converting a lead to customer/contact."""
        fields = dict(payload.fields)
        lead_id = self._resolve_lead_id(payload.lead_id, fields)
        lead_detail = await self._get_lead_detail(lead_id)
        current_user = await self._get_current_user()
        guard_result = self.conversion_guard.evaluate(
            lead_detail,
            current_user=current_user,
            operator_id=payload.operator_id,
        )
        if not guard_result.can_convert:
            return CrmLeadConversionPrepareResponse(
                leadId=guard_result.lead_id or lead_id,
                stateCode=guard_result.state_code,
                stateName=guard_result.state_name,
                allowed=False,
                reasonCode=guard_result.reason_code,
                reason=guard_result.reason,
                missingFields=[],
                preview={},
            )

        prepared_fields = self._build_prepared_fields(lead_id, lead_detail, fields)
        missing_fields = self._find_missing_customer_contact_fields(prepared_fields)
        if missing_fields:
            missing_labels = "、".join(item["label"] for item in missing_fields)
            return self._blocked_prepare_response(
                lead_id=guard_result.lead_id or lead_id,
                state_code=guard_result.state_code,
                state_name=guard_result.state_name,
                reason_code="missing_required_fields",
                reason="线索转化缺少必填字段：" + missing_labels,
                missing_fields=missing_fields,
            )
        if len(str(prepared_fields.get("company") or "")) > 30:
            return self._blocked_prepare_response(
                lead_id=guard_result.lead_id or lead_id,
                state_code=guard_result.state_code,
                state_name=guard_result.state_name,
                reason_code="customer_name_too_long",
                reason="客户名称不能超过 30 个字符。",
                missing_fields=[],
            )

        similar_customer = await self.java_crm_client.check_similar_customer(
            str(prepared_fields["company"])
        )
        similar_contact = await self.java_crm_client.check_similar_contact(
            {
                "contactsName": str(prepared_fields["contactsName"]),
                "phone": str(prepared_fields["phone"]),
                "leadsId": lead_id,
            }
        )

        return CrmLeadConversionPrepareResponse(
            leadId=guard_result.lead_id or lead_id,
            stateCode=guard_result.state_code,
            stateName=guard_result.state_name,
            allowed=True,
            reasonCode="ready",
            reason=guard_result.reason,
            missingFields=[],
            similarCustomer=similar_customer,
            similarContact=similar_contact,
            preview=prepared_fields,
        )

    async def confirm_transition_lead(
        self,
        payload: CrmLeadTransitionConfirmRequest,
    ) -> CrmLeadTransitionConfirmResponse:
        """Revalidate and submit a confirmed lead conversion to Java CRM."""
        idempotency_key = self._build_idempotency_key(payload)
        if idempotency_key and self.idempotency_store:
            cached = self.idempotency_store.get(idempotency_key)
            if cached:
                logger.info(
                    "Lead conversion confirm hit idempotency cache "
                    "workflow_id=%s idempotency_key=%s",
                    payload.workflow_id,
                    payload.idempotency_key,
                )
                return CrmLeadTransitionConfirmResponse.model_validate(cached)

        fields = dict(payload.fields)
        lead_id = self._resolve_lead_id(None, fields)
        lead_detail = await self._get_lead_detail(lead_id)
        current_user = await self._get_current_user()
        guard_result = self.conversion_guard.evaluate(
            lead_detail,
            current_user=current_user,
            operator_id=payload.operator_id,
        )
        if not guard_result.can_convert:
            raise ValueError(guard_result.reason)

        prepared_fields = self._build_prepared_fields(lead_id, lead_detail, fields)
        missing_fields = self._find_missing_customer_contact_fields(prepared_fields)
        if missing_fields:
            raise ValueError(
                "线索转化缺少必填字段：" + "、".join(item["label"] for item in missing_fields)
            )
        if len(str(prepared_fields.get("company") or "")) > 30:
            raise ValueError("客户名称不能超过 30 个字符。")

        java_payload = self._build_java_payload(prepared_fields)
        java_response = await self.java_crm_client.transition_lead_pool(java_payload)
        result = CrmLeadTransitionConfirmResponse(
            transitionId=self._extract_created_id(java_response),
            leadId=str(prepared_fields.get("leadId") or ""),
            company=str(java_payload.get("company") or ""),
            conversionTarget=str(java_payload.get("conversionTarget") or ""),
            javaResponse=java_response,
        )
        if idempotency_key and self.idempotency_store:
            self.idempotency_store.set(
                idempotency_key,
                result.model_dump(by_alias=True),
                self.idempotency_ttl_seconds,
            )
        return result

    def _build_idempotency_key(self, payload: CrmLeadTransitionConfirmRequest) -> str | None:
        if not payload.workflow_id or not payload.idempotency_key:
            return None
        return f"transition_lead:{payload.workflow_id}:{payload.idempotency_key}"

    async def _get_lead_detail(self, lead_id: str) -> dict[str, Any]:
        response = await self.java_crm_client.get_lead_pool_detail(lead_id)
        data = response.get("data")
        if isinstance(data, dict):
            return data
        return response

    async def _get_current_user(self) -> dict[str, Any]:
        response = await self.java_crm_client.get_personal_info()
        data = response.get("data")
        if isinstance(data, dict):
            return data
        return response

    def _resolve_lead_id(self, explicit_lead_id: str | None, fields: dict[str, Any]) -> str:
        lead_id = str(
            explicit_lead_id or fields.get("leadId") or fields.get("leadsId") or ""
        ).strip()
        if not lead_id:
            raise ValueError("缺少线索ID。")
        return lead_id

    def _build_prepared_fields(
        self,
        lead_id: str,
        lead_detail: dict[str, Any],
        fields: dict[str, Any],
    ) -> dict[str, Any]:
        company = self._first_text(
            fields.get("customerName"),
            fields.get("company"),
            lead_detail.get("customerName"),
            lead_detail.get("company"),
            lead_detail.get("leadName"),
        )
        contacts_name = self._first_text(
            fields.get("contactsName"),
            fields.get("contactName"),
            lead_detail.get("contactsName"),
            lead_detail.get("contactName"),
        )
        phone = self._first_text(
            fields.get("phone"),
            fields.get("mobilePhone"),
            lead_detail.get("phone"),
            lead_detail.get("mobilePhone"),
        )
        contacts_type = self._first_text(
            fields.get("contactsType"),
            lead_detail.get("contactsType"),
        )
        return {
            "leadId": lead_id,
            "leadsId": fields.get("leadsId") or lead_id,
            "leadName": self._first_text(
                fields.get("leadName"),
                lead_detail.get("leadName"),
                company,
            ),
            "company": company,
            "customerName": company,
            "conversionTarget": self.customer_contact_target,
            "contactsName": contacts_name,
            "contactName": contacts_name,
            "phone": phone,
            "mobilePhone": phone,
            "contactsType": contacts_type,
            "isSameCustomer": self._bool_or_default(fields.get("isSameCustomer"), False),
            "isSameContacts": self._bool_or_default(fields.get("isSameContacts"), False),
            "isPermissionCustomer": self._bool_or_default(
                fields.get("isPermissionCustomer"), False
            ),
            "isPermissionContacts": self._bool_or_default(
                fields.get("isPermissionContacts"), False
            ),
            "isCreateChance": False,
            "businessChanceName": "",
            "businessChanceType": "",
            "chanceSource": "",
            "estimatedAccountBillDate": "",
            "saleMoney": "",
            "crmBusiType": self._first_text(
                fields.get("crmBusiType"),
                lead_detail.get("crmBusiType"),
            ),
            "crmBusiLine": self._first_text(
                fields.get("crmBusiLine"),
                lead_detail.get("crmBusiLine"),
            ),
            "userId": self._first_text(fields.get("userId"), fields.get("ownerId")),
            "userName": self._first_text(fields.get("userName"), fields.get("ownerName")),
            "remark": self._first_text(fields.get("remark")),
        }

    def _find_missing_customer_contact_fields(self, fields: dict[str, Any]) -> list[dict[str, str]]:
        missing = []
        for key, label in self.required_customer_contact_fields:
            if not str(fields.get(key) or "").strip():
                missing.append({"field": key, "label": label})
        return missing

    def _blocked_prepare_response(
        self,
        lead_id: str,
        state_code: str,
        state_name: str,
        reason_code: str,
        reason: str,
        missing_fields: list[dict[str, str]],
    ) -> CrmLeadConversionPrepareResponse:
        return CrmLeadConversionPrepareResponse(
            leadId=lead_id,
            stateCode=state_code,
            stateName=state_name,
            allowed=False,
            reasonCode=reason_code,
            reason=reason,
            missingFields=missing_fields,
            preview={},
        )

    def _build_java_payload(self, fields: dict[str, Any]) -> dict[str, Any]:
        payload_keys = [
            "leadsId",
            "leadName",
            "company",
            "customerName",
            "conversionTarget",
            "contactsName",
            "contactName",
            "phone",
            "mobilePhone",
            "contactsType",
            "isSameCustomer",
            "isSameContacts",
            "isPermissionCustomer",
            "isPermissionContacts",
            "isCreateChance",
            "businessChanceName",
            "businessChanceType",
            "chanceSource",
            "estimatedAccountBillDate",
            "saleMoney",
            "crmBusiType",
            "crmBusiLine",
            "userId",
            "userName",
            "remark",
        ]
        payload = {key: fields.get(key, "") for key in payload_keys}
        payload["leadsId"] = fields.get("leadsId") or fields.get("leadId") or ""
        return payload

    def _extract_created_id(self, java_response: dict[str, Any]) -> str | None:
        data = java_response.get("data")
        if isinstance(data, str):
            return data
        if isinstance(data, dict):
            for key in ["id", "transitionId", "customerId", "contactId"]:
                value = data.get(key)
                if value:
                    return str(value)
        return None

    def _first_text(self, *values: Any) -> str:
        for value in values:
            text = str(value or "").strip()
            if text:
                return text
        return ""

    def _bool_or_default(self, value: Any, default: bool) -> bool:
        if isinstance(value, bool):
            return value
        if value is None:
            return default
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"true", "1", "yes", "y"}:
                return True
            if normalized in {"false", "0", "no", "n", ""}:
                return False
        return bool(value)
