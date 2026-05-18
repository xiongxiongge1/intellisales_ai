import pytest

from app.repositories.crm_resolution_repository import CustomerSearchHint
from app.services.java_crm_customer_resolution_service import JavaCrmPermissionCustomerResolver


@pytest.mark.asyncio
async def test_permission_customer_resolver_lists_visible_customers_without_keyword() -> None:
    calls: list[dict] = []

    class FakePermissionCustomerClient:
        async def list_permission_customers(self, **kwargs) -> dict:
            calls.append(kwargs)
            return {
                "data": {
                    "records": [
                        {"id": "customer-001", "name": "Chengdu Siping Software"},
                        {"id": "customer-002", "name": "Siping"},
                    ]
                }
            }

    resolver = JavaCrmPermissionCustomerResolver(FakePermissionCustomerClient())

    result = await resolver.resolve_customer(CustomerSearchHint(), limit=10)

    assert calls == [{"keyword": None, "current": 1, "size": 20}]
    assert [candidate.id for candidate in result] == ["customer-001", "customer-002"]


@pytest.mark.asyncio
async def test_permission_customer_resolver_resolves_contacts_from_common_get_api() -> None:
    """联系人下拉候选应优先走原 CRM searchInput common 接口。"""
    common_calls: list[dict] = []
    page_calls: list[dict] = []

    class FakePermissionCustomerClient:
        async def list_permission_customers(self, **kwargs) -> dict:
            return {"data": {"records": []}}

        async def list_contacts_page(self, **kwargs) -> dict:
            page_calls.append(kwargs)
            return {"data": {"records": []}}

        async def search_common_api(
            self,
            busi_unit_id: str,
            payload: dict | None = None,
            *,
            current: int = 1,
            size: int = 20,
        ) -> dict:
            common_calls.append(
                {
                    "busi_unit_id": busi_unit_id,
                    "payload": payload,
                    "current": current,
                    "size": size,
                }
            )
            return {
                "data": {
                    "records": [
                        {
                            "id": "contact-001",
                            "name": "陈总",
                            "customerId": "customer-001",
                            "customerName": "正西智能",
                            "cellphoneNo": "13800138000",
                            "telephone": "028-12345678",
                            "position": "采购负责人",
                        }
                    ]
                }
            }

    resolver = JavaCrmPermissionCustomerResolver(FakePermissionCustomerClient())

    result = await resolver.resolve_contact(
        "陈总",
        customer_id="customer-001",
        phone="13800138000",
        limit=10,
    )

    assert common_calls == [
        {
            "busi_unit_id": "373f33c04e83315738bfb64829efb3a6",
            "payload": {
                "name": "陈总",
                "contactName": "陈总",
                "keyword": "陈总",
                "customerId": "customer-001",
                "cellphoneNo": "13800138000",
                "phone": "13800138000",
            },
            "current": 1,
            "size": 20,
        }
    ]
    assert page_calls == []
    assert result == [
        {
            "id": "contact-001",
            "name": "陈总",
            "customer_id": "customer-001",
            "customer_name": "正西智能",
            "cellphone_no": "13800138000",
            "telephone": "028-12345678",
            "position": "采购负责人",
            "raw": {
                "id": "contact-001",
                "name": "陈总",
                "customerId": "customer-001",
                "customerName": "正西智能",
                "cellphoneNo": "13800138000",
                "telephone": "028-12345678",
                "position": "采购负责人",
            },
        }
    ]


@pytest.mark.asyncio
async def test_permission_customer_resolver_falls_back_to_contacts_page_when_common_api_fails() -> None:
    """common 接口异常时不能让预览整体失败，应退回联系人分页接口。"""
    page_calls: list[dict] = []

    class FakePermissionCustomerClient:
        async def list_permission_customers(self, **kwargs) -> dict:
            return {"data": {"records": []}}

        async def list_contacts_page(self, **kwargs) -> dict:
            page_calls.append(kwargs)
            return {
                "data": {
                    "records": [
                        {
                            "contactId": "contact-002",
                            "contactName": "王经理",
                            "customerId": "customer-001",
                        }
                    ]
                }
            }

        async def search_common_api(
            self,
            busi_unit_id: str,
            payload: dict | None = None,
            *,
            current: int = 1,
            size: int = 20,
        ) -> dict:
            raise RuntimeError("Request method 'POST' is not supported")

    resolver = JavaCrmPermissionCustomerResolver(FakePermissionCustomerClient())

    result = await resolver.resolve_contact("王经理", customer_id="customer-001", limit=5)

    assert page_calls == [
        {
            "customer_id": "customer-001",
            "name": "王经理",
            "cellphone_no": None,
            "current": 1,
            "size": 20,
        }
    ]
    assert result[0]["id"] == "contact-002"
    assert result[0]["name"] == "王经理"
