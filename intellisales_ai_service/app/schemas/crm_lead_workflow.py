from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CrmLeadCreateConfirmRequest(BaseModel):
    """新增线索确认请求。

    fields 是前端确认卡片最终提交的字段，必须已经包含 Java 新增线索接口需要的 ID 值。
    """

    fields: dict[str, Any] = Field(default_factory=dict)
    workflow_id: str | None = Field(default=None, alias="workflowId")
    idempotency_key: str | None = Field(default=None, alias="idempotencyKey")
    metadata_version: str | None = Field(default=None, alias="metadataVersion")
    conversation_id: str | None = Field(default=None, alias="conversationId")
    operator_id: str | None = Field(default=None, alias="operatorId")

    model_config = ConfigDict(populate_by_name=True)


class CrmLeadCreateConfirmResponse(BaseModel):
    """新增线索确认响应。"""

    lead_id: str | None = Field(default=None, alias="leadId")
    name: str = ""
    company: str = ""
    java_response: dict[str, Any] = Field(default_factory=dict, alias="javaResponse")

    model_config = ConfigDict(populate_by_name=True)
