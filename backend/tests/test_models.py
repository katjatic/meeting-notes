"""Database structure: constraints, cascade, immutability, and the migration."""

import os
import subprocess
import sys
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base
from app.models import ActionItem, ImmutableActionItemError, Note
from app.models.types import UTCDateTime

BACKEND_DIR = Path(__file__).parents[1]


def make_note(**overrides: object) -> Note:
    values: dict = {"text": "Ana sends the report.", "meeting_date": date(2026, 12, 1)}
    values.update(overrides)
    return Note(**values)


def make_action_item(**overrides: object) -> ActionItem:
    values: dict = {
        "task": "Send the report",
        "assignee": "Ana",
        "assigned_to_everyone": False,
        "due_date": None,
        "due_text": None,
        "note": None,
    }
    values.update(overrides)
    return ActionItem(**values)


# ----------------------------------------------------------------------------
# Constraints and cascade
# ----------------------------------------------------------------------------


def test_note_and_items_round_trip(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        note = make_note(action_items=[make_action_item(task="B"), make_action_item(task="A")])
        session.add(note)
        session.commit()
        note_id = note.id

    with session_factory() as session:
        saved = session.get(Note, note_id)
        assert saved is not None
        assert [item.task for item in saved.action_items] == ["B", "A"]
        assert saved.meeting_date == date(2026, 12, 1)
        assert saved.created_at.tzinfo is UTC
        assert all(item.done is False and item.completed_at is None for item in saved.action_items)


def test_item_without_an_existing_note_is_rejected(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        session.add(make_action_item(note_id=999))
        with pytest.raises(IntegrityError):
            session.commit()


def test_deleting_a_note_deletes_its_items_in_the_database(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        session.add(make_note(action_items=[make_action_item(), make_action_item()]))
        session.commit()

        # Raw SQL proves the database itself cascades, not just the ORM.
        session.execute(text("DELETE FROM notes"))
        session.commit()

        assert session.execute(text("SELECT COUNT(*) FROM action_items")).scalar() == 0


def test_required_columns_cannot_be_null(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        session.add(make_note(action_items=[make_action_item(task=None)]))
        with pytest.raises(IntegrityError):
            session.commit()


# ----------------------------------------------------------------------------
# Immutability of extracted items
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("column", "new_value"),
    [
        ("task", "Changed"),
        ("assignee", "Someone else"),
        ("assigned_to_everyone", True),
        ("due_date", date(2030, 1, 1)),
        ("due_text", "never"),
        ("note", "changed"),
    ],
)
def test_immutable_columns_cannot_be_updated(
    session_factory: sessionmaker[Session], column: str, new_value: object
) -> None:
    with session_factory() as session:
        note = make_note(action_items=[make_action_item()])
        session.add(note)
        session.commit()

        item = note.action_items[0]
        setattr(item, column, new_value)
        with pytest.raises(ImmutableActionItemError, match=column):
            session.commit()


def test_done_and_completed_at_can_be_updated(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        note = make_note(action_items=[make_action_item()])
        session.add(note)
        session.commit()

        item = note.action_items[0]
        item.done = True
        item.completed_at = datetime.now(UTC)
        session.commit()

        assert item.done is True


def test_assigning_the_same_value_is_not_a_change(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        note = make_note(action_items=[make_action_item(task="Same")])
        session.add(note)
        session.commit()

        note.action_items[0].task = "Same"
        session.commit()


# ----------------------------------------------------------------------------
# UTCDateTime
# ----------------------------------------------------------------------------


def test_utc_datetime_stores_naive_utc_and_returns_aware_utc() -> None:
    column_type = UTCDateTime()
    # 14:00 at UTC+2 is 12:00 UTC.
    local_time = datetime(2026, 12, 1, 14, 0, tzinfo=timezone(timedelta(hours=2)))

    stored = column_type.process_bind_param(local_time, dialect=None)  # type: ignore[arg-type]
    assert stored == datetime(2026, 12, 1, 12, 0)
    assert stored.tzinfo is None
    assert column_type.process_result_value(stored, dialect=None).tzinfo is UTC  # type: ignore[arg-type, union-attr]


def test_utc_datetime_rejects_naive_datetimes() -> None:
    with pytest.raises(ValueError, match="Naive datetime"):
        UTCDateTime().process_bind_param(datetime(2026, 12, 1), dialect=None)  # type: ignore[arg-type]


# ----------------------------------------------------------------------------
# Migration
# ----------------------------------------------------------------------------


@pytest.fixture
def migrated_database(tmp_path: Path) -> Path:
    database_path = tmp_path / "migrated.db"
    # A subprocess runs the real `alembic` command exactly like the README tells users to,
    # and keeps alembic's logging setup away from the other tests.
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env={**os.environ, "DATABASE_PATH": str(database_path)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return database_path


def test_migration_creates_the_expected_tables(migrated_database: Path) -> None:
    inspector = inspect(create_engine(f"sqlite:///{migrated_database}"))

    assert {"notes", "action_items"} <= set(inspector.get_table_names())
    columns = {column["name"] for column in inspector.get_columns("action_items")}
    assert {"done", "completed_at", "due_date", "due_text", "assigned_to_everyone"} <= columns
    (foreign_key,) = inspector.get_foreign_keys("action_items")
    assert foreign_key["referred_table"] == "notes"
    assert foreign_key["options"]["ondelete"] == "CASCADE"


def test_migration_matches_the_models(migrated_database: Path) -> None:
    # Catches a model change that was made without a new migration.
    engine = create_engine(f"sqlite:///{migrated_database}")
    with engine.connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)

    assert differences == []
