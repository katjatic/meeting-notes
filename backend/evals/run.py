"""Manual evaluation of the real LLM providers on the test notes.

Not part of pytest: it calls the real providers (needs API keys in .env, costs tokens, and
the answers are not deterministic). Run from the backend folder:

    python -m evals.run                      # every provider, every case, once
    python -m evals.run --provider groq      # one provider
    python -m evals.run --case 01_sl_jasen   # one case (repeat the flag for more)
    python -m evals.run --runs 5             # repeat to see how stable the answers are
    python -m evals.run --show-raw           # print the raw answer of failed runs
    python -m evals.run --pause 5            # wait 5 seconds between calls

Providers are called one by one, without fallback, so they can be compared. A rate limit
(HTTP 429) is waited out and retried; if it still persists the run is SKIPPED, because it
says nothing about the quality of the answer. Note texts and raw answers are only printed to
the terminal, never written to a file.
"""

import argparse
import statistics
import sys
import time
from dataclasses import dataclass, field
from datetime import date

from app.config import get_settings
from app.services.assignee import resolve_assignee
from app.services.extraction_logging import EXTRACTION_TARGET_MS
from app.services.extraction_service import (
    load_system_prompt,
    parse_llm_response,
    prepare_user_message,
)
from app.services.llm import InvalidLLMResponse, LLMProvider, ProviderError, ProviderRateLimited
from app.services.providers.factory import build_llm_providers
from app.services.providers.retry_after import parse_retry_after_seconds
from evals.checks import check_expectations, review_hints
from tests.cases import CASES_WITH_LLM_RESPONSE

# Notes without a date get this "today", so the answers do not depend on the day of the run.
EVAL_TODAY = date(2026, 12, 1)

DEFAULT_RATE_LIMIT_WAIT_SECONDS = 10.0
MAX_RATE_LIMIT_WAIT_SECONDS = 30.0

# A module level name so tests can replace it and not really wait.
sleep = time.sleep


@dataclass
class RunResult:
    provider: str
    case_id: str
    duration_ms: int
    failures: list[str] = field(default_factory=list)
    hints: list[str] = field(default_factory=list)
    raw_response: str | None = None
    skipped: bool = False

    @property
    def passed(self) -> bool:
        return not self.skipped and not self.failures

    @property
    def failed(self) -> bool:
        return not self.skipped and bool(self.failures)

    @property
    def too_slow(self) -> bool:
        return self.duration_ms > EXTRACTION_TARGET_MS


def seconds_to_wait(error: ProviderRateLimited) -> float:
    """The wait the provider asks for ("try again in 8.6s" or "in 340ms"), with a cap."""
    seconds = error.retry_after_seconds
    if seconds is None:
        seconds = parse_retry_after_seconds(str(error))
    if seconds is None:
        return DEFAULT_RATE_LIMIT_WAIT_SECONDS
    return min(seconds + 0.5, MAX_RATE_LIMIT_WAIT_SECONDS)


@dataclass
class CallOutcome:
    """Result of calling a provider. Only the last attempt is timed, never the waiting."""

    duration_ms: int
    raw_response: str | None = None
    error: ProviderError | None = None


def call_with_retries(provider: LLMProvider, user_message: str, retries: int) -> CallOutcome:
    """Call the provider and wait out rate limits (up to `retries` times)."""
    for attempt in range(retries + 1):
        started = time.perf_counter()
        try:
            raw_response = provider.complete(load_system_prompt(), user_message)
        except ProviderRateLimited as error:
            if attempt == retries:
                return CallOutcome(_elapsed_ms(started), error=error)
            sleep(seconds_to_wait(error))
        except ProviderError as error:
            return CallOutcome(_elapsed_ms(started), error=error)
        else:
            return CallOutcome(_elapsed_ms(started), raw_response=raw_response)
    raise AssertionError("unreachable")


def _elapsed_ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


def run_case(provider: LLMProvider, case: dict, retries: int = 2) -> RunResult:
    meeting_date = date.fromisoformat(case["meeting_date"]) if case["meeting_date"] else None
    outcome = call_with_retries(
        provider, prepare_user_message(case["notes"], meeting_date, EVAL_TODAY), retries
    )

    if isinstance(outcome.error, ProviderRateLimited):
        failures = [f"rate limited: {outcome.error}"]
        return RunResult(provider.name, case["id"], 0, failures, skipped=True)
    if outcome.error is not None or outcome.raw_response is None:
        failures = [f"provider error: {outcome.error}"]
        return RunResult(provider.name, case["id"], outcome.duration_ms, failures)

    result = RunResult(
        provider.name, case["id"], outcome.duration_ms, raw_response=outcome.raw_response
    )
    try:
        parsed = parse_llm_response(outcome.raw_response).action_items
        # The assignee as the user sees it (resolved when the response is built).
        author = case.get("author")
        items = [
            item.model_copy(update={"assignee": resolve_assignee(item.assignee, author)})
            for item in parsed
        ]
    except InvalidLLMResponse as error:
        result.failures.append(f"unusable response: {type(error).__name__}")
        return result
    result.failures = check_expectations(case["expected"], items)
    result.hints = review_hints(case["expected"], items)
    return result


def print_result(result: RunResult, show_raw: bool) -> None:
    status = "SKIP" if result.skipped else "PASS" if result.passed else "FAIL"
    slow = f"  SLOW (> {EXTRACTION_TARGET_MS} ms)" if result.too_slow else ""
    timing = "" if result.skipped else f"{result.duration_ms:>6} ms"
    print(f"{status}  {result.provider:<7} {result.case_id:<30} {timing}{slow}")
    for failure in result.failures:
        print(f"        - {failure}")
    for hint in result.hints:
        print(f"        ? review {hint}")
    if show_raw and result.failed and result.raw_response is not None:
        print(f"        raw: {result.raw_response}")


def print_summary(results: list[RunResult]) -> None:
    print("\nSummary")
    for name in sorted({result.provider for result in results}):
        own = [result for result in results if result.provider == name]
        counted = [result for result in own if not result.skipped]
        line = f"  {name:<7} passed {sum(r.passed for r in counted)}/{len(counted)}"
        if counted:
            durations = [result.duration_ms for result in counted]
            line += (
                f"  median {round(statistics.median(durations))} ms"
                f"  max {max(durations)} ms"
                f"  over {EXTRACTION_TARGET_MS} ms: {sum(r.too_slow for r in counted)}"
            )
        skipped = len(own) - len(counted)
        if skipped:
            line += f"  skipped (rate limit): {skipped}"
        print(line)


def parse_arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate the LLM providers on the test notes")
    parser.add_argument("--provider", choices=["groq", "google"], help="only this provider")
    parser.add_argument("--case", action="append", help="only this case id (repeatable)")
    parser.add_argument("--runs", type=int, default=1, help="runs per case and provider")
    parser.add_argument("--show-raw", action="store_true", help="print the raw answer of failures")
    parser.add_argument("--pause", type=float, default=0, help="seconds to wait between calls")
    parser.add_argument("--retries", type=int, default=2, help="retries after a rate limit")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_arguments(argv)
    providers = [
        provider
        for provider in build_llm_providers(get_settings())
        if args.provider in (None, provider.name)
    ]
    if not providers:
        print("No provider is configured. Set GROQ_API_KEY and/or GOOGLE_API_KEY in .env.")
        return 2

    cases = [c for c in CASES_WITH_LLM_RESPONSE if args.case is None or c["id"] in args.case]
    if not cases:
        print(f"No case matches {args.case}.")
        return 2

    results: list[RunResult] = []
    for case in cases:
        for provider in providers:
            for _ in range(args.runs):
                result = run_case(provider, case, args.retries)
                print_result(result, args.show_raw)
                results.append(result)
                if args.pause:
                    sleep(args.pause)
    print_summary(results)
    return 1 if any(result.failed for result in results) else 0


if __name__ == "__main__":
    sys.exit(main())
