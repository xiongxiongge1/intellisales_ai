from fastapi.testclient import TestClient

from app.api.v1.crm_query import get_crm_query_service
from app.main import create_app
from app.schemas.crm_query import CrmQueryResponse


class FakeCrmQueryService:
    """替换真实查询服务，只验证 API 层入参、路由和统一响应包装。"""

    async def query(self, user_text: str) -> CrmQueryResponse:
        assert user_text == "查一下正西智能最近跟进"
        return CrmQueryResponse(
            state="completed",
            intent="query_followups",
            reply="已查询到正西智能最近跟进记录。",
            targetId="2028651869467197440",
            targetName="正西智能",
            result={"items": [{"content": "确认项目管理需求"}]},
        )


def test_crm_query_endpoint_returns_query_result() -> None:
    app = create_app()
    app.dependency_overrides[get_crm_query_service] = lambda: FakeCrmQueryService()
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/query",
        json={"text": "查一下正西智能最近跟进"},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["state"] == "completed"
    assert body["data"]["result"]["items"][0]["content"] == "确认项目管理需求"
