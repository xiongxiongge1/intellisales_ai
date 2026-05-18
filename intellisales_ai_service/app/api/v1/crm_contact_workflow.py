from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import get_settings
from app.core.response import success
from app.integrations.java_crm.client import JavaCrmClient, JavaCrmError
from app.integrations.java_crm.metadata_cache import RedisMetadataCache
from app.integrations.java_crm.token_store import RedisTokenStore
from app.db.session import get_db_session
from app.repositories.crm_metadata_repository import CrmMetadataRepository
from app.repositories.crm_resolution_repository import CrmResolutionRepository
from app.schemas.crm_contact_workflow import CrmContactCreateConfirmRequest
from app.services.assistant_conversation_state import RedisAssistantConversationState
from app.services.crm_contact_workflow_service import CrmContactWorkflowService
from app.services.java_crm_customer_resolution_service import JavaCrmPermissionCustomerResolver
from app.services.java_crm_metadata_cache_service import JavaCrmMetadataCacheService
from app.services.java_crm_user_service import JavaCrmCurrentUserService
from app.services.workflow_idempotency_store import RedisWorkflowIdempotencyStore
from sqlalchemy.orm import Session

router = APIRouter()


def get_crm_contact_workflow_service(
    session: Annotated[Session, Depends(get_db_session)],
) -> CrmContactWorkflowService:
    """构建联系人写入 workflow 服务。"""
    settings = get_settings()
    java_crm_client = JavaCrmClient(
        settings=settings.java_crm,
        token_store=RedisTokenStore(settings.redis),
    )
    metadata_cache = RedisMetadataCache(settings.redis)
    return CrmContactWorkflowService(
        java_crm_client,
        metadata_service=JavaCrmMetadataCacheService(
            java_crm_client=java_crm_client,
            cache=metadata_cache,
            ttl_seconds=settings.java_crm.metadata_ttl_seconds,
        ),
        user_metadata_repository=CrmMetadataRepository(session),
        customer_resolution_repository=CrmResolutionRepository(session),
        permission_customer_resolver=JavaCrmPermissionCustomerResolver(java_crm_client),
        current_user_service=JavaCrmCurrentUserService(
            java_crm_client=java_crm_client,
            cache=metadata_cache,
            ttl_seconds=settings.java_crm.token_ttl_seconds,
        ),
        idempotency_store=RedisWorkflowIdempotencyStore(settings.redis),
    )


def get_assistant_conversation_state() -> RedisAssistantConversationState:
    settings = get_settings()
    return RedisAssistantConversationState(settings.redis)


@router.post("/workflow/contact/create/confirm", response_model=dict)
async def confirm_contact_create(
    payload: CrmContactCreateConfirmRequest,
    service: Annotated[
        CrmContactWorkflowService,
        Depends(get_crm_contact_workflow_service),
    ],
    conversation_state: Annotated[
        RedisAssistantConversationState,
        Depends(get_assistant_conversation_state),
    ],
) -> dict:
    """用户确认后新增联系人，并调用 Java CRM 原系统接口。"""
    try:
        result = await service.confirm_create_contact(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except JavaCrmError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if payload.conversation_id:
        conversation_state.clear_pending_workflow(payload.conversation_id)
    return success(result.model_dump(by_alias=True))
