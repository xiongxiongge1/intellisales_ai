from fastapi import APIRouter, status

from app.schemas.ai_entry import AiEntrySessionCreate, AiEntrySessionCreated
from app.services.ai_entry_service import AiEntryService

router = APIRouter()


@router.post(
    "/sessions",
    response_model=dict,
    status_code=status.HTTP_201_CREATED,
)
def create_ai_entry_session(payload: AiEntrySessionCreate) -> dict:
    service = AiEntryService()
    created = service.create_session(payload)
    return {
        "code": 0,
        "message": "success",
        "data": AiEntrySessionCreated.model_validate(created).model_dump(by_alias=True),
    }
