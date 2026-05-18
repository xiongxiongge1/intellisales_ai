from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CrmLeadConversionPrepareRequest(BaseModel):
    """Request for validating a lead conversion before any CRM write."""

    lead_id: str | None = Field(default=None, alias="leadId")
    fields: dict[str, Any] = Field(default_factory=dict)
    operator_id: str | None = Field(default=None, alias="operatorId")
    conversation_id: str | None = Field(default=None, alias="conversationId")

    model_config = ConfigDict(populate_by_name=True)


class CrmLeadConversionPrepareResponse(BaseModel):
    """Validation result and preview for converting a lead to customer/contact."""

    lead_id: str = Field(alias="leadId")
    state_code: str = Field(default="", alias="stateCode")
    state_name: str = Field(default="", alias="stateName")
    allowed: bool
    reason_code: str = Field(alias="reasonCode")
    reason: str
    missing_fields: list[dict[str, str]] = Field(default_factory=list, alias="missingFields")
    similar_customer: dict[str, Any] | None = Field(default=None, alias="similarCustomer")
    similar_contact: dict[str, Any] | None = Field(default=None, alias="similarContact")
    preview: dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(populate_by_name=True)


class CrmLeadConversionStatusResponse(BaseModel):
    """Current conversion capability for one lead."""

    lead_id: str = Field(alias="leadId")
    state_code: str = Field(default="", alias="stateCode")
    state_name: str = Field(default="", alias="stateName")
    can_convert: bool = Field(alias="canConvert")
    reason_code: str = Field(alias="reasonCode")
    reason: str
    next_actions: list[str] = Field(default_factory=list, alias="nextActions")

    model_config = ConfigDict(populate_by_name=True)


class CrmLeadTransitionConfirmRequest(BaseModel):
    """Confirmed lead conversion request.

    fields contains the final card payload. The service revalidates state,
    permissions, and required customer/contact fields before calling Java CRM.
    """

    fields: dict[str, Any] = Field(default_factory=dict)
    workflow_id: str | None = Field(default=None, alias="workflowId")
    idempotency_key: str | None = Field(default=None, alias="idempotencyKey")
    metadata_version: str | None = Field(default=None, alias="metadataVersion")
    conversation_id: str | None = Field(default=None, alias="conversationId")
    operator_id: str | None = Field(default=None, alias="operatorId")

    model_config = ConfigDict(populate_by_name=True)


class CrmLeadTransitionConfirmResponse(BaseModel):
    """Confirmed lead conversion response."""

    transition_id: str | None = Field(default=None, alias="transitionId")
    lead_id: str = Field(default="", alias="leadId")
    company: str = ""
    conversion_target: str = Field(default="", alias="conversionTarget")
    java_response: dict[str, Any] = Field(default_factory=dict, alias="javaResponse")

    model_config = ConfigDict(populate_by_name=True)
