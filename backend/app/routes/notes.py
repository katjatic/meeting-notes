from fastapi import APIRouter

from app.dependencies import DbSession, LLMProviders
from app.models import Note
from app.schemas.notes import ExtractRequest, NoteRead
from app.services import extraction_service, notes_repository

router = APIRouter(prefix="/notes", tags=["notes"])


@router.post("/extract", response_model=NoteRead, status_code=201)
def extract_notes(request: ExtractRequest, db: DbSession, providers: LLMProviders) -> Note:
    return extraction_service.extract_and_save(db, providers, request.text, request.meeting_date)


@router.get("", response_model=list[NoteRead])
def get_notes(db: DbSession) -> list[Note]:
    return notes_repository.list_notes(db)
