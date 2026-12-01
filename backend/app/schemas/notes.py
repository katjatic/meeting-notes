"""Request and response models of the public API."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_NOTE_LENGTH = 20_000
MAX_AUTHOR_LENGTH = 100


class ExtractRequest(BaseModel):
    """Body of POST /notes/extract."""

    # Whitespace is stripped before the length check, so "   " counts as empty.
    model_config = ConfigDict(str_strip_whitespace=True)

    text: str = Field(min_length=1, max_length=MAX_NOTE_LENGTH)
    meeting_date: date | None = None
    # Who submits the notes. "I" in the notes then means this person.
    author: str | None = Field(default=None, max_length=MAX_AUTHOR_LENGTH)

    @field_validator("author")
    @classmethod
    def blank_author_means_no_author(cls, author: str | None) -> str | None:
        return author or None


class ActionItemRead(BaseModel):
    """An extracted action item. Only `done` can change after creation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    task: str
    assignee: str | None
    assigned_to_everyone: bool
    due_date: date | None
    due_text: str | None
    note: str | None
    done: bool
    completed_at: datetime | None


class NoteRead(BaseModel):
    """A saved meeting note with its action items."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    text: str
    meeting_date: date | None
    author: str | None
    created_at: datetime
    action_items: list[ActionItemRead]


class ActionItemUpdate(BaseModel):
    """Body of PATCH /action-items/{id}. Any field other than `done` is rejected."""

    model_config = ConfigDict(extra="forbid")

    done: bool


class ErrorResponse(BaseModel):
    """Body of every error response."""

    detail: str
