from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CrmLeadClaimPrepareRequest(BaseModel):
    """Validate lead claim before writing Java CRM."""

    lead_ids: list[str] = Field(default_factory=list, alias="leadIds")
    operator_id: str | None = Field(default=None, alias="operatorId")
    conversation_id: str | None = Field(default=None, alias="conversationId")

    model_config = ConfigDict(populate_by_name=True)


class CrmLeadClaimConfirmRequest(CrmLeadClaimPrepareRequest):
    """Confirmed lead claim request."""

    workflow_id: str | None = Field(default=None, alias="workflowId")
    idempotency_key: str | None = Field(default=None, alias="idempotencyKey")


class CrmLeadAssignPrepareRequest(BaseModel):
    """Validate lead assignment before writing Java CRM."""

    lead_ids: list[str] = Field(default_factory=list, alias="leadIds")
    user_id: str | None = Field(default=None, alias="userId")
    user_name: str | None = Field(default=None, alias="userName")
    operator_id: str | None = Field(default=None, alias="operatorId")
    conversation_id: str | None = Field(default=None, alias="conversationId")

    model_config = ConfigDict(populate_by_name=True)


class CrmLeadAssignConfirmRequest(CrmLeadAssignPrepareRequest):
    """Confirmed lead assignment request."""

    workflow_id: str | None = Field(default=None, alias="workflowId")
    idempotency_key: str | None = Field(default=None, alias="idempotencyKey")


class CrmLeadAssignmentPrepareResponse(BaseModel):
    """Lead claim/assignment validation result."""

    action: str
    lead_ids: list[str] = Field(default_factory=list, alias="leadIds")
    allowed: bool
    reason_code: str = Field(alias="reasonCode")
    reason: str
    missing_fields: list[dict[str, str]] = Field(default_factory=list, alias="missingFields")
    preview: dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(populate_by_name=True)


class CrmLeadAssignmentConfirmResponse(BaseModel):
    """Confirmed lead claim/assignment response."""

    action: str
    lead_ids: list[str] = Field(default_factory=list, alias="leadIds")
    java_response: dict[str, Any] = Field(default_factory=dict, alias="javaResponse")

    model_config = ConfigDict(populate_by_name=True)
