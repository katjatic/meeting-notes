import pytest
from pydantic import ValidationError

from app.schemas.llm import LLMActionItem, LLMExtraction
from app.schemas.notes import (
    MAX_AUTHOR_LENGTH,
    MAX_NOTE_LENGTH,
    ActionItemUpdate,
    ExtractRequest,
)


def valid_llm_item(**overrides: object) -> dict:
    item = {
        "task": "Send the report",
        "assignee": "Ana",
        "assigned_to_everyone": False,
        "due_date": "2026-12-05",
        "due_text": "next Friday",
        "note": None,
    }
    item.update(overrides)
    return item


# ----------------------------------------------------------------------------
# ExtractRequest
# ----------------------------------------------------------------------------


def test_extract_request_strips_whitespace() -> None:
    assert ExtractRequest(text="  hello  ").text == "hello"


@pytest.mark.parametrize("text", ["", "   ", "\n\t"])
def test_extract_request_rejects_empty_text(text: str) -> None:
    with pytest.raises(ValidationError):
        ExtractRequest(text=text)


def test_extract_request_rejects_too_long_text() -> None:
    with pytest.raises(ValidationError):
        ExtractRequest(text="a" * (MAX_NOTE_LENGTH + 1))


def test_extract_request_accepts_maximum_length() -> None:
    assert len(ExtractRequest(text="a" * MAX_NOTE_LENGTH).text) == MAX_NOTE_LENGTH


# ----------------------------------------------------------------------------
# ActionItemUpdate (immutability of action items)
# ----------------------------------------------------------------------------


def test_action_item_update_accepts_done_only() -> None:
    assert ActionItemUpdate(done=True).done is True


@pytest.mark.parametrize("extra_field", ["task", "assignee", "due_date", "id"])
def test_action_item_update_rejects_any_other_field(extra_field: str) -> None:
    with pytest.raises(ValidationError):
        ActionItemUpdate.model_validate({"done": True, extra_field: "changed"})


# ----------------------------------------------------------------------------
# LLM output schema
# ----------------------------------------------------------------------------


def test_llm_extraction_accepts_empty_list() -> None:
    assert LLMExtraction.model_validate({"action_items": []}).action_items == []


def test_llm_extraction_accepts_valid_item() -> None:
    result = LLMExtraction.model_validate({"action_items": [valid_llm_item()]})
    assert result.action_items[0].assignee == "Ana"


def test_llm_item_allows_everyone_without_assignee() -> None:
    item = LLMActionItem.model_validate(valid_llm_item(assignee=None, assigned_to_everyone=True))
    assert item.assigned_to_everyone is True


def test_llm_item_rejects_assignee_together_with_everyone() -> None:
    with pytest.raises(ValidationError):
        LLMActionItem.model_validate(valid_llm_item(assigned_to_everyone=True))


@pytest.mark.parametrize("bad_date", ["not a date", "2026-13-40", "05.12.2026"])
def test_llm_item_rejects_invalid_due_date(bad_date: str) -> None:
    with pytest.raises(ValidationError):
        LLMActionItem.model_validate(valid_llm_item(due_date=bad_date))


def test_llm_item_rejects_empty_task() -> None:
    with pytest.raises(ValidationError):
        LLMActionItem.model_validate(valid_llm_item(task="  "))


def test_llm_item_rejects_missing_key() -> None:
    item = valid_llm_item()
    del item["note"]
    with pytest.raises(ValidationError):
        LLMActionItem.model_validate(item)


def test_llm_item_rejects_unknown_key() -> None:
    with pytest.raises(ValidationError):
        LLMActionItem.model_validate(valid_llm_item(priority="high"))


def test_llm_extraction_rejects_missing_action_items_key() -> None:
    with pytest.raises(ValidationError):
        LLMExtraction.model_validate({})


# ----------------------------------------------------------------------------
# Author
# ----------------------------------------------------------------------------


def test_author_is_optional_and_stripped() -> None:
    assert ExtractRequest(text="x").author is None
    assert ExtractRequest(text="x", author="  Mojca ").author == "Mojca"


@pytest.mark.parametrize("blank", ["", "   "])
def test_blank_author_becomes_none(blank: str) -> None:
    assert ExtractRequest(text="x", author=blank).author is None


def test_author_has_a_maximum_length() -> None:
    assert ExtractRequest(text="x", author="a" * MAX_AUTHOR_LENGTH).author
    with pytest.raises(ValidationError):
        ExtractRequest(text="x", author="a" * (MAX_AUTHOR_LENGTH + 1))
