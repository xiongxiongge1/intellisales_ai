from fastapi.testclient import TestClient

from app.api.v1.java_crm_leads import get_java_crm_leads_service
from app.main import create_app


class FakeJavaCrmLeadsService:
    """替换真实 Java CRM 服务，验证 API 路由和响应包装。"""

    async def list_leads_pool_page(self, current: int = 1, size: int = 50) -> dict:
        """返回固定线索池首页数据。"""
        assert current == 2
        assert size == 10
        return {"code": 0, "data": {"records": [{"name": "测试线索"}]}}


def test_java_crm_leads_pool_page_endpoint() -> None:
    """线索池首页测试接口应返回统一响应格式。"""
    app = create_app()
    app.dependency_overrides[get_java_crm_leads_service] = lambda: FakeJavaCrmLeadsService()
    client = TestClient(app)

    response = client.get("/api/v1/java-crm/leads-pool/page?current=2&size=10")

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["javaResponse"]["data"]["records"][0]["name"] == "测试线索"
