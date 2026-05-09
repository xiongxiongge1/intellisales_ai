from fastapi import APIRouter

from app.api.v1 import ai_entry, health

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(ai_entry.router, prefix="/ai-entry", tags=["ai-entry"])
