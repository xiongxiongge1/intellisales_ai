import pytest

from app.schemas.crm_lead_assignment_workflow import (
    CrmLeadAssignConfirmRequest,
    CrmLeadAssignPrepareRequest,
    CrmLeadClaimConfirmRequest,
    CrmLeadClaimPrepareRequest,
)
from app.services.crm_lead_assignment_workflow_service import (
    CrmLeadAssignmentWorkflowService,
)
from app.services.workflow_idempotency_store import MemoryWorkflowIdempotencyStore


class FakeJavaCrmLeadAssignmentClient:
    """Test double for Java CRM lead claim/assignment APIs."""

    def __init__(self, lead_details: dict[str, dict] | None = None) -> None:
        self.lead_details = lead_details or {
            "lead-001": {
                "id": "lead-001",
                "stateCode": "2",
                "stateName": "待分配",
                "company": "青海科学技术有限公司",
                "theirPool": "pool-001",
            }
        }
        self.receive_payloads: list[list[str]] = []
        self.allot_payloads: list[dict] = []

    async def get_lead_pool_detail(self, lead_id: str) -> dict:
        return {"code": 0, "data": self.lead_details[lead_id]}

    async def receive_lead_pool(self, lead_ids: list[str]) -> dict:
        self.receive_payloads.append(lead_ids)
        return {"code": 0, "data": True, "message": "success"}

    async def allot_lead_pool(self, payload: dict) -> dict:
        self.allot_payloads.append(payload)
        return {"code": 0, "data": True, "message": "success"}


@pytest.mark.asyncio
async def test_prepare_claim_allows_pending_allocation_leads() -> None:
    java_client = FakeJavaCrmLeadAssignmentClient()
    service = CrmLeadAssignmentWorkflowService(java_client)

    result = await service.prepare_claim(CrmLeadClaimPrepareRequest(leadIds=["lead-001"]))

    assert result.allowed is True
    assert result.reason_code == "ready"
    assert result.preview["javaPayload"] == ["lead-001"]
    assert java_client.receive_payloads == []


@pytest.mark.asyncio
async def test_confirm_claim_puts_frontend_payload_shape_to_java_crm() -> None:
    java_client = FakeJavaCrmLeadAssignmentClient()
    service = CrmLeadAssignmentWorkflowService(java_client)

    result = await service.confirm_claim(
        CrmLeadClaimConfirmRequest(
            leadIds=["lead-001"],
            workflowId="wf-claim-1",
            idempotencyKey="idem-claim-1",
        )
    )

    assert result.action == "claim"
    assert result.lead_ids == ["lead-001"]
    assert java_client.receive_payloads == [["lead-001"]]


@pytest.mark.asyncio
async def test_claim_blocks_non_pending_state_before_java_write() -> None:
    java_client = FakeJavaCrmLeadAssignmentClient(
        lead_details={
            "lead-001": {
                "id": "lead-001",
                "stateCode": "3",
                "stateName": "跟进中",
                "company": "青海科学技术有限公司",
            }
        }
    )
    service = CrmLeadAssignmentWorkflowService(java_client)

    result = await service.prepare_claim(CrmLeadClaimPrepareRequest(leadIds=["lead-001"]))

    assert result.allowed is False
    assert result.reason_code == "state_not_pending_allocation"
    assert java_client.receive_payloads == []


@pytest.mark.asyncio
async def test_prepare_assign_requires_owner_user_id() -> None:
    java_client = FakeJavaCrmLeadAssignmentClient()
    service = CrmLeadAssignmentWorkflowService(java_client)

    result = await service.prepare_assign(CrmLeadAssignPrepareRequest(leadIds=["lead-001"]))

    assert result.allowed is False
    assert result.reason_code == "missing_required_fields"
    assert result.missing_fields == [{"field": "userId", "label": "所有人"}]
    assert java_client.allot_payloads == []


@pytest.mark.asyncio
async def test_assign_blocks_leads_from_different_groups() -> None:
    java_client = FakeJavaCrmLeadAssignmentClient(
        lead_details={
            "lead-001": {
                "id": "lead-001",
                "stateCode": "2",
                "stateName": "待分配",
                "company": "青海科学技术有限公司",
                "theirPool": "pool-001",
            },
            "lead-002": {
                "id": "lead-002",
                "stateCode": "2",
                "stateName": "待分配",
                "company": "德邦物流",
                "theirPool": "pool-002",
            },
        }
    )
    service = CrmLeadAssignmentWorkflowService(java_client)

    result = await service.prepare_assign(
        CrmLeadAssignPrepareRequest(leadIds=["lead-001", "lead-002"], userId="user-001")
    )

    assert result.allowed is False
    assert result.reason_code == "different_lead_groups"
    assert java_client.allot_payloads == []


@pytest.mark.asyncio
async def test_confirm_assign_posts_frontend_payload_shape_to_java_crm() -> None:
    java_client = FakeJavaCrmLeadAssignmentClient()
    service = CrmLeadAssignmentWorkflowService(java_client)

    result = await service.confirm_assign(
        CrmLeadAssignConfirmRequest(
            leadIds=["lead-001"],
            userId="user-001",
            userName="邓媛",
            workflowId="wf-assign-1",
            idempotencyKey="idem-assign-1",
        )
    )

    assert result.action == "assign"
    assert result.lead_ids == ["lead-001"]
    assert java_client.allot_payloads == [
        {"ids": ["lead-001"], "userId": "user-001", "userName": "邓媛"}
    ]


@pytest.mark.asyncio
async def test_confirm_assign_is_idempotent() -> None:
    java_client = FakeJavaCrmLeadAssignmentClient()
    idempotency_store = MemoryWorkflowIdempotencyStore()
    service = CrmLeadAssignmentWorkflowService(
        java_client,
        idempotency_store=idempotency_store,
    )
    payload = CrmLeadAssignConfirmRequest(
        leadIds=["lead-001"],
        userId="user-001",
        workflowId="wf-assign-1",
        idempotencyKey="idem-assign-1",
    )

    first = await service.confirm_assign(payload)
    second = await service.confirm_assign(payload)

    assert first.lead_ids == second.lead_ids == ["lead-001"]
    assert java_client.allot_payloads == [{"ids": ["lead-001"], "userId": "user-001"}]
