from fastapi.testclient import TestClient

from app.api.v1.crm_lead_transition_workflow import (
    get_crm_lead_transition_workflow_service,
)
from app.main import create_app
from app.schemas.crm_lead_transition_workflow import (
    CrmLeadConversionPrepareResponse,
    CrmLeadConversionStatusResponse,
    CrmLeadTransitionConfirmResponse,
)


class FakeCrmLeadTransitionWorkflowService:
    """API test double for lead conversion workflows."""

    async def get_conversion_status(self, lead_id: str) -> CrmLeadConversionStatusResponse:
        assert lead_id == "lead-001"
        return CrmLeadConversionStatusResponse(
            leadId="lead-001",
            stateCode="2",
            stateName="待分配",
            canConvert=False,
            reasonCode="need_claim_or_assign",
            reason="线索已审核但还未进入跟进中，需要先领取/分配后才能转化。",
            nextActions=["claim_or_assign"],
        )

    async def prepare_conversion(self, payload) -> CrmLeadConversionPrepareResponse:
        assert payload.lead_id == "lead-001"
        return CrmLeadConversionPrepareResponse(
            leadId="lead-001",
            stateCode="3",
            stateName="跟进中",
            allowed=True,
            reasonCode="ready",
            reason="线索已进入跟进中，可以转化为客户和联系人。",
            missingFields=[],
            similarCustomer={"code": 0, "data": []},
            similarContact={"code": 0, "data": []},
            preview={"leadId": "lead-001", "conversionTarget": "customer_contact"},
        )

    async def confirm_transition_lead(self, payload) -> CrmLeadTransitionConfirmResponse:
        assert payload.fields["leadId"] == "lead-001"
        return CrmLeadTransitionConfirmResponse(
            transitionId="transition-001",
            leadId="lead-001",
            company="Debon Logistics",
            conversionTarget="customer_contact",
            javaResponse={"meta": {"success": True, "message": "ok"}},
        )


def test_get_lead_conversion_status_endpoint() -> None:
    app = create_app()
    app.dependency_overrides[get_crm_lead_transition_workflow_service] = (
        lambda: FakeCrmLeadTransitionWorkflowService()
    )
    client = TestClient(app)

    response = client.get("/api/v1/assistant/crm/leads/lead-001/conversion-status")

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["leadId"] == "lead-001"
    assert body["data"]["canConvert"] is False
    assert body["data"]["reasonCode"] == "need_claim_or_assign"


def test_prepare_lead_conversion_endpoint() -> None:
    app = create_app()
    app.dependency_overrides[get_crm_lead_transition_workflow_service] = (
        lambda: FakeCrmLeadTransitionWorkflowService()
    )
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/workflow/lead/conversion/prepare",
        json={
            "leadId": "lead-001",
            "fields": {
                "company": "Debon Logistics",
                "contactsName": "Li",
                "phone": "13800138000",
                "contactsType": "decision_maker",
            },
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["allowed"] is True
    assert body["data"]["preview"]["conversionTarget"] == "customer_contact"


def test_confirm_lead_transition_endpoint() -> None:
    app = create_app()
    app.dependency_overrides[get_crm_lead_transition_workflow_service] = (
        lambda: FakeCrmLeadTransitionWorkflowService()
    )
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/workflow/lead/transition/confirm",
        json={"fields": {"leadId": "lead-001"}},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["transitionId"] == "transition-001"
    assert body["data"]["leadId"] == "lead-001"
    assert body["data"]["conversionTarget"] == "customer_contact"
