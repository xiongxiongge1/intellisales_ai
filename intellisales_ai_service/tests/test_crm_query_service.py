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


class FakeLeadPoolService:
    """Test double for Java CRM lead pool list queries."""

    def __init__(self) -> None:
        self.calls: list[tuple[int, int]] = []

    async def list_leads_pool_page(self, current: int = 1, size: int = 50) -> dict:
        self.calls.append((current, size))
        return {
            "meta": {"success": True},
            "data": {
                "total": 2,
                "records": [
                    {
                        "id": "2054023817262239744",
                        "60aa03051bddb2c29463e30842776d29": "德阳重工",
                        "342f5bc84149a168e431cb6d61a4b23c": "王总",
                        "source#": "网络营销",
                        "level#": "A",
                        "busiType#": "设备销售",
                        "busiLine#": "系统",
                        "owner#identityName": "邓媛",
                        "leadsTheirGroup#orgName": "西南生产基地",
                        "state#stateName": "草稿",
                        "type#typeName": "默认类型",
                        "06962e4d1e7c44add17eb1904fd51ea3": "2026-05-12 10:20:14",
                    },
                    {
                        "id": "2054016470118326272",
                        "60aa03051bddb2c29463e30842776d29": "天津东方电器",
                        "342f5bc84149a168e431cb6d61a4b23c": "顾总",
                        "source#": "市场活动",
                        "level#": "A",
                        "busiType#": "设备销售",
                        "busiLine#": "系统",
                        "owner#identityName": "邓媛",
                        "leadsTheirGroup#orgName": "西南生产基地",
                        "state#stateName": "草稿",
                        "type#typeName": "默认类型",
                        "06962e4d1e7c44add17eb1904fd51ea3": "2026-05-12 09:51:02",
                    },
                    {
                        "id": "2054011111111111111",
                        "60aa03051bddb2c29463e30842776d29": "西华大学",
                        "342f5bc84149a168e431cb6d61a4b23c": "李老师",
                        "source#": "市场活动",
                        "level#": "B",
                        "busiType#": "设备销售",
                        "busiLine#": "系统",
                        "owner#identityName": "邓媛",
                        "leadsTheirGroup#orgName": "西南生产基地",
                        "state#stateName": "草稿",
                        "type#typeName": "默认类型",
                        "06962e4d1e7c44add17eb1904fd51ea3": "2026-05-12 09:40:00",
                    },
                ],
            },
        }


class FakeLeadPoolServiceWithSiping:
    """线索池里只有一条四平软件记录，用于验证 ASR 错听后的模糊查询。"""

    def __init__(self) -> None:
        self.calls: list[tuple[int, int]] = []

    async def list_leads_pool_page(self, current: int = 1, size: int = 50) -> dict:
        self.calls.append((current, size))
        return {
            "meta": {"success": True},
            "data": {
                "total": 1,
                "records": [
                    {
                        "id": "2054094498161831936",
                        "60aa03051bddb2c29463e30842776d29": "成都四平软件",
                        "342f5bc84149a168e431cb6d61a4b23c": "吴总",
                        "source#": "市场活动",
                        "level#": "A",
                        "busiType#": "设备销售",
                        "busiLine#": "系统",
                        "owner#identityName": "邓媛",
                        "leadsTheirGroup#orgName": "西南生产基地",
                        "state#stateName": "草稿",
                        "type#typeName": "默认类型",
                        "06962e4d1e7c44add17eb1904fd51ea3": "2026-05-12 12:20:14",
                    }
                ],
            },
        }


class FakeJavaCrmQueryService:
    """Java CRM query double for permission-scoped customers and contacts."""

    def __init__(self, customer_records: list[dict] | None = None) -> None:
        self.customer_records = customer_records
        self.customer_calls: list[dict] = []
        self.contact_calls: list[dict] = []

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
    ) -> dict:
        self.customer_calls.append(
            {
                "keyword": keyword,
                "current": current,
                "size": size,
                "customer_type": customer_type,
                "category_id": category_id,
                "org_id": org_id,
                "data_permission": data_permission,
            }
        )
        if self.customer_records is not None:
            return {
                "code": 0,
                "data": {
                    "total": len(self.customer_records),
                    "records": self.customer_records,
                },
            }
        return {
            "code": 0,
            "data": {
                "total": 1,
                "records": [
                    {
                        "id": "customer-java-001",
                        "name": "正西智能",
                        "uniqueCode": "KH-001",
                        "owner": "owner-001",
                        "ownerName": "邓媛",
                        "deptId": "dept-sales",
                        "deptName": "西南片区",
                        "customerLevel#": "A类",
                        "industry#": "制造业",
                        "cellphoneNo": "13800138000",
                        "telNo": "028-88888888",
                        "latestFollowupTime": "2026-05-14 10:00:00",
                    }
                ],
            },
        }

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
    ) -> dict:
        self.contact_calls.append(
            {
                "customer_id": customer_id,
                "keyword": keyword,
                "name": name,
                "cellphone_no": cellphone_no,
                "telephone": telephone,
                "email_addr": email_addr,
                "current": current,
                "size": size,
            }
        )
        return {
            "code": 0,
            "data": {
                "total": 1,
                "records": [
                    {
                        "id": "contact-java-001",
                        "name": "陈总",
                        "customerId": customer_id or "customer-java-001",
                        "customerName": "正西智能",
                        "position": "总经理",
                        "cellphoneNo": "13800138000",
                        "telephone": "028-88888888",
                        "emailAddr": "chen@example.com",
                        "ownerName": "邓媛",
                    }
                ],
            },
        }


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


def make_service(
    payload: dict,
    candidates: list[CrmCandidate],
    lead_pool_service: FakeLeadPoolService | None = None,
    java_crm_query_service: FakeJavaCrmQueryService | None = None,
) -> CrmQueryService:
    return CrmQueryService(
        llm_client=FakeQueryLLMClient(payload),
        resolution_repository=FakeResolutionRepository(candidates),
        query_repository=FakeQueryRepository(),
        lead_pool_service=lead_pool_service,
        java_crm_query_service=java_crm_query_service,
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
async def test_query_customer_profile_prefers_java_permission_customer_api() -> None:
    java_service = FakeJavaCrmQueryService()
    service = make_service(
        {"action": "query_customer", "customer_name": "正西智能"},
        [make_candidate("local-customer-001", "本地正西智能")],
        java_crm_query_service=java_service,
    )

    result = await service.query("查一下正西智能这个客户")

    assert result.state == "completed"
    assert result.intent == "query_customer"
    assert result.target_id == "customer-java-001"
    assert result.result["customerId"] == "customer-java-001"
    assert result.result["customerName"] == "正西智能"
    assert result.result["ownerName"] == "邓媛"
    assert result.result["customerLevel"] == "A类"
    assert result.result["industry"] == "制造业"
    assert result.result["items"][0]["customerName"] == "正西智能"
    assert java_service.customer_calls == [
        {
                "keyword": "正西智能",
                "current": 1,
                "size": 10,
                "customer_type": None,
                "category_id": None,
                "org_id": None,
            "data_permission": None,
        }
    ]


@pytest.mark.asyncio
async def test_query_customer_resolution_uses_java_permission_candidates_before_local_repository() -> None:
    java_service = FakeJavaCrmQueryService(
        customer_records=[
            {
                "id": "customer-java-002",
                "name": "四平",
                "owner": "owner-001",
                "ownerName": "邓媛",
                "deptId": "dept-sales",
                "deptName": "西南片区",
            }
        ]
    )
    service = make_service(
        {"action": "query_customer", "customer_name": "四平"},
        [make_candidate("local-customer-999", "正西智能")],
        java_crm_query_service=java_service,
    )

    result = await service.query("查一下四平这个客户")

    assert result.state == "completed"
    assert result.target_id == "customer-java-002"
    assert result.target_name == "四平"
    assert result.result["customerId"] == "customer-java-002"


@pytest.mark.asyncio
async def test_query_customer_fallback_extracts_name_from_this_customer_wording() -> None:
    java_service = FakeJavaCrmQueryService(
        customer_records=[
            {
                "id": "customer-java-002",
                "name": "四平",
                "owner": "owner-001",
                "ownerName": "邓媛",
                "deptId": "dept-sales",
                "deptName": "西南片区",
            }
        ]
    )
    service = make_service(
        {"action": "unknown"},
        [],
        java_crm_query_service=java_service,
    )

    result = await service.query("查一下四平这个客户")

    assert result.state == "completed"
    assert result.intent == "query_customer"
    assert result.target_id == "customer-java-002"
    assert java_service.customer_calls[0]["keyword"] == "四平"


@pytest.mark.asyncio
async def test_query_customer_resolution_returns_selection_when_java_permission_has_multiple_matches() -> None:
    java_service = FakeJavaCrmQueryService(
        customer_records=[
            {"id": "customer-java-001", "name": "四平软件", "ownerName": "邓媛"},
            {"id": "customer-java-002", "name": "四平科技", "ownerName": "邓媛"},
        ]
    )
    service = make_service(
        {"action": "query_contacts", "customer_name": "四平"},
        [],
        java_crm_query_service=java_service,
    )

    result = await service.query("查一下四平的联系人")

    assert result.state == "needs_target_selection"
    assert result.intent == "query_contacts"
    assert [candidate.id for candidate in result.candidates] == [
        "customer-java-001",
        "customer-java-002",
    ]
    assert java_service.contact_calls == []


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
async def test_query_contacts_prefers_java_contacts_page_api() -> None:
    java_service = FakeJavaCrmQueryService()
    service = make_service(
        {"action": "query_contacts", "customer_name": "正西智能", "limit": 3},
        [make_candidate("customer-java-001", "正西智能")],
        java_crm_query_service=java_service,
    )

    result = await service.query("查一下正西智能的联系人")

    assert result.state == "completed"
    assert result.intent == "query_contacts"
    assert result.target_id == "customer-java-001"
    assert result.result["items"] == [
        {
            "contactId": "contact-java-001",
            "contactName": "陈总",
            "customerId": "customer-java-001",
            "customerName": "正西智能",
            "position": "总经理",
            "phone": "13800138000",
            "tel": "028-88888888",
            "emailAddr": "chen@example.com",
            "ownerName": "邓媛",
        }
    ]
    assert java_service.contact_calls == [
        {
            "customer_id": "customer-java-001",
            "keyword": None,
            "name": None,
            "cellphone_no": None,
            "telephone": None,
            "email_addr": None,
            "current": 1,
            "size": 3,
        }
    ]


@pytest.mark.asyncio
async def test_query_contacts_by_phone_does_not_require_customer_name() -> None:
    java_service = FakeJavaCrmQueryService()
    service = make_service(
        {"action": "query_contacts", "phone": "138", "limit": 5},
        [],
        java_crm_query_service=java_service,
    )

    result = await service.query("查手机号 138 开头的联系人")

    assert result.state == "completed"
    assert result.intent == "query_contacts"
    assert result.target_id is None
    assert result.result["items"][0]["contactName"] == "陈总"
    assert java_service.contact_calls[0]["cellphone_no"] == "138"
    assert java_service.customer_calls == []


@pytest.mark.asyncio
async def test_query_contacts_fallback_extracts_phone_prefix_without_customer_lookup() -> None:
    java_service = FakeJavaCrmQueryService()
    service = make_service(
        {"action": "unknown"},
        [],
        java_crm_query_service=java_service,
    )

    result = await service.query("查手机号 138 开头的联系人")

    assert result.state == "completed"
    assert result.intent == "query_contacts"
    assert result.result["items"][0]["contactName"] == "陈总"
    assert java_service.contact_calls[0]["cellphone_no"] == "138"
    assert java_service.customer_calls == []


@pytest.mark.asyncio
async def test_query_selected_customer_contacts_uses_customer_id_directly() -> None:
    java_service = FakeJavaCrmQueryService(
        customer_records=[
            {"id": "customer-java-001", "name": "四平软件", "ownerName": "邓媛"},
            {"id": "customer-java-002", "name": "四平", "ownerName": "邓媛"},
        ]
    )
    service = make_service(
        {"action": "query_contacts", "customer_name": "四平"},
        [],
        java_crm_query_service=java_service,
    )

    result = await service.query_selected_customer(
        intent="query_contacts",
        customer_id="customer-java-002",
        customer_name="四平",
        limit=5,
    )

    assert result.state == "completed"
    assert result.intent == "query_contacts"
    assert result.target_id == "customer-java-002"
    assert result.result["items"][0]["customerId"] == "customer-java-002"
    assert java_service.contact_calls == [
        {
            "customer_id": "customer-java-002",
            "keyword": None,
            "name": None,
            "cellphone_no": None,
            "telephone": None,
            "email_addr": None,
            "current": 1,
            "size": 5,
        }
    ]
    assert java_service.customer_calls == []


@pytest.mark.asyncio
async def test_query_selected_customer_profile_uses_selected_id_without_selection_loop() -> None:
    java_service = FakeJavaCrmQueryService(
        customer_records=[
            {"id": "customer-java-001", "name": "四平软件", "ownerName": "邓媛"},
            {"id": "customer-java-002", "name": "四平", "ownerName": "邓媛"},
        ]
    )
    service = make_service(
        {"action": "query_customer", "customer_name": "四平"},
        [],
        java_crm_query_service=java_service,
    )

    result = await service.query_selected_customer(
        intent="query_customer",
        customer_id="customer-java-002",
        customer_name="四平",
        limit=5,
    )

    assert result.state == "completed"
    assert result.intent == "query_customer"
    assert result.target_id == "customer-java-002"
    assert result.result["customerName"] == "四平"
    assert java_service.customer_calls == [
        {
            "keyword": "四平",
            "current": 1,
            "size": 5,
            "customer_type": None,
            "category_id": None,
            "org_id": None,
            "data_permission": None,
        }
    ]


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


@pytest.mark.asyncio
async def test_query_leads_pool_returns_normalized_java_records() -> None:
    lead_pool_service = FakeLeadPoolService()
    service = make_service(
        {"action": "query_leads_pool", "limit": 2},
        [],
        lead_pool_service=lead_pool_service,
    )

    result = await service.query("查一下线索池最新两条")

    assert result.state == "completed"
    assert result.intent == "query_leads_pool"
    assert result.result["count"] == 2
    assert result.result["total"] == 2
    assert result.result["items"][0]["leadId"] == "2054023817262239744"
    assert result.result["items"][0]["company"] == "德阳重工"
    assert result.result["items"][0]["contactName"] == "王总"
    assert result.result["items"][0]["sourceName"] == "网络营销"
    assert lead_pool_service.calls == [(1, 2)]


@pytest.mark.asyncio
async def test_query_leads_pool_without_java_service_is_unsupported() -> None:
    service = make_service({"action": "query_leads_pool", "limit": 2}, [])

    result = await service.query("查一下线索池最新两条")

    assert result.state == "unsupported"
    assert result.intent == "query_leads_pool"


@pytest.mark.asyncio
async def test_query_leads_pool_uses_keyword_to_filter_candidates() -> None:
    lead_pool_service = FakeLeadPoolService()
    service = make_service(
        {"action": "query_leads_pool", "keyword": "西华大学", "limit": 5},
        [],
        lead_pool_service=lead_pool_service,
    )

    result = await service.query("查询西华大学那个线索")

    assert result.state == "completed"
    assert result.intent == "query_leads_pool"
    assert result.result["count"] == 1
    assert result.result["items"][0]["company"] == "西华大学"
    assert result.result["items"][0]["contactName"] == "李老师"
    assert lead_pool_service.calls == [(1, 50)]


@pytest.mark.asyncio
async def test_query_leads_pool_fuzzy_matches_asr_misrecognized_company() -> None:
    lead_pool_service = FakeLeadPoolServiceWithSiping()
    service = make_service(
        {"action": "query_leads_pool", "keyword": "视频软件", "limit": 5},
        [],
        lead_pool_service=lead_pool_service,
    )

    result = await service.query("我想查最新的那条视频软件的线索")

    assert result.state == "completed"
    assert result.intent == "query_leads_pool"
    assert result.result["count"] == 1
    assert result.result["items"][0]["company"] == "成都四平软件"


@pytest.mark.asyncio
async def test_query_leads_pool_cleans_contextual_keyword_words() -> None:
    lead_pool_service = FakeLeadPoolService()
    service = make_service(
        {"action": "unknown"},
        [],
        lead_pool_service=lead_pool_service,
    )

    result = await service.query("查询德阳重工的最近那个线索")

    assert result.state == "completed"
    assert result.intent == "query_leads_pool"
    assert result.result["keyword"] == "德阳重工"
    assert result.result["count"] == 1
    assert result.result["items"][0]["company"] == "德阳重工"


@pytest.mark.asyncio
async def test_query_leads_pool_can_parse_created_by_me_and_last_chinese_number() -> None:
    lead_pool_service = FakeLeadPoolService()
    service = make_service(
        {"action": "unknown"},
        [],
        lead_pool_service=lead_pool_service,
    )

    result = await service.query("查询我新建的最近两条线索")

    assert result.state == "completed"
    assert result.intent == "query_leads_pool"
    assert result.result["count"] == 2
    assert result.result["scope"] == "created_by_me"
    assert lead_pool_service.calls == [(1, 50)]


@pytest.mark.asyncio
async def test_query_leads_pool_refines_generic_llm_keyword_to_company_name() -> None:
    lead_pool_service = FakeLeadPoolService()
    service = make_service(
        {
            "action": "query_leads_pool",
            "keyword": "新增",
            "scope": "created_by_me",
            "limit": 5,
        },
        [],
        lead_pool_service=lead_pool_service,
    )

    result = await service.query("我想查一下最近新增的那个线索，就是德阳重工的那一个。")

    assert result.state == "completed"
    assert result.intent == "query_leads_pool"
    assert result.result["keyword"] == "德阳重工"
    assert result.result["scope"] == "created_by_me"
    assert result.result["count"] == 1
    assert result.result["items"][0]["company"] == "德阳重工"


@pytest.mark.asyncio
async def test_query_leads_pool_refines_pool_suffix_keyword_to_company_name() -> None:
    lead_pool_service = FakeLeadPoolService()
    service = make_service(
        {
            "action": "query_leads_pool",
            "keyword": "池啊",
            "scope": "all",
            "limit": 5,
        },
        [],
        lead_pool_service=lead_pool_service,
    )

    result = await service.query("就是那个德阳重工的线索池啊。")

    assert result.state == "completed"
    assert result.intent == "query_leads_pool"
    assert result.result["keyword"] == "德阳重工"
    assert result.result["count"] == 1
    assert result.result["items"][0]["company"] == "德阳重工"


@pytest.mark.asyncio
async def test_query_leads_pool_parses_find_related_lead_wording() -> None:
    lead_pool_service = FakeLeadPoolService()
    service = make_service(
        {"action": "unknown"},
        [],
        lead_pool_service=lead_pool_service,
    )

    result = await service.query("找那个最新的有关那个德阳重工的那条线索词")

    assert result.state == "completed"
    assert result.intent == "query_leads_pool"
    assert result.result["keyword"] == "德阳重工"
    assert result.result["count"] == 1
    assert result.result["items"][0]["company"] == "德阳重工"
