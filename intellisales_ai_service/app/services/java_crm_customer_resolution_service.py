from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Protocol

from app.repositories.crm_resolution_repository import CustomerSearchHint
from app.schemas.crm_workflow import CrmCandidate

logger = logging.getLogger("intellisales.java_crm.customer_resolution")


class JavaCrmPermissionCustomerClient(Protocol):
    """Java CRM client protocol for permission-scoped customer selection."""

    async def list_permission_customers(
        self,
        *,
        keyword: str | None = None,
        current: int = 1,
        size: int = 20,
        customer_type: str | None = None,
        category_id: str | None = None,
        org_id: str | None = None,
        data_permission: str | None = None,
    ) -> dict[str, Any]:
        """List customers visible to the current Java CRM account."""

    async def list_contacts_page(
        self,
        *,
        customer_id: str | None = None,
        keyword: str | None = None,
        name: str | None = None,
        cellphone_no: str | None = None,
        telephone: str | None = None,
        email_addr: str | None = None,
        current: int = 1,
        size: int = 20,
    ) -> dict[str, Any]:
        """List contacts visible to the current Java CRM account."""

    async def search_common_api(
        self,
        busi_unit_id: str,
        payload: dict[str, Any] | None = None,
        *,
        current: int = 1,
        size: int = 20,
    ) -> dict[str, Any]:
        """Search a low-code common reference API."""


class JavaCrmPermissionCustomerResolver:
    """Resolve customers through the same permission-scoped API as the CRM picker."""

    def __init__(self, java_crm_client: JavaCrmPermissionCustomerClient) -> None:
        self.java_crm_client = java_crm_client

    async def resolve_customer(
        self,
        hint: CustomerSearchHint,
        limit: int = 10,
    ) -> list[CrmCandidate]:
        keyword = (hint.name or hint.phone or "").strip()
        response = await self.java_crm_client.list_permission_customers(
            keyword=keyword or None,
            current=1,
            size=max(limit, 20),
        )
        records = self._extract_records(response)
        return [self._record_to_candidate(record, hint) for record in records[:limit]]

    async def resolve_contact(
        self,
        name: str | None,
        customer_id: str | None = None,
        phone: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        response = await self._search_contact_reference(
            name=name,
            customer_id=customer_id,
            phone=phone,
            limit=limit,
        )
        records = self._extract_records(response)
        return [self._record_to_contact(record) for record in records[:limit]]

    async def _search_contact_reference(
        self,
        *,
        name: str | None,
        customer_id: str | None,
        phone: str | None,
        limit: int,
    ) -> dict[str, Any]:
        search_common_api = getattr(self.java_crm_client, "search_common_api", None)
        if search_common_api is not None:
            payload = self._build_contact_reference_payload(
                name=name,
                customer_id=customer_id,
                phone=phone,
            )
            try:
                return await search_common_api(
                    "373f33c04e83315738bfb64829efb3a6",
                    payload,
                    current=1,
                    size=max(limit, 20),
                )
            except Exception as exc:
                logger.warning("联系人 common 候选接口失败，退回联系人分页接口: %s", exc)
        return await self.java_crm_client.list_contacts_page(
            customer_id=customer_id,
            name=name,
            cellphone_no=phone,
            current=1,
            size=max(limit, 20),
        )

    def _build_contact_reference_payload(
        self,
        *,
        name: str | None,
        customer_id: str | None,
        phone: str | None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        if name:
            payload["name"] = name
            payload["contactName"] = name
            payload["keyword"] = name
        if customer_id:
            payload["customerId"] = customer_id
        if phone:
            payload["cellphoneNo"] = phone
            payload["phone"] = phone
        return payload

    def _extract_records(self, response: dict[str, Any]) -> list[dict[str, Any]]:
        data = response.get("data")
        if isinstance(data, dict):
            records = data.get("records") or data.get("list") or data.get("rows") or []
        elif isinstance(data, list):
            records = data
        else:
            records = []
        return [record for record in records if isinstance(record, dict)]

    def _record_to_candidate(
        self,
        record: dict[str, Any],
        hint: CustomerSearchHint,
    ) -> CrmCandidate:
        name = str(record.get("name") or record.get("customerName") or "")
        phone = record.get("cellphoneNo") or record.get("phone")
        tel = record.get("telNo") or record.get("tel")
        matched_by: list[str] = []
        confidence = 0.45
        if hint.name and name == hint.name:
            matched_by.append("name_exact")
            confidence = max(confidence, 0.92)
        elif hint.name and hint.name in name:
            matched_by.append("name_like")
            confidence = max(confidence, 0.68)
        if hint.phone and hint.phone in {phone, tel}:
            matched_by.append("phone")
            confidence = max(confidence, 0.96)

        latest_followup_time = record.get("latestFollowupTime") or record.get(
            "latest_followup_time"
        )
        if isinstance(latest_followup_time, datetime):
            latest_text = latest_followup_time.isoformat(sep=" ")
        elif latest_followup_time:
            latest_text = str(latest_followup_time)
        else:
            latest_text = None

        return CrmCandidate(
            id=str(record.get("id") or record.get("customerId") or ""),
            name=name,
            ownerId=record.get("owner") or record.get("ownerId"),
            ownerName=record.get("ownerName"),
            deptId=record.get("deptId"),
            phone=phone,
            tel=tel,
            latestFollowupTime=latest_text,
            contactCount=int(record.get("contactCount") or 0),
            confidence=confidence,
            matchedBy=matched_by,
        )

    def _record_to_contact(self, record: dict[str, Any]) -> dict[str, Any]:
        name = str(
            record.get("name")
            or record.get("contactName")
            or record.get("contactsName")
            or record.get("identityName")
            or ""
        )
        return {
            "id": str(
                record.get("id")
                or record.get("contactId")
                or record.get("contactsId")
                or record.get("identityRefId")
                or ""
            ),
            "name": name,
            "customer_id": str(
                record.get("customerId")
                or record.get("customer_id")
                or record.get("custId")
                or ""
            ),
            "customer_name": str(
                record.get("customerName")
                or record.get("customer_name")
                or record.get("custName")
                or ""
            ),
            "cellphone_no": record.get("cellphoneNo")
            or record.get("cellphone_no")
            or record.get("phone")
            or "",
            "telephone": record.get("telephone") or record.get("tel") or "",
            "position": record.get("position") or "",
            "raw": record,
        }
