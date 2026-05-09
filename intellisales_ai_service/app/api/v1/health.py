from fastapi import APIRouter

from app.core.config import get_settings
from app.core.response import success

router = APIRouter()


@router.get("/health")
def health_check() -> dict:
    settings = get_settings()
    return success(
        {
            "service": settings.app_name,
            "environment": settings.app_env,
            "status": "ok",
        }
    )
