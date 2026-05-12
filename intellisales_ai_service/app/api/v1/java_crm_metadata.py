from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import get_settings
from app.core.response import success
from app.integrations.java_crm.client import JavaCrmClient, JavaCrmError
from app.integrations.java_crm.metadata_cache import RedisMetadataCache
from app.integrations.java_crm.token_store import RedisTokenStore
from app.services.java_crm_metadata_cache_service import JavaCrmMetadataCacheService

router = APIRouter()


def get_java_crm_metadata_cache_service() -> JavaCrmMetadataCacheService:
    """构建 Java CRM 线索元数据缓存服务。"""
    settings = get_settings()
    java_crm_client = JavaCrmClient(
        settings=settings.java_crm,
        token_store=RedisTokenStore(settings.redis),
    )
    return JavaCrmMetadataCacheService(
        java_crm_client=java_crm_client,
        cache=RedisMetadataCache(settings.redis),
        ttl_seconds=settings.java_crm.metadata_ttl_seconds,
    )


@router.post("/lead-metadata/refresh", response_model=dict)
async def refresh_lead_metadata(
    service: Annotated[
        JavaCrmMetadataCacheService,
        Depends(get_java_crm_metadata_cache_service),
    ],
) -> dict[str, Any]:
    """手动刷新线索新增所需的 Java CRM 字典到 Redis。"""
    try:
        result = await service.refresh_all()
    except JavaCrmError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return success(result)


@router.get("/lead-metadata", response_model=dict)
async def get_all_lead_metadata(
    service: Annotated[
        JavaCrmMetadataCacheService,
        Depends(get_java_crm_metadata_cache_service),
    ],
) -> dict[str, Any]:
    """读取 Redis 中的全部线索元数据聚合缓存。"""
    cached = service.get_all()
    if cached is None:
        raise HTTPException(status_code=404, detail="线索元数据缓存不存在，请先刷新")
    return success(cached)


@router.get("/lead-metadata/{metadata_key}", response_model=dict)
async def get_lead_metadata_group(
    metadata_key: str,
    service: Annotated[
        JavaCrmMetadataCacheService,
        Depends(get_java_crm_metadata_cache_service),
    ],
) -> dict[str, Any]:
    """读取 Redis 中的单个线索元数据分组。"""
    cached = service.get_group(metadata_key)
    if cached is None:
        raise HTTPException(status_code=404, detail=f"线索元数据缓存不存在：{metadata_key}")
    return success(cached)
