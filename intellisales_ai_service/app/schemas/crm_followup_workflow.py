from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CrmFollowupCreateConfirmRequest(BaseModel):
    """新增跟进记录确认请求。

    fields 是前端确认卡片最终提交的字段，后端会再次校验后再调用 Java CRM。
    """

    fields: dict[str, Any] = Field(default_factory=dict)
    workflow_id: str | None = Field(default=None, alias="workflowId")
    idempotency_key: str | None = Field(default=None, alias="idempotencyKey")
    metadata_version: str | None = Field(default=None, alias="metadataVersion")
    conversation_id: str | None = Field(default=None, alias="conversationId")
    operator_id: str | None = Field(default=None, alias="operatorId")

    model_config = ConfigDict(populate_by_name=True)


class CrmFollowupCreateConfirmResponse(BaseModel):
    """新增跟进记录确认响应。"""

    followup_id: str | None = Field(default=None, alias="followupId")
    customer_id: str = Field(default="", alias="customerId")
    customer_name: str = Field(default="", alias="customerName")
    followup_content: str = Field(default="", alias="followupContent")
    java_response: dict[str, Any] = Field(default_factory=dict, alias="javaResponse")

    model_config = ConfigDict(populate_by_name=True)
