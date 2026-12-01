"""Behaviour of GET /notes (see docs/api-contract.md)."""

from collections.abc import Callable

from fastapi.testclient import TestClient

from tests.helpers import extract, list_notes, make_item, working_provider
from tests.markers import pending

ConfigureLLM = Callable[..., None]


@pending
def test_no_notes_returns_an_empty_list(client: TestClient):
    response = client.get("/notes")

    assert response.status_code == 200
    assert response.json() == []


@pending
def test_notes_are_returned_newest_first_with_their_items(
    client: TestClient, configure_llm: ConfigureLLM
):
    configure_llm(working_provider(items=[make_item(task="First note task")]))
    first = extract(client, text="first note").json()
    configure_llm(working_provider(items=[make_item(task="Second note task")]))
    second = extract(client, text="second note").json()

    notes = list_notes(client)

    assert [note["id"] for note in notes] == [second["id"], first["id"]]
    assert notes[0]["action_items"][0]["task"] == "Second note task"
    assert notes[1]["action_items"][0]["task"] == "First note task"


@pending
def test_note_without_action_items_is_listed(client: TestClient, configure_llm: ConfigureLLM):
    configure_llm(working_provider(items=[]))
    extract(client, text="nothing to do")

    (note,) = list_notes(client)

    assert note["action_items"] == []
