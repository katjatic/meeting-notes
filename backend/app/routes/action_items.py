from fastapi import APIRouter, HTTPException

from app.dependencies import DbSession
from app.models import Note
from app.schemas.notes import ActionItemRead, ActionItemUpdate
from app.services import notes_repository
from app.services.presentation import present_action_item

router = APIRouter(prefix="/action-items", tags=["action items"])


@router.patch("/{item_id}", response_model=ActionItemRead)
def update_action_item(item_id: int, update: ActionItemUpdate, db: DbSession) -> ActionItemRead:
    item = notes_repository.set_action_item_done(db, item_id, update.done)
    if item is None:
        raise HTTPException(status_code=404, detail=f"Action item {item_id} not found")
    note = db.get(Note, item.note_id)
    return present_action_item(item, note.author if note else None)
