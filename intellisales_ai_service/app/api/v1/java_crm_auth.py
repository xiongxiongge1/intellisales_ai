from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import get_settings
from app.core.response import success
from app.integrations.java_crm.client import JavaCrmClient, JavaCrmError
from app.integrations.java_crm.metadata_cache import RedisMetadataCache
from app.integrations.java_crm.token_store import RedisTokenStore
from app.services.java_crm_auth_service import JavaCrmAuthService
from app.services.java_crm_user_service import JavaCrmCurrentUserService

router = APIRouter()


def get_java_crm_auth_service() -> JavaCrmAuthService:
    """Build Java CRM auth service from configured Redis and CRM settings."""
    settings = get_settings()
    token_store = RedisTokenStore(settings.redis)
    java_crm_client = JavaCrmClient(
        settings=settings.java_crm,
        token_store=token_store,
    )
    current_user_service = JavaCrmCurrentUserService(
        java_crm_client=java_crm_client,
        cache=RedisMetadataCache(settings.redis),
        ttl_seconds=settings.java_crm.token_ttl_seconds,
    )
    return JavaCrmAuthService(
        java_crm_client=java_crm_client,
        current_user_service=current_user_service,
    )


@router.post("/auth/login", response_model=dict)
async def login_java_crm(
    service: Annotated[JavaCrmAuthService, Depends(get_java_crm_auth_service)],
) -> dict[str, Any]:
    """Login to Java CRM and cache the current operator profile."""
    try:
        result = await service.login()
    except JavaCrmError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return success(result)


@router.get("/auth/status", response_model=dict)
async def get_java_crm_auth_status(
    service: Annotated[JavaCrmAuthService, Depends(get_java_crm_auth_service)],
) -> dict[str, Any]:
    """Check Java CRM auth status and return the cached/current operator profile."""
    result = await service.status()
    return success(result)


@router.post("/auth/logout", response_model=dict)
async def logout_java_crm(
    service: Annotated[JavaCrmAuthService, Depends(get_java_crm_auth_service)],
) -> dict[str, Any]:
    """Clear cached Java CRM login token."""
    result = await service.logout()
    return success(result)
