"""The evaluation runner, exercised with fake providers (no API keys, no network)."""

import pytest

from app.services.llm import ProviderRateLimited, ProviderTimeout
from evals import run
from tests.cases import CASES_WITH_LLM_RESPONSE
from tests.fakes import FakeProvider
from tests.helpers import llm_response


def canned_provider(case: dict) -> FakeProvider:
    return FakeProvider("fake", response=llm_response(case["canned_llm_response"]["action_items"]))


@pytest.mark.parametrize("case", CASES_WITH_LLM_RESPONSE, ids=lambda case: case["id"])
def test_a_correct_answer_passes(case: dict) -> None:
    result = run.run_case(canned_provider(case), case)

    assert result.passed
    assert result.provider == "fake"


def test_the_provider_receives_the_prompt_and_the_wrapped_notes() -> None:
    case = CASES_WITH_LLM_RESPONSE[0]
    provider = canned_provider(case)

    run.run_case(provider, case)

    (system_prompt, user_message) = provider.calls[0]
    assert system_prompt.startswith("You are an assistant")
    assert "<notes>" in user_message
    assert f"<meeting_date>{case['meeting_date']}</meeting_date>" in user_message


def test_a_wrong_answer_fails_with_the_reason() -> None:
    case = CASES_WITH_LLM_RESPONSE[0]
    provider = FakeProvider("fake", response=llm_response([]))

    result = run.run_case(provider, case)

    assert not result.passed
    assert any("action items" in failure for failure in result.failures)


@pytest.mark.parametrize("raw", ["not json", '{"action_items": "x"}'])
def test_an_unusable_answer_fails(raw: str) -> None:
    result = run.run_case(FakeProvider("fake", response=raw), CASES_WITH_LLM_RESPONSE[0])

    assert not result.passed
    assert result.failures == [
        "unusable response: InvalidJSONResponse"
        if raw == "not json"
        else "unusable response: SchemaMismatchResponse"
    ]
    assert result.raw_response == raw


def test_a_provider_error_is_a_failure_not_a_crash() -> None:
    provider = FakeProvider("fake", error=ProviderTimeout("slow"))

    result = run.run_case(provider, CASES_WITH_LLM_RESPONSE[0])

    assert not result.passed
    assert "provider error" in result.failures[0]


def test_main_without_a_configured_provider_explains_what_to_do(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(run, "build_llm_providers", lambda _settings: [])

    assert run.main([]) == 2
    assert "GROQ_API_KEY" in capsys.readouterr().out


def test_main_runs_every_case_and_reports_success(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Two cases share the same notes (with and without an author). A provider that only sees
    # the message cannot tell them apart, so keep the first case of each notes text.
    unique: dict[str, dict] = {}
    for case in CASES_WITH_LLM_RESPONSE:
        unique.setdefault(case["notes"], case)
    cases = list(unique.values())
    monkeypatch.setattr(run, "CASES_WITH_LLM_RESPONSE", cases)

    # One fake provider that answers every case correctly, recognised by its notes.
    class AnsweringProvider(FakeProvider):
        def complete(self, system_prompt: str, user_message: str) -> str:
            case = next(case for case in cases if case["notes"] in user_message)
            return llm_response(case["canned_llm_response"]["action_items"])

    monkeypatch.setattr(run, "build_llm_providers", lambda _s: [AnsweringProvider("groq")])

    exit_code = run.main(["--runs", "2"])

    output = capsys.readouterr().out
    total = 2 * len(cases)
    assert exit_code == 0
    assert output.count("PASS") == total
    assert f"passed {total}/{total}" in output


# ----------------------------------------------------------------------------
# Rate limits
# ----------------------------------------------------------------------------


class RateLimitedThenWorking(FakeProvider):
    """Answers with a rate limit error `limited_calls` times, then works."""

    def __init__(self, name: str, response: str, limited_calls: int, message: str = "429") -> None:
        super().__init__(name, response=response)
        self.limited_calls, self.message = limited_calls, message

    def complete(self, system_prompt: str, user_message: str) -> str:
        if self.call_count < self.limited_calls:
            self.calls.append((system_prompt, user_message))
            raise ProviderRateLimited(self.message)
        return super().complete(system_prompt, user_message)


@pytest.fixture
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Replaces sleeping and records how long the runner would have waited."""
    recorded: list[float] = []
    monkeypatch.setattr(run, "sleep", recorded.append)
    return recorded


def test_a_rate_limit_is_waited_out_and_retried(waits: list[float]) -> None:
    case = CASES_WITH_LLM_RESPONSE[0]
    answer = llm_response(case["canned_llm_response"]["action_items"])
    provider = RateLimitedThenWorking(
        "groq", answer, limited_calls=2, message="Please try again in 8.6325s."
    )

    result = run.run_case(provider, case, retries=2)

    assert result.passed
    assert provider.call_count == 3
    assert waits == [pytest.approx(9.1325), pytest.approx(9.1325)]


def test_a_persistent_rate_limit_is_skipped_not_failed(waits: list[float]) -> None:
    provider = RateLimitedThenWorking("groq", "{}", limited_calls=99)

    result = run.run_case(provider, CASES_WITH_LLM_RESPONSE[0], retries=1)

    assert result.skipped
    assert not result.passed
    assert not result.failed
    assert provider.call_count == 2
    assert len(waits) == 1


@pytest.mark.parametrize(
    ("message", "expected_wait"),
    [
        ("Please try again in 8.6325s.", 9.1325),
        ("try again in 340ms", 0.84),
        ("try again in 120s", 30.0),
        ("no hint in this message", 10.0),
    ],
)
def test_wait_time_is_taken_from_the_message_with_a_cap(message: str, expected_wait: float) -> None:
    assert run.seconds_to_wait(ProviderRateLimited(message)) == pytest.approx(expected_wait)


def test_summary_and_exit_code_ignore_skipped_runs(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], waits: list[float]
) -> None:
    case = CASES_WITH_LLM_RESPONSE[0]
    provider = RateLimitedThenWorking("groq", "{}", limited_calls=99)
    monkeypatch.setattr(run, "build_llm_providers", lambda _s: [provider])

    exit_code = run.main(["--case", case["id"], "--retries", "0"])

    output = capsys.readouterr().out
    assert exit_code == 0
    assert "SKIP" in output
    assert "passed 0/0" in output
    assert "skipped (rate limit): 1" in output


def test_pause_waits_between_calls(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], waits: list[float]
) -> None:
    case = CASES_WITH_LLM_RESPONSE[0]
    monkeypatch.setattr(run, "build_llm_providers", lambda _s: [canned_provider(case)])

    run.main(["--case", case["id"], "--runs", "3", "--pause", "7"])

    assert waits == [7, 7, 7]


def test_error_duration_does_not_include_the_waiting_for_a_rate_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import time as real_time

    class LimitedThenSlowFailure(FakeProvider):
        def complete(self, system_prompt: str, user_message: str) -> str:
            self.calls.append((system_prompt, user_message))
            if self.call_count == 1:
                raise ProviderRateLimited("try again in 0.1s")
            real_time.sleep(0.02)
            raise ProviderTimeout("slow")

    # The wait really takes 0.3 seconds here, but it must not be counted as call time.
    monkeypatch.setattr(run, "sleep", lambda _seconds: real_time.sleep(0.3))

    result = run.run_case(LimitedThenSlowFailure("groq"), CASES_WITH_LLM_RESPONSE[0], retries=2)

    assert "provider error" in result.failures[0]
    assert 10 <= result.duration_ms < 200


def test_the_evaluation_uses_the_wait_the_provider_stated() -> None:
    assert run.seconds_to_wait(ProviderRateLimited("limit", retry_after_seconds=7)) == 7.5
    assert run.seconds_to_wait(ProviderRateLimited("limit", retry_after_seconds=500)) == 30
