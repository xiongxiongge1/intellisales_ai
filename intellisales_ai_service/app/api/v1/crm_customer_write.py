from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.response import success
from app.db.session import get_db_session
from app.repositories.crm_customer_mutation_repository import CrmCustomerMutationRepository
from app.repositories.crm_metadata_repository import CrmMetadataRepository
from app.schemas.crm_customer_write import CrmCustomerCreateConfirmRequest
from app.services.crm_customer_write_service import (
    CrmCustomerWriteDefaults,
    CrmCustomerWriteService,
    create_crm_customer_write_service,
)

router = APIRouter()


def get_crm_customer_write_service(
    session: Annotated[Session, Depends(get_db_session)],
) -> CrmCustomerWriteService:
    """构建 CRM 客户写库服务。"""
    settings = get_settings()
    crm_write = settings.crm_write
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
    )


@router.post("/workflow/customer/create/confirm", response_model=dict)
def confirm_customer_create(
    payload: CrmCustomerCreateConfirmRequest,
    service: Annotated[CrmCustomerWriteService, Depends(get_crm_customer_write_service)],
) -> dict:
    """用户确认后新增客户，并同步写入 sys_customer 与 crm_customer。"""
    try:
        result = service.confirm_customer_create(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    data = result.model_dump(by_alias=True)
    return success(data)
