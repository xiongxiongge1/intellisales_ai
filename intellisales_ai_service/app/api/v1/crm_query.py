from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.factory import create_llm_client
from app.core.config import get_settings
from app.core.response import success
from app.db.session import get_db_session
from app.integrations.java_crm.client import JavaCrmClient
from app.integrations.java_crm.token_store import RedisTokenStore
from app.repositories.crm_query_repository import CrmQueryRepository
from app.repositories.crm_resolution_repository import CrmResolutionRepository
from app.schemas.crm_query import CrmQueryCreate, CrmQueryResponse
from app.services.crm_query_service import CrmQueryService
from app.services.java_crm_leads_service import JavaCrmLeadsService

router = APIRouter()


def get_crm_query_service(
    session: Annotated[Session, Depends(get_db_session)],
) -> CrmQueryService:
    """构建 CRM 查询服务，接口层不直接拼 SQL。"""
    settings = get_settings()
    java_crm_client = JavaCrmClient(
        settings=settings.java_crm,
        token_store=RedisTokenStore(settings.redis),
    )
    return CrmQueryService(
        llm_client=create_llm_client(settings.llm),
        resolution_repository=CrmResolutionRepository(session),
        query_repository=CrmQueryRepository(session),
        lead_pool_service=JavaCrmLeadsService(java_crm_client),
        java_crm_query_service=java_crm_client,
    )


@router.post("/query", response_model=dict)
async def query_crm(
    payload: CrmQueryCreate,
    service: Annotated[CrmQueryService, Depends(get_crm_query_service)],
) -> dict:
    """自然语言查询 CRM 数据，只读，不写库。"""
    try:
        query_result = await service.query(payload.text)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    data = CrmQueryResponse.model_validate(query_result).model_dump(by_alias=True)
    return success(data)
