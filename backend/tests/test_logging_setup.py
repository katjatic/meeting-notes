import json
import logging
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from app.logging_config import (
    APP_LOGGER_NAME,
    EXTRACTION_LOGGER_NAME,
    _remove_handlers,
    setup_logging,
)
from app.services.extraction_logging import (
    EXTRACTION_TARGET_MS,
    ExtractionOutcome,
    ProviderAttempt,
    log_extraction,
    log_rejected_request,
    new_request_id,
)


@pytest.fixture
def log_dir(tmp_path: Path) -> Iterator[Path]:
    setup_logging(tmp_path)
    yield tmp_path
    for name in (APP_LOGGER_NAME, EXTRACTION_LOGGER_NAME):
        _remove_handlers(logging.getLogger(name))


def read_records(log_file: Path) -> list[dict]:
    return [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]


def write_extraction(
    outcome: ExtractionOutcome = ExtractionOutcome.SUCCESS,
    duration_ms: int = 500,
    attempts: list[ProviderAttempt] | None = None,
    note_text: str = "Ana pripravi porocilo do petka.",
) -> None:
    log_extraction(
        request_id=new_request_id(),
        note_text=note_text,
        meeting_date=date(2026, 12, 1),
        attempts=attempts or [ProviderAttempt("groq", 400, raw_response='{"action_items":[]}')],
        outcome=outcome,
        item_count=0,
        duration_ms=duration_ms,
    )


def test_setup_creates_console_and_file_handlers(log_dir: Path) -> None:
    for name in (APP_LOGGER_NAME, EXTRACTION_LOGGER_NAME):
        handler_types = {type(handler).__name__ for handler in logging.getLogger(name).handlers}
        assert handler_types == {"StreamHandler", "RotatingFileHandler"}


def test_setup_twice_does_not_duplicate_records(log_dir: Path) -> None:
    setup_logging(log_dir)
    write_extraction()
    assert len(read_records(log_dir / "extractions.log")) == 1


def test_extraction_record_contains_full_text_and_raw_response(log_dir: Path) -> None:
    note_text = "Sestanek: Ana pripravi porocilo do petka.\nDruga vrstica s sumniki: cesnja."
    write_extraction(note_text=note_text)

    (record,) = read_records(log_dir / "extractions.log")
    assert record["level"] == "INFO"
    assert record["data"]["note_text"] == note_text
    assert record["data"]["attempts"][0]["raw_response"] == '{"action_items":[]}'
    assert record["data"]["meeting_date"] == "2026-12-01"


def test_invalid_response_is_logged_with_raw_text(log_dir: Path) -> None:
    broken_response = '{"action_items": [oops'
    write_extraction(
        outcome=ExtractionOutcome.INVALID_JSON,
        attempts=[ProviderAttempt("groq", 300, raw_response=broken_response)],
    )

    (record,) = read_records(log_dir / "extractions.log")
    assert record["level"] == "ERROR"
    assert record["data"]["outcome"] == "invalid_json"
    assert record["data"]["attempts"][0]["raw_response"] == broken_response


def test_fallback_logs_both_attempts_in_one_record(log_dir: Path) -> None:
    write_extraction(
        attempts=[
            ProviderAttempt("groq", 200, error="rate limit"),
            ProviderAttempt("google", 600, raw_response='{"action_items":[]}'),
        ]
    )

    (record,) = read_records(log_dir / "extractions.log")
    first, second = record["data"]["attempts"]
    assert first["error"] == "rate limit"
    assert first["raw_response"] is None
    assert second["provider"] == "google"


def test_slow_success_is_a_warning_and_marks_target_missed(log_dir: Path) -> None:
    write_extraction(duration_ms=EXTRACTION_TARGET_MS + 1)

    (record,) = read_records(log_dir / "extractions.log")
    assert record["level"] == "WARNING"
    assert record["data"]["target_missed"] is True


def test_fast_success_does_not_mark_target_missed(log_dir: Path) -> None:
    write_extraction(duration_ms=EXTRACTION_TARGET_MS)

    (record,) = read_records(log_dir / "extractions.log")
    assert record["data"]["target_missed"] is False


def test_rejected_request_logs_reason_but_not_the_text(log_dir: Path) -> None:
    log_rejected_request(new_request_id(), reason="empty text", text_length=0)

    (record,) = read_records(log_dir / "app.log")
    assert record["data"]["reason"] == "empty text"
    assert record["data"]["text_length"] == 0
    assert "note_text" not in record["data"]
    assert not (log_dir / "extractions.log").read_text(encoding="utf-8")
