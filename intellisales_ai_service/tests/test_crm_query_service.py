import json

import pytest

from app.ai.base import LLMCompletionRequest, LLMCompletionResponse
from app.repositories.crm_resolution_repository import CustomerSearchHint
from app.schemas.crm_query import CrmCustomerProfile, CrmQueryResponse
from app.schemas.crm_workflow import CrmCandidate
from app.services.crm_query_service import CrmQueryService


class FakeQueryLLMClient:
    """CRM 查询测试大模型，只返回指定 JSON，不访问真实模型。"""

    provider_name = "fake"
    model = "fake-model"
    base_url = "https://fake.local/v1"

    def __init__(self, payload: dict) -> None:
        self.payload = payload
        self.requests: list[LLMCompletionRequest] = []

    async def complete(self, request: LLMCompletionRequest) -> LLMCompletionResponse:
        self.requests.append(request)
        return LLMCompletionResponse(content=json.dumps(self.payload, ensure_ascii=False))


class FakeResolutionRepository:
    """客户候选解析替身，覆盖 0/1/多候选分支。"""

    def __init__(self, candidates: list[CrmCandidate]) -> None:
        self.candidates = candidates
        self.last_hint: CustomerSearchHint | None = None

    def resolve_customer(self, hint: CustomerSearchHint, limit: int = 10) -> list[CrmCandidate]:
        _ = limit
        self.last_hint = hint
        return self.candidates


class FakeQueryRepository:
    """查询仓储替身，返回固定客户资料、联系人、跟进记录。"""

    def get_customer_profile(self, customer_id: str) -> CrmCustomerProfile | None:
        if customer_id != "2028651869467197440":
            return None
        return CrmCustomerProfile(
            customerId=customer_id,
            customerName="正西智能",
            ownerName="zixi.wang",
            customerLevel="A",
            phone=None,
            tel=None,
            latestFollowupTime="2026-03-02 10:05:03",
            contactCount=0,
            followupCount=2,
        )

    def list_customer_contacts(self, customer_id: str, limit: int = 5) -> list[dict]:
        _ = customer_id, limit
        return [{"contactName": "陈总", "phone": "13800138000", "position": "总经理"}]

    def list_customer_followups(self, customer_id: str, limit: int = 5) -> list[dict]:
        _ = customer_id, limit
        return [{"followupTime": "2026-03-02 10:05:03", "content": "确认项目管理需求"}]


def make_candidate(customer_id: str, name: str, confidence: float = 0.92) -> CrmCandidate:
    return CrmCandidate(
        id=customer_id,
        name=name,
        ownerName="zixi.wang",
        deptId="dept-1",
        latestFollowupTime="2026-03-02 10:05:03",
        contactCount=0,
        confidence=confidence,
        matchedBy=["name_exact"],
    )


def make_service(payload: dict, candidates: list[CrmCandidate]) -> CrmQueryService:
    return CrmQueryService(
        llm_client=FakeQueryLLMClient(payload),
        resolution_repository=FakeResolutionRepository(candidates),
        query_repository=FakeQueryRepository(),
    )


@pytest.mark.asyncio
async def test_query_customer_profile_returns_completed_result() -> None:
    service = make_service(
        {"action": "query_customer", "customer_name": "正西智能"},
        [make_candidate("2028651869467197440", "正西智能")],
    )

    result = await service.query("查一下正西智能的客户信息")

    assert isinstance(result, CrmQueryResponse)
    assert result.state == "completed"
    assert result.intent == "query_customer"
    assert result.target_id == "2028651869467197440"
    assert result.result["customerName"] == "正西智能"
    assert result.result["followupCount"] == 2


@pytest.mark.asyncio
async def test_query_followups_returns_recent_followup_records() -> None:
    service = make_service(
        {"action": "query_followups", "customer_name": "正西智能", "limit": 3},
        [make_candidate("2028651869467197440", "正西智能")],
    )

    result = await service.query("查一下正西智能最近跟进")

    assert result.state == "completed"
    assert result.intent == "query_followups"
    assert result.result["items"][0]["content"] == "确认项目管理需求"


@pytest.mark.asyncio
async def test_query_customer_with_multiple_candidates_needs_target_selection() -> None:
    service = make_service(
        {"action": "query_customer", "customer_name": "四川睿宏实业有限公司"},
        [
            make_candidate("93", "四川睿宏实业有限公司"),
            make_candidate("94", "四川睿宏实业有限公司"),
        ],
    )

    result = await service.query("查一下四川睿宏实业有限公司")

    assert result.state == "needs_target_selection"
    assert len(result.candidates) == 2
    assert "选择" in result.reply


@pytest.mark.asyncio
async def test_query_without_customer_name_asks_for_more_info() -> None:
    service = make_service({"action": "query_followups"}, [])

    result = await service.query("查最近跟进")

    assert result.state == "need_more_info"
    assert result.missing_fields[0].field == "customer_name"


@pytest.mark.asyncio
async def test_query_accepts_llm_null_limit_as_default_limit() -> None:
    service = make_service(
        {"action": "query_followups", "customer_name": "正西智能"},
        [make_candidate("2028651869467197440", "正西智能")],
    )

    intent = service._parse_intent_json(
        '{"action":"query_followups","customer_name":"正西智能","limit":null}'
    )

    assert intent.action == "query_followups"
    assert intent.customer_name == "正西智能"
    assert intent.limit == 5
