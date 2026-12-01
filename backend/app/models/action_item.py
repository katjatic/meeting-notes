from datetime import date, datetime

from sqlalchemy import Date, ForeignKey, Text, event, inspect
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Mapped, Mapper, mapped_column

from app.database import Base
from app.models.types import UTCDateTime

# Everything except these columns is fixed once the item is created.
MUTABLE_COLUMNS = {"done", "completed_at"}
IMMUTABLE_COLUMNS = (
    "note_id",
    "task",
    "assignee",
    "assigned_to_everyone",
    "due_date",
    "due_text",
    "note",
)


class ImmutableActionItemError(Exception):
    """An attempt was made to change a field that is fixed after creation."""


class ActionItem(Base):
    """An action item extracted from a note. Only `done` (and `completed_at`) can change."""

    __tablename__ = "action_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    note_id: Mapped[int] = mapped_column(ForeignKey("notes.id", ondelete="CASCADE"), index=True)
    task: Mapped[str] = mapped_column(Text)
    assignee: Mapped[str | None] = mapped_column(Text)
    assigned_to_everyone: Mapped[bool]
    due_date: Mapped[date | None] = mapped_column(Date)
    due_text: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    done: Mapped[bool] = mapped_column(default=False)
    # Set when `done` becomes true, cleared when it becomes false.
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


@event.listens_for(ActionItem, "before_update")
def reject_changes_to_immutable_columns(
    _mapper: Mapper[ActionItem], _connection: Connection, item: ActionItem
) -> None:
    # Defence in depth: the API only offers PATCH done, but a bug elsewhere in the code
    # must not be able to rewrite an extracted item either.
    state = inspect(item)
    changed = [name for name in IMMUTABLE_COLUMNS if state.attrs[name].history.has_changes()]
    if changed:
        raise ImmutableActionItemError(
            f"Action item {item.id} is immutable, cannot change: {', '.join(changed)}"
        )
