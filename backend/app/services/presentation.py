"""Builds the API response models from the stored data."""

from app.models import ActionItem, Note
from app.schemas.notes import ActionItemRead, NoteRead
from app.services.assignee import resolve_assignee


def present_action_item(item: ActionItem, author: str | None) -> ActionItemRead:
    shown = ActionItemRead.model_validate(item)
    return shown.model_copy(update={"assignee": resolve_assignee(shown.assignee, author)})


def present_note(note: Note) -> NoteRead:
    shown = NoteRead.model_validate(note)
    items = [
        item.model_copy(update={"assignee": resolve_assignee(item.assignee, note.author)})
        for item in shown.action_items
    ]
    return shown.model_copy(update={"action_items": items})
