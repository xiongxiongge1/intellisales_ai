from __future__ import annotations

import logging
from typing import Any, Protocol

from app.schemas.crm_followup_workflow import (
    CrmFollowupCreateConfirmRequest,
    CrmFollowupCreateConfirmResponse,
)
from app.services.workflow_idempotency_store import WorkflowIdempotencyStore

logger = logging.getLogger("intellisales.crm_followup_workflow")


class JavaCrmFollowupClient(Protocol):
    """Java CRM 跟进记录接口协议。"""

    async def create_followup_record(self, payload: dict[str, Any]) -> dict[str, Any]:
        """调用 Java CRM 新增跟进记录接口。"""


class CrmFollowupWorkflowService:
    """CRM 跟进记录写入 workflow 服务。

    这个服务只负责用户确认后的写入动作；确认前的语义解析和客户解析由上游 workflow 完成。
    """

    required_fields = {
        "customerId": "客户ID",
        "customerName": "客户名称",
        "contactsId": "联系人",
        "followupContent": "跟进内容",
        "followupTime": "跟进时间",
    }

    def __init__(
        self,
        java_crm_client: JavaCrmFollowupClient,
        idempotency_store: WorkflowIdempotencyStore | None = None,
        idempotency_ttl_seconds: int = 86400,
    ) -> None:
        self.java_crm_client = java_crm_client
        self.idempotency_store = idempotency_store
        self.idempotency_ttl_seconds = idempotency_ttl_seconds

    async def confirm_create_followup(
        self,
        payload: CrmFollowupCreateConfirmRequest,
    ) -> CrmFollowupCreateConfirmResponse:
        """确认新增跟进记录，校验通过后调用 Java CRM。"""
        idempotency_key = self._build_idempotency_key(payload)
        if idempotency_key and self.idempotency_store:
            cached = self.idempotency_store.get(idempotency_key)
            if cached:
                logger.info(
                    "新增跟进确认命中幂等缓存 workflow_id=%s idempotency_key=%s",
                    payload.workflow_id,
                    payload.idempotency_key,
                )
                return CrmFollowupCreateConfirmResponse.model_validate(cached)

        fields = dict(payload.fields)
        self._validate_required_fields(fields)
        semantic_payload = self._build_java_payload(fields)
        java_payload = self._build_lowcode_payload(semantic_payload)
        java_response = await self.java_crm_client.create_followup_record(java_payload)
        result = CrmFollowupCreateConfirmResponse(
            followupId=self._extract_created_id(java_response),
            customerId=str(semantic_payload.get("customerId") or ""),
            customerName=str(semantic_payload.get("customerName") or ""),
            followupContent=str(semantic_payload.get("followupContent") or ""),
            javaResponse=java_response,
        )
        if idempotency_key and self.idempotency_store:
            self.idempotency_store.set(
                idempotency_key,
                result.model_dump(by_alias=True),
                self.idempotency_ttl_seconds,
            )
        return result

    def _build_idempotency_key(self, payload: CrmFollowupCreateConfirmRequest) -> str | None:
        """生成确认提交幂等键，避免前端重复点击造成重复写入。"""
        if not payload.workflow_id or not payload.idempotency_key:
            return None
        return f"create_followup:{payload.workflow_id}:{payload.idempotency_key}"

    def _validate_required_fields(self, fields: dict[str, Any]) -> None:
        """校验 Java 新增跟进记录接口的核心必填字段。"""
        missing = [
            label
            for key, label in self.required_fields.items()
            if not str(fields.get(key) or "").strip()
        ]
        if missing:
            raise ValueError(f"新增跟进记录缺少必填字段：{'、'.join(missing)}")

    def _build_java_payload(self, fields: dict[str, Any]) -> dict[str, Any]:
        """把确认卡字段转换为 Java 新增跟进记录接口字段。"""
        allowed_keys = [
            "customerId",
            "customerName",
            "contactsId",
            "contactsName",
            "contactName",
            "phone",
            "name",
            "followupContent",
            "followupTime",
            "followupWay",
            "followupWayName",
            "relatedType",
            "relatedTypeName",
            "relationType",
            "businessType",
            "businessTypeName",
            "state",
            "stateName",
            "nextFollowupTime",
            "remindTime",
            "isAllDay",
            "location",
            "allAddress",
            "area",
            "owner",
            "ownerName",
            "principal",
            "principalName",
            "participant",
            "priority",
            "priorityName",
            "userId",
            "userName",
            "relationId",
            "relationName",
            "attachmentIds",
            "remark",
        ]
        java_payload = {key: fields.get(key, "") for key in allowed_keys}
        java_payload["relatedType"] = (
            java_payload.get("relatedType")
            or fields.get("relationType")
            or fields.get("related_type")
            or ""
        )
        java_payload["contactsName"] = (
            java_payload.get("contactsName")
            or java_payload.get("contactName")
            or fields.get("contactName")
            or ""
        )
        java_payload["name"] = java_payload.get("name") or self._build_default_subject(java_payload)
        java_payload["relationId"] = (
            java_payload.get("relationId") or java_payload.get("customerId")
        )
        java_payload["relationName"] = (
            java_payload.get("relationName") or java_payload.get("customerName")
        )
        java_payload["businessTypeName"] = (
            java_payload.get("businessTypeName") or java_payload.get("customerName")
        )
        java_payload["isAllDay"] = self._to_int(java_payload.get("isAllDay"), default=0)
        return java_payload

    def _build_lowcode_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Build the DDP button-handler payload used by the original followup form."""
        primary_id = str(
            payload.get("id")
            or payload.get("contactsId")
            or payload.get("customerId")
            or ""
        )
        record = {
            "9cd0071c9c4503ca83f3141a53aff01f": payload.get("name") or "",
            "c8f92843827047228aafe92f84103b96": payload.get("followupWay") or "",
            "followupWay#": payload.get("followupWayName") or "",
            "863113d428d58e1343a007f37359854a": payload.get("followupTime") or "",
            "1048963791296442368": payload.get("relatedType") or "",
            "relatedType#": payload.get("relatedTypeName") or "",
            "1052543432557576192": payload.get("relationName") or payload.get("customerName") or "",
            "1048964976157962240": payload.get("businessType") or "",
            "businessType#": payload.get("businessTypeName") or "",
            "1052543541907275776": payload.get("businessTypeName") or payload.get("customerName") or "",
            "9e66e2bb8bd035fd8dff56d578845a16": payload.get("principal") or payload.get("owner") or "",
            "principal#identityName": payload.get("principalName") or payload.get("ownerName") or "",
            "3500fd6c8fcea88b979a1d3fc0af22e7": payload.get("participant") or "",
            "participant#identityName": payload.get("participantName") or "",
            "f17fb5091373fa45fb7dc4addbe27b53": payload.get("priority") or "",
            "priority#": payload.get("priorityName") or "",
            "1063094481565011968": payload.get("allAddress") or payload.get("location") or "",
            "fa9673c4aee82d9c512350a6768c4d2e": payload.get("state") or "",
            "state#stateName": payload.get("stateName") or "",
            "followupState#stateName": payload.get("stateName") or "",
            "363430b9d9d6ff13d4693e4029eb070c": payload.get("remark") or "",
            "5ba59da9e6dfe5d17ef132677f81c8ed": self._html_text(payload.get("followupContent") or ""),
            "5bdff1e908a130288c411386698ccdf3": payload.get("isAllDay") or 0,
        }
        return {
            "btnId": "e69e28b1d5194112a473ff59b3e00595",
            "uiId": "1051453379626385408",
            "billId": primary_id,
            "primaryId": primary_id,
            "objectId": "",
            "exportType": 0,
            "uiType": 5,
            "formFilter": [
                {
                    "tableName": "crm_followup_records",
                    "paramName": "rowId",
                    "value": "-1",
                }
            ],
            "data": {
                "f7d3284694d341608c45dc7ff5d0ba81": record,
            },
        }

    def _html_text(self, value: Any) -> str:
        text = str(value or "")
        if text.startswith("<"):
            return text
        return f"<p>{text}</p>"

    def _build_default_subject(self, payload: dict[str, Any]) -> str:
        """未填主题时，用跟进方式生成一个贴近 CRM 列表的主题。"""
        followup_way = str(payload.get("followupWayName") or payload.get("followupWay") or "跟进")
        return f"{followup_way}客户"

    def _to_int(self, value: Any, default: int = 0) -> int:
        """把前端可能传来的布尔值、数字字符串统一转成整数。"""
        if value in (True, "true", "True", "1", 1):
            return 1
        if value in (False, "false", "False", "0", 0, "", None):
            return default
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    def _extract_created_id(self, java_response: dict[str, Any]) -> str | None:
        """从 Java CRM 响应中尽量提取新跟进记录 ID。"""
        data = java_response.get("data")
        if isinstance(data, str):
            return data
        if isinstance(data, dict):
            for key in ["id", "followupId", "followupRecordId"]:
                value = data.get(key)
                if value:
                    return str(value)
        return None
