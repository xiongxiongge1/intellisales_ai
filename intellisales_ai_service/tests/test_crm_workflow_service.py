import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from app.ai.base import LLMCompletionRequest, LLMCompletionResponse
from app.api.v1.crm_workflow import get_crm_workflow_service
from app.main import create_app
from app.repositories.crm_metadata_repository import CrmOption
from app.repositories.crm_resolution_repository import CustomerSearchHint
from app.schemas.crm_workflow import CrmCandidate
from app.services.crm_workflow_service import CrmWorkflowDefaults, CrmWorkflowService


class FakeWorkflowLLMClient:
    """CRM workflow 测试大模型，只返回指定 JSON，不访问真实模型。"""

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
    """候选解析仓储替身，用于覆盖 0/1/多候选分支。"""

    def __init__(self, candidates: list[CrmCandidate]) -> None:
        self.candidates = candidates
        self.last_hint: CustomerSearchHint | None = None

    def resolve_customer(self, hint: CustomerSearchHint, limit: int = 10) -> list[CrmCandidate]:
        _ = limit
        self.last_hint = hint
        return self.candidates

    def resolve_contact(
        self,
        name: str | None,
        customer_id: str | None = None,
        phone: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, object]]:
        _ = name, customer_id, phone, limit
        return []


class FakeResolutionRepositoryWithContacts(FakeResolutionRepository):
    def __init__(
        self,
        candidates: list[CrmCandidate],
        contacts: list[dict[str, object]],
    ) -> None:
        super().__init__(candidates)
        self.contacts = contacts
        self.last_contact_query: dict[str, object] | None = None
        self.contact_queries: list[dict[str, object]] = []

    def resolve_contact(
        self,
        name: str | None,
        customer_id: str | None = None,
        phone: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, object]]:
        self.last_contact_query = {
            "name": name,
            "customer_id": customer_id,
            "phone": phone,
            "limit": limit,
        }
        self.contact_queries.append(self.last_contact_query)
        filtered_contacts: list[dict[str, object]] = []
        for contact in self.contacts:
            if customer_id and str(contact.get("customer_id") or contact.get("customerId") or "") != customer_id:
                continue
            if name:
                contact_name = str(
                    contact.get("name")
                    or contact.get("contactName")
                    or contact.get("contactsName")
                    or ""
                )
                if name not in contact_name:
                    continue
            if phone:
                contact_phone = str(
                    contact.get("cellphone_no")
                    or contact.get("cellphoneNo")
                    or contact.get("phone")
                    or contact.get("telephone")
                    or ""
                )
                if contact_phone != phone:
                    continue
            filtered_contacts.append(contact)
        return filtered_contacts[:limit]


class FakePermissionCustomerResolver:
    def __init__(
        self,
        candidates: list[CrmCandidate],
        default_candidates: list[CrmCandidate] | None = None,
        contacts: list[dict[str, object]] | None = None,
    ) -> None:
        self.candidates = candidates
        self.default_candidates = default_candidates if default_candidates is not None else candidates
        self.contacts = contacts or []
        self.last_hint: CustomerSearchHint | None = None
        self.last_limit: int | None = None
        self.hints: list[CustomerSearchHint] = []
        self.contact_queries: list[dict[str, object]] = []

    async def resolve_customer(
        self,
        hint: CustomerSearchHint,
        limit: int = 10,
    ) -> list[CrmCandidate]:
        self.last_hint = hint
        self.last_limit = limit
        self.hints.append(hint)
        if hint.name or hint.phone:
            return self.candidates
        return self.default_candidates[:limit]

    async def resolve_contact(
        self,
        name: str | None,
        customer_id: str | None = None,
        phone: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, object]]:
        self.contact_queries.append(
            {
                "name": name,
                "customer_id": customer_id,
                "phone": phone,
                "limit": limit,
            }
        )
        filtered_contacts: list[dict[str, object]] = []
        for contact in self.contacts:
            if customer_id and str(contact.get("customer_id") or contact.get("customerId") or "") != customer_id:
                continue
            if name:
                contact_name = str(
                    contact.get("name")
                    or contact.get("contactName")
                    or contact.get("contactsName")
                    or ""
                )
                if name not in contact_name:
                    continue
            if phone:
                contact_phone = str(
                    contact.get("cellphone_no")
                    or contact.get("cellphoneNo")
                    or contact.get("phone")
                    or contact.get("telephone")
                    or ""
                )
                if contact_phone != phone:
                    continue
            filtered_contacts.append(contact)
        return filtered_contacts[:limit]


class FakeMetadataRepository:
    """CRM 元数据替身，验证新增客户预览必须带类型和分类。"""

    def get_customer_type(self, type_id: str) -> CrmOption | None:
        assert type_id == "type-default"
        return CrmOption(id=type_id, name="客户默认类型")

    def get_customer_category(self, category_id: str) -> CrmOption | None:
        assert category_id == "category-enterprise"
        return CrmOption(id=category_id, name="企业客户")

    def list_customer_types(self, limit: int = 10) -> list[CrmOption]:
        _ = limit
        return [CrmOption(id="type-default", name="客户默认类型")]

    def list_customer_categories(self, limit: int = 10) -> list[CrmOption]:
        _ = limit
        return [CrmOption(id="category-enterprise", name="企业客户")]

    def list_customer_groups(self, limit: int = 50) -> list[CrmOption]:
        _ = limit
        return [CrmOption(id="group-customer-1", name="2B")]

    def list_enabled_users(self, limit: int = 200) -> list[CrmOption]:
        _ = limit
        return [
            CrmOption(id="user-100", name="邓源"),
            CrmOption(id="user-101", name="李销售"),
        ]


class FakeLeadMetadataService:
    """线索元数据缓存替身，用于验证新增线索字段匹配。"""

    def get_all(self) -> dict:
        """返回新增线索所需的 Redis 聚合缓存结构。"""
        return {
            "refreshedAt": "2026-05-11T16:00:00",
            "groups": {
                "lead_type": {
                    "items": [
                        {
                            "id": "lead-type-default",
                            "label": "默认类型",
                            "value": "lead-type-default",
                        }
                    ]
                },
                "customer_type": {
                    "items": [
                        {
                            "id": "customer-type-java",
                            "label": "CustomerTypeJava",
                            "value": "customer-type-java",
                        }
                    ]
                },
                "customer_category": {
                    "items": [
                        {
                            "id": "category-java",
                            "label": "EnterpriseCustomer",
                            "value": "category-java",
                        }
                    ]
                },
                "source": {
                    "items": [
                        {"id": "source-market", "label": "市场活动", "value": "source-market"},
                        {"id": "source-online", "label": "网络营销", "value": "source-online"},
                    ]
                },
                "market_activity_type": {
                    "items": [{"id": "activity-expo", "label": "展会", "value": "activity-expo"}]
                },
                "online_channel": {
                    "items": [
                        {"id": "online-official", "label": "官网", "value": "online-official"},
                        {"id": "online-douyin", "label": "抖音", "value": "online-douyin"},
                    ]
                },
                "level": {"items": [{"id": "level-b", "label": "B", "value": "level-b"}]},
                "busi_type": {
                    "items": [{"id": "busi-device", "label": "设备销售", "value": "busi-device"}]
                },
                "busi_line": {
                    "items": [{"id": "line-system", "label": "系统", "value": "line-system"}]
                },
                "pools": {
                    "items": [
                        {"id": "pool-test", "label": "测试线索组（勿动）", "value": "pool-test"}
                    ]
                },
                "orgs": {
                    "items": [
                        {
                            "id": "org-main",
                            "label": "成都四平软件有限公司",
                            "value": "org-main",
                            "raw": {"parentId": "-1"},
                        },
                        {
                            "id": "dept-sw",
                            "label": "西南区",
                            "value": "dept-sw",
                            "raw": {"parentId": "org-main"},
                        },
                    ]
                },
                "title": {"items": [{"id": "title-mr", "label": "先生", "value": "title-mr"}]},
                "contact_type": {
                    "items": [
                        {"id": "contact-type-main", "label": "主要联系人", "value": "contact-type-main"}
                    ]
                },
                "contact_org_role": {
                    "items": [{"id": "role-member", "label": "公司成员", "value": "role-member"}]
                },
                "owners": {
                    "items": [
                        {"id": "user-100", "label": "邓源", "value": "user-100"},
                        {"id": "user-101", "label": "李销售", "value": "user-101"},
                    ]
                },
                "industry": {
                    "items": [{"id": "industry-it", "label": "软件", "value": "industry-it"}]
                },
                "region_tree": {
                    "items": [{"id": "area-sw", "label": "西南大区", "value": "area-sw"}]
                },
                "customer_property": {
                    "items": [{"id": "property-private", "label": "民营", "value": "property-private"}]
                },
                "customer_positioning": {
                    "items": [{"id": "position-core", "label": "重点", "value": "position-core"}]
                },
                "customer_level": {
                    "items": [{"id": "customer-level-a", "label": "A", "value": "customer-level-a"}]
                },
                "customer_groups": {
                    "items": [
                        {
                            "id": "group-customer-cache",
                            "label": "2B",
                            "value": "group-customer-cache",
                        }
                    ]
                },
                "org_departments": {
                    "items": [{"id": "dept-sales-1", "label": "销售一部", "value": "dept-sales-1"}]
                },
                "lead_orgs": {
                    "items": [
                        {
                            "id": "org-main",
                            "label": "成都四平软件有限公司",
                            "value": "org-main",
                        },
                        {
                            "id": "org-cache",
                            "label": "绵阳中创慧科科技有限公司",
                            "value": "org-cache",
                        }
                    ]
                },
                "classification": {
                    "items": [{"id": "class-normal", "label": "普通", "value": "class-normal"}]
                },
                "followup_way": {
                    "items": [
                        {"id": "followup-visit", "label": "拜访", "value": "followup-visit"},
                        {"id": "followup-phone", "label": "电话", "value": "followup-phone"},
                    ]
                },
                "crm_followup_way": {
                    "items": [
                        {
                            "id": "legacy-wrong-way",
                            "label": "错误旧跟进方式",
                            "value": "legacy-wrong-way",
                        }
                    ]
                },
                "followup_relation_type": {
                    "items": [
                        {
                            "id": "1976485249074241536",
                            "label": "客户",
                            "value": "1976485249074241536",
                        }
                    ]
                },
                "followup_business_type": {
                    "items": [
                        {"id": "business-customer", "label": "客户", "value": "business-customer"}
                    ]
                },
                "followup_priority": {
                    "items": [{"id": "priority-normal", "label": "普通", "value": "priority-normal"}]
                },
                "followup_state": {
                    "items": [{"id": "state-processing", "label": "进行中", "value": "state-processing"}]
                },
            }
        }


class FakeJavaCrmCurrentUserService:
    """测试用 Java CRM 当前用户服务。"""

    def get_current_user(self) -> dict:
        """返回当前 token 对应的用户基础信息。"""
        return {
            "userId": "user-100",
            "userName": "邓源",
            "orgId": "org-main",
            "orgName": "成都四平软件有限公司",
        }


class FakeAsyncJavaCrmCurrentUserService:
    async def get_current_user(self) -> dict:
        return {
            "userId": "1923203345848819712",
            "userName": "邓媛",
            "orgId": "1111ok5499d5403f924249dbf035b188",
            "orgName": "绵阳中创慧科科技有限公司",
            "deptId": "1924355654312026112",
            "deptName": "西南片区",
        }


def make_candidate(customer_id: str, name: str, confidence: float = 0.92) -> CrmCandidate:
    return CrmCandidate(
        id=customer_id,
        name=name,
        ownerName="zixi.wang",
        deptId="dept-1",
        latestFollowupTime="2026-03-02 10:05:03",
        contactCount=2,
        confidence=confidence,
        matchedBy=["name_exact"],
    )


def make_service(payload: dict, candidates: list[CrmCandidate]) -> CrmWorkflowService:
    return CrmWorkflowService(
        llm_client=FakeWorkflowLLMClient(payload),
        resolution_repository=FakeResolutionRepository(candidates),
    )


def make_service_with_metadata(payload: dict, candidates: list[CrmCandidate]) -> CrmWorkflowService:
    return CrmWorkflowService(
        llm_client=FakeWorkflowLLMClient(payload),
        resolution_repository=FakeResolutionRepository(candidates),
        metadata_repository=FakeMetadataRepository(),
        defaults=CrmWorkflowDefaults(
            customer_type_id="type-default",
            customer_category_id="category-enterprise",
        ),
        lead_metadata_service=FakeLeadMetadataService(),
    )


def make_lead_service(payload: dict) -> CrmWorkflowService:
    return CrmWorkflowService(
        llm_client=FakeWorkflowLLMClient(payload),
        resolution_repository=FakeResolutionRepository([]),
        lead_metadata_service=FakeLeadMetadataService(),
        current_user_service=FakeJavaCrmCurrentUserService(),
    )


def make_contact_service(
    payload: dict,
    candidates: list[CrmCandidate],
    permission_customer_resolver: FakePermissionCustomerResolver | None = None,
) -> CrmWorkflowService:
    return CrmWorkflowService(
        llm_client=FakeWorkflowLLMClient(payload),
        resolution_repository=FakeResolutionRepository(candidates),
        lead_metadata_service=FakeLeadMetadataService(),
        current_user_service=FakeJavaCrmCurrentUserService(),
        permission_customer_resolver=permission_customer_resolver,
    )


def test_create_customer_preview_resolves_dropdown_options_from_metadata_cache() -> None:
    service = make_service_with_metadata(
        {
            "action": "create_customer",
            "customer_name": "上海XX科技",
            "fields": {
                "industry": "软件",
                "property": "民营",
                "positioning": "重点",
                "customerRating": "A",
                "groupCustomerId": "2B",
                "deptId": "销售一部",
                "customerOrg": "绵阳中创慧科科技有限公司",
            },
        },
        [],
    )

    result = asyncio.run(
        service.preview(
            "新增客户上海XX科技，行业软件，客户性质民营，所属公海2B，部门销售一部，客户定位重点，评级A"
        )
    )

    fields = result.confirm_payload["fields"]
    options = result.confirm_payload["options"]
    assert result.state == "needs_confirmation"
    assert result.missing_fields == []
    assert fields["customerTypeId"] == "customer-type-java"
    assert fields["categoryId"] == "category-java"
    assert fields["industry"] == "industry-it"
    assert fields["property"] == "property-private"
    assert fields["positioning"] == "position-core"
    assert fields["customerRating"] == "customer-level-a"
    assert fields["groupCustomerId"] == "group-customer-cache"
    assert fields["deptId"] == "dept-sales-1"
    assert fields["customerOrg"] == "org-cache"
    assert options["customerType"][0]["id"] == "customer-type-java"
    assert options["category"][0]["id"] == "category-java"
    assert options["property"][0]["id"] == "property-private"


@pytest.mark.asyncio
async def test_update_customer_with_one_high_confidence_candidate_needs_confirmation() -> None:
    service = make_service(
        {
            "action": "update_customer",
            "customer_name": "众信通用",
            "fields": {"customer_level": "A"},
        },
        [make_candidate("2028667806895456256", "众信通用")],
    )

    result = await service.preview("把众信通用的客户等级改成 A")

    assert result.state == "needs_confirmation"
    assert result.target_id == "2028667806895456256"
    assert result.confirm_payload["operation"] == "update_customer"
    assert result.confirm_payload["fields"]["fields"]["customer_level"] == "A"


@pytest.mark.asyncio
async def test_update_customer_with_multiple_candidates_needs_user_selection() -> None:
    service = make_service(
        {
            "action": "update_customer",
            "customer_name": "四川睿宏实业有限公司",
            "fields": {"customer_level": "A"},
        },
        [
            make_candidate("93", "四川睿宏实业有限公司", 0.92),
            make_candidate("94", "四川睿宏实业有限公司", 0.92),
        ],
    )

    result = await service.preview("把四川睿宏实业有限公司客户等级改成 A")

    assert result.state == "needs_target_selection"
    assert len(result.candidates) == 2
    assert "选择" in result.reply


@pytest.mark.asyncio
async def test_update_customer_with_no_candidate_asks_user_to_create_or_rename() -> None:
    service = make_service(
        {
            "action": "update_customer",
            "customer_name": "不存在客户",
            "fields": {"customer_level": "A"},
        },
        [],
    )

    result = await service.preview("把不存在客户客户等级改成 A")

    assert result.state == "need_more_info"
    assert "没找到" in result.reply


@pytest.mark.asyncio
async def test_create_customer_without_name_asks_for_required_field() -> None:
    service = make_service({"action": "create_customer", "fields": {"remark": "重点客户"}}, [])

    result = await service.preview("帮我新增一个重点客户")

    assert result.state == "need_more_info"
    assert result.missing_fields[0].field == "customer_name"


@pytest.mark.asyncio
async def test_create_customer_preview_prefers_java_customer_type_and_category_options() -> None:
    service = make_service_with_metadata(
        {
            "action": "create_customer",
            "customer_name": "测试智能科技有限公司",
            "phone": "13800138000",
        },
        [],
    )

    result = await service.preview("新增客户测试智能科技有限公司，电话 13800138000")

    assert result.preview["customerTypeId"] == "customer-type-java"
    assert result.state == "needs_confirmation"
    assert result.preview["customerTypeName"] == "CustomerTypeJava"
    assert result.preview["categoryId"] == "category-java"
    assert result.preview["categoryName"] == "EnterpriseCustomer"
    assert result.missing_fields == []


@pytest.mark.asyncio
async def test_create_customer_with_frontend_required_fields_needs_confirmation() -> None:
    service = make_service_with_metadata(
        {
            "action": "create_customer",
            "customer_name": "娴嬭瘯鏅鸿兘绉戞妧鏈夐檺鍏徃",
            "fields": {
                    "customerArea": "area-sw",
                    "industry": "industry-it",
                    "property": "property-private",
                    "groupCustomerId": "group-customer-cache",
                    "deptId": "dept-sales-1",
                    "customerOrg": "org-main",
                    "positioning": "position-core",
                    "customerRating": "customer-level-a",
            },
        },
        [],
    )

    result = await service.preview("鏂板瀹㈡埛娴嬭瘯鏅鸿兘绉戞妧鏈夐檺鍏徃")

    assert result.intent == "create_customer"
    assert result.state == "needs_confirmation"
    assert result.confirm_payload["operation"] == "create_customer"
    fields = result.confirm_payload["fields"]
    assert fields["customerName"] == "娴嬭瘯鏅鸿兘绉戞妧鏈夐檺鍏徃"
    assert fields["customerTypeId"] == "customer-type-java"
    assert fields["categoryId"] == "category-java"
    assert fields["customerArea"] == "area-sw"
    assert fields["positioning"] == "position-core"


@pytest.mark.asyncio
async def test_create_customer_preview_returns_frontend_dropdown_options() -> None:
    service = make_service_with_metadata(
        {
            "action": "create_customer",
            "customer_name": "西南选项科技有限公司",
            "fields": {
                "customerArea": "area-sw",
                "industry": "industry-it",
                "property": "property-private",
                "groupCustomerId": "group-customer-cache",
                "deptId": "dept-sales-1",
                "customerOrg": "org-main",
                "positioning": "position-core",
                "customerRating": "customer-level-a",
            },
        },
        [],
    )

    result = await service.preview("新增客户西南选项科技有限公司，客户评级A")

    assert result.state == "needs_confirmation"
    options = result.confirm_payload["options"]
    assert options["customerType"][0]["id"] == "customer-type-java"
    assert options["category"][0]["id"] == "category-java"
    assert options["industry"][0]["id"] == "industry-it"
    assert options["customerArea"][0]["id"] == "area-sw"
    assert options["property"][0]["id"] == "property-private"
    assert options["groupCustomerId"][0]["id"] == "group-customer-cache"
    assert options["deptId"][0]["id"] == "dept-sales-1"
    assert options["customerOrg"][0]["id"] == "org-main"
    assert options["positioning"][0]["id"] == "position-core"
    assert options["customerRating"][0]["id"] == "customer-level-a"


@pytest.mark.asyncio
async def test_explicit_followup_record_overrides_lead_purchase_context() -> None:
    service = CrmWorkflowService(
        llm_client=FakeWorkflowLLMClient(
            {
                "action": "create_lead",
                "customer_name": "正西智能",
                "contact_name": "陈总",
                "fields": {"company": "正西智能"},
            }
        ),
        resolution_repository=FakeResolutionRepositoryWithContacts(
            [make_candidate("2028651869467197440", "正西智能")],
            [
                {
                    "id": "contact-001",
                    "name": "陈总",
                    "customer_id": "2028651869467197440",
                    "customer_name": "正西智能",
                }
            ],
        ),
        lead_metadata_service=FakeLeadMetadataService(),
        current_user_service=FakeJavaCrmCurrentUserService(),
    )

    result = await service.preview(
        "今天拜访了正西智能陈总，聊了 ERP 采购计划，下周继续跟进，给它记一条跟进记录"
    )

    assert result.state == "needs_confirmation"
    assert result.intent == "create_followup"
    assert result.confirm_payload["operation"] == "create_followup"
    assert result.confirm_payload["targetId"] == "2028651869467197440"
    assert result.confirm_payload["fields"]["contactName"] == "陈总"
    assert result.confirm_payload["fields"]["contactsId"] == "contact-001"
    assert "ERP 采购计划" in result.confirm_payload["fields"]["followupContent"]


@pytest.mark.asyncio
async def test_visit_followup_context_without_lead_word_routes_to_followup() -> None:
    service = CrmWorkflowService(
        llm_client=FakeWorkflowLLMClient(
            {
                "action": "create_lead",
                "customer_name": "正西智能",
                "contact_name": "陈总",
                "fields": {"company": "正西智能"},
            }
        ),
        resolution_repository=FakeResolutionRepositoryWithContacts(
            [make_candidate("2028651869467197440", "正西智能")],
            [
                {
                    "id": "contact-001",
                    "name": "陈总",
                    "customer_id": "2028651869467197440",
                    "customer_name": "正西智能",
                }
            ],
        ),
        lead_metadata_service=FakeLeadMetadataService(),
        current_user_service=FakeJavaCrmCurrentUserService(),
    )

    result = await service.preview("今天拜访了正西智能陈总，聊了 ERP 采购计划，下周继续跟进")

    assert result.state == "needs_confirmation"
    assert result.intent == "create_followup"
    assert result.confirm_payload["operation"] == "create_followup"
    fields = result.confirm_payload["fields"]
    assert fields["customerId"] == "2028651869467197440"
    assert fields["customerName"] == "正西智能"
    assert fields["contactsId"] == "contact-001"
    assert fields["contactsName"] == "陈总"
    assert fields["name"] == "拜访客户"
    assert fields["followupWayName"] == "拜访"
    assert fields["relatedTypeName"] == "客户"
    assert fields["relationName"] == "正西智能"
    assert fields["businessTypeName"] == "客户"
    assert fields["remark"] == fields["followupContent"]


@pytest.mark.asyncio
async def test_create_followup_preview_returns_dropdown_options_and_current_user_default() -> None:
    service = CrmWorkflowService(
        llm_client=FakeWorkflowLLMClient(
            {
                "action": "create_followup",
                "customer_name": "正西智能",
                "contact_name": "陈总",
                "followup_content": "今天拜访陈总，聊了 ERP 采购计划",
            }
        ),
        resolution_repository=FakeResolutionRepositoryWithContacts(
            [make_candidate("2028651869467197440", "正西智能")],
            [
                {
                    "id": "contact-001",
                    "name": "陈总",
                    "customer_id": "2028651869467197440",
                    "customer_name": "正西智能",
                }
            ],
        ),
        lead_metadata_service=FakeLeadMetadataService(),
        current_user_service=FakeJavaCrmCurrentUserService(),
    )

    result = await service.preview("今天拜访了正西智能陈总，聊了 ERP 采购计划")

    assert result.state == "needs_confirmation"
    fields = result.confirm_payload["fields"]
    options = result.confirm_payload["options"]
    assert fields["followupWay"] == "followup-visit"
    assert fields["followupWayName"] == "拜访"
    assert fields["relatedType"] == "1976485249074241536"
    assert fields["relatedTypeName"] == "客户"
    assert fields["businessType"] == "business-customer"
    assert fields["businessTypeName"] == "客户"
    assert fields["principal"] == "user-100"
    assert fields["principalName"] == "邓源"
    assert fields["state"] == "state-processing"
    assert fields["stateName"] == "进行中"
    assert fields["contactsId"] == "contact-001"
    assert fields["contactsName"] == "陈总"
    assert options["contact"][0]["id"] == "contact-001"
    assert options["followupWay"][0]["id"] == "followup-visit"
    assert options["relatedType"][0]["id"] == "1976485249074241536"
    assert options["businessType"][0]["id"] == "business-customer"
    assert options["principal"][0]["id"] == "user-100"
    assert options["participant"][0]["id"] == "user-100"
    assert options["priority"][0]["id"] == "priority-normal"
    assert options["state"][0]["id"] == "state-processing"
    assert options["area"][0]["id"] == "area-sw"
    assert fields["displayFields"] == [
        "contactsId",
        "followupWay",
        "principal",
        "participant",
        "followupTime",
        "state",
        "priority",
        "area",
        "detailAddress",
        "followupContent",
        "remark",
    ]
    assert fields["requiredFields"] == [
        "contactsId",
        "followupWay",
        "principal",
        "followupTime",
        "state",
        "followupContent",
    ]
    assert "relatedType" not in fields["displayFields"]
    assert "relationName" not in fields["displayFields"]
    assert "businessType" not in fields["displayFields"]
    assert "customerName" not in fields["displayFields"]


@pytest.mark.asyncio
async def test_create_followup_preview_resolves_and_requires_contact_binding() -> None:
    repository = FakeResolutionRepositoryWithContacts(
        [make_candidate("customer-001", "正西智能")],
        [
            {
                "id": "contact-001",
                "name": "陈总",
                "customer_id": "customer-001",
                "customer_name": "正西智能",
                "cellphone_no": "13800138000",
            }
        ],
    )
    service = CrmWorkflowService(
        llm_client=FakeWorkflowLLMClient(
            {
                "action": "create_followup",
                "customer_name": "正西智能",
                "contact_name": "陈总",
                "followup_content": "今天拜访陈总，聊了 ERP 采购计划",
            }
        ),
        resolution_repository=repository,
        lead_metadata_service=FakeLeadMetadataService(),
        current_user_service=FakeJavaCrmCurrentUserService(),
    )

    result = await service.preview("今天拜访了正西智能陈总，聊了 ERP 采购计划")

    fields = result.confirm_payload["fields"]
    assert result.state == "needs_confirmation"
    assert repository.last_contact_query == {
        "name": "陈总",
        "customer_id": "customer-001",
        "phone": None,
        "limit": 10,
    }
    assert fields["contactsId"] == "contact-001"
    assert fields["contactsName"] == "陈总"
    assert fields["contactName"] == "陈总"
    assert fields["phone"] == "13800138000"
    assert "contactsId" in fields["requiredFields"]
    assert fields["displayFields"][:3] == ["contactsId", "followupWay", "principal"]
    assert result.missing_fields == []


@pytest.mark.asyncio
async def test_create_followup_preview_requires_contact_selection_when_contact_not_resolved() -> None:
    service = CrmWorkflowService(
        llm_client=FakeWorkflowLLMClient(
            {
                "action": "create_followup",
                "customer_name": "正西智能",
                "contact_name": "陈总",
                "followup_content": "今天拜访陈总，聊了 ERP 采购计划",
            }
        ),
        resolution_repository=FakeResolutionRepositoryWithContacts(
            [make_candidate("customer-001", "正西智能")],
            [],
        ),
        lead_metadata_service=FakeLeadMetadataService(),
        current_user_service=FakeJavaCrmCurrentUserService(),
    )

    result = await service.preview("今天拜访了正西智能陈总，聊了 ERP 采购计划")

    assert result.state == "need_more_info"
    assert {field.field for field in result.missing_fields} == {"contactsId"}
    fields = result.confirm_payload["fields"]
    assert fields["contactName"] == "陈总"
    assert fields["contactsName"] == "陈总"
    assert fields["contactsId"] == ""
    assert fields["contactResolutionState"] == "unresolved"


@pytest.mark.asyncio
async def test_create_followup_preview_lists_customer_contacts_when_contact_name_missing() -> None:
    repository = FakeResolutionRepositoryWithContacts(
        [make_candidate("customer-001", "正西智能")],
        [
            {
                "id": "contact-001",
                "name": "陈总",
                "customer_id": "customer-001",
                "customer_name": "正西智能",
            },
            {
                "id": "contact-002",
                "name": "王经理",
                "customer_id": "customer-001",
                "customer_name": "正西智能",
            },
        ],
    )
    service = CrmWorkflowService(
        llm_client=FakeWorkflowLLMClient(
            {
                "action": "create_followup",
                "customer_name": "正西智能",
                "followup_content": "今天沟通了 ERP 采购计划，下周继续跟进",
            }
        ),
        resolution_repository=repository,
        lead_metadata_service=FakeLeadMetadataService(),
        current_user_service=FakeJavaCrmCurrentUserService(),
    )

    result = await service.preview("给正西智能新增跟进记录，今天沟通了 ERP 采购计划")

    assert result.state == "need_more_info"
    assert {field.field for field in result.missing_fields} == {"contactsId"}
    assert repository.last_contact_query == {
        "name": None,
        "customer_id": "customer-001",
        "phone": None,
        "limit": 10,
    }
    fields = result.confirm_payload["fields"]
    options = result.confirm_payload["options"]
    assert fields["contactsId"] == ""
    assert fields["contactResolutionState"] == "unresolved"
    assert options["contact"] == [
        {"id": "contact-001", "label": "陈总", "value": "contact-001"},
        {"id": "contact-002", "label": "王经理", "value": "contact-002"},
    ]


@pytest.mark.asyncio
async def test_create_followup_preview_falls_back_to_customer_contacts_when_named_contact_not_found() -> None:
    permission_resolver = FakePermissionCustomerResolver(
        [make_candidate("customer-001", "正西智能")],
        contacts=[
            {
                "id": "contact-001",
                "name": "陈总",
                "customer_id": "customer-001",
                "customer_name": "正西智能",
            },
            {
                "id": "contact-002",
                "name": "王经理",
                "customer_id": "customer-001",
                "customer_name": "正西智能",
            },
        ],
    )
    service = CrmWorkflowService(
        llm_client=FakeWorkflowLLMClient(
            {
                "action": "create_followup",
                "customer_name": "正西智能",
                "contact_name": "李总",
                "followup_content": "今天沟通了 ERP 采购计划，下周继续跟进",
            }
        ),
        resolution_repository=FakeResolutionRepositoryWithContacts(
            [make_candidate("db-customer-001", "本地旧客户")],
            [],
        ),
        lead_metadata_service=FakeLeadMetadataService(),
        current_user_service=FakeJavaCrmCurrentUserService(),
        permission_customer_resolver=permission_resolver,
    )

    result = await service.preview("给正西智能李总新增跟进记录，今天沟通了 ERP 采购计划")

    assert result.state == "need_more_info"
    fields = result.confirm_payload["fields"]
    options = result.confirm_payload["options"]
    assert fields["customerId"] == "customer-001"
    assert fields["contactsId"] == ""
    assert fields["contactResolutionState"] == "unresolved"
    assert options["contact"] == [
        {"id": "contact-001", "label": "陈总", "value": "contact-001"},
        {"id": "contact-002", "label": "王经理", "value": "contact-002"},
    ]
    assert permission_resolver.contact_queries == [
        {"name": "李总", "customer_id": "customer-001", "phone": None, "limit": 10},
        {"name": None, "customer_id": "customer-001", "phone": None, "limit": 10},
    ]


def test_workflow_preview_endpoint_returns_candidates() -> None:
    app = create_app()
    service = make_service(
        {
            "action": "update_customer",
            "customer_name": "众信通用",
            "fields": {"customer_level": "A"},
        },
        [make_candidate("2028667806895456256", "众信通用")],
    )
    app.dependency_overrides[get_crm_workflow_service] = lambda: service
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/workflow/preview",
        json={"text": "把众信通用的客户等级改成 A"},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["state"] == "needs_confirmation"
    assert body["data"]["targetId"] == "2028667806895456256"


@pytest.mark.asyncio
async def test_create_contact_preview_resolves_customer_and_metadata_options() -> None:
    service = make_contact_service(
        {
            "action": "create_contact",
            "customer_name": "正西智能",
            "contact_name": "陈总",
            "phone": "13800138000",
            "fields": {
                "job": "采购负责人",
                "department": "采购部",
                "title": "先生",
                "role": "公司成员",
                "email": "chen@example.com",
                "area": "西南大区",
                "address": "高新区天府大道",
                "remark": "负责 ERP 采购",
            },
        },
        [make_candidate("customer-001", "正西智能")],
    )

    result = await service.preview("给正西智能新增联系人陈总，手机 13800138000，采购负责人")

    assert result.state == "needs_confirmation"
    assert result.intent == "create_contact"
    assert result.action == "prepare_contact_create"
    assert result.confirm_payload["operation"] == "create_contact"
    assert result.confirm_payload["workflowId"].startswith("wf_")
    assert result.confirm_payload["metadataVersion"] == "2026-05-11T16:00:00"
    fields = result.confirm_payload["fields"]
    assert fields["customerId"] == "customer-001"
    assert fields["customerName"] == "正西智能"
    assert fields["type"] == "contact-type-main"
    assert fields["typeName"] == "主要联系人"
    assert fields["name"] == "陈总"
    assert fields["phone"] == "13800138000"
    assert fields["role"] == "role-member"
    assert fields["roleName"] == "公司成员"
    assert fields["userId"] == "user-100"
    assert fields["userName"] == "邓源"
    assert fields["deptId"] == "dept-sales-1"
    assert fields["deptName"] == "销售一部"
    assert fields["orgId"] == "org-main"
    assert fields["orgName"] == "成都四平软件有限公司"
    assert fields["title"] == "title-mr"
    assert fields["area"] == "area-sw"
    assert result.confirm_payload["options"]["contactType"][0]["label"] == "主要联系人"
    assert result.confirm_payload["options"]["role"][0]["label"] == "公司成员"
    assert result.confirm_payload["options"]["owner"] == [
        {"id": "user-100", "label": "邓源", "value": "user-100"},
        {"id": "user-101", "label": "李销售", "value": "user-101"},
    ]
    assert result.missing_fields == []


@pytest.mark.asyncio
async def test_create_contact_preview_prefers_permission_customer_resolver() -> None:
    db_repository = FakeResolutionRepository([make_candidate("db-001", "Hidden Customer")])
    permission_resolver = FakePermissionCustomerResolver(
        [make_candidate("permission-001", "Allowed Customer")]
    )
    service = CrmWorkflowService(
        llm_client=FakeWorkflowLLMClient(
            {
                "action": "create_contact",
                "customer_name": "Allowed Customer",
                "contact_name": "Alice",
                "phone": "13800138000",
            }
        ),
        resolution_repository=db_repository,
        lead_metadata_service=FakeLeadMetadataService(),
        current_user_service=FakeJavaCrmCurrentUserService(),
        permission_customer_resolver=permission_resolver,
    )

    result = await service.preview("Add Alice to Allowed Customer, phone 13800138000")

    assert result.state == "needs_confirmation"
    assert result.confirm_payload["fields"]["customerId"] == "permission-001"
    assert result.confirm_payload["fields"]["customerName"] == "Allowed Customer"
    assert permission_resolver.last_hint == CustomerSearchHint(
        name="Allowed Customer",
        phone="13800138000",
    )
    assert db_repository.last_hint is None


@pytest.mark.asyncio
async def test_create_contact_preview_defaults_to_permission_customer_options_when_named_customer_missing() -> None:
    permission_resolver = FakePermissionCustomerResolver(
        [],
        [
            make_candidate("permission-001", "成都四平软件有限公司"),
            make_candidate("permission-002", "四平"),
        ],
    )
    service = make_contact_service(
        {
            "action": "create_contact",
            "customer_name": "正西智能",
            "contact_name": "李明",
            "phone": "13900001122",
            "fields": {
                "role": "公司成员",
            },
        },
        [],
        permission_customer_resolver=permission_resolver,
    )

    result = await service.preview("给正西智能新增联系人李明，手机 13900001122")

    assert result.state == "needs_confirmation"
    fields = result.confirm_payload["fields"]
    options = result.confirm_payload["options"]
    assert fields["customerId"] == "permission-001"
    assert fields["customerName"] == "成都四平软件有限公司"
    assert options["customer"] == [
        {"id": "permission-001", "label": "成都四平软件有限公司", "value": "permission-001"},
        {"id": "permission-002", "label": "四平", "value": "permission-002"},
    ]
    assert result.missing_fields == []
    assert permission_resolver.hints == [
        CustomerSearchHint(name="正西智能", phone="13900001122"),
        CustomerSearchHint(name=None, phone=None),
    ]


def test_create_contact_preview_with_missing_customer_still_returns_draft_card() -> None:
    permission_resolver = FakePermissionCustomerResolver(
        [],
        [
            make_candidate("permission-001", "Allowed Customer"),
            make_candidate("permission-002", "Second Customer"),
        ],
    )
    service = make_contact_service(
        {
            "action": "create_contact",
            "contact_name": "Huang Jun",
            "phone": "18933335555",
        },
        [],
        permission_customer_resolver=permission_resolver,
    )

    result = asyncio.run(service.preview("新增一个联系人 Huang Jun 18933335555"))

    assert result.state == "need_more_info"
    assert result.confirm_payload["operation"] == "create_contact"
    assert result.confirm_payload["workflowId"].startswith("wf_")
    fields = result.confirm_payload["fields"]
    options = result.confirm_payload["options"]
    assert fields["name"] == "Huang Jun"
    assert fields["phone"] == "18933335555"
    assert fields["customerId"] == "permission-001"
    assert fields["customerName"] == "Allowed Customer"
    assert options["customer"] == [
        {"id": "permission-001", "label": "Allowed Customer", "value": "permission-001"},
        {"id": "permission-002", "label": "Second Customer", "value": "permission-002"},
    ]
    assert result.missing_fields == []


def test_contact_preview_keeps_current_java_crm_owner_when_owner_options_differ() -> None:
    service = make_contact_service(
        {
            "action": "create_contact",
            "customer_name": "Allowed Customer",
            "contact_name": "Huang Jun",
            "phone": "18933335555",
        },
        [make_candidate("permission-001", "Allowed Customer")],
    )

    result = asyncio.run(service.preview("给 Allowed Customer 新增联系人 Huang Jun 18933335555"))

    fields = result.confirm_payload["fields"]
    assert fields["userId"] == "user-100"
    assert fields["userName"] == "邓源"


def test_contact_preview_awaits_async_current_java_crm_user() -> None:
    service = CrmWorkflowService(
        llm_client=FakeWorkflowLLMClient(
            {
                "action": "create_contact",
                "customer_name": "Allowed Customer",
                "contact_name": "Huang Jun",
                "phone": "18933335555",
            }
        ),
        resolution_repository=FakeResolutionRepository([make_candidate("permission-001", "Allowed Customer")]),
        lead_metadata_service=FakeLeadMetadataService(),
        current_user_service=FakeAsyncJavaCrmCurrentUserService(),
    )

    result = asyncio.run(service.preview("给 Allowed Customer 新增联系人 Huang Jun 18933335555"))

    fields = result.confirm_payload["fields"]
    assert fields["userId"] == "1923203345848819712"
    assert fields["userName"] == "邓媛"
    assert fields["orgId"] == "1111ok5499d5403f924249dbf035b188"
    assert fields["deptId"] == "1924355654312026112"
    assert fields["deptName"] == "西南片区"


@pytest.mark.asyncio
async def test_create_lead_preview_matches_required_options() -> None:
    service = make_lead_service(
        {
            "action": "create_lead",
            "contact_name": "熊熊哥",
            "fields": {
                "company": "北京新大陆科技有限公司",
                "source": "市场活动",
                "market_activity_type": "展会",
                "level": "B",
                "busi_type": "设备销售",
                "busi_line": "系统",
                "their_pool": "测试线索组",
                "leads_their_group": "西南区",
                "remark": "已加微信",
            },
        }
    )

    result = await service.preview(
        "新增线索，北京新大陆科技有限公司，熊熊哥，来源市场活动展会，B级"
    )

    assert result.state == "needs_confirmation"
    assert result.intent == "create_lead"
    assert result.confirm_payload["operation"] == "create_lead"
    assert result.confirm_payload["workflowId"].startswith("wf_")
    assert result.confirm_payload["metadataVersion"] == "2026-05-11T16:00:00"
    fields = result.confirm_payload["fields"]
    assert fields["company"] == "北京新大陆科技有限公司"
    assert fields["name"] == "熊熊哥"
    assert fields["source"] == "source-market"
    assert fields["sourceName"] == "市场活动"
    assert fields["marketActivityType"] == "activity-expo"
    assert fields["level"] == "level-b"
    assert fields["busiType"] == "busi-device"
    assert fields["busiLine"] == "line-system"
    assert fields["theirPool"] == "pool-test"
    assert fields["leadsTheirGroup"] == "dept-sales-1"
    assert fields["userId"] == "user-100"
    assert fields["userName"] == "邓源"
    assert result.missing_fields == []


@pytest.mark.asyncio
async def test_create_lead_preview_returns_missing_fields_when_required_values_absent() -> None:
    service = make_lead_service(
        {
            "action": "create_lead",
            "fields": {
                "company": "北京新大陆科技有限公司",
                "source": "网络营销",
            },
        }
    )

    result = await service.preview("新增线索，北京新大陆科技有限公司，来源网络营销")

    assert result.state == "need_more_info"
    missing = {field.field for field in result.missing_fields}
    assert "name" in missing
    fields = result.confirm_payload["fields"]
    assert fields["theirPool"] == "pool-test"
    assert fields["theirPoolName"] == "测试线索组（勿动）"
    assert fields["leadsTheirGroup"] == "dept-sales-1"
    assert fields["leadsTheirGroupName"] == "销售一部"
    assert fields["leadsOrg"] == "org-main"
    assert fields["leadsOrgName"] == "成都四平软件有限公司"
    department_labels = [
        item["label"] for item in result.confirm_payload["options"]["leadsTheirGroup"]
    ]
    assert "成都四平软件有限公司" not in department_labels
    assert result.confirm_payload["fields"]["onlineChannel"] == "online-official"
    assert result.confirm_payload["fields"]["onlineChannelName"] == "官网"
    assert result.confirm_payload["fields"]["level"] == "level-b"
    assert result.confirm_payload["operation"] == "create_lead"
    assert result.confirm_payload["options"]["onlineChannel"][0]["label"] == "官网"


@pytest.mark.asyncio
async def test_create_lead_preview_defaults_required_options_when_hint_is_unknown() -> None:
    service = make_lead_service(
        {
            "action": "create_lead",
            "contact_name": "李总",
            "fields": {
                "company": "成都默认选项测试有限公司",
                "source": "不确定来源",
                "level": "未知等级",
                "busi_type": "未知业务类别",
                "busi_line": "未知业务线",
            },
        }
    )

    result = await service.preview("新增线索，成都默认选项测试有限公司，联系人李总")

    assert result.state == "needs_confirmation"
    fields = result.confirm_payload["fields"]
    assert fields["type"] == "lead-type-default"
    assert fields["typeName"] == "默认类型"
    assert fields["source"] == "source-market"
    assert fields["sourceName"] == "市场活动"
    assert fields["marketActivityType"] == "activity-expo"
    assert fields["marketActivityTypeName"] == "展会"
    assert fields["level"] == "level-b"
    assert fields["levelName"] == "B"
    assert fields["busiType"] == "busi-device"
    assert fields["busiTypeName"] == "设备销售"
    assert fields["busiLine"] == "line-system"
    assert fields["busiLineName"] == "系统"
    assert fields["theirPool"] == "pool-test"
    assert fields["leadsTheirGroup"] == "dept-sales-1"
    assert fields["leadsOrg"] == "org-main"
    assert result.missing_fields == []


@pytest.mark.asyncio
async def test_create_lead_preview_maps_exhibition_to_market_activity() -> None:
    service = make_lead_service(
        {
            "action": "create_lead",
            "contact_name": "王总",
            "fields": {
                "company": "北京西南时代科技有限公司",
                "source": "西博城展销会",
            },
        }
    )

    result = await service.preview(
        "新增一条线索，北京西南时代科技有限公司联系人是王总，是在西博城展销会上认识的。"
    )

    fields = result.confirm_payload["fields"]
    assert fields["source"] == "source-market"
    assert fields["sourceName"] == "市场活动"
    assert fields["marketActivityType"] == "activity-expo"
    assert fields["marketActivityTypeName"] == "展会"


@pytest.mark.asyncio
async def test_create_lead_preview_uses_contact_name_from_fields() -> None:
    service = make_lead_service(
        {
            "action": "create_lead",
            "fields": {
                "company": "北京新大陆时代科技有限公司",
                "contact_name": "王总",
                "source": "西博城展销会",
            },
        }
    )

    result = await service.preview(
        "今天拜访北京新大陆时代科技有限公司，联系人是王总，在西博城展销会上认识。"
    )

    fields = result.confirm_payload["fields"]
    assert fields["company"] == "北京新大陆时代科技有限公司"
    assert fields["name"] == "王总"


@pytest.mark.asyncio
async def test_patch_lead_create_keeps_draft_and_updates_online_channel() -> None:
    service = make_lead_service(
        {
            "fields": {
                "source": "网络营销",
                "online_channel": "抖音",
            }
        }
    )
    current_fields = {
        "company": "北京新大陆时代科技有限公司",
        "name": "王总",
        "source": "source-market",
        "sourceName": "市场活动",
        "marketActivityType": "activity-expo",
        "marketActivityTypeName": "展会",
        "type": "lead-type-default",
        "level": "level-b",
        "busiType": "busi-device",
        "busiLine": "line-system",
        "theirPool": "pool-test",
        "leadsTheirGroup": "dept-sw",
    }

    result = await service.patch_lead_create(
        current_fields,
        "不是，我想说上一句，来源改成网络营销，渠道改成抖音",
    )

    fields = result.confirm_payload["fields"]
    assert fields["company"] == "北京新大陆时代科技有限公司"
    assert fields["name"] == "王总"
    assert fields["sourceName"] == "网络营销"
    assert fields["onlineChannel"] == "online-douyin"
    assert fields["onlineChannelName"] == "抖音"
    assert fields["marketActivityType"] == ""
    assert fields["marketActivityTypeName"] == ""
