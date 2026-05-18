from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import get_settings
from app.core.response import success
from app.integrations.java_crm.client import JavaCrmClient, JavaCrmError
from app.integrations.java_crm.token_store import RedisTokenStore
from app.schemas.crm_lead_assignment_workflow import (
    CrmLeadAssignConfirmRequest,
    CrmLeadAssignPrepareRequest,
    CrmLeadClaimConfirmRequest,
    CrmLeadClaimPrepareRequest,
)
from app.services.assistant_conversation_state import RedisAssistantConversationState
from app.services.crm_lead_assignment_workflow_service import (
    CrmLeadAssignmentWorkflowService,
)
from app.services.workflow_idempotency_store import RedisWorkflowIdempotencyStore

router = APIRouter()


def get_crm_lead_assignment_workflow_service() -> CrmLeadAssignmentWorkflowService:
    """Build the lead claim/assignment workflow service."""
    settings = get_settings()
    java_crm_client = JavaCrmClient(
        settings=settings.java_crm,
        token_store=RedisTokenStore(settings.redis),
    )
    return CrmLeadAssignmentWorkflowService(
        java_crm_client,
        idempotency_store=RedisWorkflowIdempotencyStore(settings.redis),
    )


def get_assistant_conversation_state() -> RedisAssistantConversationState:
    """Build the assistant conversation state service."""
    settings = get_settings()
    return RedisAssistantConversationState(settings.redis)


@router.post("/workflow/lead/claim/prepare", response_model=dict)
async def prepare_lead_claim(
    payload: CrmLeadClaimPrepareRequest,
    service: Annotated[
        CrmLeadAssignmentWorkflowService,
        Depends(get_crm_lead_assignment_workflow_service),
    ],
) -> dict:
    """Validate claiming public-pool leads without writing Java CRM."""
    try:
        result = await service.prepare_claim(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except JavaCrmError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return success(result.model_dump(by_alias=True))


@router.post("/workflow/lead/claim/confirm", response_model=dict)
async def confirm_lead_claim(
    payload: CrmLeadClaimConfirmRequest,
    service: Annotated[
        CrmLeadAssignmentWorkflowService,
        Depends(get_crm_lead_assignment_workflow_service),
    ],
    conversation_state: Annotated[
        RedisAssistantConversationState,
        Depends(get_assistant_conversation_state),
    ],
) -> dict:
    """Claim public-pool leads after user confirmation."""
    try:
        result = await service.confirm_claim(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except JavaCrmError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if payload.conversation_id:
        conversation_state.clear_pending_workflow(payload.conversation_id)
    return success(result.model_dump(by_alias=True))


@router.post("/workflow/lead/assign/prepare", response_model=dict)
async def prepare_lead_assign(
    payload: CrmLeadAssignPrepareRequest,
    service: Annotated[
        CrmLeadAssignmentWorkflowService,
        Depends(get_crm_lead_assignment_workflow_service),
    ],
) -> dict:
    """Validate assigning public-pool leads without writing Java CRM."""
    try:
        result = await service.prepare_assign(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except JavaCrmError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return success(result.model_dump(by_alias=True))


@router.post("/workflow/lead/assign/confirm", response_model=dict)
async def confirm_lead_assign(
    payload: CrmLeadAssignConfirmRequest,
    service: Annotated[
        CrmLeadAssignmentWorkflowService,
        Depends(get_crm_lead_assignment_workflow_service),
    ],
    conversation_state: Annotated[
        RedisAssistantConversationState,
        Depends(get_assistant_conversation_state),
    ],
) -> dict:
    """Assign public-pool leads after user confirmation."""
    try:
        result = await service.confirm_assign(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except JavaCrmError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if payload.conversation_id:
        conversation_state.clear_pending_workflow(payload.conversation_id)
    return success(result.model_dump(by_alias=True))
