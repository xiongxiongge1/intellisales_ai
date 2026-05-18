import pytest

from app.schemas.crm_followup_workflow import CrmFollowupCreateConfirmRequest
from app.services.crm_followup_workflow_service import CrmFollowupWorkflowService


class FakeJavaCrmFollowupClient:
    """测试用 Java CRM 跟进记录客户端。"""

    def __init__(self) -> None:
        self.payloads: list[dict] = []

    async def create_followup_record(self, payload: dict) -> dict:
        """记录提交 payload，并返回模拟 Java CRM 响应。"""
        self.payloads.append(payload)
        return {"code": 0, "data": "followup-001", "message": "success"}


@pytest.mark.asyncio
async def test_confirm_create_followup_posts_to_java_crm() -> None:
    java_client = FakeJavaCrmFollowupClient()
    service = CrmFollowupWorkflowService(java_client)

    result = await service.confirm_create_followup(
        CrmFollowupCreateConfirmRequest(
            workflowId="wf-followup-1",
            idempotencyKey="idem-followup-1",
            fields={
                "customerId": "customer-001",
                "customerName": "正西智能",
                "contactsId": "contact-001",
                "contactsName": "陈总",
                "contactName": "陈总",
                "name": "拜访客户",
                "followupWay": "followup-visit",
                "followupWayName": "拜访",
                "followupContent": "拜访客户，聊了 ERP 采购计划，下周继续跟进",
                "followupTime": "2026-05-12 15:30:00",
                "relatedType": "1976485249074241536",
                "relatedTypeName": "客户",
                "businessType": "business-customer",
                "businessTypeName": "客户",
                "state": "state-not-started",
                "principalName": "邓媛",
                "participant": "DEV职位职级员工",
                "priorityName": "高",
                "allAddress": "成都",
                "stateName": "未开始",
                "remark": "客户下周要报价",
            },
        )
    )

    assert result.followup_id == "followup-001"
    assert len(java_client.payloads) == 1
    submitted = java_client.payloads[0]
    assert submitted["btnId"] == "e69e28b1d5194112a473ff59b3e00595"
    assert submitted["uiId"] == "1051453379626385408"
    assert submitted["billId"] == "contact-001"
    assert submitted["primaryId"] == "contact-001"
    assert submitted["objectId"] == ""
    assert submitted["exportType"] == 0
    assert submitted["uiType"] == 5
    assert submitted["formFilter"] == [
        {"tableName": "crm_followup_records", "paramName": "rowId", "value": "-1"}
    ]
    record = submitted["data"]["f7d3284694d341608c45dc7ff5d0ba81"]
    assert record["9cd0071c9c4503ca83f3141a53aff01f"] == "拜访客户"
    assert record["c8f92843827047228aafe92f84103b96"] == "followup-visit"
    assert record["followupWay#"] == "拜访"
    assert record["863113d428d58e1343a007f37359854a"] == "2026-05-12 15:30:00"
    assert record["1048963791296442368"] == "1976485249074241536"
    assert record["relatedType#"] == "客户"
    assert record["1052543432557576192"] == "正西智能"
    assert record["1048964976157962240"] == "business-customer"
    assert record["businessType#"] == "客户"
    assert record["1052543541907275776"] == "客户"
    assert record["9e66e2bb8bd035fd8dff56d578845a16"] == ""
    assert record["principal#identityName"] == "邓媛"
    assert record["3500fd6c8fcea88b979a1d3fc0af22e7"] == "DEV职位职级员工"
    assert record["priority#"] == "高"
    assert record["1063094481565011968"] == "成都"
    assert record["fa9673c4aee82d9c512350a6768c4d2e"] == "state-not-started"
    assert record["state#stateName"] == "未开始"
    assert record["followupState#stateName"] == "未开始"
    assert record["363430b9d9d6ff13d4693e4029eb070c"] == "客户下周要报价"
    assert record["5ba59da9e6dfe5d17ef132677f81c8ed"] == "<p>拜访客户，聊了 ERP 采购计划，下周继续跟进</p>"
    assert record["5bdff1e908a130288c411386698ccdf3"] == 0
    assert "1048965029313994752" not in record
    assert "1050349483482923008" not in record


@pytest.mark.asyncio
async def test_confirm_create_followup_requires_core_fields() -> None:
    service = CrmFollowupWorkflowService(FakeJavaCrmFollowupClient())

    with pytest.raises(ValueError, match="客户ID"):
        await service.confirm_create_followup(
            CrmFollowupCreateConfirmRequest(
                fields={
                    "customerName": "正西智能",
                    "contactsId": "contact-001",
                    "followupContent": "拜访客户",
                    "followupTime": "2026-05-12 15:30:00",
                }
            )
        )


@pytest.mark.asyncio
async def test_confirm_create_followup_requires_contact_id() -> None:
    service = CrmFollowupWorkflowService(FakeJavaCrmFollowupClient())

    with pytest.raises(ValueError, match="联系人"):
        await service.confirm_create_followup(
            CrmFollowupCreateConfirmRequest(
                fields={
                    "customerId": "customer-001",
                    "customerName": "正西智能",
                    "contactsName": "陈总",
                    "followupContent": "拜访客户",
                    "followupTime": "2026-05-12 15:30:00",
                }
            )
        )
