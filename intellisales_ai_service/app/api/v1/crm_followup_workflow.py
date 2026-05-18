from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import get_settings
from app.core.response import success
from app.integrations.java_crm.client import JavaCrmClient, JavaCrmError
from app.integrations.java_crm.token_store import RedisTokenStore
from app.schemas.crm_followup_workflow import CrmFollowupCreateConfirmRequest
from app.services.assistant_conversation_state import RedisAssistantConversationState
from app.services.crm_followup_workflow_service import CrmFollowupWorkflowService
from app.services.workflow_idempotency_store import RedisWorkflowIdempotencyStore

router = APIRouter()


def get_crm_followup_workflow_service() -> CrmFollowupWorkflowService:
    """构建跟进记录写入 workflow 服务。"""
    settings = get_settings()
    java_crm_client = JavaCrmClient(
        settings=settings.java_crm,
        token_store=RedisTokenStore(settings.redis),
    )
    return CrmFollowupWorkflowService(
        java_crm_client,
        idempotency_store=RedisWorkflowIdempotencyStore(settings.redis),
    )


def get_assistant_conversation_state() -> RedisAssistantConversationState:
    settings = get_settings()
    return RedisAssistantConversationState(settings.redis)


@router.post("/workflow/followup/create/confirm", response_model=dict)
async def confirm_followup_create(
    payload: CrmFollowupCreateConfirmRequest,
    service: Annotated[
        CrmFollowupWorkflowService,
        Depends(get_crm_followup_workflow_service),
    ],
    conversation_state: Annotated[
        RedisAssistantConversationState,
        Depends(get_assistant_conversation_state),
    ],
) -> dict:
    """用户确认后新增跟进记录，并调用 Java CRM 原系统接口。"""
    try:
        result = await service.confirm_create_followup(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except JavaCrmError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if payload.conversation_id:
        conversation_state.clear_pending_workflow(payload.conversation_id)
    return success(result.model_dump(by_alias=True))
