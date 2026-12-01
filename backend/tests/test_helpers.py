"""Tests of the test infrastructure itself. A mistake here would be hidden by xfail tests."""

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.services.llm import ProviderTimeout, get_llm_providers
from tests.fakes import FakeProvider
from tests.helpers import llm_response, make_item


def test_fake_provider_returns_response_and_records_calls() -> None:
    provider = FakeProvider("groq", response="hello")
    assert provider.complete("system", "user") == "hello"
    assert provider.calls == [("system", "user")]
    assert provider.call_count == 1


def test_fake_provider_raises_configured_error_and_still_records_the_call() -> None:
    provider = FakeProvider("groq", error=ProviderTimeout("too slow"))
    with pytest.raises(ProviderTimeout):
        provider.complete("system", "user")
    assert provider.call_count == 1


def test_fake_provider_without_response_fails_loudly() -> None:
    with pytest.raises(AssertionError):
        FakeProvider("groq").complete("system", "user")


def test_llm_response_is_compact_single_line_json() -> None:
    raw = llm_response([make_item(task="Pošlji poročilo")])
    assert "\n" not in raw
    assert ": " not in raw
    assert json.loads(raw)["action_items"][0]["task"] == "Pošlji poročilo"
    assert "Pošlji" in raw


def test_client_uses_the_configured_fake_providers(client: TestClient, configure_llm) -> None:
    provider = FakeProvider("groq", response="x")
    configure_llm(provider)
    from app.main import app

    assert app.dependency_overrides[get_llm_providers]() == [provider]


def test_in_memory_database_is_shared_across_threads(
    session_factory: sessionmaker[Session],
) -> None:
    import threading

    with session_factory() as session:
        session.execute(text("CREATE TABLE probe (id INTEGER)"))
        session.execute(text("INSERT INTO probe VALUES (1)"))
        session.commit()

    seen: list[int] = []

    def read_from_other_thread() -> None:
        with session_factory() as session:
            seen.extend(row[0] for row in session.execute(text("SELECT id FROM probe")))

    thread = threading.Thread(target=read_from_other_thread)
    thread.start()
    thread.join()
    assert seen == [1]


def test_foreign_keys_are_enforced_on_the_test_database(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory() as session:
        assert session.execute(text("PRAGMA foreign_keys")).scalar() == 1
