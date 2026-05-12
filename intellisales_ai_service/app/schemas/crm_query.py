from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.crm_workflow import CrmCandidate, MissingField

CrmQueryState = Literal[
    "need_more_info",
    "not_found",
    "needs_target_selection",
    "completed",
    "unsupported",
]


class CrmQueryCreate(BaseModel):
    """CRM 自然语言查询请求。"""

    text: str = Field(min_length=1, max_length=4000)
    session_id: str | None = Field(default=None, alias="sessionId")

    model_config = ConfigDict(populate_by_name=True)


class CrmCustomerProfile(BaseModel):
    """客户基础资料查询结果。"""

    customer_id: str = Field(alias="customerId")
    customer_name: str = Field(alias="customerName")
    owner_name: str | None = Field(default=None, alias="ownerName")
    owner_id: str | None = Field(default=None, alias="ownerId")
    dept_id: str | None = Field(default=None, alias="deptId")
    phone: str | None = None
    tel: str | None = None
    email: str | None = None
    full_address: str | None = Field(default=None, alias="fullAddress")
    customer_level: str | None = Field(default=None, alias="customerLevel")
    property: str | None = None
    intention_product: str | None = Field(default=None, alias="intentionProduct")
    brief_introduction: str | None = Field(default=None, alias="briefIntroduction")
    latest_followup_time: str | None = Field(default=None, alias="latestFollowupTime")
    contact_count: int = Field(default=0, alias="contactCount")
    followup_count: int = Field(default=0, alias="followupCount")

    model_config = ConfigDict(populate_by_name=True)


class CrmQueryResponse(BaseModel):
    """CRM 查询统一响应。

    查询类接口不会写库。如果命中唯一客户，直接返回 result；
    如果命中多条客户，返回 candidates 让前端选择目标。
    """

    state: CrmQueryState
    intent: str
    reply: str
    target_id: str | None = Field(default=None, alias="targetId")
    target_name: str | None = Field(default=None, alias="targetName")
    candidates: list[CrmCandidate] = Field(default_factory=list)
    result: dict[str, Any] = Field(default_factory=dict)
    missing_fields: list[MissingField] = Field(default_factory=list, alias="missingFields")

    model_config = ConfigDict(populate_by_name=True)
