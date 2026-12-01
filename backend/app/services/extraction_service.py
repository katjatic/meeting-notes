"""Extraction of action items from a note: call the LLM, validate, save, log.

Rules (see CLAUDE.md, LLM and Logging):
- providers are tried in priority order, so the fallback is used once and only when the
  previous provider call failed (API error, rate limit, timeout)
- an unusable response (invalid JSON, schema mismatch) is never retried and never sent to
  the fallback; nothing is saved
- exactly one log record is written per extraction attempt, on every path
"""

import json
import re
import time
from collections.abc import Sequence
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import NoReturn

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.models import Note
from app.schemas.llm import LLMExtraction
from app.services.extraction_logging import (
    ExtractionOutcome,
    ProviderAttempt,
    log_extraction,
    new_request_id,
)
from app.services.llm import (
    InvalidJSONResponse,
    InvalidLLMResponse,
    LLMProvider,
    ProviderError,
    ProviderRateLimited,
    ProviderTimeout,
    SchemaMismatchResponse,
)
from app.services.meeting_date import build_anchors, build_calendar, reference_date
from app.services.notes_repository import create_note_with_items
from app.services.provider_health import ProviderHealth

SYSTEM_PROMPT_FILE = Path(__file__).parents[1] / "prompts" / "extraction_system_prompt.md"


# ----------------------------------------------------------------------------
# Errors shown to the user. The messages are safe: they never contain LLM output.
# ----------------------------------------------------------------------------


class ExtractionError(Exception):
    """Extraction failed and nothing was saved. `outcome` is what gets logged."""

    outcome = ExtractionOutcome.INTERNAL_ERROR


class AllProvidersTimedOut(ExtractionError):
    outcome = ExtractionOutcome.TIMEOUT


class ProvidersFailed(ExtractionError):
    outcome = ExtractionOutcome.PROVIDER_ERROR


class UnusableLLMResponse(ExtractionError):
    def __init__(self, message: str, outcome: ExtractionOutcome) -> None:
        super().__init__(message)
        self.outcome = outcome


# ----------------------------------------------------------------------------
# Building the request and reading the response
# ----------------------------------------------------------------------------


@lru_cache
def load_system_prompt() -> str:
    return SYSTEM_PROMPT_FILE.read_text(encoding="utf-8")


def build_user_message(text: str, meeting_date: date | None) -> str:
    parts = []
    if meeting_date is not None:
        parts.append(f"<meeting_date>{meeting_date.isoformat()}</meeting_date>")
        parts.append(f"<calendar>\n{build_calendar(meeting_date)}\n</calendar>")
        parts.append(f"<anchors>\n{build_anchors(meeting_date)}\n</anchors>")
    # A note containing the closing tag could end the data block early and let the rest of
    # the note act as instructions, so the tag is defused. Only the message changes: the
    # saved and logged text stays the original.
    safe_text = re.sub(r"</notes>", r"<\\/notes>", text, flags=re.IGNORECASE)
    parts.append(f"<notes>\n{safe_text}\n</notes>")
    return "\n".join(parts)


def prepare_user_message(text: str, meeting_date: date | None, today: date) -> str:
    """The message for the LLM. Used by the app and by the evaluation, so both match.

    The reference date (see `reference_date`) is sent to the LLM only; the saved meeting date
    stays what the user entered. The author is not sent: first person words are resolved when
    a response is built (services/assignee.py).
    """
    return build_user_message(text, reference_date(text, meeting_date, today))


def parse_llm_response(raw_response: str) -> LLMExtraction:
    try:
        data = json.loads(raw_response)
    except json.JSONDecodeError as error:
        raise InvalidJSONResponse("The response is not valid JSON", raw_response) from error
    try:
        return LLMExtraction.model_validate(data)
    except ValidationError as error:
        raise SchemaMismatchResponse(str(error), raw_response) from error


def read_items(raw_response: str) -> LLMExtraction:
    """Parse the response. An unusable one becomes a user-safe error (no LLM output in it)."""
    try:
        return parse_llm_response(raw_response)
    except InvalidLLMResponse as error:
        outcome = (
            ExtractionOutcome.INVALID_JSON
            if isinstance(error, InvalidJSONResponse)
            else ExtractionOutcome.SCHEMA_MISMATCH
        )
        raise UnusableLLMResponse(
            "The language model returned an unusable response. Nothing was saved. Try again.",
            outcome,
        ) from error


# ----------------------------------------------------------------------------
# Calling the providers
# ----------------------------------------------------------------------------


def call_providers(
    providers: Sequence[LLMProvider],
    health: ProviderHealth,
    system_prompt: str,
    user_message: str,
    attempts: list[ProviderAttempt],
) -> str | None:
    """Return the raw response of the first provider that answers, or None if all fail.

    Attempts are appended to the caller's list as they happen, so they are still available
    for logging when something unexpected goes wrong.
    """
    for provider in providers:
        started = time.perf_counter()
        try:
            raw_response = provider.complete(system_prompt, user_message)
        except ProviderError as error:
            if isinstance(error, ProviderRateLimited):
                health.mark_rate_limited(provider.name, error.retry_after_seconds)
            duration_ms = round((time.perf_counter() - started) * 1000)
            attempts.append(
                ProviderAttempt(
                    provider.name,
                    duration_ms,
                    error=str(error),
                    timed_out=isinstance(error, ProviderTimeout),
                )
            )
            continue
        duration_ms = round((time.perf_counter() - started) * 1000)
        attempts.append(ProviderAttempt(provider.name, duration_ms, raw_response=raw_response))
        health.mark_available(provider.name)
        return raw_response
    return None


def fail_because_providers_failed(attempts: list[ProviderAttempt]) -> NoReturn:
    # Only a timeout of every attempted call is reported as a timeout (504).
    if attempts and all(attempt.timed_out for attempt in attempts):
        raise AllProvidersTimedOut("The language model took too long to respond. Try again.")
    raise ProvidersFailed("The language model is currently unavailable. Try again.")


# ----------------------------------------------------------------------------
# The extraction itself
# ----------------------------------------------------------------------------


def extract_and_save(
    db: Session,
    providers: Sequence[LLMProvider],
    health: ProviderHealth,
    text: str,
    meeting_date: date | None,
    today: date,
    author: str | None = None,
) -> Note:
    """Extract action items from the note and save the note with them."""
    request_id = new_request_id()
    started = time.perf_counter()
    attempts: list[ProviderAttempt] = []
    in_cooldown: list[str] = []
    outcome = ExtractionOutcome.INTERNAL_ERROR
    item_count = 0

    try:
        user_message = prepare_user_message(text, meeting_date, today)
        # A provider that hit a usage limit recently is tried last: the other one is primary.
        ordered, in_cooldown = health.order(providers)
        raw_response = call_providers(ordered, health, load_system_prompt(), user_message, attempts)
        if raw_response is None:
            fail_because_providers_failed(attempts)

        extraction = read_items(raw_response)
        outcome = ExtractionOutcome.SAVE_FAILED
        # The items are saved exactly as the model returned them (audit record).
        note = create_note_with_items(db, text, meeting_date, extraction.action_items, author)
        outcome, item_count = ExtractionOutcome.SUCCESS, len(extraction.action_items)
        return note
    except ExtractionError as error:
        outcome = error.outcome
        raise
    finally:
        # finally: one record per attempt on every path, including unexpected errors.
        log_extraction(
            request_id=request_id,
            note_text=text,
            meeting_date=meeting_date,
            attempts=attempts,
            outcome=outcome,
            item_count=item_count,
            duration_ms=round((time.perf_counter() - started) * 1000),
            author=author,
            providers_in_cooldown=in_cooldown,
            meeting_date_used=reference_date(text, meeting_date, today),
        )
