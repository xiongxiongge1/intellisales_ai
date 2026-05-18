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
        return {"meta": {"success": True}, "id": "java-customer-1", "data": payload["name"]}


class FakeMetadataRepository:
    def next_customer_unique_code(self) -> str:
        return "20260509-000725"

    def get_customer_type(self, type_id: str) -> CrmOption | None:
        if type_id == "type-1":
            return CrmOption(id="type-1", name="企业客户类型")
        return None

    def get_customer_category(self, category_id: str) -> CrmOption | None:
        if category_id == "category-1":
            return CrmOption(id="category-1", name="企业客户")
        return None

    def customer_group_exists(self, group_id: str) -> bool:
        return group_id == "group-1"


def make_service(java_client: FakeJavaCrmCustomerClient) -> CrmCustomerWriteService:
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
        java_crm_client=java_client,
    )


def test_confirm_customer_create_calls_java_crm_with_frontend_required_fields() -> None:
    java_client = FakeJavaCrmCustomerClient()
    service = make_service(java_client)
    request = CrmCustomerCreateConfirmRequest.model_validate(
        {
            "fields": {
                "customerName": "测试智能科技有限公司",
                "customerTypeId": "type-1",
                "categoryId": "category-1",
                "customerArea": "area-east",
                "industry": "software",
                "property": "private",
                "groupCustomerId": "group-1",
                "deptId": "dept-1",
                "customerOrg": "org-1",
                "positioning": "重点",
                "customerRating": "A",
            },
            "operatorId": "dev-sales-user",
        }
    )

    result = asyncio.run(service.confirm_customer_create(request))

    assert result.customer_id == "java-customer-1"
    assert java_client.last_payload is not None
    assert java_client.last_payload["name"] == "测试智能科技有限公司"
    assert java_client.last_payload["type"] == "type-1"
    assert java_client.last_payload["categoryId"] == "category-1"
    assert java_client.last_payload["groupCustomerId"] == "group-1"
    assert java_client.last_payload["customerArea"] == "area-east"
    assert java_client.last_payload["industry"] == "software"
    assert java_client.last_payload["positioning"] == "重点"
    assert java_client.last_payload["customerRating"] == "A"


def test_confirm_customer_create_rejects_invalid_customer_group() -> None:
    service = make_service(FakeJavaCrmCustomerClient())
    request = CrmCustomerCreateConfirmRequest.model_validate(
        {
            "fields": {
                "customerName": "上海XX科技",
                "customerTypeId": "type-1",
                "categoryId": "category-1",
                "customerArea": "华东",
                "industry": "软件",
                "property": "民营",
                "groupCustomerId": "2",
                "deptId": "2",
                "customerOrg": "2",
                "positioning": "重点",
                "customerRating": "A",
            }
        }
    )

    with pytest.raises(ValueError, match="所属公海/客户组"):
        asyncio.run(service.confirm_customer_create(request))


def test_confirm_customer_create_rejects_invalid_type() -> None:
    service = make_service(FakeJavaCrmCustomerClient())
    request = CrmCustomerCreateConfirmRequest.model_validate(
        {
            "fields": {
                "customerName": "测试客户",
                "customerTypeId": "bad-type",
                "categoryId": "category-1",
                "customerArea": "华东",
                "industry": "软件",
                "property": "民营",
                "groupCustomerId": "group-1",
                "deptId": "dept-1",
                "customerOrg": "org-1",
                "positioning": "重点",
                "customerRating": "A",
            }
        }
    )

    with pytest.raises(ValueError, match="客户类型必须从前端下拉选择"):
        asyncio.run(service.confirm_customer_create(request))
