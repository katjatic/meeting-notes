from fastapi import APIRouter, HTTPException

from app.dependencies import DbSession
from app.models import ActionItem
from app.schemas.notes import ActionItemRead, ActionItemUpdate
from app.services import notes_repository

router = APIRouter(prefix="/action-items", tags=["action items"])


@router.patch("/{item_id}", response_model=ActionItemRead)
def update_action_item(item_id: int, update: ActionItemUpdate, db: DbSession) -> ActionItem:
    item = notes_repository.set_action_item_done(db, item_id, update.done)
    if item is None:
        raise HTTPException(status_code=404, detail=f"Action item {item_id} not found")
    return item
