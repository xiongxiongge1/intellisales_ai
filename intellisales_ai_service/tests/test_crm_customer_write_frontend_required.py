import asyncio

import pytest

from app.repositories.crm_metadata_repository import CrmOption
from app.schemas.crm_customer_write import CrmCustomerCreateConfirmRequest
from app.services.crm_customer_write_service import (
    CrmCustomerWriteDefaults,
    CrmCustomerWriteService,
)


class FixedSnowflakeGenerator:
    def next_id(self) -> str:
        return "unused-local-id"


class FakeCustomerMutationRepository:
    pass


class FakeJavaCrmCustomerClient:
    def __init__(self) -> None:
        self.last_payload: dict | None = None

    async def create_customer(self, payload: dict) -> dict:
        self.last_payload = payload
        return {"meta": {"success": True}, "id": "java-customer-2", "data": payload["name"]}


class FakeMetadataRepository:
    def next_customer_unique_code(self) -> str:
        return "20260514-000001"

    def get_customer_type(self, type_id: str) -> CrmOption | None:
        if type_id == "type-1":
            return CrmOption(id=type_id, name="企业客户类型")
        return None

    def get_customer_category(self, category_id: str) -> CrmOption | None:
        if category_id == "category-1":
            return CrmOption(id=category_id, name="企业客户")
        return None

    def customer_group_exists(self, group_id: str) -> bool:
        return group_id == "group-1"


class FakeLeadMetadataService:
    def get_all(self) -> dict:
        return {
            "groups": {
                "customer_type": {
                    "items": [
                        {"id": "java-type-1", "label": "客户默认类型"},
                        {"id": "1970416548243935232", "label": "企业"},
                    ]
                },
                "customer_category": {"items": [{"id": "java-category-1", "label": "一级客户"}]},
                "customer_area": {"items": [{"id": "java-area-1", "label": "国内"}]},
                "industry": {"items": [{"id": "java-industry-1", "label": "软件"}]},
                "customer_property": {"items": [{"id": "java-property-1", "label": "民营"}]},
                "customer_groups": {"items": [{"id": "java-group-1", "label": "客户分组测试05"}]},
                "org_departments": {"items": [{"id": "java-dept-1", "label": "西南生产基地"}]},
                "lead_orgs": {"items": [{"id": "java-org-1", "label": "绵阳中创慧科科技有限公司"}]},
                "customer_positioning": {"items": [{"id": "java-position-1", "label": "集团大客户"}]},
                "customer_level": {"items": [{"id": "java-level-1", "label": "重点客户"}]},
            }
        }


def make_service(
    java_client: FakeJavaCrmCustomerClient,
    lead_metadata_service: object | None = None,
) -> CrmCustomerWriteService:
    return CrmCustomerWriteService(
        repository=FakeCustomerMutationRepository(),
        metadata_repository=FakeMetadataRepository(),
        id_generator=FixedSnowflakeGenerator(),
        defaults=CrmCustomerWriteDefaults(
            owner_id="owner-default",
            org_id="org-default",
            dept_id="dept-default",
            group_customer_id="group-default",
            create_by="system-default",
            state="state-default",
            audit_state=1,
        ),
        lead_metadata_service=lead_metadata_service,
        java_crm_client=java_client,
    )


def test_confirm_customer_create_requires_frontend_required_fields() -> None:
    service = make_service(FakeJavaCrmCustomerClient())
    request = CrmCustomerCreateConfirmRequest.model_validate(
        {
            "fields": {
                "customerName": "测试智能科技有限公司",
                "customerTypeId": "type-1",
                "categoryId": "category-1",
                "property": "重点客户",
            }
        }
    )

    with pytest.raises(ValueError, match="客户区域"):
        asyncio.run(service.confirm_customer_create(request))


def test_confirm_customer_create_accepts_frontend_aliases_and_required_ids() -> None:
    java_client = FakeJavaCrmCustomerClient()
    service = make_service(java_client)
    request = CrmCustomerCreateConfirmRequest.model_validate(
        {
            "fields": {
                "name": "测试智能科技有限公司",
                "type": "type-1",
                "categoryId": "category-1",
                "cellphoneNo": "13800138000",
                "customerArea": "area-1",
                "industry": "industry-1",
                "property": "重点客户",
                "groupCustomerId": "group-1",
                "deptId": "dept-1",
                "customerOrg": "org-1",
                "positioning": "position-1",
                "customerRating": "A",
            },
            "operatorId": "dev-sales-user",
        }
    )

    result = asyncio.run(service.confirm_customer_create(request))

    assert result.created is True
    assert java_client.last_payload is not None
    assert java_client.last_payload["name"] == "测试智能科技有限公司"
    assert java_client.last_payload["type"] == "type-1"
    assert java_client.last_payload["cellphoneNo"] == "13800138000"
    assert java_client.last_payload["groupCustomerId"] == "group-1"
    assert java_client.last_payload["deptId"] == "dept-1"
    assert java_client.last_payload["customerOrg"] == "org-1"
    assert java_client.last_payload["customerRating"] == "A"


def test_confirm_customer_create_accepts_java_frontend_option_ids_from_cache() -> None:
    java_client = FakeJavaCrmCustomerClient()
    service = make_service(java_client, FakeLeadMetadataService())
    request = CrmCustomerCreateConfirmRequest.model_validate(
        {
            "fields": {
                "customerName": "测试前端选项科技有限公司",
                "customerTypeId": "java-type-1",
                "categoryId": "java-category-1",
                "customerArea": "java-area-1",
                "industry": "java-industry-1",
                "property": "java-property-1",
                "groupCustomerId": "java-group-1",
                "deptId": "java-dept-1",
                "customerOrg": "java-org-1",
                "positioning": "java-position-1",
                "customerRating": "A",
            },
            "operatorId": "dev-sales-user",
        }
    )

    result = asyncio.run(service.confirm_customer_create(request))

    assert result.created is True
    assert java_client.last_payload is not None
    assert java_client.last_payload["categoryId"] == "java-category-1"
    assert java_client.last_payload["property"] == "java-property-1"
    assert java_client.last_payload["groupCustomerId"] == "java-group-1"


def test_confirm_customer_create_does_not_require_uniform_credit_code_for_enterprise_type() -> None:
    java_client = FakeJavaCrmCustomerClient()
    service = make_service(java_client, FakeLeadMetadataService())
    request = CrmCustomerCreateConfirmRequest.model_validate(
        {
            "fields": {
                "customerName": "测试企业类型科技有限公司",
                "customerTypeId": "1970416548243935232",
                "categoryId": "java-category-1",
                "customerArea": "java-area-1",
                "industry": "java-industry-1",
                "property": "java-property-1",
                "groupCustomerId": "java-group-1",
                "deptId": "java-dept-1",
                "customerOrg": "java-org-1",
                "positioning": "java-position-1",
                "customerRating": "A",
            },
            "operatorId": "dev-sales-user",
        }
    )

    result = asyncio.run(service.confirm_customer_create(request))

    assert result.created is True
    assert java_client.last_payload is not None
    assert java_client.last_payload["uniformCreditCode"] == ""


def test_confirm_customer_create_rejects_category_label_when_cache_has_options() -> None:
    service = make_service(FakeJavaCrmCustomerClient(), FakeLeadMetadataService())
    request = CrmCustomerCreateConfirmRequest.model_validate(
        {
            "fields": {
                "customerName": "测试前端选项科技有限公司",
                "customerTypeId": "java-type-1",
                "categoryId": "一级客户",
                "customerArea": "java-area-1",
                "industry": "java-industry-1",
                "property": "java-property-1",
                "groupCustomerId": "java-group-1",
                "deptId": "java-dept-1",
                "customerOrg": "java-org-1",
                "positioning": "java-position-1",
                "customerRating": "A",
            }
        }
    )

    with pytest.raises(ValueError, match="客户分类必须从前端下拉选择"):
        asyncio.run(service.confirm_customer_create(request))
