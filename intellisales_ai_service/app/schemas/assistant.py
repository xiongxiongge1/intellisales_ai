from pydantic import BaseModel, ConfigDict, Field


class AssistantTextMessageCreate(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    client_message_id: str | None = Field(default=None, alias="clientMessageId")
    conversation_id: str | None = Field(default=None, alias="conversationId")
    scene: str = "crm_assistant"

    model_config = ConfigDict(populate_by_name=True)


class AssistantVoiceMessageCreate(BaseModel):
    voice_id: str = Field(alias="voiceId")
    file_url: str = Field(alias="fileUrl")
    client_message_id: str | None = Field(default=None, alias="clientMessageId")
    conversation_id: str | None = Field(default=None, alias="conversationId")
    scene: str = "crm_assistant"

    model_config = ConfigDict(populate_by_name=True)


class AssistantWorkflowCancelRequest(BaseModel):
    conversation_id: str = Field(alias="conversationId", min_length=1)
    reason: str | None = None

    model_config = ConfigDict(populate_by_name=True)


class AssistantMessageResponse(BaseModel):
    message_id: str = Field(alias="messageId")
    input_type: str = Field(alias="inputType")
    transcript: str
    reply: str
    next_action: str = Field(default="none", alias="nextAction")
    need_confirm: bool = Field(default=False, alias="needConfirm")
    voice_id: str | None = Field(default=None, alias="voiceId")
    workflow: dict | None = None

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)


class VoiceUploadResponse(BaseModel):
    voice_id: str = Field(alias="voiceId")
    file_url: str = Field(alias="fileUrl")
    format: str
    duration_ms: int | None = Field(default=None, alias="durationMs")

    model_config = ConfigDict(populate_by_name=True, from_attributes=True)
