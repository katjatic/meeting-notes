from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Date, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.types import UTCDateTime, utc_now

if TYPE_CHECKING:
    from app.models.action_item import ActionItem


class Note(Base):
    """A raw meeting note that was submitted for extraction."""

    __tablename__ = "notes"

    id: Mapped[int] = mapped_column(primary_key=True)
    text: Mapped[str] = mapped_column(Text)
    meeting_date: Mapped[date | None] = mapped_column(Date)
    author: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)

    # passive_deletes: the database removes the items itself (ON DELETE CASCADE).
    action_items: Mapped[list["ActionItem"]] = relationship(
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ActionItem.id",
    )
