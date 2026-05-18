from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import get_settings
from app.core.response import success
from app.integrations.java_crm.client import JavaCrmClient, JavaCrmError
from app.integrations.java_crm.token_store import RedisTokenStore
from app.schemas.crm_lead_transition_workflow import (
    CrmLeadConversionPrepareRequest,
    CrmLeadTransitionConfirmRequest,
)
from app.services.assistant_conversation_state import RedisAssistantConversationState
from app.services.crm_lead_transition_workflow_service import CrmLeadTransitionWorkflowService
from app.services.workflow_idempotency_store import RedisWorkflowIdempotencyStore

router = APIRouter()


def get_crm_lead_transition_workflow_service() -> CrmLeadTransitionWorkflowService:
    """Build the lead conversion workflow service."""
    settings = get_settings()
    java_crm_client = JavaCrmClient(
        settings=settings.java_crm,
        token_store=RedisTokenStore(settings.redis),
    )
    return CrmLeadTransitionWorkflowService(
        java_crm_client,
        idempotency_store=RedisWorkflowIdempotencyStore(settings.redis),
    )


def get_assistant_conversation_state() -> RedisAssistantConversationState:
    """Build the assistant conversation state service."""
    settings = get_settings()
    return RedisAssistantConversationState(settings.redis)


@router.get("/crm/leads/{lead_id}/conversion-status", response_model=dict)
async def get_lead_conversion_status(
    lead_id: str,
    service: Annotated[
        CrmLeadTransitionWorkflowService,
        Depends(get_crm_lead_transition_workflow_service),
    ],
) -> dict:
    """Return whether a lead can be converted to customer/contact."""
    try:
        result = await service.get_conversion_status(lead_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except JavaCrmError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return success(result.model_dump(by_alias=True))


@router.post("/workflow/lead/conversion/prepare", response_model=dict)
async def prepare_lead_conversion(
    payload: CrmLeadConversionPrepareRequest,
    service: Annotated[
        CrmLeadTransitionWorkflowService,
        Depends(get_crm_lead_transition_workflow_service),
    ],
) -> dict:
    """Validate and preview lead conversion without writing Java CRM."""
    try:
        result = await service.prepare_conversion(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except JavaCrmError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return success(result.model_dump(by_alias=True))


@router.post("/workflow/lead/transition/confirm", response_model=dict)
async def confirm_lead_transition(
    payload: CrmLeadTransitionConfirmRequest,
    service: Annotated[
        CrmLeadTransitionWorkflowService,
        Depends(get_crm_lead_transition_workflow_service),
    ],
    conversation_state: Annotated[
        RedisAssistantConversationState,
        Depends(get_assistant_conversation_state),
    ],
) -> dict:
    """Execute lead conversion after user confirmation."""
    try:
        result = await service.confirm_transition_lead(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except JavaCrmError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if payload.conversation_id:
        conversation_state.clear_pending_workflow(payload.conversation_id)
    return success(result.model_dump(by_alias=True))
