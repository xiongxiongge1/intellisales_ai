from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.factory import create_llm_client
from app.core.config import get_settings
from app.core.response import success
from app.db.session import get_db_session
from app.integrations.java_crm.client import JavaCrmClient
from app.integrations.java_crm.metadata_cache import RedisMetadataCache
from app.integrations.java_crm.token_store import RedisTokenStore
from app.repositories.crm_metadata_repository import CrmMetadataRepository
from app.repositories.crm_resolution_repository import CrmResolutionRepository
from app.schemas.crm_workflow import CrmWorkflowPreviewCreate, CrmWorkflowPreviewResponse
from app.services.crm_workflow_service import CrmWorkflowDefaults, CrmWorkflowService
from app.services.java_crm_customer_resolution_service import JavaCrmPermissionCustomerResolver
from app.services.java_crm_metadata_cache_service import JavaCrmMetadataCacheService
from app.services.java_crm_user_service import JavaCrmCurrentUserService

router = APIRouter()


def get_crm_workflow_service(
    session: Annotated[Session, Depends(get_db_session)],
) -> CrmWorkflowService:
    """构建 CRM workflow 服务，接口层不直接访问大模型或数据库细节。"""
    settings = get_settings()
    java_crm_client = JavaCrmClient(
        settings=settings.java_crm,
        token_store=RedisTokenStore(settings.redis),
    )
    metadata_cache = RedisMetadataCache(settings.redis)
    return CrmWorkflowService(
        llm_client=create_llm_client(settings.llm),
        resolution_repository=CrmResolutionRepository(session),
        metadata_repository=CrmMetadataRepository(session),
        defaults=CrmWorkflowDefaults(
            customer_type_id=settings.crm_write.default_type_id,
            customer_category_id=settings.crm_write.default_category_id,
        ),
        lead_metadata_service=JavaCrmMetadataCacheService(
            java_crm_client=java_crm_client,
            cache=metadata_cache,
            ttl_seconds=settings.java_crm.metadata_ttl_seconds,
        ),
        current_user_service=JavaCrmCurrentUserService(
            java_crm_client=java_crm_client,
            cache=metadata_cache,
            ttl_seconds=settings.java_crm.token_ttl_seconds,
        ),
        permission_customer_resolver=JavaCrmPermissionCustomerResolver(java_crm_client),
    )


@router.post("/workflow/preview", response_model=dict)
async def preview_crm_workflow(
    payload: CrmWorkflowPreviewCreate,
    service: Annotated[CrmWorkflowService, Depends(get_crm_workflow_service)],
) -> dict:
    """解析用户输入并返回前端确认工作流，不直接写 CRM 业务表。"""
    try:
        preview = await service.preview(payload.text)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    data = CrmWorkflowPreviewResponse.model_validate(preview).model_dump(by_alias=True)
    return success(data)
