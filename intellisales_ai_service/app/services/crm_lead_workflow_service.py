from __future__ import annotations

import logging
from typing import Any, Protocol

from app.schemas.crm_lead_workflow import (
    CrmLeadCreateConfirmRequest,
    CrmLeadCreateConfirmResponse,
)
from app.services.workflow_idempotency_store import WorkflowIdempotencyStore

logger = logging.getLogger("intellisales.crm_lead_workflow")


class JavaCrmLeadClient(Protocol):
    """Java CRM 线索接口协议。"""

    async def create_lead_pool(self, payload: dict[str, Any]) -> dict[str, Any]:
        """调用 Java CRM 新增线索池接口。"""


class LeadMetadataProvider(Protocol):
    """线索元数据版本提供者。"""

    def get_all(self) -> dict[str, Any] | None:
        """读取当前线索元数据聚合缓存。"""


class CrmLeadWorkflowService:
    """CRM 线索写入 workflow 服务。

    这个服务只在用户确认之后调用 Java 原系统，确认前只做草稿预览和必填校验。
    """

    required_fields = {
        "name": "姓名",
        "company": "公司",
        "type": "线索类型",
        "source": "线索来源",
        "level": "线索等级",
        "busiType": "业务类别",
        "busiLine": "业务线",
        "theirPool": "所属公海",
        "leadsTheirGroup": "线索所属部门",
        "leadsOrg": "线索所属组织",
    }

    def __init__(
        self,
        java_crm_client: JavaCrmLeadClient,
        idempotency_store: WorkflowIdempotencyStore | None = None,
        lead_metadata_service: LeadMetadataProvider | None = None,
        idempotency_ttl_seconds: int = 86400,
    ) -> None:
        self.java_crm_client = java_crm_client
        self.idempotency_store = idempotency_store
        self.lead_metadata_service = lead_metadata_service
        self.idempotency_ttl_seconds = idempotency_ttl_seconds

    async def confirm_create_lead(
        self,
        payload: CrmLeadCreateConfirmRequest,
    ) -> CrmLeadCreateConfirmResponse:
        """确认新增线索，校验通过后调用 Java CRM。"""
        idempotency_key = self._build_idempotency_key(payload)
        if idempotency_key and self.idempotency_store:
            cached = self.idempotency_store.get(idempotency_key)
            if cached:
                logger.info(
                    "新增线索确认命中幂等缓存 workflow_id=%s idempotency_key=%s",
                    payload.workflow_id,
                    payload.idempotency_key,
                )
                return CrmLeadCreateConfirmResponse.model_validate(cached)

        fields = dict(payload.fields)
        self._validate_metadata_version(payload)
        self._validate_required_fields(fields)
        java_payload = self._build_java_payload(fields)
        java_response = await self.java_crm_client.create_lead_pool(java_payload)
        result = CrmLeadCreateConfirmResponse(
            leadId=self._extract_created_id(java_response),
            name=str(java_payload.get("name") or ""),
            company=str(java_payload.get("company") or ""),
            javaResponse=java_response,
        )
        if idempotency_key and self.idempotency_store:
            self.idempotency_store.set(
                idempotency_key,
                result.model_dump(by_alias=True),
                self.idempotency_ttl_seconds,
            )
        return result

    def _build_idempotency_key(self, payload: CrmLeadCreateConfirmRequest) -> str | None:
        """生成确认提交幂等键，前端未传时保持旧接口兼容。"""
        if not payload.workflow_id or not payload.idempotency_key:
            return None
        return f"create_lead:{payload.workflow_id}:{payload.idempotency_key}"

    def _validate_metadata_version(self, payload: CrmLeadCreateConfirmRequest) -> None:
        """确认提交前校验线索元数据版本，避免使用过期选项 ID。"""
        if not self.lead_metadata_service:
            return
        metadata = self.lead_metadata_service.get_all()
        current_version = str((metadata or {}).get("refreshedAt") or "")
        if not current_version:
            raise ValueError("线索元数据缓存不可用，请先刷新线索元数据")
        if not payload.metadata_version:
            raise ValueError("缺少线索元数据版本，请重新生成确认卡片")
        if payload.metadata_version != current_version:
            raise ValueError("线索元数据已更新，请重新生成确认卡片后再提交")

    def _validate_required_fields(self, fields: dict[str, Any]) -> None:
        """校验 Java 新增线索接口必填字段。"""
        missing = [
            label
            for key, label in self.required_fields.items()
            if not str(fields.get(key) or "").strip()
        ]
        source_name = str(fields.get("sourceName") or "")
        if source_name == "市场活动" and not str(fields.get("marketActivityType") or "").strip():
            missing.append("活动类型")
        if source_name == "网络营销" and not str(fields.get("onlineChannel") or "").strip():
            missing.append("网络渠道")
        if missing:
            raise ValueError(f"新增线索缺少必填字段：{'、'.join(missing)}")

    def _build_java_payload(self, fields: dict[str, Any]) -> dict[str, Any]:
        """把确认卡字段转换为 Java 新增线索池接口字段。"""
        allowed_keys = [
            "area",
            "busiLine",
            "busiType",
            "business",
            "classification",
            "company",
            "department",
            "designInstitute",
            "detailedAddress",
            "email",
            "finalProductLevel",
            "isPool",
            "job",
            "leadsOrg",
            "leadsOrgName",
            "leadsTheirGroup",
            "leadsTheirGroupName",
            "level",
            "marketActivityName",
            "marketActivityType",
            "mobilePhone",
            "name",
            "onlineChannel",
            "oreType",
            "phone",
            "postalCode",
            "processingYield",
            "remark",
            "source",
            "theirPool",
            "theirPoolName",
            "title",
            "type",
            "uniqueCode",
            "userId",
            "userName",
            "whatsapp",
        ]
        java_payload = {key: fields.get(key, "") for key in allowed_keys}
        java_payload["isPool"] = int(java_payload.get("isPool") or 0)
        java_payload["processingYield"] = int(java_payload.get("processingYield") or 0)
        self._clear_irrelevant_conditional_fields(fields, java_payload)
        return java_payload

    def _clear_irrelevant_conditional_fields(
        self,
        fields: dict[str, Any],
        java_payload: dict[str, Any],
    ) -> None:
        """根据线索来源清理不适用的条件字段，避免前端旧选择残留。"""
        source_name = str(fields.get("sourceName") or "")
        if source_name != "市场活动":
            java_payload["marketActivityType"] = ""
            java_payload["marketActivityName"] = ""
        if source_name != "网络营销":
            java_payload["onlineChannel"] = ""

    def _extract_created_id(self, java_response: dict[str, Any]) -> str | None:
        """从 Java CRM 响应中尽量提取新线索 ID。"""
        data = java_response.get("data")
        if isinstance(data, str):
            return data
        if isinstance(data, dict):
            for key in ["id", "leadId", "leadsId"]:
                value = data.get(key)
                if value:
                    return str(value)
        return None
