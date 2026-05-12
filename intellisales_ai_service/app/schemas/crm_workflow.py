from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

WorkflowState = Literal[
    "need_more_info",
    "needs_target_selection",
    "needs_confirmation",
    "needs_duplicate_decision",
    "unsupported",
]


class CrmWorkflowPreviewCreate(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    session_id: str | None = Field(default=None, alias="sessionId")

    model_config = ConfigDict(populate_by_name=True)


class CrmCandidate(BaseModel):
    id: str
    name: str
    owner_id: str | None = Field(default=None, alias="ownerId")
    owner_name: str | None = Field(default=None, alias="ownerName")
    dept_id: str | None = Field(default=None, alias="deptId")
    phone: str | None = None
    tel: str | None = None
    latest_followup_time: str | None = Field(default=None, alias="latestFollowupTime")
    contact_count: int = Field(default=0, alias="contactCount")
    confidence: float = 0
    matched_by: list[str] = Field(default_factory=list, alias="matchedBy")

    model_config = ConfigDict(populate_by_name=True)


class MissingField(BaseModel):
    field: str
    label: str
    question: str


class CrmWorkflowPreviewResponse(BaseModel):
    state: WorkflowState
    intent: str
    reply: str
    action: str | None = None
    target_id: str | None = Field(default=None, alias="targetId")
    target_name: str | None = Field(default=None, alias="targetName")
    candidates: list[CrmCandidate] = Field(default_factory=list)
    preview: dict[str, Any] = Field(default_factory=dict)
    missing_fields: list[MissingField] = Field(default_factory=list, alias="missingFields")
    confirm_payload: dict[str, Any] = Field(default_factory=dict, alias="confirmPayload")

    model_config = ConfigDict(populate_by_name=True)
