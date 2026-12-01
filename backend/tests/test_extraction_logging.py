"""The extraction service must write exactly one log record per extraction attempt.

The record format itself is tested in test_logging_setup.py. These tests check that the
service writes it on every path, including failures (see CLAUDE.md, Logging).
"""

import logging
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.logging_config import APP_LOGGER_NAME, EXTRACTION_LOGGER_NAME
from app.main import app
from app.services import extraction_logging, extraction_service
from app.services.llm import ProviderError, ProviderTimeout
from app.services.notes_repository import NoteSaveError
from tests.fakes import FakeProvider
from tests.helpers import extract, llm_response, make_item, working_provider

ConfigureLLM = Callable[..., None]


@pytest.fixture(autouse=True)
def capture_logs(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO, logger=EXTRACTION_LOGGER_NAME)
    caplog.set_level(logging.INFO, logger=APP_LOGGER_NAME)


def records_of(caplog: pytest.LogCaptureFixture, logger_name: str) -> list[dict[str, Any]]:
    return [
        record.data  # type: ignore[attr-defined]
        for record in caplog.records
        if record.name == logger_name and hasattr(record, "data")
    ]


def test_successful_extraction_logs_full_text_and_raw_response(
    client: TestClient, configure_llm: ConfigureLLM, caplog: pytest.LogCaptureFixture
):
    raw = llm_response([make_item()])
    configure_llm(FakeProvider("groq", response=raw))
    note_text = "Sestanek.\nAna pošlje poročilo do petka.\nŠumniki: č, š, ž."

    extract(client, text=note_text, meeting_date="2026-12-01")

    (record,) = records_of(caplog, EXTRACTION_LOGGER_NAME)
    assert record["outcome"] == "success"
    assert record["note_text"] == note_text
    assert record["meeting_date"] == "2026-12-01"
    assert record["item_count"] == 1
    assert record["attempts"][0]["provider"] == "groq"
    assert record["attempts"][0]["raw_response"] == raw
    assert record["request_id"]


def test_very_long_note_text_is_logged_in_full(
    client: TestClient, configure_llm: ConfigureLLM, caplog: pytest.LogCaptureFixture
):
    configure_llm(working_provider(items=[]))
    note_text = "word " * 3000

    extract(client, text=note_text)

    (record,) = records_of(caplog, EXTRACTION_LOGGER_NAME)
    assert record["note_text"] == note_text.strip()


def test_invalid_json_is_logged_with_the_raw_response(
    client: TestClient, configure_llm: ConfigureLLM, caplog: pytest.LogCaptureFixture
):
    raw = '{"action_items": [oops'
    configure_llm(FakeProvider("groq", response=raw))

    extract(client)

    (record,) = records_of(caplog, EXTRACTION_LOGGER_NAME)
    assert record["outcome"] == "invalid_json"
    assert record["attempts"][0]["raw_response"] == raw


def test_schema_mismatch_is_logged_with_the_raw_response(
    client: TestClient, configure_llm: ConfigureLLM, caplog: pytest.LogCaptureFixture
):
    raw = llm_response([make_item(due_date="05.12.2026")])
    configure_llm(FakeProvider("groq", response=raw))

    extract(client)

    (record,) = records_of(caplog, EXTRACTION_LOGGER_NAME)
    assert record["outcome"] == "schema_mismatch"
    assert record["attempts"][0]["raw_response"] == raw


def test_fallback_logs_both_attempts_in_one_record(
    client: TestClient, configure_llm: ConfigureLLM, caplog: pytest.LogCaptureFixture
):
    raw = llm_response([make_item()])
    configure_llm(
        FakeProvider("groq", error=ProviderError("rate limit")),
        FakeProvider("google", response=raw),
    )

    extract(client)

    (record,) = records_of(caplog, EXTRACTION_LOGGER_NAME)
    first, second = record["attempts"]
    assert record["outcome"] == "success"
    assert (first["provider"], first["raw_response"]) == ("groq", None)
    assert "rate limit" in first["error"]
    assert (second["provider"], second["raw_response"], second["error"]) == ("google", raw, None)


def test_provider_error_is_logged_as_an_error(
    client: TestClient, configure_llm: ConfigureLLM, caplog: pytest.LogCaptureFixture
):
    configure_llm(
        FakeProvider("groq", error=ProviderError("down")),
        FakeProvider("google", error=ProviderError("also down")),
    )

    extract(client)

    (record,) = records_of(caplog, EXTRACTION_LOGGER_NAME)
    assert record["outcome"] == "provider_error"
    assert [attempt["error"] for attempt in record["attempts"]] == ["down", "also down"]
    assert [r.levelno for r in caplog.records if r.name == EXTRACTION_LOGGER_NAME] == [
        logging.ERROR
    ]


def test_timeout_is_logged_with_its_own_outcome(
    client: TestClient, configure_llm: ConfigureLLM, caplog: pytest.LogCaptureFixture
):
    configure_llm(
        FakeProvider("groq", error=ProviderTimeout("slow")),
        FakeProvider("google", error=ProviderTimeout("slow")),
    )

    extract(client)

    (record,) = records_of(caplog, EXTRACTION_LOGGER_NAME)
    assert record["outcome"] == "timeout"


def test_each_extraction_writes_exactly_one_record_with_its_own_request_id(
    client: TestClient, configure_llm: ConfigureLLM, caplog: pytest.LogCaptureFixture
):
    configure_llm(working_provider(items=[]))

    extract(client, text="first")
    extract(client, text="second")

    first, second = records_of(caplog, EXTRACTION_LOGGER_NAME)
    assert first["request_id"] != second["request_id"]
    assert (first["note_text"], second["note_text"]) == ("first", "second")


def test_slow_extraction_is_reported_as_a_missed_target(
    client: TestClient,
    configure_llm: ConfigureLLM,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
):
    # A target of 0 ms makes any extraction "slow" without sleeping for 2 seconds in a test.
    monkeypatch.setattr(extraction_logging, "EXTRACTION_TARGET_MS", 0)
    configure_llm(FakeProvider("groq", response=llm_response([]), delay_seconds=0.01))

    extract(client)

    (record,) = records_of(caplog, EXTRACTION_LOGGER_NAME)
    assert record["target_missed"] is True
    assert record["duration_ms"] > 0
    assert [r.levelno for r in caplog.records if r.name == EXTRACTION_LOGGER_NAME] == [
        logging.WARNING
    ]


def test_rejected_request_is_logged_without_the_text_and_is_not_an_extraction(
    client: TestClient, configure_llm: ConfigureLLM, caplog: pytest.LogCaptureFixture
):
    provider = working_provider()
    configure_llm(provider)
    secret_text = "x" * 20_001 + " CONFIDENTIAL"

    extract(client, text=secret_text)

    assert records_of(caplog, EXTRACTION_LOGGER_NAME) == []
    (record,) = records_of(caplog, APP_LOGGER_NAME)
    assert record["text_length"] == len(secret_text)
    assert record["reason"]
    assert "CONFIDENTIAL" not in str(record)
    assert "CONFIDENTIAL" not in caplog.text


# ----------------------------------------------------------------------------
# Failures after the LLM answered, and unexpected errors
# ----------------------------------------------------------------------------


def test_database_failure_returns_500_and_is_logged(
    client: TestClient,
    configure_llm: ConfigureLLM,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
):
    def failing_save(*_args: Any, **_kwargs: Any) -> None:
        raise NoteSaveError("The note and its action items could not be saved")

    monkeypatch.setattr(extraction_service, "create_note_with_items", failing_save)
    configure_llm(working_provider())

    response = extract(client)

    assert response.status_code == 500
    assert response.json() == {"detail": "The note and its action items could not be saved"}
    (record,) = records_of(caplog, EXTRACTION_LOGGER_NAME)
    assert record["outcome"] == "save_failed"
    assert record["attempts"][0]["raw_response"] is not None


def test_unexpected_error_still_writes_the_log_record(
    client: TestClient, configure_llm: ConfigureLLM, caplog: pytest.LogCaptureFixture
):
    class BrokenProvider(FakeProvider):
        def complete(self, system_prompt: str, user_message: str) -> str:
            raise RuntimeError("bug in a provider")

    configure_llm(BrokenProvider("groq"))
    lenient_client = TestClient(app, raise_server_exceptions=False)

    response = lenient_client.post("/notes/extract", json={"text": "Some note text"})

    assert response.status_code == 500
    (record,) = records_of(caplog, EXTRACTION_LOGGER_NAME)
    assert record["outcome"] == "internal_error"
    assert record["note_text"] == "Some note text"


def test_author_is_part_of_the_log_record(
    client: TestClient, configure_llm: ConfigureLLM, caplog: pytest.LogCaptureFixture
):
    configure_llm(working_provider(items=[]))

    extract(client, author="Mojca")

    (record,) = records_of(caplog, EXTRACTION_LOGGER_NAME)
    assert record["author"] == "Mojca"


def test_the_log_records_which_date_the_relative_dates_were_counted_from(
    client: TestClient, configure_llm: ConfigureLLM, caplog: pytest.LogCaptureFixture
):
    configure_llm(working_provider(items=[]))

    extract(client)
    extract(client, meeting_date="2026-12-08")
    extract(client, text="Datum: 3. 12. 2026\nAna pošlje poročilo.")

    records = records_of(caplog, EXTRACTION_LOGGER_NAME)
    assert [r["meeting_date_used"] for r in records] == ["2026-12-01", "2026-12-08", "2026-12-03"]
    assert [r["meeting_date"] for r in records] == [None, "2026-12-08", None]
