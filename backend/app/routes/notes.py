from fastapi import APIRouter

from app.dependencies import DbSession, HealthTracker, LLMProviders, Today
from app.schemas.notes import ExtractRequest, NoteRead
from app.services import extraction_service, notes_repository
from app.services.presentation import present_note

router = APIRouter(prefix="/notes", tags=["notes"])


@router.post("/extract", response_model=NoteRead, status_code=201)
def extract_notes(
    request: ExtractRequest,
    db: DbSession,
    providers: LLMProviders,
    health: HealthTracker,
    today: Today,
) -> NoteRead:
    note = extraction_service.extract_and_save(
        db, providers, health, request.text, request.meeting_date, today, request.author
    )
    return present_note(note)


@router.get("", response_model=list[NoteRead])
def get_notes(db: DbSession) -> list[NoteRead]:
    return [present_note(note) for note in notes_repository.list_notes(db)]
