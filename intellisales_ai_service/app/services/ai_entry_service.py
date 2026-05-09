from dataclasses import dataclass

from app.schemas.ai_entry import AiEntrySessionCreate
from app.utils.id_generator import generate_prefixed_id


@dataclass(frozen=True)
class AiEntrySessionRecord:
    session_id: str
    status: str
    touches_crm_tables: bool


class AiEntryService:
    def create_session(self, payload: AiEntrySessionCreate) -> AiEntrySessionRecord:
        _ = payload
        return AiEntrySessionRecord(
            session_id=generate_prefixed_id("aes"),
            status="created",
            touches_crm_tables=False,
        )
