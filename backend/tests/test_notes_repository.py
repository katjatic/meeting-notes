"""Transactions and queries of the notes repository."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.models import ActionItem, Note
from app.schemas.llm import LLMActionItem
from app.services.notes_repository import (
    NoteSaveError,
    create_note_with_items,
    delete_action_item,
    list_notes,
    set_action_item_done,
)


def llm_item(**overrides: object) -> LLMActionItem:
    values: dict = {
        "task": "Send the report",
        "assignee": "Ana",
        "assigned_to_everyone": False,
        "due_date": date(2026, 12, 4),
        "due_text": "by Friday",
        "note": None,
    }
    values.update(overrides)
    return LLMActionItem(**values)


def count_rows(session: Session, model: type) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


# ----------------------------------------------------------------------------
# create_note_with_items
# ----------------------------------------------------------------------------


def test_note_and_items_are_saved_together(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        note = create_note_with_items(
            session,
            text="Ana sends the report.",
            meeting_date=date(2026, 12, 1),
            items=[llm_item(task="First"), llm_item(task="Second", assignee=None)],
        )

        assert note.id is not None
        assert [item.task for item in note.action_items] == ["First", "Second"]
        assert all(item.done is False for item in note.action_items)
        assert all(item.completed_at is None for item in note.action_items)
        assert note.action_items[0].due_date == date(2026, 12, 4)


def test_note_without_items_is_saved(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        note = create_note_with_items(session, "Nothing to do.", None, items=[])

        assert note.action_items == []
        assert count_rows(session, Note) == 1


def test_nothing_is_saved_when_one_item_fails(session_factory: sessionmaker[Session]) -> None:
    # model_construct skips validation, so the database rejects the missing task.
    broken_item = LLMActionItem.model_construct(
        task=None,
        assignee=None,
        assigned_to_everyone=False,
        due_date=None,
        due_text=None,
        note=None,
    )

    with session_factory() as session:
        with pytest.raises(NoteSaveError, match="could not be saved"):
            create_note_with_items(session, "Text", None, items=[llm_item(), broken_item])

        assert count_rows(session, Note) == 0
        assert count_rows(session, ActionItem) == 0


def test_session_is_usable_after_a_failed_save(session_factory: sessionmaker[Session]) -> None:
    broken_item = LLMActionItem.model_construct(
        task=None,
        assignee=None,
        assigned_to_everyone=False,
        due_date=None,
        due_text=None,
        note=None,
    )

    with session_factory() as session:
        with pytest.raises(NoteSaveError):
            create_note_with_items(session, "Broken", None, items=[broken_item])

        create_note_with_items(session, "Fine", None, items=[llm_item()])

        assert count_rows(session, Note) == 1


# ----------------------------------------------------------------------------
# list_notes
# ----------------------------------------------------------------------------


def test_no_notes_gives_an_empty_list(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        assert list_notes(session) == []


def test_notes_are_listed_newest_first_with_items_in_creation_order(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        create_note_with_items(session, "old", None, [llm_item(task="old 1")])
        create_note_with_items(
            session, "new", None, [llm_item(task="new 1"), llm_item(task="new 2")]
        )

        notes = list_notes(session)

        assert [note.text for note in notes] == ["new", "old"]
        assert [item.task for item in notes[0].action_items] == ["new 1", "new 2"]


# ----------------------------------------------------------------------------
# set_action_item_done
# ----------------------------------------------------------------------------


def saved_item_id(session: Session) -> int:
    note = create_note_with_items(session, "Text", None, [llm_item()])
    return note.action_items[0].id


def test_marking_done_sets_the_completion_time(session_factory: sessionmaker[Session]) -> None:
    moment = datetime(2026, 12, 2, 9, 30, tzinfo=UTC)
    with session_factory() as session:
        item = set_action_item_done(session, saved_item_id(session), True, now=moment)

        assert item is not None
        assert item.done is True
        assert item.completed_at == moment


def test_marking_not_done_clears_the_completion_time(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        item_id = saved_item_id(session)
        set_action_item_done(session, item_id, True)

        item = set_action_item_done(session, item_id, False)

        assert item is not None
        assert item.done is False
        assert item.completed_at is None


def test_marking_done_twice_keeps_the_first_completion_time(
    session_factory: sessionmaker[Session],
) -> None:
    first = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)
    second = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)
    with session_factory() as session:
        item_id = saved_item_id(session)
        set_action_item_done(session, item_id, True, now=first)

        item = set_action_item_done(session, item_id, True, now=second)

        assert item is not None
        assert item.completed_at == first


def test_completion_time_is_stored_in_the_database(session_factory: sessionmaker[Session]) -> None:
    moment = datetime(2026, 12, 2, 9, 30, tzinfo=UTC)
    with session_factory() as session:
        item_id = saved_item_id(session)
        set_action_item_done(session, item_id, True, now=moment)

    with session_factory() as session:
        stored = session.get(ActionItem, item_id)
        assert stored is not None
        assert stored.completed_at == moment


def test_unknown_item_returns_none(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        assert set_action_item_done(session, 999, True) is None


def test_marking_done_changes_no_other_field(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        item_id = saved_item_id(session)
        before = session.get(ActionItem, item_id)
        assert before is not None
        snapshot = (before.task, before.assignee, before.due_date, before.due_text, before.note)

        item = set_action_item_done(session, item_id, True)

        assert item is not None
        assert (item.task, item.assignee, item.due_date, item.due_text, item.note) == snapshot


def test_author_is_saved_with_the_note(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        with_author = create_note_with_items(session, "a", None, [], author="Mojca")
        without_author = create_note_with_items(session, "b", None, [])

        assert with_author.author == "Mojca"
        assert without_author.author is None


# ----------------------------------------------------------------------------
# delete_action_item
# ----------------------------------------------------------------------------


def test_deleting_removes_only_that_row(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        items = [llm_item(task="A"), llm_item(task="B")]
        note = create_note_with_items(session, "Text", None, items)
        first_id = note.action_items[0].id

        assert delete_action_item(session, first_id) is True

        assert [item.task for item in session.scalars(select(ActionItem))] == ["B"]
        assert count_rows(session, Note) == 1


def test_deleting_an_unknown_item_changes_nothing(session_factory: sessionmaker[Session]) -> None:
    with session_factory() as session:
        create_note_with_items(session, "Text", None, [llm_item()])

        assert delete_action_item(session, 999) is False

        assert count_rows(session, ActionItem) == 1


def test_a_failing_delete_is_rolled_back_with_a_clear_error(
    session_factory: sessionmaker[Session], monkeypatch: pytest.MonkeyPatch
) -> None:
    from sqlalchemy.exc import OperationalError

    with session_factory() as session:
        note = create_note_with_items(session, "Text", None, [llm_item()])
        item_id = note.action_items[0].id

        def failing_commit() -> None:
            raise OperationalError("DELETE", {}, Exception("disk full"))

        monkeypatch.setattr(session, "commit", failing_commit)
        with pytest.raises(NoteSaveError, match="could not be deleted"):
            delete_action_item(session, item_id)
        monkeypatch.undo()

        assert count_rows(session, ActionItem) == 1
