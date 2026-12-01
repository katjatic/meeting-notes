"""Persistence of notes and action items.

Every write is one short transaction that is committed or rolled back explicitly.
"""

import logging
from collections.abc import Sequence
from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.logging_config import APP_LOGGER_NAME
from app.models import ActionItem, Note
from app.models.types import utc_now
from app.schemas.llm import LLMActionItem

app_logger = logging.getLogger(APP_LOGGER_NAME)


class NoteSaveError(Exception):
    """Saving to the database failed. Nothing was saved."""


def create_note_with_items(
    db: Session,
    text: str,
    meeting_date: date | None,
    items: Sequence[LLMActionItem],
    author: str | None = None,
) -> Note:
    """Save a note and all its action items in one transaction (all or nothing)."""
    note = Note(
        text=text,
        meeting_date=meeting_date,
        author=author,
        action_items=[ActionItem(**item.model_dump(), done=False) for item in items],
    )
    try:
        db.add(note)
        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        raise NoteSaveError("The note and its action items could not be saved") from error
    return note


def list_notes(db: Session) -> list[Note]:
    """All notes with their action items, newest first."""
    statement = (
        select(Note)
        .options(selectinload(Note.action_items))
        # id is the tie-breaker for notes created within the same timestamp.
        .order_by(Note.created_at.desc(), Note.id.desc())
    )
    return list(db.scalars(statement))


def set_action_item_done(
    db: Session, item_id: int, done: bool, now: datetime | None = None
) -> ActionItem | None:
    """Set the done status of an item. Returns None if the item does not exist.

    completed_at is set when the item becomes done (an already done item keeps its
    original time) and cleared when it is marked as not done.
    """
    item = db.get(ActionItem, item_id)
    if item is None:
        return None

    if done and not item.done:
        item.completed_at = now or utc_now()
    elif not done:
        item.completed_at = None
    item.done = done

    try:
        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        raise NoteSaveError(f"Action item {item_id} could not be updated") from error
    return item


def delete_action_item(db: Session, item_id: int) -> bool:
    """Delete one action item. Returns False if it does not exist.

    Only an explicit decision of the user leads here (the interface asks to type "delete").
    The note with its original text stays. What was deleted is logged, and the raw answer of
    the model stays in the extraction log.
    """
    item = db.get(ActionItem, item_id)
    if item is None:
        return False

    details = {"item_id": item.id, "note_id": item.note_id, "task": item.task}
    try:
        db.delete(item)
        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        raise NoteSaveError(f"Action item {item_id} could not be deleted") from error
    app_logger.info("action item deleted", extra={"data": details})
    return True
