from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.response import success
from app.db.session import get_db_session
from app.integrations.java_crm.client import JavaCrmClient, JavaCrmError
from app.integrations.java_crm.metadata_cache import RedisMetadataCache
from app.integrations.java_crm.token_store import RedisTokenStore
from app.repositories.crm_customer_mutation_repository import CrmCustomerMutationRepository
from app.repositories.crm_metadata_repository import CrmMetadataRepository
from app.schemas.crm_customer_write import CrmCustomerCreateConfirmRequest
from app.services.crm_customer_write_service import (
    CrmCustomerWriteDefaults,
    CrmCustomerWriteService,
    create_crm_customer_write_service,
)
from app.services.java_crm_metadata_cache_service import JavaCrmMetadataCacheService

router = APIRouter()


def get_crm_customer_write_service(
    session: Annotated[Session, Depends(get_db_session)],
) -> CrmCustomerWriteService:
    """构建 CRM 客户新增服务。"""
    settings = get_settings()
    crm_write = settings.crm_write
    java_crm_client = JavaCrmClient(
        settings=settings.java_crm,
        token_store=RedisTokenStore(settings.redis),
    )
    return create_crm_customer_write_service(
        repository=CrmCustomerMutationRepository(session),
        metadata_repository=CrmMetadataRepository(session),
        worker_id=crm_write.snowflake_worker_id,
        defaults=CrmCustomerWriteDefaults(
            owner_id=crm_write.default_owner_id,
            org_id=crm_write.default_org_id,
            dept_id=crm_write.default_dept_id,
            group_customer_id=crm_write.default_group_customer_id,
            create_by=crm_write.default_create_by,
            state=crm_write.default_state,
            audit_state=crm_write.default_audit_state,
        ),
        lead_metadata_service=JavaCrmMetadataCacheService(
            java_crm_client=java_crm_client,
            cache=RedisMetadataCache(settings.redis),
            ttl_seconds=settings.java_crm.metadata_ttl_seconds,
        ),
        java_crm_client=java_crm_client,
    )


@router.post("/workflow/customer/create/confirm", response_model=dict)
async def confirm_customer_create(
    payload: CrmCustomerCreateConfirmRequest,
    service: Annotated[CrmCustomerWriteService, Depends(get_crm_customer_write_service)],
) -> dict:
    """用户确认后通过原 Java CRM 新增客户。"""
    try:
        result = await service.confirm_customer_create(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except JavaCrmError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    data = result.model_dump(by_alias=True)
    return success(data)
