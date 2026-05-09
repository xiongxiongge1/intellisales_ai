from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class AiInputType(StrEnum):
    VOICE = "voice"
    IMAGE = "image"
    TEXT = "text"
    MIXED = "mixed"


class AiEntryScene(StrEnum):
    AUTO = "auto"
    CUSTOMER_ENTRY = "customer_entry"
    CONTACT_ENTRY = "contact_entry"
    RELATION_ENTRY = "relation_entry"
    FOLLOWUP_ENTRY = "followup_entry"


class AiEntrySessionCreate(BaseModel):
    input_type: AiInputType = Field(alias="inputType")
    scene: AiEntryScene = AiEntryScene.AUTO
    source: str = "wechat_miniapp"

    model_config = ConfigDict(populate_by_name=True)


class AiEntrySessionCreated(BaseModel):
    session_id: str = Field(alias="sessionId")
    status: str
    touches_crm_tables: bool = Field(alias="touchesCrmTables")

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)
