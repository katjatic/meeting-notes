import json
from typing import Any

from fastapi.testclient import TestClient

from tests.fakes import FakeProvider

DEFAULT_NOTE_TEXT = "Ana sends the report by Friday."


def make_item(**overrides: Any) -> dict[str, Any]:
    """A valid action item as the LLM returns it."""
    item: dict[str, Any] = {
        "task": "Send the report",
        "assignee": "Ana",
        "assigned_to_everyone": False,
        "due_date": "2026-12-04",
        "due_text": "by Friday",
        "note": None,
    }
    item.update(overrides)
    return item


def llm_response(items: list[dict[str, Any]]) -> str:
    """The compact one-line JSON the system prompt asks for."""
    return json.dumps({"action_items": items}, ensure_ascii=False, separators=(",", ":"))


def working_provider(name: str = "groq", items: list[dict[str, Any]] | None = None) -> FakeProvider:
    return FakeProvider(name, response=llm_response([make_item()] if items is None else items))


def extract(
    client: TestClient,
    text: str = DEFAULT_NOTE_TEXT,
    meeting_date: str | None = None,
    author: str | None = None,
) -> Any:
    body: dict[str, Any] = {"text": text}
    if meeting_date is not None:
        body["meeting_date"] = meeting_date
    if author is not None:
        body["author"] = author
    return client.post("/notes/extract", json=body)


def list_notes(client: TestClient) -> Any:
    return client.get("/notes").json()
