import pytest

from app.schemas.crm_lead_workflow import CrmLeadCreateConfirmRequest
from app.services.crm_lead_workflow_service import CrmLeadWorkflowService
from app.services.workflow_idempotency_store import MemoryWorkflowIdempotencyStore


class FakeJavaCrmLeadClient:
    """测试用 Java CRM 线索客户端。"""

    def __init__(self) -> None:
        self.created_payloads: list[dict] = []

    async def create_lead_pool(self, payload: dict) -> dict:
        """记录新增线索请求并返回固定响应。"""
        self.created_payloads.append(payload)
        return {"meta": {"success": True, "message": "ok"}, "data": "lead-1", "id": None}


class FakeLeadMetadataService:
    """测试用线索元数据服务。"""

    def __init__(self, refreshed_at: str = "2026-05-11T16:00:00") -> None:
        self.refreshed_at = refreshed_at

    def get_all(self) -> dict:
        """返回当前线索元数据版本。"""
        return {"refreshedAt": self.refreshed_at, "groups": {}}


def valid_fields() -> dict:
    return {
        "name": "熊熊哥",
        "company": "北京新大陆科技有限公司",
        "type": "lead-type-default",
        "source": "source-market",
        "sourceName": "市场活动",
        "marketActivityType": "activity-expo",
        "level": "level-b",
        "busiType": "busi-device",
        "busiLine": "line-system",
        "theirPool": "pool-test",
        "theirPoolName": "测试线索组（勿动）",
        "leadsTheirGroup": "dept-sw",
        "leadsTheirGroupName": "西南区",
        "leadsOrg": "org-main",
        "leadsOrgName": "成都四平软件有限公司",
        "processingYield": 0,
        "remark": "已加微信",
    }


@pytest.mark.asyncio
async def test_confirm_create_lead_calls_java_crm_with_allowed_payload() -> None:
    client = FakeJavaCrmLeadClient()
    service = CrmLeadWorkflowService(client)

    result = await service.confirm_create_lead(CrmLeadCreateConfirmRequest(fields=valid_fields()))

    assert result.lead_id == "lead-1"
    assert result.name == "熊熊哥"
    assert len(client.created_payloads) == 1
    java_payload = client.created_payloads[0]
    assert java_payload["name"] == "熊熊哥"
    assert java_payload["company"] == "北京新大陆科技有限公司"
    assert java_payload["marketActivityType"] == "activity-expo"
    assert java_payload["processingYield"] == 0
    assert "sourceName" not in java_payload


@pytest.mark.asyncio
async def test_confirm_create_lead_rejects_missing_required_fields() -> None:
    service = CrmLeadWorkflowService(FakeJavaCrmLeadClient())
    fields = valid_fields()
    fields["name"] = ""

    with pytest.raises(ValueError, match="姓名"):
        await service.confirm_create_lead(CrmLeadCreateConfirmRequest(fields=fields))


@pytest.mark.asyncio
async def test_confirm_create_lead_rejects_missing_online_channel_for_online_source() -> None:
    service = CrmLeadWorkflowService(FakeJavaCrmLeadClient())
    fields = valid_fields()
    fields["source"] = "source-online"
    fields["sourceName"] = "网络营销"
    fields["marketActivityType"] = ""
    fields["onlineChannel"] = ""

    with pytest.raises(ValueError, match="网络渠道"):
        await service.confirm_create_lead(CrmLeadCreateConfirmRequest(fields=fields))


@pytest.mark.asyncio
async def test_confirm_create_lead_clears_irrelevant_conditional_fields() -> None:
    client = FakeJavaCrmLeadClient()
    service = CrmLeadWorkflowService(client)
    fields = valid_fields()
    fields["source"] = "source-online"
    fields["sourceName"] = "网络营销"
    fields["marketActivityType"] = "stale-activity"
    fields["marketActivityName"] = "旧活动"
    fields["onlineChannel"] = "online-official"

    await service.confirm_create_lead(CrmLeadCreateConfirmRequest(fields=fields))

    java_payload = client.created_payloads[0]
    assert java_payload["marketActivityType"] == ""
    assert java_payload["marketActivityName"] == ""
    assert java_payload["onlineChannel"] == "online-official"


@pytest.mark.asyncio
async def test_confirm_create_lead_is_idempotent_for_same_workflow_and_key() -> None:
    client = FakeJavaCrmLeadClient()
    store = MemoryWorkflowIdempotencyStore()
    service = CrmLeadWorkflowService(client, idempotency_store=store)
    request = CrmLeadCreateConfirmRequest(
        workflowId="wf-create-lead-1",
        idempotencyKey="miniapp-submit-1",
        fields=valid_fields(),
    )

    first = await service.confirm_create_lead(request)
    second = await service.confirm_create_lead(request)

    assert first.lead_id == "lead-1"
    assert second.lead_id == "lead-1"
    assert len(client.created_payloads) == 1


@pytest.mark.asyncio
async def test_confirm_create_lead_rejects_stale_metadata_version() -> None:
    service = CrmLeadWorkflowService(
        FakeJavaCrmLeadClient(),
        lead_metadata_service=FakeLeadMetadataService("2026-05-11T16:00:00"),
    )
    request = CrmLeadCreateConfirmRequest(
        metadataVersion="2026-05-11T15:00:00",
        fields=valid_fields(),
    )

    with pytest.raises(ValueError, match="线索元数据已更新"):
        await service.confirm_create_lead(request)
