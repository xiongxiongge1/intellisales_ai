import pytest

from app.schemas.crm_lead_transition_workflow import (
    CrmLeadConversionPrepareRequest,
    CrmLeadTransitionConfirmRequest,
)
from app.services.crm_lead_transition_workflow_service import CrmLeadTransitionWorkflowService
from app.services.workflow_idempotency_store import MemoryWorkflowIdempotencyStore


class FakeJavaCrmLeadTransitionClient:
    """Test double for Java CRM lead conversion APIs."""

    def __init__(
        self,
        lead_detail: dict | None = None,
        personal_info: dict | None = None,
        similar_customer: dict | None = None,
        similar_contact: dict | None = None,
    ) -> None:
        self.payloads: list[dict] = []
        self.similar_customer_names: list[str] = []
        self.similar_contact_payloads: list[dict] = []
        self.lead_detail = lead_detail or {
            "id": "lead-001",
            "stateCode": "3",
            "stateName": "跟进中",
            "owner": "user-001",
            "company": "Debon Logistics",
            "contactsName": "Li",
            "phone": "13800138000",
        }
        self.personal_info = personal_info or {"id": "user-001", "isManager": "0"}
        self.similar_customer = similar_customer or {"code": 0, "data": []}
        self.similar_contact = similar_contact or {"code": 0, "data": []}

    async def get_lead_pool_detail(self, lead_id: str) -> dict:
        assert lead_id == "lead-001"
        return {"code": 0, "data": self.lead_detail}

    async def get_personal_info(self) -> dict:
        return {"code": 0, "data": self.personal_info}

    async def check_similar_customer(self, name: str) -> dict:
        self.similar_customer_names.append(name)
        return self.similar_customer

    async def check_similar_contact(self, payload: dict) -> dict:
        self.similar_contact_payloads.append(payload)
        return self.similar_contact

    async def transition_lead_pool(self, payload: dict) -> dict:
        self.payloads.append(payload)
        return {"code": 0, "data": {"id": "transition-001"}, "message": "success"}


def _confirm_request(fields: dict) -> CrmLeadTransitionConfirmRequest:
    return CrmLeadTransitionConfirmRequest(
        workflowId="wf-transition-1",
        idempotencyKey="idem-transition-1",
        fields={
            "leadId": "lead-001",
            "leadName": "Debon Logistics lead",
            "company": "Debon Logistics",
            "contactsName": "Li",
            "phone": "13800138000",
            "contactsType": "decision_maker",
            **fields,
        },
    )


@pytest.mark.asyncio
async def test_conversion_status_waits_for_claim_or_assign_when_pending_allocation() -> None:
    java_client = FakeJavaCrmLeadTransitionClient(
        lead_detail={
            "id": "lead-001",
            "stateCode": "2",
            "stateName": "待分配",
            "owner": "",
            "company": "Debon Logistics",
        }
    )
    service = CrmLeadTransitionWorkflowService(java_client)

    result = await service.get_conversion_status("lead-001")

    assert result.can_convert is False
    assert result.reason_code == "need_claim_or_assign"
    assert result.reason == "线索已审核但还未进入跟进中，需要先领取/分配后才能转化。"
    assert result.next_actions == ["claim_or_assign"]
    assert java_client.payloads == []


@pytest.mark.asyncio
async def test_prepare_conversion_allows_following_owner_and_checks_similar_entities() -> None:
    java_client = FakeJavaCrmLeadTransitionClient()
    service = CrmLeadTransitionWorkflowService(java_client)

    result = await service.prepare_conversion(
        CrmLeadConversionPrepareRequest(
            leadId="lead-001",
            fields={
                "company": "Debon Logistics",
                "contactsName": "Li",
                "phone": "13800138000",
                "contactsType": "decision_maker",
            },
        )
    )

    assert result.allowed is True
    assert result.reason_code == "ready"
    assert result.preview["conversionTarget"] == "customer_contact"
    assert result.preview["isCreateChance"] is False
    assert result.missing_fields == []
    assert java_client.payloads == []
    assert java_client.similar_customer_names == ["Debon Logistics"]
    assert java_client.similar_contact_payloads == [
        {
            "contactsName": "Li",
            "phone": "13800138000",
            "leadsId": "lead-001",
        }
    ]


@pytest.mark.asyncio
async def test_prepare_conversion_blocks_missing_customer_contact_fields() -> None:
    java_client = FakeJavaCrmLeadTransitionClient(
        lead_detail={
            "id": "lead-001",
            "stateCode": "3",
            "stateName": "跟进中",
            "owner": "user-001",
            "company": "Debon Logistics",
        }
    )
    service = CrmLeadTransitionWorkflowService(java_client)

    result = await service.prepare_conversion(
        CrmLeadConversionPrepareRequest(
            leadId="lead-001",
            fields={"company": "Debon Logistics", "contactsName": "Li"},
        )
    )

    assert result.allowed is False
    assert result.reason_code == "missing_required_fields"
    assert result.missing_fields == [
        {"field": "phone", "label": "手机号"},
        {"field": "contactsType", "label": "联系人类型"},
    ]
    assert java_client.payloads == []


@pytest.mark.asyncio
async def test_confirm_transition_lead_posts_customer_contact_payload_to_java_crm() -> None:
    java_client = FakeJavaCrmLeadTransitionClient()
    service = CrmLeadTransitionWorkflowService(java_client)

    result = await service.confirm_transition_lead(_confirm_request({}))

    assert result.transition_id == "transition-001"
    assert result.lead_id == "lead-001"
    assert result.company == "Debon Logistics"
    assert result.conversion_target == "customer_contact"
    assert java_client.payloads == [
        {
            "leadsId": "lead-001",
            "leadName": "Debon Logistics lead",
            "company": "Debon Logistics",
            "customerName": "Debon Logistics",
            "conversionTarget": "customer_contact",
            "contactsName": "Li",
            "contactName": "Li",
            "phone": "13800138000",
            "mobilePhone": "13800138000",
            "contactsType": "decision_maker",
            "isSameCustomer": False,
            "isSameContacts": False,
            "isPermissionCustomer": False,
            "isPermissionContacts": False,
            "isCreateChance": False,
            "businessChanceName": "",
            "businessChanceType": "",
            "chanceSource": "",
            "estimatedAccountBillDate": "",
            "saleMoney": "",
            "crmBusiType": "",
            "crmBusiLine": "",
            "userId": "",
            "userName": "",
            "remark": "",
        }
    ]


@pytest.mark.asyncio
async def test_confirm_transition_prefers_java_current_user_over_frontend_operator_id() -> None:
    java_client = FakeJavaCrmLeadTransitionClient(
        lead_detail={
            "id": "lead-001",
            "stateCode": "3",
            "stateName": "跟进中",
            "owner": "1923203345848819712",
            "ownerName": "邓媛",
            "company": "Debon Logistics",
            "name": "Li",
        },
        personal_info={
            "userId": "1923203345848819712",
            "identityName": "邓媛",
            "username": "dengyuan",
        },
    )
    service = CrmLeadTransitionWorkflowService(java_client)
    payload = _confirm_request({})
    payload.operator_id = "dev-sales-user"

    result = await service.confirm_transition_lead(payload)

    assert result.transition_id == "transition-001"
    assert len(java_client.payloads) == 1


@pytest.mark.asyncio
async def test_confirm_transition_lead_is_idempotent() -> None:
    java_client = FakeJavaCrmLeadTransitionClient()
    idempotency_store = MemoryWorkflowIdempotencyStore()
    service = CrmLeadTransitionWorkflowService(
        java_client,
        idempotency_store=idempotency_store,
    )
    payload = _confirm_request({})

    first = await service.confirm_transition_lead(payload)
    second = await service.confirm_transition_lead(payload)

    assert first.transition_id == second.transition_id == "transition-001"
    assert len(java_client.payloads) == 1


@pytest.mark.asyncio
async def test_confirm_transition_lead_rejects_pending_allocation_state() -> None:
    java_client = FakeJavaCrmLeadTransitionClient(
        lead_detail={
            "id": "lead-001",
            "stateCode": "2",
            "stateName": "待分配",
            "owner": "",
            "company": "Debon Logistics",
        }
    )
    service = CrmLeadTransitionWorkflowService(java_client)

    with pytest.raises(ValueError, match="需要先领取/分配后才能转化"):
        await service.confirm_transition_lead(_confirm_request({}))

    assert java_client.payloads == []
