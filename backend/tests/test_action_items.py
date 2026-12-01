"""Behaviour of PATCH /action-items/{id}. Only `done` can ever change."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.helpers import extract, list_notes, make_item, working_provider

ConfigureLLM = Callable[..., None]


@pytest.fixture
def saved_item(client: TestClient, configure_llm: ConfigureLLM) -> dict[str, Any]:
    """An action item that was extracted and saved."""
    configure_llm(working_provider(items=[make_item()]))
    return extract(client).json()["action_items"][0]


def saved_items(client: TestClient) -> list[dict[str, Any]]:
    return [item for note in list_notes(client) for item in note["action_items"]]


def test_done_can_be_set_and_cleared(client: TestClient, saved_item: dict[str, Any]):
    url = f"/action-items/{saved_item['id']}"

    marked = client.patch(url, json={"done": True})
    assert marked.status_code == 200
    assert marked.json()["done"] is True
    assert marked.json()["completed_at"] is not None
    assert saved_items(client)[0]["done"] is True

    cleared = client.patch(url, json={"done": False})
    assert cleared.status_code == 200
    assert cleared.json()["done"] is False
    assert cleared.json()["completed_at"] is None
    assert saved_items(client)[0]["done"] is False
    assert saved_items(client)[0]["completed_at"] is None


def test_marking_done_changes_nothing_else(client: TestClient, saved_item: dict[str, Any]):
    response = client.patch(f"/action-items/{saved_item['id']}", json={"done": True})

    unchanged = {key: value for key, value in saved_item.items() if key != "completed_at"}
    updated = {key: value for key, value in response.json().items() if key != "completed_at"}
    assert updated == {**unchanged, "done": True}


def test_new_item_has_no_completion_time(saved_item: dict[str, Any]):
    assert saved_item["done"] is False
    assert saved_item["completed_at"] is None


def test_marking_done_again_keeps_the_original_completion_time(
    client: TestClient, saved_item: dict[str, Any]
):
    url = f"/action-items/{saved_item['id']}"
    first = client.patch(url, json={"done": True}).json()["completed_at"]

    second = client.patch(url, json={"done": True}).json()["completed_at"]

    assert first is not None
    assert second == first


def test_unknown_item_returns_404(client: TestClient, saved_item: dict[str, Any]):
    # The route must exist (an existing item can be patched) before 404 means "unknown item".
    assert client.patch(f"/action-items/{saved_item['id']}", json={"done": True}).status_code == 200

    response = client.patch(f"/action-items/{saved_item['id'] + 1000}", json={"done": True})

    assert response.status_code == 404
    assert isinstance(response.json()["detail"], str)


@pytest.mark.parametrize(
    "forbidden_field",
    [
        {"task": "Changed task"},
        {"assignee": "Someone else"},
        {"assigned_to_everyone": True},
        {"due_date": "2030-01-01"},
        {"due_text": "never"},
        {"note": "changed"},
        {"id": 12345},
        {"completed_at": "2030-01-01T00:00:00Z"},
    ],
    ids=lambda field: next(iter(field)),
)
def test_fields_other_than_done_are_rejected_and_nothing_changes(
    client: TestClient, saved_item: dict[str, Any], forbidden_field: dict[str, Any]
):
    response = client.patch(
        f"/action-items/{saved_item['id']}", json={"done": True, **forbidden_field}
    )

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], str)
    assert saved_items(client) == [saved_item]


@pytest.mark.parametrize("body", [{}, {"done": "maybe"}, {"done": None}], ids=str)
def test_invalid_body_is_rejected(client: TestClient, saved_item: dict[str, Any], body: Any):
    response = client.patch(f"/action-items/{saved_item['id']}", json=body)

    assert response.status_code == 422
    assert saved_items(client) == [saved_item]


def test_items_cannot_be_replaced(client: TestClient, saved_item: dict[str, Any]):
    response = client.put(f"/action-items/{saved_item['id']}", json={"done": True})

    assert response.status_code == 405
    assert saved_items(client) == [saved_item]


# ----------------------------------------------------------------------------
# Deleting an item (an explicit user decision, confirmed in the interface)
# ----------------------------------------------------------------------------


def test_an_item_can_be_deleted(client: TestClient, saved_item: dict[str, Any]):
    response = client.delete(f"/action-items/{saved_item['id']}")

    assert response.status_code == 204
    assert response.content == b""
    assert saved_items(client) == []


def test_deleting_an_item_keeps_the_note_and_the_other_items(
    client: TestClient, configure_llm: ConfigureLLM
):
    configure_llm(working_provider(items=[make_item(task="Keep me"), make_item(task="Delete me")]))
    note = extract(client, text="The original notes").json()
    to_delete = next(i for i in note["action_items"] if i["task"] == "Delete me")

    client.delete(f"/action-items/{to_delete['id']}")

    (remaining,) = list_notes(client)
    assert remaining["text"] == "The original notes"
    assert [item["task"] for item in remaining["action_items"]] == ["Keep me"]


def test_a_note_whose_last_item_was_deleted_stays(client: TestClient, saved_item: dict[str, Any]):
    client.delete(f"/action-items/{saved_item['id']}")

    (note,) = list_notes(client)
    assert note["action_items"] == []


def test_deleting_an_unknown_item_returns_404(client: TestClient, saved_item: dict[str, Any]):
    response = client.delete(f"/action-items/{saved_item['id'] + 1000}")

    assert response.status_code == 404
    assert isinstance(response.json()["detail"], str)
    assert saved_items(client) == [saved_item]


def test_an_item_can_only_be_deleted_once(client: TestClient, saved_item: dict[str, Any]):
    url = f"/action-items/{saved_item['id']}"
    assert client.delete(url).status_code == 204

    assert client.delete(url).status_code == 404


def test_a_deleted_item_cannot_be_changed_any_more(client: TestClient, saved_item: dict[str, Any]):
    url = f"/action-items/{saved_item['id']}"
    client.delete(url)

    assert client.patch(url, json={"done": True}).status_code == 404


def test_the_deletion_is_logged_with_what_was_deleted(
    client: TestClient, saved_item: dict[str, Any], caplog: pytest.LogCaptureFixture
):
    import logging

    caplog.set_level(logging.INFO, logger="app")

    client.delete(f"/action-items/{saved_item['id']}")

    (record,) = [r.data for r in caplog.records if hasattr(r, "data") and r.name == "app"]
    assert record["item_id"] == saved_item["id"]
    assert record["task"] == saved_item["task"]
    assert caplog.records[-1].getMessage() == "action item deleted"
