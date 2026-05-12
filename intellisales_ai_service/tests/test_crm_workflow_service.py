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
                        {"id": "org-main", "label": "成都四平软件有限公司", "value": "org-main"},
                        {"id": "dept-sw", "label": "西南区", "value": "dept-sw"},
                    ]
                },
                "title": {"items": [{"id": "title-mr", "label": "先生", "value": "title-mr"}]},
                "industry": {
                    "items": [{"id": "industry-it", "label": "软件", "value": "industry-it"}]
                },
                "classification": {
                    "items": [{"id": "class-normal", "label": "普通", "value": "class-normal"}]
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
    )


def make_lead_service(payload: dict) -> CrmWorkflowService:
    return CrmWorkflowService(
        llm_client=FakeWorkflowLLMClient(payload),
        resolution_repository=FakeResolutionRepository([]),
        lead_metadata_service=FakeLeadMetadataService(),
        current_user_service=FakeJavaCrmCurrentUserService(),
    )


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
async def test_create_customer_preview_includes_customer_type_and_category_defaults() -> None:
    service = make_service_with_metadata(
        {
            "action": "create_customer",
            "customer_name": "测试智能科技有限公司",
            "phone": "13800138000",
        },
        [],
    )

    result = await service.preview("新增客户测试智能科技有限公司，电话 13800138000")

    assert result.state == "needs_confirmation"
    assert result.preview["customerTypeId"] == "type-default"
    assert result.preview["customerTypeName"] == "客户默认类型"
    assert result.preview["categoryId"] == "category-enterprise"
    assert result.preview["categoryName"] == "企业客户"
    assert result.confirm_payload["fields"]["customerTypeId"] == "type-default"
    assert result.confirm_payload["fields"]["categoryId"] == "category-enterprise"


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
    assert fields["leadsTheirGroup"] == "dept-sw"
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
    assert "leadsTheirGroup" in missing
    assert "onlineChannel" in missing
    assert result.confirm_payload["fields"]["onlineChannel"] == ""
    assert result.confirm_payload["fields"]["level"] == "level-b"
    assert result.confirm_payload["operation"] == "create_lead"
    assert result.confirm_payload["options"]["onlineChannel"][0]["label"] == "官网"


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
