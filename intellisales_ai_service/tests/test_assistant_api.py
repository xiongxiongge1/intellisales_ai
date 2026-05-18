from pathlib import Path

from fastapi.testclient import TestClient

from app.ai.base import LLMCompletionRequest, LLMCompletionResponse
from app.api.v1.assistant import get_assistant_conversation_state, get_assistant_service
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


class FixedTranscriptAsrClient:
    """ASR test double that returns the provided transcript."""

    def __init__(self, transcript: str) -> None:
        self.transcript = transcript

    def transcribe_file(self, file_path: str, audio_format: str) -> str:
        assert Path(file_path).exists()
        assert audio_format == "m4a"
        return self.transcript


class FakeLLMClient:
    """测试替身，用于验证助手服务确实调用了大模型客户端。"""

    provider_name = "fake"
    model = "fake-model"
    base_url = "https://fake.local/v1"

    def __init__(self, response_content: str | None = None) -> None:
        self.requests: list[LLMCompletionRequest] = []
        self.response_content = response_content

    async def complete(self, request: LLMCompletionRequest) -> LLMCompletionResponse:
        self.requests.append(request)
        if self.response_content is not None:
            return LLMCompletionResponse(content=self.response_content)
        user_content = request.messages[-1].content
        return LLMCompletionResponse(content=f"大模型回复：{user_content}")


class FakeAssistantQueryService:
    """测试用 CRM 查询服务，验证聊天入口会调用后端工具而不是普通问答。"""

    def __init__(self) -> None:
        self.queries: list[str] = []

    async def query(self, user_text: str) -> CrmQueryResponse:
        self.queries.append(user_text)
        if "线索" in user_text:
            return CrmQueryResponse(
                state="completed",
                intent="query_leads_pool",
                reply="已查询到线索池最新 1 条线索。",
                result={
                    "items": [
                        {
                            "leadId": "2054023817262239744",
                            "company": "德阳重工",
                            "contactName": "王总",
                            "mobilePhone": "13800138000",
                            "sourceName": "网络营销",
                            "onlineChannelName": "抖音",
                            "levelName": "A",
                            "busiTypeName": "设备销售",
                            "busiLineName": "系统",
                            "ownerName": "邓媛",
                            "groupName": "西南生产基地",
                            "leadsOrgName": "成都四平软件有限公司",
                            "stateName": "草稿",
                            "typeName": "默认类型",
                            "remark": "客户希望了解 CRM 系统",
                            "createdAt": "2026-05-12 10:20:14",
                        }
                    ],
                    "count": 1,
                    "total": 1,
                },
            )
        if "客户资料" in user_text or "客户信息" in user_text:
            return CrmQueryResponse(
                state="completed",
                intent="query_customer",
                reply="已查询到正西智能的客户资料。",
                targetId="2028651869467197440",
                targetName="正西智能",
                result={
                    "customerId": "2028651869467197440",
                    "customerName": "正西智能",
                    "ownerName": "邓媛",
                    "customerLevel": "A",
                    "phone": "13800138000",
                    "latestFollowupTime": "2026-03-02 10:05:03",
                    "contactCount": 2,
                    "followupCount": 3,
                },
            )
        return CrmQueryResponse(
            state="completed",
            intent="query_followups",
            reply="已查询到正西智能最近 1 条跟进记录。",
            targetId="2028651869467197440",
            targetName="正西智能",
            result={
                "items": [
                    {
                        "followupId": "followup-001",
                        "followupTime": "2026-03-02 10:05:03",
                        "content": "确认项目管理需求",
                        "followupWay": "电话",
                        "location": "成都",
                        "businessTypeName": "CRM 系统",
                    }
                ],
                "count": 1,
            },
        )


class FakeMultiLeadQueryService:
    def __init__(self) -> None:
        self.queries: list[str] = []

    async def query(self, user_text: str) -> CrmQueryResponse:
        self.queries.append(user_text)
        return CrmQueryResponse(
            state="completed",
            intent="query_leads_pool",
            reply="已查询到线索池中最近 2 条线索。",
            result={
                "items": [
                    {
                        "leadId": "lead-first",
                        "company": "第一家公司",
                        "contactName": "王总",
                        "mobilePhone": "13800138001",
                        "stateName": "草稿",
                    },
                    {
                        "leadId": "lead-second",
                        "company": "青海科学技术有限公司",
                        "contactName": "吴总",
                        "mobilePhone": "",
                        "stateName": "跟进中",
                        "ownerName": "邓媛",
                    },
                ],
                "count": 2,
                "total": 2,
            },
        )


class FakeMultiCustomerQueryService:
    """Query double that returns permission-scoped customer candidates."""

    def __init__(self) -> None:
        self.queries: list[str] = []

    async def query(self, user_text: str) -> CrmQueryResponse:
        self.queries.append(user_text)
        return CrmQueryResponse(
            state="needs_target_selection",
            intent="query_customer",
            reply="找到多个可能客户，请先选择要查询的目标客户。",
            targetName="四平",
            candidates=[
                {
                    "id": "customer-first",
                    "name": "成都四平软件",
                    "ownerName": "邓媛",
                    "confidence": 0.92,
                    "matchedBy": ["java_name_contains"],
                },
                {
                    "id": "customer-second",
                    "name": "四平",
                    "ownerName": "邓媛",
                    "confidence": 0.92,
                    "matchedBy": ["java_name_exact"],
                },
            ],
        )


class FakeNeedCustomerThenQueryService:
    """Query double for a missing-customer query that is completed after the user patches it."""

    def __init__(self) -> None:
        self.queries: list[str] = []

    async def query(self, user_text: str) -> CrmQueryResponse:
        self.queries.append(user_text)
        if "四平" not in user_text:
            return CrmQueryResponse(
                state="need_more_info",
                intent="query_customer",
                reply="查询前还需要客户名称或客户电话，请补充后我再查。",
                missingFields=[
                    {
                        "field": "customer_name",
                        "label": "客户名称",
                        "question": "你想查询哪个客户？",
                    }
                ],
            )
        return CrmQueryResponse(
            state="completed",
            intent="query_customer",
            reply="已查询到四平的客户资料。",
            targetId="customer-siping",
            targetName="四平",
            result={
                "customerId": "customer-siping",
                "customerName": "四平",
                "ownerName": "邓媛",
            },
        )


class FakeMultiContactCustomerQueryService:
    """Query double that asks the user to choose a customer before listing contacts."""

    def __init__(self) -> None:
        self.queries: list[str] = []

    async def query(self, user_text: str) -> CrmQueryResponse:
        self.queries.append(user_text)
        if len(self.queries) == 1:
            return CrmQueryResponse(
                state="needs_target_selection",
                intent="query_contacts",
                reply="找到多个可能客户，请先选择要查询的目标客户。",
                targetName="四平",
                candidates=[
                    {
                        "id": "customer-first",
                        "name": "成都四平软件",
                        "ownerName": "邓媛",
                        "confidence": 0.92,
                        "matchedBy": ["java_name_contains"],
                    },
                    {
                        "id": "customer-second",
                        "name": "四平",
                        "ownerName": "邓媛",
                        "confidence": 0.92,
                        "matchedBy": ["java_name_exact"],
                    },
                ],
            )
        return CrmQueryResponse(
            state="completed",
            intent="query_contacts",
            reply="已查询到四平的联系人信息。",
            targetId="customer-second",
            targetName="四平",
            result={
                "items": [
                    {
                        "contactId": "contact-001",
                        "contactName": "赵经理",
                        "phone": "13911112222",
                    }
                ],
                "count": 1,
            },
        )


class FakeDirectCustomerSelectionQueryService:
    """Query double that fails if selected customer is queried again by fuzzy name."""

    def __init__(self, source_intent: str) -> None:
        self.source_intent = source_intent
        self.queries: list[str] = []
        self.selected_calls: list[dict[str, object]] = []

    async def query(self, user_text: str) -> CrmQueryResponse:
        self.queries.append(user_text)
        return CrmQueryResponse(
            state="needs_target_selection",
            intent=self.source_intent,
            reply="找到多个可能客户，请先选择要查询的目标客户。",
            targetName="四平",
            candidates=[
                {
                    "id": "customer-first",
                    "name": "成都四平软件",
                    "ownerName": "邓媛",
                    "confidence": 0.92,
                    "matchedBy": ["java_name_contains"],
                },
                {
                    "id": "customer-second",
                    "name": "四平",
                    "ownerName": "邓媛",
                    "confidence": 0.92,
                    "matchedBy": ["java_name_exact"],
                },
                {
                    "id": "customer-third",
                    "name": "四平科技",
                    "ownerName": "邓媛",
                    "confidence": 0.9,
                    "matchedBy": ["java_name_contains"],
                },
            ],
        )

    async def query_selected_customer(
        self,
        *,
        intent: str,
        customer_id: str,
        customer_name: str,
        limit: int = 5,
    ) -> CrmQueryResponse:
        self.selected_calls.append(
            {
                "intent": intent,
                "customer_id": customer_id,
                "customer_name": customer_name,
                "limit": limit,
            }
        )
        if intent == "query_contacts":
            return CrmQueryResponse(
                state="completed",
                intent="query_contacts",
                reply="已查询到四平的联系人信息。",
                targetId=customer_id,
                targetName=customer_name,
                result={
                    "items": [
                        {
                            "contactId": "contact-001",
                            "contactName": "赵经理",
                            "phone": "13911112222",
                        }
                    ],
                    "count": 1,
                },
            )
        return CrmQueryResponse(
            state="completed",
            intent="query_customer",
            reply="已查询到四平的客户资料。",
            targetId=customer_id,
            targetName=customer_name,
            result={
                "customerId": customer_id,
                "customerName": customer_name,
                "ownerName": "邓媛",
            },
        )


class FakeAssistantWorkflowService:
    """测试用 CRM 写入 workflow，验证聊天入口会返回确认预览。"""

    def __init__(self) -> None:
        self.previews: list[str] = []
        self.lead_patches: list[tuple[dict, str]] = []

    async def preview(self, user_text: str) -> CrmWorkflowPreviewResponse:
        self.previews.append(user_text)
        if "联系人" in user_text and "客户" in user_text:
            return CrmWorkflowPreviewResponse(
                state="needs_confirmation",
                intent="create_contact",
                action="prepare_contact_create",
                reply="我已整理出新增联系人草稿，请确认后再写入 CRM。",
                targetName="正西智能",
                preview={
                    "customerName": "正西智能",
                    "name": "陈总",
                    "phone": "13800138000",
                },
                confirmPayload={
                    "operation": "create_contact",
                    "fields": {
                        "customerName": "正西智能",
                        "name": "陈总",
                        "phone": "13800138000",
                    },
                },
            )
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


class PatchableWorkflowService:
    """Workflow double for pending non-lead draft patching."""

    def __init__(self, operation: str) -> None:
        self.operation = operation
        self.previews: list[str] = []

    async def preview(self, user_text: str) -> CrmWorkflowPreviewResponse:
        self.previews.append(user_text)
        if self.operation == "create_contact":
            has_phone = "13800138000" in user_text
            fields = {
                "customerName": "正西智能",
                "name": "陈总",
                "phone": "13800138000" if has_phone else "",
            }
            return CrmWorkflowPreviewResponse(
                state="needs_confirmation" if has_phone else "need_more_info",
                intent="create_contact",
                action="prepare_contact_create",
                reply="联系人草稿已更新。",
                targetName="正西智能",
                preview=fields,
                missingFields=[] if has_phone else [{"field": "phone", "label": "手机", "question": "请补充手机号。"}],
                confirmPayload={
                    "operation": "create_contact",
                    "workflowId": "wf-contact-patch-1",
                    "metadataVersion": "meta-1",
                    "fields": fields,
                    "options": {},
                },
            )
        if self.operation == "create_followup":
            has_content = "报价" in user_text
            fields = {
                "customerName": "正西智能",
                "customerId": "customer-001",
                "followupContent": "今天聊了报价" if has_content else "",
                "followupTime": "2026-05-15 10:00:00",
            }
            return CrmWorkflowPreviewResponse(
                state="needs_confirmation" if has_content else "need_more_info",
                intent="create_followup",
                action="prepare_followup_create",
                reply="跟进草稿已更新。",
                targetName="正西智能",
                preview=fields,
                missingFields=[] if has_content else [{"field": "followup_content", "label": "跟进内容", "question": "这次跟进沟通了什么？"}],
                confirmPayload={
                    "operation": "create_followup",
                    "workflowId": "wf-followup-patch-1",
                    "metadataVersion": "meta-1",
                    "fields": fields,
                    "options": {},
                },
            )
        raise AssertionError(f"Unsupported operation: {self.operation}")

    async def patch_lead_create(
        self,
        current_fields: dict,
        user_text: str,
    ) -> CrmWorkflowPreviewResponse:
        raise AssertionError("lead patch should not be called in this test")


class TargetSelectionContactWorkflowService:
    """Workflow double that first asks for a customer choice, then accepts field patches."""

    def __init__(self) -> None:
        self.previews: list[str] = []

    async def preview(self, user_text: str) -> CrmWorkflowPreviewResponse:
        self.previews.append(user_text)
        has_phone = "13800138000" in user_text
        fields = {
            "customerName": "正西智能",
            "name": "陈总",
            "phone": "13800138000" if has_phone else "",
        }
        if not has_phone:
            return CrmWorkflowPreviewResponse(
                state="needs_target_selection",
                intent="create_contact",
                action="prepare_contact_create",
                reply="找到多个同名客户，请先选择联系人属于哪一个客户。",
                targetName="正西智能",
                candidates=[
                    {
                        "id": "customer-001",
                        "name": "正西智能",
                        "ownerName": "邓媛",
                    }
                ],
                preview=fields,
                confirmPayload={
                    "operation": "create_contact",
                    "workflowId": "wf-contact-target-1",
                    "metadataVersion": "meta-1",
                    "fields": fields,
                    "options": {
                        "customer": [
                            {"id": "customer-001", "label": "正西智能", "value": "customer-001"}
                        ]
                    },
                },
            )
        return CrmWorkflowPreviewResponse(
            state="needs_confirmation",
            intent="create_contact",
            action="prepare_contact_create",
            reply="联系人草稿已更新。",
            targetName="正西智能",
            preview=fields,
            confirmPayload={
                "operation": "create_contact",
                "workflowId": "wf-contact-target-1",
                "metadataVersion": "meta-1",
                "fields": fields,
                "options": {},
            },
        )

    async def patch_lead_create(
        self,
        current_fields: dict,
        user_text: str,
    ) -> CrmWorkflowPreviewResponse:
        raise AssertionError("lead patch should not be called in this test")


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

    def get_last_query_context(self, conversation_id: str) -> dict | None:
        return self.pending.get(f"{conversation_id}:lastQueryContext")

    def set_last_query_context(self, conversation_id: str, context: dict) -> None:
        self.pending[f"{conversation_id}:lastQueryContext"] = context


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


def test_text_message_uses_previous_contact_details_when_user_later_requests_create(
    tmp_path: Path,
) -> None:
    app = create_app()
    workflow_service = FakeAssistantWorkflowService()
    conversation_state = MemoryAssistantConversationState()
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        crm_workflow_service=workflow_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    first_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "正西智能联系人陈总，手机号 13800138000，职务采购负责人",
            "clientMessageId": "miniapp-text-contact-memory-1",
            "conversationId": "conv-contact-memory-1",
            "scene": "crm_assistant",
        },
    )
    second_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "帮我新增这个联系人",
            "clientMessageId": "miniapp-text-contact-memory-2",
            "conversationId": "conv-contact-memory-1",
            "scene": "crm_assistant",
        },
    )

    first_body = first_response.json()
    second_body = second_response.json()
    assert first_response.status_code == 200
    assert first_body["data"]["nextAction"] == "context_saved"
    assert second_response.status_code == 200
    assert second_body["data"]["nextAction"] == "workflow_preview"
    assert second_body["data"]["workflow"]["confirmPayload"]["operation"] == "create_contact"
    assert workflow_service.previews == [
        "给正西智能客户新增联系人，联系人陈总，手机号13800138000，职务采购负责人"
    ]
    assert llm_client.requests == []


def test_text_message_routes_followup_create_to_workflow_preview(tmp_path: Path) -> None:
    app = create_app()
    query_service = FakeAssistantQueryService()
    workflow_service = FakeAssistantWorkflowService()
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        crm_query_service=query_service,
        crm_workflow_service=workflow_service,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)
    text = (
        "今天拜访了正西智能陈总，聊了 ERP 采购计划，下周继续跟进，"
        "给它记一条跟进记录，客户说下周要报价"
    )

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": text,
            "clientMessageId": "miniapp-text-followup-create-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["nextAction"] == "workflow_preview"
    assert body["data"]["workflow"]["state"] == "needs_confirmation"
    assert workflow_service.previews == [text]
    assert query_service.queries == []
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


def test_text_message_routes_leads_pool_query_to_query_service(tmp_path: Path) -> None:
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
            "text": "查一下线索池最新两条",
            "clientMessageId": "miniapp-text-query-leads-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["nextAction"] == "query_result"
    assert "德阳重工" in body["data"]["reply"]
    assert "王总" in body["data"]["reply"]
    assert query_service.queries == ["查一下线索池最新两条"]
    assert llm_client.requests == []


def test_text_message_routes_created_leads_query_even_when_contains_create_word(
    tmp_path: Path,
) -> None:
    app = create_app()
    query_service = FakeAssistantQueryService()
    workflow_service = FakeAssistantWorkflowService()
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        crm_query_service=query_service,
        crm_workflow_service=workflow_service,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查询我新建的最近两条线索",
            "clientMessageId": "miniapp-text-query-created-leads-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["nextAction"] == "query_result"
    assert query_service.queries == ["查询我新建的最近两条线索"]
    assert workflow_service.previews == []
    assert llm_client.requests == []


def test_text_message_routes_find_latest_related_lead_to_query_service(tmp_path: Path) -> None:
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
            "text": "找那个最新的有关那个德阳重工的那条线索词",
            "clientMessageId": "miniapp-text-find-related-lead-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["nextAction"] == "query_result"
    assert "德阳重工" in body["data"]["reply"]
    assert "稍候" not in body["data"]["reply"]
    assert "正在为您调用" not in body["data"]["reply"]
    assert query_service.queries == ["找那个最新的有关那个德阳重工的那条线索词"]
    assert llm_client.requests == []


def test_text_message_uses_previous_single_lead_context_for_detail_followup(
    tmp_path: Path,
) -> None:
    app = create_app()
    query_service = FakeAssistantQueryService()
    workflow_service = FakeAssistantWorkflowService()
    conversation_state = MemoryAssistantConversationState()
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

    first_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查询德阳重工的最近那个线索",
            "clientMessageId": "miniapp-text-query-lead-context-1",
            "conversationId": "conv-lead-context-1",
            "scene": "crm_assistant",
        },
    )
    second_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "它的所有信息，谁负责的",
            "clientMessageId": "miniapp-text-query-lead-context-2",
            "conversationId": "conv-lead-context-1",
            "scene": "crm_assistant",
        },
    )

    first_body = first_response.json()
    second_body = second_response.json()
    assert first_response.status_code == 200
    assert first_body["data"]["nextAction"] == "query_result"
    assert second_response.status_code == 200
    assert second_body["data"]["nextAction"] == "query_result"
    assert "德阳重工" in second_body["data"]["reply"]
    assert "负责人：邓媛" in second_body["data"]["reply"]
    assert "业务类别：设备销售" in second_body["data"]["reply"]
    assert query_service.queries == ["查询德阳重工的最近那个线索"]
    assert workflow_service.previews == []
    assert llm_client.requests == []


def test_text_message_uses_previous_single_lead_context_for_more_detail_wording(
    tmp_path: Path,
) -> None:
    app = create_app()
    query_service = FakeAssistantQueryService()
    workflow_service = FakeAssistantWorkflowService()
    conversation_state = MemoryAssistantConversationState()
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

    first_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "我要查那个德阳重工的线索信息",
            "clientMessageId": "miniapp-text-query-lead-detail-wording-1",
            "conversationId": "conv-lead-detail-wording-1",
            "scene": "crm_assistant",
        },
    )
    second_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "能不能详细一点呢？现在这个太简略了。",
            "clientMessageId": "miniapp-text-query-lead-detail-wording-2",
            "conversationId": "conv-lead-detail-wording-1",
            "scene": "crm_assistant",
        },
    )

    first_body = first_response.json()
    second_body = second_response.json()
    assert first_response.status_code == 200
    assert first_body["data"]["nextAction"] == "query_result"
    assert second_response.status_code == 200
    assert second_body["data"]["nextAction"] == "query_result"
    assert "这是 德阳重工 这条线索的已知完整信息" in second_body["data"]["reply"]
    assert "手机：13800138000" in second_body["data"]["reply"]
    assert "网络渠道：抖音" in second_body["data"]["reply"]
    assert "备注：客户希望了解 CRM 系统" in second_body["data"]["reply"]
    assert query_service.queries == ["我要查那个德阳重工的线索信息"]
    assert workflow_service.previews == []
    assert llm_client.requests == []


def test_text_message_selects_lead_from_previous_multi_result_by_name(
    tmp_path: Path,
) -> None:
    app = create_app()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context(
        "conv-lead-multi-name-1",
        {
            "type": "lead_pool",
            "items": [
                {
                    "leadId": "2054046734052831232",
                    "company": "长虹",
                    "contactName": "小陈总",
                    "sourceName": "市场活动",
                    "levelName": "A",
                    "ownerName": "邓媛",
                    "createdAt": "2026-05-12 11:51:18",
                },
                {
                    "leadId": "2054034305849147392",
                    "company": "德邦物流",
                    "contactName": "小李总",
                    "sourceName": "网络营销",
                    "levelName": "C",
                    "ownerName": "邓媛",
                    "createdAt": "2026-05-12 11:01:55",
                },
            ],
            "currentItem": None,
            "sourceIntent": "query_leads_pool",
        },
    )
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "嗯，我要看这个长虹的小陈总这一条的全部详细信息。",
            "clientMessageId": "miniapp-text-lead-multi-name-1",
            "conversationId": "conv-lead-multi-name-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "query_result"
    assert "长虹" in body["data"]["reply"]
    assert "小陈总" in body["data"]["reply"]
    assert "线索ID：2054046734052831232" in body["data"]["reply"]
    assert llm_client.requests == []


def test_text_message_selects_lead_from_previous_multi_result_by_ordinal(
    tmp_path: Path,
) -> None:
    app = create_app()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context(
        "conv-lead-multi-ordinal-1",
        {
            "type": "lead_pool",
            "items": [
                {
                    "leadId": "2054046734052831232",
                    "company": "长虹",
                    "contactName": "小陈总",
                    "sourceName": "市场活动",
                    "levelName": "A",
                    "ownerName": "邓媛",
                },
                {
                    "leadId": "2054034305849147392",
                    "company": "德邦物流",
                    "contactName": "小李总",
                    "sourceName": "网络营销",
                    "levelName": "C",
                    "ownerName": "邓媛",
                },
            ],
            "currentItem": None,
            "sourceIntent": "query_leads_pool",
        },
    )
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "看第一条的所有信息。",
            "clientMessageId": "miniapp-text-lead-multi-ordinal-1",
            "conversationId": "conv-lead-multi-ordinal-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "query_result"
    assert "长虹" in body["data"]["reply"]
    assert "小陈总" in body["data"]["reply"]
    assert "德邦物流" not in body["data"]["reply"]
    assert llm_client.requests == []


def test_text_message_builds_lead_transition_preview_from_previous_result(
    tmp_path: Path,
) -> None:
    app = create_app()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context(
        "conv-lead-transition-1",
        {
            "type": "lead_pool",
            "items": [
                {
                    "leadId": "2054046734052831232",
                    "company": "长虹",
                    "contactName": "小陈总",
                    "mobilePhone": "13800138000",
                    "contactsType": "decision_maker",
                    "sourceName": "市场活动",
                    "levelName": "A",
                    "ownerName": "邓媛",
                    "stateName": "跟进中",
                },
                {
                    "leadId": "2054034305849147392",
                    "company": "德邦物流",
                    "contactName": "小李总",
                    "sourceName": "网络营销",
                    "levelName": "C",
                    "ownerName": "邓媛",
                },
            ],
            "currentItem": None,
            "sourceIntent": "query_leads_pool",
        },
    )
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "把第一条线索转成客户和联系人。",
            "clientMessageId": "miniapp-text-lead-transition-1",
            "conversationId": "conv-lead-transition-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    workflow = body["data"]["workflow"]
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "workflow_preview"
    assert body["data"]["needConfirm"] is True
    assert workflow["operation"] == "transition_lead"
    assert workflow["confirmPayload"]["operation"] == "transition_lead"
    assert workflow["confirmPayload"]["fields"]["leadId"] == "2054046734052831232"
    assert workflow["confirmPayload"]["fields"]["company"] == "长虹"
    assert workflow["confirmPayload"]["fields"]["contactName"] == "小陈总"
    assert workflow["confirmPayload"]["fields"]["conversionTarget"] == "customer_contact"
    assert workflow["confirmPayload"]["fields"]["stateName"] == "跟进中"
    assert llm_client.requests == []


def test_text_message_builds_lead_transition_preview_for_second_lead(
    tmp_path: Path,
) -> None:
    app = create_app()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context(
        "conv-lead-transition-second-1",
        {
            "type": "lead_pool",
            "items": [
                {
                    "leadId": "lead-first",
                    "company": "第一家公司",
                    "contactName": "王总",
                    "mobilePhone": "13800138001",
                    "stateName": "跟进中",
                },
                {
                    "leadId": "lead-second",
                    "company": "第二家公司",
                    "contactName": "李总",
                    "mobilePhone": "13800138002",
                    "contactsType": "decision_maker",
                    "stateName": "跟进中",
                },
            ],
            "currentItem": None,
            "sourceIntent": "query_leads_pool",
        },
    )
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "帮我把第二条线索转化为客户和联系人",
            "clientMessageId": "miniapp-text-lead-transition-second-1",
            "conversationId": "conv-lead-transition-second-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    workflow = body["data"]["workflow"]
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "workflow_preview"
    assert body["data"]["needConfirm"] is True
    assert workflow["operation"] == "transition_lead"
    assert workflow["confirmPayload"]["fields"]["leadId"] == "lead-second"
    assert workflow["confirmPayload"]["fields"]["company"] == "第二家公司"
    assert workflow["confirmPayload"]["fields"]["contactName"] == "李总"
    assert workflow["confirmPayload"]["fields"]["conversionTarget"] == "customer_contact"
    assert llm_client.requests == []


def test_text_message_asks_for_missing_fields_before_second_lead_transition(
    tmp_path: Path,
) -> None:
    app = create_app()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context(
        "conv-lead-transition-second-missing-1",
        {
            "type": "lead_pool",
            "items": [
                {
                    "leadId": "lead-first",
                    "company": "第一家公司",
                    "contactName": "王总",
                    "mobilePhone": "13800138001",
                    "stateName": "草稿",
                },
                {
                    "leadId": "lead-second",
                    "company": "青海科学技术有限公司",
                    "contactName": "吴总",
                    "mobilePhone": "",
                    "stateName": "跟进中",
                    "ownerName": "邓媛",
                },
            ],
            "currentItem": None,
            "sourceIntent": "query_leads_pool",
        },
    )
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=FakeLLMClient(),
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "帮我把第二条线索转化为客户和联系人",
            "clientMessageId": "miniapp-text-lead-transition-second-missing-1",
            "conversationId": "conv-lead-transition-second-missing-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    workflow = body["data"]["workflow"]
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "need_more_info"
    assert body["data"]["needConfirm"] is False
    assert workflow["operation"] == "transition_lead"
    assert workflow["state"] == "need_more_info"
    assert workflow["targetId"] == "lead-second"
    assert workflow["confirmPayload"]["fields"]["conversionTarget"] == "customer_contact"
    assert workflow["missingFields"] == [
        {"field": "phone", "label": "手机号", "question": "请补充联系人手机号。"},
        {"field": "contactsType", "label": "联系人类型", "question": "请补充联系人类型。"},
    ]
    assert conversation_state.get_pending_workflow(
        "conv-lead-transition-second-missing-1"
    )["fields"]["leadId"] == "lead-second"


def test_text_message_query_then_convert_second_lead_requests_missing_fields(
    tmp_path: Path,
) -> None:
    app = create_app()
    query_service = FakeMultiLeadQueryService()
    conversation_state = MemoryAssistantConversationState()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=FakeLLMClient(),
        crm_query_service=query_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    query_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查询线索",
            "clientMessageId": "miniapp-text-query-leads-before-transition-1",
            "conversationId": "conv-query-then-transition-second-1",
            "scene": "crm_assistant",
        },
    )
    assert query_response.status_code == 200
    assert query_response.json()["data"]["nextAction"] == "query_result"

    transition_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "帮我把第二条线索转化为客户和联系人",
            "clientMessageId": "miniapp-text-query-then-transition-second-1",
            "conversationId": "conv-query-then-transition-second-1",
            "scene": "crm_assistant",
        },
    )

    body = transition_response.json()
    workflow = body["data"]["workflow"]
    assert transition_response.status_code == 200
    assert body["data"]["nextAction"] == "need_more_info"
    assert workflow["targetId"] == "lead-second"
    assert workflow["targetName"] == "青海科学技术有限公司"
    assert workflow["confirmPayload"]["fields"]["contactsName"] == "吴总"
    assert workflow["missingFields"] == [
        {"field": "phone", "label": "手机号", "question": "请补充联系人手机号。"},
        {"field": "contactsType", "label": "联系人类型", "question": "请补充联系人类型。"},
    ]
    assert query_service.queries == ["查询线索"]


def test_text_message_query_then_convert_second_lead_without_saying_lead(
    tmp_path: Path,
) -> None:
    app = create_app()
    query_service = FakeMultiLeadQueryService()
    conversation_state = MemoryAssistantConversationState()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=FakeLLMClient(),
        crm_query_service=query_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查询线索",
            "clientMessageId": "miniapp-text-query-leads-before-transition-loose-1",
            "conversationId": "conv-query-then-transition-loose-1",
            "scene": "crm_assistant",
        },
    )
    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "把第二一条转化为客户、和联系人",
            "clientMessageId": "miniapp-text-query-then-transition-loose-1",
            "conversationId": "conv-query-then-transition-loose-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    workflow = body["data"]["workflow"]
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "need_more_info"
    assert workflow["operation"] == "transition_lead"
    assert workflow["targetId"] == "lead-second"
    assert workflow["targetName"] == "青海科学技术有限公司"
    assert workflow["confirmPayload"]["fields"]["contactsName"] == "吴总"
    assert query_service.queries == ["查询线索"]


def test_text_message_converts_current_lead_when_subject_is_omitted(
    tmp_path: Path,
) -> None:
    app = create_app()
    query_service = FakeMultiLeadQueryService()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context(
        "conv-current-lead-transition-1",
        {
            "type": "lead_pool",
            "items": [
                {
                    "leadId": "lead-first",
                    "company": "第一家公司",
                    "contactName": "王总",
                    "mobilePhone": "13800138001",
                    "stateName": "草稿",
                },
                {
                    "leadId": "lead-second",
                    "company": "青海科学技术有限公司",
                    "contactName": "吴总",
                    "mobilePhone": "",
                    "stateName": "跟进中",
                    "ownerName": "邓媛",
                },
            ],
            "currentItem": {
                "leadId": "lead-second",
                "company": "青海科学技术有限公司",
                "contactName": "吴总",
                "mobilePhone": "",
                "stateName": "跟进中",
                "ownerName": "邓媛",
            },
            "sourceIntent": "query_leads_pool",
        },
    )
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=FakeLLMClient(),
        crm_query_service=query_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "转化为客户和联系人",
            "clientMessageId": "miniapp-text-current-lead-transition-1",
            "conversationId": "conv-current-lead-transition-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    workflow = body["data"]["workflow"]
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "need_more_info"
    assert workflow["operation"] == "transition_lead"
    assert workflow["targetId"] == "lead-second"
    assert workflow["targetName"] == "青海科学技术有限公司"
    assert workflow["missingFields"] == [
        {"field": "phone", "label": "手机号", "question": "请补充联系人手机号。"},
        {"field": "contactsType", "label": "联系人类型", "question": "请补充联系人类型。"},
    ]
    assert query_service.queries == []


def test_text_message_converts_named_lead_without_saying_lead(
    tmp_path: Path,
) -> None:
    app = create_app()
    query_service = FakeMultiLeadQueryService()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context(
        "conv-named-lead-transition-1",
        {
            "type": "lead_pool",
            "items": [
                {
                    "leadId": "lead-first",
                    "company": "第一家公司",
                    "contactName": "王总",
                    "mobilePhone": "13800138001",
                    "stateName": "草稿",
                },
                {
                    "leadId": "lead-second",
                    "company": "青海科学技术有限公司",
                    "contactName": "吴总",
                    "mobilePhone": "",
                    "stateName": "跟进中",
                    "ownerName": "邓媛",
                },
            ],
            "currentItem": None,
            "sourceIntent": "query_leads_pool",
        },
    )
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=FakeLLMClient(),
        crm_query_service=query_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "把这个青海科学技术有限公司转为客户联系人",
            "clientMessageId": "miniapp-text-named-lead-transition-1",
            "conversationId": "conv-named-lead-transition-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    workflow = body["data"]["workflow"]
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "need_more_info"
    assert workflow["operation"] == "transition_lead"
    assert workflow["targetId"] == "lead-second"
    assert workflow["targetName"] == "青海科学技术有限公司"
    assert query_service.queries == []


def test_text_message_repeated_lead_transition_phrase_keeps_current_transition(
    tmp_path: Path,
) -> None:
    app = create_app()
    query_service = FakeMultiLeadQueryService()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_pending_workflow(
        "conv-repeat-transition-1",
        {
            "operation": "transition_lead",
            "state": "need_more_info",
            "workflowId": "wf-repeat-transition-1",
            "metadataVersion": "",
            "fields": {
                "leadId": "lead-second",
                "company": "青海科学技术有限公司",
                "contactsName": "吴总",
                "contactName": "吴总",
                "phone": "",
                "mobilePhone": "",
                "conversionTarget": "customer_contact",
            },
            "options": {},
        },
    )
    conversation_state.set_last_query_context(
        "conv-repeat-transition-1",
        {
            "type": "lead_pool",
            "items": [
                {
                    "leadId": "lead-second",
                    "company": "青海科学技术有限公司",
                    "contactName": "吴总",
                    "mobilePhone": "",
                    "stateName": "跟进中",
                    "ownerName": "邓媛",
                }
            ],
            "currentItem": {
                "leadId": "lead-second",
                "company": "青海科学技术有限公司",
                "contactName": "吴总",
                "mobilePhone": "",
                "stateName": "跟进中",
                "ownerName": "邓媛",
            },
            "sourceIntent": "query_leads_pool",
        },
    )
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=FakeLLMClient(),
        crm_query_service=query_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "转化为客户和联系人",
            "clientMessageId": "miniapp-text-repeat-transition-1",
            "conversationId": "conv-repeat-transition-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    workflow = body["data"]["workflow"]
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "need_more_info"
    assert workflow["operation"] == "transition_lead"
    assert workflow["targetId"] == "lead-second"
    assert workflow["targetName"] == "青海科学技术有限公司"
    assert body["data"]["nextAction"] != "workflow_conflict"
    assert query_service.queries == []


def test_text_message_blocks_lead_transition_when_state_is_not_following(
    tmp_path: Path,
) -> None:
    app = create_app()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context(
        "conv-lead-transition-draft-1",
        {
            "type": "lead_pool",
            "items": [
                {
                    "leadId": "2054012826452242432",
                    "company": "德商科技有限公司",
                    "contactName": "王总",
                    "sourceName": "市场活动",
                    "levelName": "A",
                    "ownerName": "邓媛",
                    "stateName": "草稿",
                },
            ],
            "currentItem": None,
            "sourceIntent": "query_leads_pool",
        },
    )
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=FakeLLMClient(),
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "把这条线索转成客户、联系人和业务机会",
            "clientMessageId": "miniapp-text-transition-draft-1",
            "conversationId": "conv-lead-transition-draft-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "workflow_blocked"
    assert body["data"]["needConfirm"] is False
    assert "只有“跟进中”状态的线索才能转化" in body["data"]["reply"]
    assert conversation_state.get_pending_workflow("conv-lead-transition-draft-1") is None


def test_text_message_explicit_lead_name_overrides_previous_current_item(
    tmp_path: Path,
) -> None:
    app = create_app()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context(
        "conv-lead-current-override-1",
        {
            "type": "lead_pool",
            "items": [
                {
                    "leadId": "2054014454763642880",
                    "company": "乐土之行",
                    "contactName": "朱总",
                    "sourceName": "市场活动",
                    "levelName": "C",
                    "ownerName": "邓媛",
                },
                {
                    "leadId": "2054034305849147392",
                    "company": "德邦物流",
                    "contactName": "小李总",
                    "sourceName": "网络营销",
                    "levelName": "C",
                    "ownerName": "邓媛",
                },
            ],
            "currentItem": {
                "leadId": "2054014454763642880",
                "company": "乐土之行",
                "contactName": "朱总",
                "sourceName": "市场活动",
                "levelName": "C",
                "ownerName": "邓媛",
            },
            "sourceIntent": "query_leads_pool",
        },
    )
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查询德邦物流那条的详细信息。",
            "clientMessageId": "miniapp-text-lead-current-override-1",
            "conversationId": "conv-lead-current-override-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "query_result"
    assert "德邦物流" in body["data"]["reply"]
    assert "线索ID：2054034305849147392" in body["data"]["reply"]
    assert "乐土之行" not in body["data"]["reply"]
    assert llm_client.requests == []


def test_text_message_uses_customer_context_for_followup_query(tmp_path: Path) -> None:
    app = create_app()
    query_service = FakeAssistantQueryService()
    conversation_state = MemoryAssistantConversationState()
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        crm_query_service=query_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    first_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查一下正西智能的客户资料",
            "clientMessageId": "miniapp-text-customer-context-1",
            "conversationId": "conv-customer-context-1",
            "scene": "crm_assistant",
        },
    )
    second_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "看它最近两条跟进",
            "clientMessageId": "miniapp-text-customer-context-2",
            "conversationId": "conv-customer-context-1",
            "scene": "crm_assistant",
        },
    )

    first_body = first_response.json()
    second_body = second_response.json()
    assert first_response.status_code == 200
    assert first_body["data"]["nextAction"] == "query_result"
    assert "正西智能" in first_body["data"]["reply"]
    assert second_response.status_code == 200
    assert second_body["data"]["nextAction"] == "query_result"
    assert "确认项目管理需求" in second_body["data"]["reply"]
    assert query_service.queries == [
        "查一下正西智能的客户资料",
        "查询正西智能最近 2 条跟进记录",
    ]
    assert llm_client.requests == []


def test_text_message_uses_customer_context_for_contact_create(tmp_path: Path) -> None:
    app = create_app()
    query_service = FakeAssistantQueryService()
    workflow_service = FakeAssistantWorkflowService()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context(
        "conv-contact-context-1",
        {
            "type": "customer",
            "targetId": "2028651869467197440",
            "targetName": "正西智能",
            "sourceIntent": "query_customer",
            "result": {
                "customerId": "2028651869467197440",
                "customerName": "正西智能",
                "ownerName": "邓媛",
            },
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
            "text": "给这个客户新增联系人陈总，手机号 13800138000",
            "clientMessageId": "miniapp-text-contact-context-1",
            "conversationId": "conv-contact-context-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "workflow_preview"
    assert body["data"]["needConfirm"] is True
    assert body["data"]["workflow"]["confirmPayload"]["operation"] == "create_contact"
    assert workflow_service.previews == [
        "给正西智能客户新增联系人陈总，手机号 13800138000"
    ]
    assert query_service.queries == []
    assert llm_client.requests == []


def test_text_message_uses_customer_list_ordinal_for_contact_create(tmp_path: Path) -> None:
    app = create_app()
    query_service = FakeAssistantQueryService()
    workflow_service = FakeAssistantWorkflowService()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context(
        "conv-contact-context-list-1",
        {
            "type": "customer",
            "sourceIntent": "query_customer",
            "items": [
                {
                    "customerId": "customer-001",
                    "customerName": "成都四平软件",
                    "ownerName": "邓媛",
                },
                {
                    "customerId": "customer-002",
                    "customerName": "正西智能",
                    "ownerName": "邓媛",
                },
            ],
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
            "text": "为第二条新增联系人陈总，手机号 13800138000",
            "clientMessageId": "miniapp-text-contact-context-list-1",
            "conversationId": "conv-contact-context-list-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "workflow_preview"
    assert body["data"]["workflow"]["confirmPayload"]["operation"] == "create_contact"
    assert workflow_service.previews == [
        "为正西智能客户新增联系人陈总，手机号 13800138000"
    ]
    assert query_service.queries == []
    assert llm_client.requests == []


def test_text_message_saves_customer_candidates_for_later_ordinal_contact_create(
    tmp_path: Path,
) -> None:
    app = create_app()
    query_service = FakeMultiCustomerQueryService()
    workflow_service = FakeAssistantWorkflowService()
    conversation_state = MemoryAssistantConversationState()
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

    first_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查一下四平这个客户",
            "clientMessageId": "miniapp-text-customer-candidate-1",
            "conversationId": "conv-customer-candidate-1",
            "scene": "crm_assistant",
        },
    )
    second_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "给第二条新增联系人陈总，手机号 13800138000",
            "clientMessageId": "miniapp-text-customer-candidate-2",
            "conversationId": "conv-customer-candidate-1",
            "scene": "crm_assistant",
        },
    )

    first_body = first_response.json()
    second_body = second_response.json()
    assert first_response.status_code == 200
    assert first_body["data"]["nextAction"] == "select_target"
    assert second_response.status_code == 200
    assert second_body["data"]["nextAction"] == "workflow_preview"
    assert workflow_service.previews == [
        "给四平客户新增联系人陈总，手机号 13800138000"
    ]
    assert query_service.queries == ["查一下四平这个客户"]
    assert llm_client.requests == []


def test_text_message_does_not_create_contact_from_lead_pool_context(tmp_path: Path) -> None:
    app = create_app()
    workflow_service = FakeAssistantWorkflowService()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context(
        "conv-contact-lead-pool-1",
        {
            "type": "lead_pool",
            "items": [
                {
                    "leadId": "lead-001",
                    "company": "待转化线索公司",
                    "contactName": "陈总",
                }
            ],
            "currentItem": {
                "leadId": "lead-001",
                "company": "待转化线索公司",
                "contactName": "陈总",
            },
        },
    )
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        crm_workflow_service=workflow_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "给这个客户新增联系人陈总，手机号 13800138000",
            "clientMessageId": "miniapp-text-contact-lead-pool-1",
            "conversationId": "conv-contact-lead-pool-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "workflow_preview"
    assert workflow_service.previews == ["给这个客户新增联系人陈总，手机号 13800138000"]
    assert "待转化线索公司" not in workflow_service.previews[0]
    assert llm_client.requests == []


def test_text_message_answers_owner_from_previous_customer_context(tmp_path: Path) -> None:
    app = create_app()
    query_service = FakeAssistantQueryService()
    conversation_state = MemoryAssistantConversationState()
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        crm_query_service=query_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查一下正西智能的客户资料",
            "clientMessageId": "miniapp-text-customer-owner-1",
            "conversationId": "conv-customer-owner-1",
            "scene": "crm_assistant",
        },
    )
    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "这个客户谁负责",
            "clientMessageId": "miniapp-text-customer-owner-2",
            "conversationId": "conv-customer-owner-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "query_result"
    assert "正西智能" in body["data"]["reply"]
    assert "负责人：邓媛" in body["data"]["reply"]
    assert query_service.queries == ["查一下正西智能的客户资料"]
    assert llm_client.requests == []


def test_text_message_summarizes_previous_customer_context_with_llm(tmp_path: Path) -> None:
    app = create_app()
    query_service = FakeAssistantQueryService()
    conversation_state = MemoryAssistantConversationState()
    llm_client = FakeLLMClient(
        response_content="正西智能由邓媛负责，客户等级 A，最近一次跟进在 2026-03-02。"
    )
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        crm_query_service=query_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查一下正西智能的客户资料",
            "clientMessageId": "miniapp-text-customer-summary-1",
            "conversationId": "conv-customer-summary-1",
            "scene": "crm_assistant",
        },
    )
    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "帮我总结一下这个客户",
            "clientMessageId": "miniapp-text-customer-summary-2",
            "conversationId": "conv-customer-summary-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "context_chat"
    assert "正西智能由邓媛负责" in body["data"]["reply"]
    assert query_service.queries == ["查一下正西智能的客户资料"]
    assert len(llm_client.requests) == 1
    assert "正西智能" in llm_client.requests[0].messages[1].content
    assert "ownerName" in llm_client.requests[0].messages[1].content


def test_text_message_selects_followup_detail_from_previous_result_by_ordinal(
    tmp_path: Path,
) -> None:
    app = create_app()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context(
        "conv-followup-context-1",
        {
            "type": "followup_records",
            "targetId": "2028651869467197440",
            "targetName": "正西智能",
            "items": [
                {
                    "followupId": "followup-001",
                    "followupTime": "2026-03-02 10:05:03",
                    "content": "确认项目管理需求",
                    "followupWay": "电话",
                    "location": "成都",
                    "businessTypeName": "CRM 系统",
                    "createTime": "2026-03-02 10:06:00",
                },
                {
                    "followupId": "followup-002",
                    "followupTime": "2026-02-28 09:30:00",
                    "content": "发送报价资料",
                    "followupWay": "微信",
                },
            ],
            "currentItem": None,
            "sourceIntent": "query_followups",
        },
    )
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "第一条详细一点",
            "clientMessageId": "miniapp-text-followup-context-1",
            "conversationId": "conv-followup-context-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "query_result"
    assert "确认项目管理需求" in body["data"]["reply"]
    assert "跟进方式：电话" in body["data"]["reply"]
    assert "发送报价资料" not in body["data"]["reply"]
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


def test_text_message_patches_pending_lead_transition_missing_fields(tmp_path: Path) -> None:
    app = create_app()
    query_service = FakeAssistantQueryService()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_pending_workflow(
        "conv-transition-patch-1",
        {
            "operation": "transition_lead",
            "state": "need_more_info",
            "workflowId": "wf-transition-patch-1",
            "metadataVersion": "",
            "fields": {
                "leadId": "lead-second",
                "company": "青海科学技术有限公司",
                "contactsName": "吴总",
                "contactName": "吴总",
                "phone": "",
                "mobilePhone": "",
                "contactsType": "",
                "conversionTarget": "customer_contact",
            },
            "options": {
                "conversionTarget": [
                    {"value": "customer_contact", "label": "客户 + 联系人"}
                ]
            },
        },
    )
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=llm_client,
        crm_query_service=query_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "手机号是 13800138002，联系人类型是决策人",
            "clientMessageId": "miniapp-text-transition-patch-1",
            "conversationId": "conv-transition-patch-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    workflow = body["data"]["workflow"]
    fields = workflow["confirmPayload"]["fields"]
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "workflow_preview"
    assert body["data"]["needConfirm"] is True
    assert workflow["state"] == "needs_confirmation"
    assert workflow["missingFields"] == []
    assert fields["leadId"] == "lead-second"
    assert fields["phone"] == "13800138002"
    assert fields["mobilePhone"] == "13800138002"
    assert fields["contactsType"] == "决策人"
    assert query_service.queries == []
    assert llm_client.requests == []


def test_text_message_saves_pending_contact_workflow_for_later_patch(tmp_path: Path) -> None:
    app = create_app()
    workflow_service = PatchableWorkflowService("create_contact")
    conversation_state = MemoryAssistantConversationState()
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
            "text": "给正西智能新增联系人陈总",
            "clientMessageId": "miniapp-text-contact-pending-1",
            "conversationId": "conv-contact-pending-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    pending = conversation_state.get_pending_workflow("conv-contact-pending-1")
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "need_more_info"
    assert pending is not None
    assert pending["operation"] == "create_contact"
    assert pending["fields"]["customerName"] == "正西智能"
    assert pending["fields"]["name"] == "陈总"


def test_text_message_patches_pending_contact_workflow(tmp_path: Path) -> None:
    app = create_app()
    workflow_service = PatchableWorkflowService("create_contact")
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_pending_workflow(
        "conv-contact-patch-1",
        {
            "operation": "create_contact",
            "state": "need_more_info",
            "workflowId": "wf-contact-patch-1",
            "metadataVersion": "meta-1",
            "fields": {"customerName": "正西智能", "name": "陈总"},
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
            "text": "手机号是 13800138000",
            "clientMessageId": "miniapp-text-contact-patch-1",
            "conversationId": "conv-contact-patch-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "workflow_preview"
    assert body["data"]["needConfirm"] is True
    assert workflow_service.previews == [
        "新增联系人，客户名称正西智能，联系人陈总，手机号是 13800138000"
    ]
    assert body["data"]["workflow"]["confirmPayload"]["fields"]["phone"] == "13800138000"


def test_text_message_patches_contact_after_customer_target_selection(
    tmp_path: Path,
) -> None:
    app = create_app()
    workflow_service = PatchableWorkflowService("create_contact")
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_pending_workflow(
        "conv-contact-target-patch-1",
        {
            "operation": "create_contact",
            "state": "needs_target_selection",
            "workflowId": "wf-contact-target-1",
            "metadataVersion": "meta-1",
            "fields": {"customerName": "正西智能", "name": "陈总"},
            "options": {
                "customer": [
                    {"id": "customer-001", "label": "正西智能", "value": "customer-001"}
                ]
            },
            "targetName": "正西智能",
            "candidates": [
                {"id": "customer-001", "name": "正西智能", "ownerName": "邓媛"}
            ],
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
            "text": "手机号是 13800138000",
            "clientMessageId": "miniapp-text-contact-target-patch-1",
            "conversationId": "conv-contact-target-patch-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "workflow_preview"
    assert workflow_service.previews == [
        "新增联系人，客户名称正西智能，联系人陈总，手机号是 13800138000"
    ]
    assert body["data"]["workflow"]["confirmPayload"]["fields"]["phone"] == "13800138000"


def test_text_message_saves_target_selection_contact_for_later_patch(
    tmp_path: Path,
) -> None:
    app = create_app()
    workflow_service = TargetSelectionContactWorkflowService()
    conversation_state = MemoryAssistantConversationState()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=FakeLLMClient(),
        crm_workflow_service=workflow_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    first_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "给正西智能新增联系人陈总",
            "clientMessageId": "miniapp-text-contact-target-save-1",
            "conversationId": "conv-contact-target-save-1",
            "scene": "crm_assistant",
        },
    )
    second_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "手机号是 13800138000",
            "clientMessageId": "miniapp-text-contact-target-save-2",
            "conversationId": "conv-contact-target-save-1",
            "scene": "crm_assistant",
        },
    )

    first_body = first_response.json()
    second_body = second_response.json()
    assert first_response.status_code == 200
    assert first_body["data"]["nextAction"] == "select_target"
    assert conversation_state.get_pending_workflow("conv-contact-target-save-1") is not None
    assert second_response.status_code == 200
    assert second_body["data"]["nextAction"] == "workflow_preview"
    assert workflow_service.previews == [
        "给正西智能新增联系人陈总",
        "新增联系人，客户名称正西智能，联系人陈总，手机号是 13800138000",
    ]


def test_text_message_saves_pending_followup_workflow_for_later_patch(tmp_path: Path) -> None:
    app = create_app()
    workflow_service = PatchableWorkflowService("create_followup")
    conversation_state = MemoryAssistantConversationState()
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
            "text": "给正西智能记一条跟进",
            "clientMessageId": "miniapp-text-followup-pending-1",
            "conversationId": "conv-followup-pending-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    pending = conversation_state.get_pending_workflow("conv-followup-pending-1")
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "need_more_info"
    assert pending is not None
    assert pending["operation"] == "create_followup"
    assert pending["fields"]["customerName"] == "正西智能"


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


def test_cancel_workflow_endpoint_clears_backend_pending_workflow_only() -> None:
    app = create_app()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_pending_workflow(
        "conv-cancel-button-1",
        {
            "operation": "create_lead",
            "state": "need_more_info",
            "fields": {"company": "pending-company"},
            "options": {},
        },
    )
    conversation_state.set_last_query_context(
        "conv-cancel-button-1",
        {
            "type": "lead_pool",
            "targetName": "last-query-target",
        },
    )
    app.dependency_overrides[get_assistant_conversation_state] = lambda: conversation_state
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/workflow/cancel",
        json={
            "conversationId": "conv-cancel-button-1",
            "reason": "miniapp_user_cancel",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["cancelled"] is True
    assert body["data"]["conversationId"] == "conv-cancel-button-1"
    assert conversation_state.get_pending_workflow("conv-cancel-button-1") is None
    assert conversation_state.get_last_query_context("conv-cancel-button-1") == {
        "type": "lead_pool",
        "targetName": "last-query-target",
    }


def test_text_message_switches_to_new_query_when_pending_workflow_exists(tmp_path: Path) -> None:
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
    assert body["data"]["nextAction"] == "query_result"
    assert conversation_state.get_pending_workflow("conv-conflict-1") is None
    assert workflow_service.lead_patches == []
    assert query_service.queries == ["查一下正西智能最近跟进"]


def test_text_message_patches_pending_customer_query_with_customer_name(tmp_path: Path) -> None:
    app = create_app()
    query_service = FakeNeedCustomerThenQueryService()
    conversation_state = MemoryAssistantConversationState()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=FakeLLMClient(),
        crm_query_service=query_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    first_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查询这个客户",
            "clientMessageId": "miniapp-text-query-pending-1",
            "conversationId": "conv-query-pending-1",
            "scene": "crm_assistant",
        },
    )
    second_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "客户名称是四平",
            "clientMessageId": "miniapp-text-query-pending-2",
            "conversationId": "conv-query-pending-1",
            "scene": "crm_assistant",
        },
    )

    first_body = first_response.json()
    second_body = second_response.json()
    assert first_response.status_code == 200
    assert first_body["data"]["nextAction"] == "need_more_info"
    assert second_response.status_code == 200
    assert second_body["data"]["nextAction"] == "query_result"
    assert "四平" in second_body["data"]["reply"]
    assert query_service.queries == ["查询这个客户", "查询四平这个客户"]
    assert conversation_state.get_pending_workflow("conv-query-pending-1") is None


def test_text_message_selects_customer_candidate_by_bare_number_for_contact_query(
    tmp_path: Path,
) -> None:
    app = create_app()
    query_service = FakeDirectCustomerSelectionQueryService("query_contacts")
    conversation_state = MemoryAssistantConversationState()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=FakeLLMClient(),
        crm_query_service=query_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    first_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查一下四平的联系人",
            "clientMessageId": "miniapp-text-contact-select-1",
            "conversationId": "conv-contact-select-1",
            "scene": "crm_assistant",
        },
    )
    second_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "2",
            "clientMessageId": "miniapp-text-contact-select-2",
            "conversationId": "conv-contact-select-1",
            "scene": "crm_assistant",
        },
    )

    first_body = first_response.json()
    second_body = second_response.json()
    assert first_response.status_code == 200
    assert first_body["data"]["nextAction"] == "select_target"
    assert second_response.status_code == 200
    assert second_body["data"]["nextAction"] == "query_result"
    assert "赵经理" in second_body["data"]["reply"]
    assert query_service.queries == ["查一下四平的联系人"]
    assert query_service.selected_calls == [
        {
            "intent": "query_contacts",
            "customer_id": "customer-second",
            "customer_name": "四平",
            "limit": 5,
        }
    ]


def test_text_message_selects_customer_candidate_with_spoken_suffix_for_contact_query(
    tmp_path: Path,
) -> None:
    app = create_app()
    query_service = FakeDirectCustomerSelectionQueryService("query_contacts")
    conversation_state = MemoryAssistantConversationState()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=FakeLLMClient(),
        crm_query_service=query_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    first_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查一下四平的联系人",
            "clientMessageId": "miniapp-text-contact-select-spoken-1",
            "conversationId": "conv-contact-select-spoken-1",
            "scene": "crm_assistant",
        },
    )
    second_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "2啊",
            "clientMessageId": "miniapp-text-contact-select-spoken-2",
            "conversationId": "conv-contact-select-spoken-1",
            "scene": "crm_assistant",
        },
    )

    assert first_response.status_code == 200
    assert first_response.json()["data"]["nextAction"] == "select_target"
    assert second_response.status_code == 200
    body = second_response.json()
    assert body["data"]["nextAction"] == "query_result"
    assert "赵经理" in body["data"]["reply"]
    assert query_service.queries == ["查一下四平的联系人"]
    assert query_service.selected_calls[0]["customer_id"] == "customer-second"


def test_text_message_selects_customer_candidate_with_number_and_name_for_contact_query(
    tmp_path: Path,
) -> None:
    app = create_app()
    query_service = FakeDirectCustomerSelectionQueryService("query_contacts")
    conversation_state = MemoryAssistantConversationState()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=FakeLLMClient(),
        crm_query_service=query_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    first_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查一下四平的联系人",
            "clientMessageId": "miniapp-text-contact-select-name-1",
            "conversationId": "conv-contact-select-name-1",
            "scene": "crm_assistant",
        },
    )
    second_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "2.四平",
            "clientMessageId": "miniapp-text-contact-select-name-2",
            "conversationId": "conv-contact-select-name-1",
            "scene": "crm_assistant",
        },
    )

    assert first_response.status_code == 200
    assert first_response.json()["data"]["nextAction"] == "select_target"
    assert second_response.status_code == 200
    body = second_response.json()
    assert body["data"]["nextAction"] == "query_result"
    assert "赵经理" in body["data"]["reply"]
    assert query_service.queries == ["查一下四平的联系人"]
    assert query_service.selected_calls[0]["customer_id"] == "customer-second"


def test_text_message_selects_customer_candidate_by_bare_number_for_customer_query(
    tmp_path: Path,
) -> None:
    app = create_app()
    query_service = FakeDirectCustomerSelectionQueryService("query_customer")
    conversation_state = MemoryAssistantConversationState()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FakeAsrClient(),
        llm_client=FakeLLMClient(),
        crm_query_service=query_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    first_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "查一下四平这个客户",
            "clientMessageId": "miniapp-text-customer-select-1",
            "conversationId": "conv-customer-select-1",
            "scene": "crm_assistant",
        },
    )
    second_response = client.post(
        "/api/v1/assistant/messages/text",
        json={
            "text": "2",
            "clientMessageId": "miniapp-text-customer-select-2",
            "conversationId": "conv-customer-select-1",
            "scene": "crm_assistant",
        },
    )

    assert first_response.status_code == 200
    assert first_response.json()["data"]["nextAction"] == "select_target"
    assert second_response.status_code == 200
    body = second_response.json()
    assert body["data"]["nextAction"] == "query_result"
    assert "客户名称：四平" in body["data"]["reply"]
    assert query_service.queries == ["查一下四平这个客户"]
    assert query_service.selected_calls == [
        {
            "intent": "query_customer",
            "customer_id": "customer-second",
            "customer_name": "四平",
            "limit": 5,
        }
    ]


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


def test_voice_message_uses_conversation_context_for_contact_create(tmp_path: Path) -> None:
    app = create_app()
    workflow_service = FakeAssistantWorkflowService()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context(
        "conv-voice-contact-1",
        {
            "type": "customer_list",
            "items": [
                {
                    "customerId": "customer-first",
                    "customerName": "四平软件",
                    "ownerName": "邓媛",
                },
                {
                    "customerId": "customer-second",
                    "customerName": "正西智能",
                    "ownerName": "邓媛",
                },
            ],
            "currentItem": None,
            "sourceIntent": "query_customer",
        },
    )
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FixedTranscriptAsrClient("给第一条客户新增联系人陈总，手机号 13800138000"),
        llm_client=llm_client,
        crm_workflow_service=workflow_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    upload_response = client.post(
        "/api/v1/assistant/voice/upload",
        data={"clientMessageId": "miniapp-voice-context-1", "format": "m4a"},
        files={"file": ("sample.m4a", b"fake audio bytes", "audio/mp4")},
    )
    voice = upload_response.json()["data"]
    response = client.post(
        "/api/v1/assistant/messages/voice",
        json={
            "voiceId": voice["voiceId"],
            "fileUrl": voice["fileUrl"],
            "clientMessageId": "miniapp-voice-context-1",
            "conversationId": "conv-voice-contact-1",
            "scene": "crm_assistant",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "workflow_preview"
    assert body["data"]["workflow"]["confirmPayload"]["operation"] == "create_contact"
    assert workflow_service.previews == ["给四平软件客户新增联系人陈总，手机号 13800138000"]
    assert llm_client.requests == []


def test_voice_file_message_uses_conversation_context_for_contact_create(tmp_path: Path) -> None:
    app = create_app()
    workflow_service = FakeAssistantWorkflowService()
    conversation_state = MemoryAssistantConversationState()
    conversation_state.set_last_query_context(
        "conv-voice-file-contact-1",
        {
            "type": "customer_list",
            "items": [
                {
                    "customerId": "customer-first",
                    "customerName": "四平软件",
                    "ownerName": "邓媛",
                },
                {
                    "customerId": "customer-second",
                    "customerName": "正西智能",
                    "ownerName": "邓媛",
                },
            ],
            "currentItem": None,
            "sourceIntent": "query_customer",
        },
    )
    llm_client = FakeLLMClient()
    service = AssistantService(
        upload_dir=tmp_path,
        asr_client=FixedTranscriptAsrClient("给第二条客户新增联系人陈总，手机号 13800138000"),
        llm_client=llm_client,
        crm_workflow_service=workflow_service,
        conversation_state=conversation_state,
    )
    app.dependency_overrides[get_assistant_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/messages/voice-file",
        data={
            "clientMessageId": "miniapp-voice-file-context-1",
            "conversationId": "conv-voice-file-contact-1",
            "durationMs": "2800",
            "format": "m4a",
            "scene": "crm_assistant",
        },
        files={"file": ("sample.m4a", b"fake audio bytes", "audio/mp4")},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["nextAction"] == "workflow_preview"
    assert body["data"]["workflow"]["confirmPayload"]["operation"] == "create_contact"
    assert workflow_service.previews == ["给正西智能客户新增联系人陈总，手机号 13800138000"]
    assert llm_client.requests == []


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
