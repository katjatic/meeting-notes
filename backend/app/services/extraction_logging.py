"""Logging helpers for extractions.

Every extraction attempt is logged exactly once, including failed ones, so that
problems can be debugged afterwards. A record contains:
- request_id, outcome, item_count, duration_ms, target_ms, target_missed
- the full note text and the meeting date
- one entry per provider attempt with its raw response (even when it is invalid
  JSON or does not match the schema) or its error message

Requests rejected before any LLM call are not extractions. They are logged
separately with only the reason and the text length, never the text itself.
"""

import logging
import uuid
from dataclasses import asdict, dataclass
from datetime import date
from enum import StrEnum

from app.logging_config import APP_LOGGER_NAME, EXTRACTION_LOGGER_NAME

EXTRACTION_TARGET_MS = 2000

extraction_logger = logging.getLogger(EXTRACTION_LOGGER_NAME)
app_logger = logging.getLogger(APP_LOGGER_NAME)


class ExtractionOutcome(StrEnum):
    SUCCESS = "success"
    INVALID_JSON = "invalid_json"
    SCHEMA_MISMATCH = "schema_mismatch"
    PROVIDER_ERROR = "provider_error"
    TIMEOUT = "timeout"
    # The LLM answered correctly but the database save failed.
    SAVE_FAILED = "save_failed"
    # An unexpected bug. Logged so that even this path leaves a record with the note text.
    INTERNAL_ERROR = "internal_error"


@dataclass(frozen=True)
class ProviderAttempt:
    """One call to one LLM provider. Exactly one of raw_response and error is set."""

    provider: str
    duration_ms: int
    raw_response: str | None = None
    error: str | None = None
    timed_out: bool = False


def new_request_id() -> str:
    return uuid.uuid4().hex


def log_extraction(
    request_id: str,
    note_text: str,
    meeting_date: date | None,
    attempts: list[ProviderAttempt],
    outcome: ExtractionOutcome,
    item_count: int,
    duration_ms: int,
    author: str | None = None,
    providers_in_cooldown: list[str] | None = None,
    meeting_date_used: date | None = None,
) -> None:
    """Write the single log record for one extraction attempt."""
    target_missed = duration_ms > EXTRACTION_TARGET_MS
    data = {
        "request_id": request_id,
        "outcome": outcome.value,
        "note_text": note_text,
        "meeting_date": meeting_date.isoformat() if meeting_date else None,
        "author": author,
        # The date that relative due dates were counted from (the field, the notes, or today).
        "meeting_date_used": meeting_date_used.isoformat() if meeting_date_used else None,
        # Providers that were put last because they had hit a usage limit earlier.
        "providers_in_cooldown": providers_in_cooldown or [],
        "attempts": [asdict(attempt) for attempt in attempts],
        "item_count": item_count,
        "duration_ms": duration_ms,
        "target_ms": EXTRACTION_TARGET_MS,
        "target_missed": target_missed,
    }

    # Failures are errors; a slow success is a warning so it stands out in the log.
    if outcome is not ExtractionOutcome.SUCCESS:
        level = logging.ERROR
    elif target_missed:
        level = logging.WARNING
    else:
        level = logging.INFO

    extraction_logger.log(level, "extraction %s", outcome.value, extra={"data": data})


def log_rejected_request(request_id: str, reason: str, text_length: int) -> None:
    """Log a request rejected before any LLM call. The note text is not logged."""
    app_logger.warning(
        "extraction request rejected",
        extra={"data": {"request_id": request_id, "reason": reason, "text_length": text_length}},
    )
