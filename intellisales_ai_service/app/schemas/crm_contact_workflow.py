from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CrmContactCreateConfirmRequest(BaseModel):
    """新增联系人确认请求。"""

    fields: dict[str, Any] = Field(default_factory=dict)
    workflow_id: str | None = Field(default=None, alias="workflowId")
    idempotency_key: str | None = Field(default=None, alias="idempotencyKey")
    metadata_version: str | None = Field(default=None, alias="metadataVersion")
    conversation_id: str | None = Field(default=None, alias="conversationId")
    operator_id: str | None = Field(default=None, alias="operatorId")

    model_config = ConfigDict(populate_by_name=True)


class CrmContactCreateConfirmResponse(BaseModel):
    """新增联系人确认响应。"""

    contact_id: str | None = Field(default=None, alias="contactId")
    customer_id: str = Field(default="", alias="customerId")
    customer_name: str = Field(default="", alias="customerName")
    contact_name: str = Field(default="", alias="contactName")
    java_response: dict[str, Any] = Field(default_factory=dict, alias="javaResponse")

    model_config = ConfigDict(populate_by_name=True)
