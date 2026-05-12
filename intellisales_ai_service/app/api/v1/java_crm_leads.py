from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.config import get_settings
from app.core.response import success
from app.integrations.java_crm.client import JavaCrmClient, JavaCrmError
from app.integrations.java_crm.token_store import RedisTokenStore
from app.services.java_crm_leads_service import JavaCrmLeadsService

router = APIRouter()


def get_java_crm_leads_service() -> JavaCrmLeadsService:
    """构建线索 Java CRM 服务。

    这里统一装配配置、Redis token 缓存和 Java CRM 客户端，API 方法不直接接触 token。
    """
    settings = get_settings()
    token_store = RedisTokenStore(settings.redis)
    java_crm_client = JavaCrmClient(settings=settings.java_crm, token_store=token_store)
    return JavaCrmLeadsService(java_crm_client)


@router.get("/leads-pool/page", response_model=dict)
async def list_leads_pool_page(
    service: Annotated[JavaCrmLeadsService, Depends(get_java_crm_leads_service)],
    current: int = Query(default=1, ge=1, description="当前页码"),
    size: int = Query(default=50, ge=1, le=200, description="每页条数"),
) -> dict[str, Any]:
    """查询 Java CRM 线索池首页数据。

    这是第一阶段联调接口：验证 Python 后端能登录 Java CRM，并携带 token 调用原系统接口。
    """
    try:
        java_response = await service.list_leads_pool_page(current=current, size=size)
    except JavaCrmError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return success({"javaResponse": java_response})
