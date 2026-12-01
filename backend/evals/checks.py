"""Checks of an LLM answer against the expectations in tests/fixtures/notes_cases.json.

The format of the expectations is described at the top of that file.
"""

from typing import Any

from app.schemas.llm import LLMActionItem

MISSING = object()


def _same(expected: str | None, actual: str | None) -> bool:
    if expected is None or actual is None:
        return expected is actual
    return expected.casefold() == actual.casefold()


def _contains(needle: str, text: str | None) -> bool:
    return text is not None and needle.casefold() in text.casefold()


def _due_date_text(item: LLMActionItem) -> str | None:
    return item.due_date.isoformat() if item.due_date else None


def item_matches(entry: dict[str, Any], item: LLMActionItem) -> bool:
    """True if the item satisfies every key of one expected entry."""
    checks = {
        "task_contains": lambda value: _contains(value, item.task),
        # The task must give context: at least one of these words (for example the occasion).
        "task_contains_any": lambda words: any(_contains(word, item.task) for word in words),
        "assignee": lambda value: _same(value, item.assignee),
        # Several people for one task: the assignee text must name every one of them.
        "assignee_contains_all": lambda names: all(
            _contains(name, item.assignee) for name in names
        ),
        "assigned_to_everyone": lambda value: item.assigned_to_everyone is value,
        "due_date": lambda value: _same(value, _due_date_text(item)),
        "due_text": lambda value: _same(value, item.due_text),
        "due_text_contains": lambda value: _contains(value, item.due_text),
        "due_any_of": lambda values: any(
            _same(value, _due_date_text(item)) or _contains(value, item.due_text)
            for value in values
        ),
    }
    unknown = set(entry) - set(checks)
    if unknown:
        raise ValueError(f"Unknown expectation keys: {sorted(unknown)}")
    return all(checks[key](value) for key, value in entry.items())


def check_expectations(expected: dict[str, Any], items: list[LLMActionItem]) -> list[str]:
    """Return the failed expectations as readable messages (empty list = all passed)."""
    failures: list[str] = []

    bounds = expected.get("item_count", {})
    if len(items) < bounds.get("min", 0) or len(items) > bounds.get("max", len(items)):
        failures.append(f"expected {bounds} action items, got {len(items)}")

    for entry in expected.get("items", []):
        if not any(item_matches(entry, item) for item in items):
            failures.append(f"no action item matches {entry}")

    for rule in expected.get("task_contains_counts", []):
        count = sum(_contains(rule["text"], item.task) for item in items)
        if count != rule["count"]:
            failures.append(f"expected {rule['count']} task(s) with '{rule['text']}', got {count}")

    for forbidden in expected.get("no_task_contains", []):
        if any(_contains(forbidden, item.task) for item in items):
            failures.append(f"a task contains '{forbidden}'")

    if expected.get("all_due_dates_null") and any(item.due_date for item in items):
        failures.append("a due date was invented (no meeting date was given)")

    words = expected.get("task_words")
    for item in items if words else []:
        count = len(item.task.split())
        if count < words.get("min", 0) or count > words.get("max", count):
            failures.append(f"'{item.task}' has {count} words, expected {words}")

    if expected.get("due_date_needs_wording"):
        for item in items:
            if item.due_date is not None and not item.due_text:
                failures.append(f"'{item.task}' has a due date but no words of the notes for it")

    if expected.get("all_notes_null") and any(item.note for item in items):
        failures.append("a note was written for a clear task")

    return failures


def review_hints(expected: dict[str, Any], items: list[LLMActionItem]) -> list[str]:
    """Things a person should look at. They cannot be checked automatically."""
    if not expected.get("notes_null_except_unclear"):
        return []
    return [f"note on '{item.task}': {item.note}" for item in items if item.note]
