from pathlib import Path

from fastapi.testclient import TestClient

from app.ai.base import LLMCompletionRequest, LLMCompletionResponse
from app.api.v1.assistant import get_assistant_service
from app.main import create_app
from app.services.assistant_service import AssistantService


class FakeAsrClient:
    def transcribe_file(self, file_path: str, audio_format: str) -> str:
        return ""


class FakeLLMClient:
    provider_name = "fake"
    model = "fake-model"
    base_url = "https://fake.local/v1"

    def __init__(self) -> None:
        self.requests: list[LLMCompletionRequest] = []

    async def complete(self, request: LLMCompletionRequest) -> LLMCompletionResponse:
        self.requests.append(request)
        return LLMCompletionResponse(content="普通回复")


class MemoryAssistantConversationState:
    def __init__(self) -> None:
        self.pending: dict[str, dict] = {}

    def get_pending_workflow(self, conversation_id: str) -> dict | None:
        return self.pending.get(conversation_id)

    def set_pending_workflow(self, conversation_id: str, workflow: dict) -> None:
        self.pending[conversation_id] = workflow

    def clear_pending_workflow(self, conversation_id: str) -> None:
        self.pending.pop(conversation_id, None)

    def get_last_query_context(self, conversation_id: str) -> dict | None:
        return self.pending.get(f"{conversation_id}:lastQueryContext")

    def set_last_query_context(self, conversation_id: str, context: dict) -> None:
        self.pending[f"{conversation_id}:lastQueryContext"] = context


def _client_with_lead_context(tmp_path: Path, context: dict) -> tuple[TestClient, FakeLLMClient, MemoryAssistantConversationState]:
    app = create_app()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context("conv-lead-assign-1", context)
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    return TestClient(app), llm_client, conversation_state


def _lead_context(second_state: str = "待分配") -> dict:
    return {
        "type": "lead_pool",
        "items": [
            {
                "leadId": "lead-first",
                "company": "第一家公司",
                "stateName": "待分配",
            },
            {
                "leadId": "lead-second",
                "company": "青海科学技术有限公司",
                "contactName": "吴总",
                "stateName": second_state,
                "theirPool": "pool-001",
            },
        ],
        "currentItem": None,
        "sourceIntent": "query_leads_pool",
    }


def test_text_message_builds_lead_claim_preview_from_previous_result(tmp_path: Path) -> None:
    client, llm_client, conversation_state = _client_with_lead_context(
        tmp_path,
        _lead_context(),
    )

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "把第二条线索领取了",
            "clientMessageId": "miniapp-text-claim-lead-1",
            "conversationId": "conv-lead-assign-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    workflow = body["data"]["workflow"]
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "workflow_preview"
    assert body["data"]["needConfirm"] is True
    assert workflow["operation"] == "claim_lead"
    assert workflow["confirmPayload"]["operation"] == "claim_lead"
    assert workflow["confirmPayload"]["leadIds"] == ["lead-second"]
    assert workflow["targetName"] == "青海科学技术有限公司"
    assert conversation_state.get_pending_workflow("conv-lead-assign-1")["operation"] == "claim_lead"
    assert llm_client.requests == []


def test_text_message_blocks_claim_before_system_audit_finishes(tmp_path: Path) -> None:
    client, llm_client, _ = _client_with_lead_context(
        tmp_path,
        _lead_context(second_state="已提交"),
    )

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "把第二条线索领取了",
            "clientMessageId": "miniapp-text-claim-lead-blocked-1",
            "conversationId": "conv-lead-assign-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    workflow = body["data"]["workflow"]
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "workflow_blocked"
    assert body["data"]["needConfirm"] is False
    assert workflow["operation"] == "claim_lead"
    assert workflow["reason"] == "lead_state_not_pending_allocation"
    assert workflow["requiredStateName"] == "待分配"
    assert llm_client.requests == []


def test_text_message_assign_lead_requires_owner_selection(tmp_path: Path) -> None:
    client, llm_client, _ = _client_with_lead_context(
        tmp_path,
        _lead_context(),
    )

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "把第二条线索分配给邓媛",
            "clientMessageId": "miniapp-text-assign-lead-1",
            "conversationId": "conv-lead-assign-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    workflow = body["data"]["workflow"]
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "need_more_info"
    assert body["data"]["needConfirm"] is False
    assert workflow["operation"] == "assign_lead"
    assert workflow["targetId"] == "lead-second"
    assert workflow["missingFields"] == [
        {"field": "userId", "label": "所有人", "question": "请选择要分配给哪个所有人。"}
    ]
    assert llm_client.requests == []
