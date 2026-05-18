from fastapi.testclient import TestClient

from app.api.v1.crm_lead_assignment_workflow import (
    get_crm_lead_assignment_workflow_service,
)
from app.main import create_app
from app.schemas.crm_lead_assignment_workflow import (
    CrmLeadAssignmentConfirmResponse,
    CrmLeadAssignmentPrepareResponse,
)


class FakeCrmLeadAssignmentWorkflowService:
    """API test double for lead claim/assignment workflows."""

    async def prepare_claim(self, payload) -> CrmLeadAssignmentPrepareResponse:
        assert payload.lead_ids == ["lead-001"]
        return CrmLeadAssignmentPrepareResponse(
            action="claim",
            leadIds=["lead-001"],
            allowed=True,
            reasonCode="ready",
            reason="线索处于待分配状态，可以领取。",
            preview={"javaPayload": ["lead-001"]},
        )

    async def confirm_claim(self, payload) -> CrmLeadAssignmentConfirmResponse:
        assert payload.lead_ids == ["lead-001"]
        return CrmLeadAssignmentConfirmResponse(
            action="claim",
            leadIds=["lead-001"],
            javaResponse={"code": 0, "data": True},
        )

    async def prepare_assign(self, payload) -> CrmLeadAssignmentPrepareResponse:
        assert payload.lead_ids == ["lead-001"]
        assert payload.user_id == "user-001"
        return CrmLeadAssignmentPrepareResponse(
            action="assign",
            leadIds=["lead-001"],
            allowed=True,
            reasonCode="ready",
            reason="线索处于待分配状态，可以分配。",
            preview={
                "javaPayload": {
                    "ids": ["lead-001"],
                    "userId": "user-001",
                    "userName": "邓媛",
                }
            },
        )

    async def confirm_assign(self, payload) -> CrmLeadAssignmentConfirmResponse:
        assert payload.lead_ids == ["lead-001"]
        assert payload.user_id == "user-001"
        return CrmLeadAssignmentConfirmResponse(
            action="assign",
            leadIds=["lead-001"],
            javaResponse={"code": 0, "data": True},
        )


def test_prepare_lead_claim_endpoint() -> None:
    app = create_app()
    app.dependency_overrides[get_crm_lead_assignment_workflow_service] = (
        lambda: FakeCrmLeadAssignmentWorkflowService()
    )
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/workflow/lead/claim/prepare",
        json={"leadIds": ["lead-001"]},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["allowed"] is True
    assert body["data"]["preview"]["javaPayload"] == ["lead-001"]


def test_confirm_lead_claim_endpoint() -> None:
    app = create_app()
    app.dependency_overrides[get_crm_lead_assignment_workflow_service] = (
        lambda: FakeCrmLeadAssignmentWorkflowService()
    )
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/workflow/lead/claim/confirm",
        json={"leadIds": ["lead-001"]},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["action"] == "claim"
    assert body["data"]["leadIds"] == ["lead-001"]


def test_prepare_lead_assign_endpoint() -> None:
    app = create_app()
    app.dependency_overrides[get_crm_lead_assignment_workflow_service] = (
        lambda: FakeCrmLeadAssignmentWorkflowService()
    )
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/workflow/lead/assign/prepare",
        json={"leadIds": ["lead-001"], "userId": "user-001", "userName": "邓媛"},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["allowed"] is True
    assert body["data"]["preview"]["javaPayload"]["ids"] == ["lead-001"]


def test_confirm_lead_assign_endpoint() -> None:
    app = create_app()
    app.dependency_overrides[get_crm_lead_assignment_workflow_service] = (
        lambda: FakeCrmLeadAssignmentWorkflowService()
    )
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/workflow/lead/assign/confirm",
        json={"leadIds": ["lead-001"], "userId": "user-001", "userName": "邓媛"},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["action"] == "assign"
    assert body["data"]["leadIds"] == ["lead-001"]
