from fastapi.testclient import TestClient

from app.api.v1.crm_lead_workflow import get_crm_lead_workflow_service
from app.main import create_app
from app.schemas.crm_lead_workflow import CrmLeadCreateConfirmResponse


class FakeCrmLeadWorkflowService:
    """替换真实线索写入服务，验证 API 路由和响应包装。"""

    async def confirm_create_lead(self, payload) -> CrmLeadCreateConfirmResponse:
        """返回固定新增线索结果。"""
        assert payload.fields["name"] == "熊熊哥"
        return CrmLeadCreateConfirmResponse(
            leadId="lead-1",
            name="熊熊哥",
            company="北京新大陆科技有限公司",
            javaResponse={"meta": {"success": True, "message": "ok"}},
        )


def test_confirm_lead_create_endpoint() -> None:
    """确认新增线索接口应返回统一响应格式。"""
    app = create_app()
    app.dependency_overrides[get_crm_lead_workflow_service] = (
        lambda: FakeCrmLeadWorkflowService()
    )
    client = TestClient(app)

    response = client.post(
        "/api/v1/assistant/workflow/lead/create/confirm",
        json={"fields": {"name": "熊熊哥"}},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["code"] == 0
    assert body["data"]["leadId"] == "lead-1"
    assert body["data"]["name"] == "熊熊哥"
