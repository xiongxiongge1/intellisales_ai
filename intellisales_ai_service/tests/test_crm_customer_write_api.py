from fastapi.testclient import TestClient

from app.api.v1.crm_customer_write import get_crm_customer_write_service
from app.main import create_app
from app.schemas.crm_customer_write import CrmCustomerCreateResult


class FakeCustomerWriteService:
    """替换真实写库服务，只验证 API 层路由、入参和出参包装。"""

    async def confirm_customer_create(self, request):
        return CrmCustomerCreateResult(
            customerId="2029000000000000003",
            sysCustomerId="2029000000000000003",
            crmCustomerId="2029000000000000003",
            customerName=request.fields.customer_name,
            created=True,
        )


def test_confirm_customer_create_endpoint_returns_created_customer() -> None:
    app = create_app()
    app.dependency_overrides[get_crm_customer_write_service] = lambda: FakeCustomerWriteService()
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/workflow/customer/create/confirm",
        json={
            "fields": {
                "customerName": "测试智能科技有限公司",
                "phone": "13800138000",
            },
            "operatorId": "dev-sales-user",
        },
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["customerId"] == "2029000000000000003"
    assert body["data"]["customerName"] == "测试智能科技有限公司"
