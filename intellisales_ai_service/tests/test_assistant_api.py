from pathlib import Path

from fastapi.testclient import TestClient

from app.ai.base import LLMCompletionRequest, LLMCompletionResponse
from app.api.v1.assistant import get_assistant_service
from app.main import create_app
from app.schemas.crm_query import CrmQueryResponse
from app.schemas.crm_workflow import CrmWorkflowPreviewResponse
from app.services.assistant_service import AssistantService


class FakeAsrClient:
    """测试替身，用于让单元测试不依赖腾讯云服务。"""

    def transcribe_file(self, file_path: str, audio_format: str) -> str:
        assert Path(file_path).exists()
        assert audio_format == "m4a"
        return "新增华峰矿业张总，采购负责人，电话 13800138000"


class FakeLLMClient:
    """测试替身，用于验证助手服务确实调用了大模型客户端。"""

    provider_name = "fake"
    model = "fake-model"
    base_url = "https://fake.local/v1"

    def __init__(self) -> None:
        self.requests: list[LLMCompletionRequest] = []

    async def complete(self, request: LLMCompletionRequest) -> LLMCompletionResponse:
        self.requests.append(request)
        user_content = request.messages[-1].content
        return LLMCompletionResponse(content=f"大模型回复：{user_content}")


class FakeAssistantQueryService:
    """测试用 CRM 查询服务，验证聊天入口会调用后端工具而不是普通问答。"""

    def __init__(self) -> None:
        self.queries: list[str] = []

    async def query(self, user_text: str) -> CrmQueryResponse:
        self.queries.append(user_text)
        return CrmQueryResponse(
            state="completed",
            intent="query_followups",
            reply="已查询到正西智能最近 1 条跟进记录。",
            targetId="2028651869467197440",
            targetName="正西智能",
            result={
                "items": [
                    {
                        "followupTime": "2026-03-02 10:05:03",
                        "content": "确认项目管理需求",
                    }
                ],
                "count": 1,
            },
        )


class FakeAssistantWorkflowService:
    """测试用 CRM 写入 workflow，验证聊天入口会返回确认预览。"""

    def __init__(self) -> None:
        self.previews: list[str] = []
        self.lead_patches: list[tuple[dict, str]] = []

    async def preview(self, user_text: str) -> CrmWorkflowPreviewResponse:
        self.previews.append(user_text)
        return CrmWorkflowPreviewResponse(
            state="needs_confirmation",
            intent="create_customer",
            action="prepare_customer_create",
            reply="我已整理出新增客户草稿，请确认后再写入 CRM。",
            targetName="华峰矿业",
            preview={
                "customerName": "华峰矿业",
                "phone": "13800138000",
            },
            confirmPayload={
                "operation": "create_customer",
                "fields": {
                    "customerName": "华峰矿业",
                    "phone": "13800138000",
                },
            },
        )

    async def patch_lead_create(
        self,
        current_fields: dict,
        user_text: str,
    ) -> CrmWorkflowPreviewResponse:
        self.lead_patches.append((current_fields, user_text))
        patched_fields = {
            **current_fields,
            "source": "source-online",
            "sourceName": "网络营销",
            "onlineChannel": "online-douyin",
            "onlineChannelName": "抖音",
            "marketActivityType": "",
            "marketActivityTypeName": "",
        }
        return CrmWorkflowPreviewResponse(
            state="need_more_info",
            intent="create_lead",
            action="prepare_lead_create",
            reply="已根据你的补充更新新增线索草稿，请继续确认或补充。",
            targetName=patched_fields.get("company"),
            preview=patched_fields,
            missingFields=[],
            confirmPayload={
                "operation": "create_lead",
                "fields": patched_fields,
                "options": {},
            },
        )


class MemoryAssistantConversationState:
    """测试用会话状态存储，模拟 Redis 中的 pending workflow。"""

    def __init__(self) -> None:
        self.pending: dict[str, dict] = {}

    def get_pending_workflow(self, conversation_id: str) -> dict | None:
        return self.pending.get(conversation_id)

    def set_pending_workflow(self, conversation_id: str, workflow: dict) -> None:
        self.pending[conversation_id] = workflow

    def clear_pending_workflow(self, conversation_id: str) -> None:
        self.pending.pop(conversation_id, None)


def build_test_service(tmp_path: Path) -> tuple[AssistantService, FakeLLMClient]:
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
    )
    return service, llm_client


def test_text_message_routes_create_customer_to_workflow_preview(tmp_path: Path) -> None:
    app = create_app()
    workflow_service = FakeAssistantWorkflowService()
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        crm_workflow_service=workflow_service,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "新增客户华峰矿业，电话 13800138000",
            "clientMessageId": "miniapp-text-create-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["reply"] == "我已整理出新增客户草稿，请确认后再写入 CRM。"
    assert body["data"]["needConfirm"] is True
    assert body["data"]["nextAction"] == "workflow_preview"
    assert body["data"]["workflow"]["state"] == "needs_confirmation"
    assert body["data"]["workflow"]["confirmPayload"]["operation"] == "create_customer"
    assert workflow_service.previews == ["新增客户华峰矿业，电话 13800138000"]
    assert llm_client.requests == []


def test_text_message_routes_visit_purchase_context_to_workflow_preview(tmp_path: Path) -> None:
    app = create_app()
    workflow_service = FakeAssistantWorkflowService()
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        crm_workflow_service=workflow_service,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)
    text = (
        "今天去拜访了北京新大陆时代科技有限公司，联系人是王总，"
        "我是在西博城展销会上认识的，他们有意向购买 e CRM 系统。"
    )

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": text,
            "clientMessageId": "miniapp-text-lead-visit-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["nextAction"] == "workflow_preview"
    assert body["data"]["workflow"]["state"] == "needs_confirmation"
    assert workflow_service.previews == [text]
    assert llm_client.requests == []


def test_text_message_routes_crm_query_to_query_service(tmp_path: Path) -> None:
    app = create_app()
    query_service = FakeAssistantQueryService()
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        crm_query_service=query_service,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查一下正西智能最近跟进",
            "clientMessageId": "miniapp-text-query-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["reply"] == (
        "已查询到正西智能最近 1 条跟进记录。\n\n"
        "1. 2026-03-02 10:05:03：确认项目管理需求"
    )
    assert body["data"]["nextAction"] == "query_result"
    assert query_service.queries == ["查一下正西智能最近跟进"]
    assert llm_client.requests == []


def test_text_message_patches_pending_lead_workflow_before_query_or_chat(tmp_path: Path) -> None:
    app = create_app()
    workflow_service = FakeAssistantWorkflowService()
    query_service = FakeAssistantQueryService()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_pending_workflow(
        "conv-lead-1",
        {
            "operation": "create_lead",
            "state": "need_more_info",
            "fields": {
                "company": "北京新大陆时代科技有限公司",
                "name": "王总",
                "source": "source-market",
                "sourceName": "市场活动",
                "marketActivityType": "activity-expo",
                "marketActivityTypeName": "展会",
            },
            "options": {},
        },
    )
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        crm_query_service=query_service,
        crm_workflow_service=workflow_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "不是，我想说上一句，来源改成网络营销，渠道改成抖音",
            "clientMessageId": "miniapp-text-patch-1",
            "conversationId": "conv-lead-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["nextAction"] == "need_more_info"
    fields = body["data"]["workflow"]["confirmPayload"]["fields"]
    assert fields["sourceName"] == "网络营销"
    assert fields["onlineChannelName"] == "抖音"
    assert fields["marketActivityType"] == ""
    assert workflow_service.lead_patches[0][1] == (
        "不是，我想说上一句，来源改成网络营销，渠道改成抖音"
    )
    assert query_service.queries == []
    assert llm_client.requests == []


def test_text_message_can_cancel_pending_workflow(tmp_path: Path) -> None:
    app = create_app()
    workflow_service = FakeAssistantWorkflowService()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_pending_workflow(
        "conv-cancel-1",
        {
            "operation": "create_lead",
            "state": "need_more_info",
            "fields": {"company": "北京新大陆时代科技有限公司"},
            "options": {},
        },
    )
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=FakeLLMClient(),
        crm_workflow_service=workflow_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "算了，取消这条",
            "clientMessageId": "miniapp-text-cancel-1",
            "conversationId": "conv-cancel-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "workflow_cancelled"
    assert "已取消" in body["data"]["reply"]
    assert conversation_state.get_pending_workflow("conv-cancel-1") is None
    assert workflow_service.lead_patches == []


def test_text_message_blocks_new_query_when_pending_workflow_exists(tmp_path: Path) -> None:
    app = create_app()
    workflow_service = FakeAssistantWorkflowService()
    query_service = FakeAssistantQueryService()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_pending_workflow(
        "conv-conflict-1",
        {
            "operation": "create_lead",
            "state": "need_more_info",
            "fields": {"company": "北京新大陆时代科技有限公司"},
            "options": {},
        },
    )
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=FakeLLMClient(),
        crm_query_service=query_service,
        crm_workflow_service=workflow_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查一下正西智能最近跟进",
            "clientMessageId": "miniapp-text-conflict-1",
            "conversationId": "conv-conflict-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "workflow_conflict"
    assert "当前还有一条未完成" in body["data"]["reply"]
    assert conversation_state.get_pending_workflow("conv-conflict-1") is not None
    assert workflow_service.lead_patches == []
    assert query_service.queries == []


def test_text_message_returns_llm_reply(tmp_path: Path) -> None:
    app = create_app()
    service, llm_client = build_test_service(tmp_path)
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "新增华峰矿业张总，采购负责人，电话 13800138000",
            "clientMessageId": "miniapp-text-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["inputType"] == "text"
    assert body["data"]["transcript"] == "新增华峰矿业张总，采购负责人，电话 13800138000"
    assert body["data"]["reply"] == "大模型回复：新增华峰矿业张总，采购负责人，电话 13800138000"
    assert body["data"]["needConfirm"] is False
    assert len(llm_client.requests) == 1


def test_voice_upload_stores_file_and_returns_voice_reference(tmp_path: Path) -> None:
    app = create_app()
    service, _ = build_test_service(tmp_path)
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/voice/upload",
        data={
            "clientMessageId": "miniapp-voice-1",
            "durationMs": "3200",
            "format": "m4a",
        },
        files={"file": ("sample.m4a", b"fake audio bytes", "audio/mp4")},
    )

    body = response.json()
    assert response.status_code == 201
    assert body["code"] == 0
    assert body["data"]["voiceId"].startswith("voice_")
    assert body["data"]["fileUrl"].startswith("local://")
    assert body["data"]["format"] == "m4a"
    assert body["data"]["durationMs"] == 3200


def test_voice_message_returns_fake_asr_transcript(tmp_path: Path) -> None:
    app = create_app()
    service, llm_client = build_test_service(tmp_path)
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    upload_response = client.post(
        "/api/v1/assistant/voice/upload",
        data={"clientMessageId": "miniapp-voice-2", "format": "m4a"},
        files={"file": ("sample.m4a", b"fake audio bytes", "audio/mp4")},
    )
    voice = upload_response.json()["data"]

    response = client.post(
        "/api/v1/assistant/messages/voice",
        json={
            "voiceId": voice["voiceId"],
            "fileUrl": voice["fileUrl"],
            "clientMessageId": "miniapp-voice-2",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["inputType"] == "voice"
    assert body["data"]["voiceId"] == voice["voiceId"]
    assert body["data"]["transcript"] == "新增华峰矿业张总，采购负责人，电话 13800138000"
    assert body["data"]["reply"] == "大模型回复：新增华峰矿业张总，采购负责人，电话 13800138000"
    assert len(llm_client.requests) == 1


def test_voice_file_message_uploads_and_transcribes_in_one_request(tmp_path: Path) -> None:
    app = create_app()
    service, llm_client = build_test_service(tmp_path)
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/voice-file",
        data={
            "clientMessageId": "miniapp-voice-file-1",
            "durationMs": "2800",
            "format": "m4a",
            "scene": "crm_assistant",
        },
        files={"file": ("sample.m4a", b"fake audio bytes", "audio/mp4")},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["inputType"] == "voice"
    assert body["data"]["voiceId"].startswith("voice_")
    assert body["data"]["transcript"] == "新增华峰矿业张总，采购负责人，电话 13800138000"
    assert body["data"]["reply"] == "大模型回复：新增华峰矿业张总，采购负责人，电话 13800138000"
    assert len(llm_client.requests) == 1


def test_voice_transcribe_file_message_only_returns_transcript(tmp_path: Path) -> None:
    app = create_app()
    service, llm_client = build_test_service(tmp_path)
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/voice-transcribe-file",
        data={
            "clientMessageId": "miniapp-voice-transcribe-file-1",
            "durationMs": "2800",
            "format": "m4a",
            "scene": "crm_assistant",
        },
        files={"file": ("sample.m4a", b"fake audio bytes", "audio/mp4")},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["inputType"] == "voice"
    assert body["data"]["voiceId"].startswith("voice_")
    assert body["data"]["transcript"] == "新增华峰矿业张总，采购负责人，电话 13800138000"
    assert body["data"]["reply"] == ""
    assert body["data"]["nextAction"] == "voice_transcribed"
    assert len(llm_client.requests) == 0


def test_voice_upload_uses_mp3_when_format_and_filename_suffix_are_missing(tmp_path: Path) -> None:
    app = create_app()
    service, _ = build_test_service(tmp_path)
    service.default_audio_format = "mp3"
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/voice/upload",
        data={"clientMessageId": "miniapp-voice-mp3-default"},
        files={"file": ("voice", b"fake audio bytes", "audio/mpeg")},
    )

    body = response.json()
    assert response.status_code == 201
    assert body["code"] == 0
    assert body["data"]["format"] == "mp3"
    assert body["data"]["fileUrl"].endswith(".mp3")
