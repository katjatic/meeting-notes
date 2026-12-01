"""The real providers, tested with fake SDK clients (no network, no API keys)."""

import time
from types import SimpleNamespace
from typing import Any

import groq
import httpx
import pytest
from google.genai import errors as google_errors

from app.config import Settings
from app.services.llm import ProviderError, ProviderRateLimited, ProviderTimeout
from app.services.providers.deadline import run_with_deadline
from app.services.providers.factory import build_llm_providers
from app.services.providers.google_provider import GoogleProvider
from app.services.providers.groq_provider import GroqProvider

API_KEY = "sk-test-secret-key"
REQUEST = httpx.Request("POST", "https://example.test/")


# ----------------------------------------------------------------------------
# Fake SDK clients
# ----------------------------------------------------------------------------


class FakeGroqClient:
    def __init__(
        self, content: str | None = "{}", error: Exception | None = None, delay: float = 0
    ):
        self.content, self.error, self.delay = content, error, delay
        self.calls: list[dict[str, Any]] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        time.sleep(self.delay)
        if self.error:
            raise self.error
        choices = [SimpleNamespace(message=SimpleNamespace(content=self.content))]
        return SimpleNamespace(choices=choices if self.content is not False else [])


class FakeGoogleClient:
    def __init__(self, text: str | None = "{}", error: Exception | None = None, delay: float = 0):
        self.text, self.error, self.delay = text, error, delay
        self.calls: list[dict[str, Any]] = []
        self.models = SimpleNamespace(generate_content=self._generate)

    def _generate(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        time.sleep(self.delay)
        if self.error:
            raise self.error
        return SimpleNamespace(text=self.text)


def groq_provider(client: FakeGroqClient, timeout: float = 2.0) -> GroqProvider:
    return GroqProvider(API_KEY, "test-model", timeout, client=client)  # type: ignore[arg-type]


def google_provider(client: FakeGoogleClient, timeout: float = 2.0) -> GoogleProvider:
    return GoogleProvider(API_KEY, "test-model", timeout, client=client)  # type: ignore[arg-type]


# ----------------------------------------------------------------------------
# Deadline
# ----------------------------------------------------------------------------


def test_deadline_returns_the_result_of_a_fast_call() -> None:
    assert run_with_deadline(lambda: "done", seconds=1) == "done"


def test_deadline_raises_a_timeout_without_waiting_for_the_slow_call() -> None:
    started = time.perf_counter()

    with pytest.raises(ProviderTimeout, match="within 0.05 seconds"):
        run_with_deadline(lambda: time.sleep(0.5), seconds=0.05)

    assert time.perf_counter() - started < 0.3


# ----------------------------------------------------------------------------
# Groq
# ----------------------------------------------------------------------------


def test_groq_sends_prompt_json_mode_and_returns_the_raw_text() -> None:
    client = FakeGroqClient(content='{"action_items":[]}')

    raw = groq_provider(client).complete("SYSTEM", "USER")

    assert raw == '{"action_items":[]}'
    (call,) = client.calls
    assert call["model"] == "test-model"
    assert call["messages"] == [
        {"role": "system", "content": "SYSTEM"},
        {"role": "user", "content": "USER"},
    ]
    assert call["response_format"] == {"type": "json_object"}
    assert call["temperature"] == 0


def test_groq_sends_reasoning_effort_only_when_configured() -> None:
    plain, tuned = FakeGroqClient(), FakeGroqClient()

    groq_provider(plain).complete("s", "u")
    GroqProvider(API_KEY, "m", 2.0, client=tuned, reasoning_effort="low").complete("s", "u")  # type: ignore[arg-type]

    assert "reasoning_effort" not in plain.calls[0]
    assert tuned.calls[0]["reasoning_effort"] == "low"


def test_empty_reasoning_effort_setting_is_not_sent() -> None:
    (provider,) = build_llm_providers(settings(groq_api_key="a", groq_reasoning_effort=""))

    assert provider._reasoning_effort is None  # type: ignore[attr-defined]


@pytest.mark.parametrize("content", [None, False])
def test_groq_empty_answer_is_returned_as_empty_text(content: Any) -> None:
    assert groq_provider(FakeGroqClient(content=content)).complete("s", "u") == ""


def test_groq_timeout_error_becomes_provider_timeout() -> None:
    client = FakeGroqClient(error=groq.APITimeoutError(request=REQUEST))

    with pytest.raises(ProviderTimeout):
        groq_provider(client).complete("s", "u")


def test_groq_rate_limit_becomes_provider_error_but_not_a_timeout() -> None:
    response = httpx.Response(429, request=REQUEST)
    client = FakeGroqClient(error=groq.RateLimitError("rate limit", response=response, body=None))

    with pytest.raises(ProviderRateLimited) as raised:
        groq_provider(client).complete("s", "u")

    assert not isinstance(raised.value, ProviderTimeout)
    assert "RateLimitError" in str(raised.value)


def test_groq_connection_error_becomes_provider_error() -> None:
    client = FakeGroqClient(error=groq.APIConnectionError(request=REQUEST))

    with pytest.raises(ProviderError):
        groq_provider(client).complete("s", "u")


def test_groq_call_over_the_deadline_becomes_provider_timeout() -> None:
    client = FakeGroqClient(delay=0.5)

    with pytest.raises(ProviderTimeout):
        groq_provider(client, timeout=0.05).complete("s", "u")


def test_api_key_never_appears_in_error_messages() -> None:
    client = FakeGroqClient(
        error=groq.APIConnectionError(message=f"failed with key {API_KEY}", request=REQUEST)
    )

    with pytest.raises(ProviderError) as raised:
        groq_provider(client).complete("s", "u")

    assert API_KEY not in str(raised.value)
    assert "[redacted]" in str(raised.value)


def test_unexpected_errors_are_not_hidden_as_provider_errors() -> None:
    client = FakeGroqClient(error=RuntimeError("a bug"))

    with pytest.raises(RuntimeError):
        groq_provider(client).complete("s", "u")


# ----------------------------------------------------------------------------
# Google
# ----------------------------------------------------------------------------


def test_google_sends_prompt_json_mime_type_and_returns_the_raw_text() -> None:
    client = FakeGoogleClient(text='{"action_items":[]}')

    raw = google_provider(client).complete("SYSTEM", "USER")

    assert raw == '{"action_items":[]}'
    (call,) = client.calls
    assert call["model"] == "test-model"
    assert call["contents"] == "USER"
    assert call["config"].system_instruction == "SYSTEM"
    assert call["config"].response_mime_type == "application/json"
    assert call["config"].temperature == 0


def test_google_empty_answer_is_returned_as_empty_text() -> None:
    assert google_provider(FakeGoogleClient(text=None)).complete("s", "u") == ""


@pytest.mark.parametrize("status_code", [408, 504])
def test_google_timeout_status_becomes_provider_timeout(status_code: int) -> None:
    error = google_errors.APIError(status_code, {"error": {"message": "deadline"}})

    with pytest.raises(ProviderTimeout):
        google_provider(FakeGoogleClient(error=error)).complete("s", "u")


def test_google_other_api_error_becomes_provider_error() -> None:
    error = google_errors.APIError(429, {"error": {"message": "quota"}})

    with pytest.raises(ProviderRateLimited):
        google_provider(FakeGoogleClient(error=error)).complete("s", "u")


def test_google_server_error_is_a_plain_provider_error() -> None:
    error = google_errors.APIError(500, {"error": {"message": "boom"}})

    with pytest.raises(ProviderError) as raised:
        google_provider(FakeGoogleClient(error=error)).complete("s", "u")

    assert type(raised.value) is ProviderError


def test_google_network_timeout_becomes_provider_timeout() -> None:
    client = FakeGoogleClient(error=httpx.ReadTimeout("slow", request=REQUEST))

    with pytest.raises(ProviderTimeout):
        google_provider(client).complete("s", "u")


def test_google_call_over_the_deadline_becomes_provider_timeout() -> None:
    with pytest.raises(ProviderTimeout):
        google_provider(FakeGoogleClient(delay=0.5), timeout=0.05).complete("s", "u")


# ----------------------------------------------------------------------------
# Factory
# ----------------------------------------------------------------------------


def settings(**values: Any) -> Settings:
    # _env_file=None: the developer's real .env must not leak into the test.
    return Settings(_env_file=None, **values)  # type: ignore[call-arg]


def test_no_keys_gives_no_providers() -> None:
    assert build_llm_providers(settings()) == []


def test_both_keys_give_groq_first_and_google_as_fallback() -> None:
    providers = build_llm_providers(settings(groq_api_key="a", google_api_key="b"))

    assert [provider.name for provider in providers] == ["groq", "google"]


def test_missing_google_key_leaves_only_groq() -> None:
    providers = build_llm_providers(settings(groq_api_key="a"))

    assert [provider.name for provider in providers] == ["groq"]


def test_google_alone_is_used_as_the_primary() -> None:
    providers = build_llm_providers(settings(google_api_key="b"))

    assert [provider.name for provider in providers] == ["google"]


def test_groq_uses_low_reasoning_by_default() -> None:
    (provider,) = build_llm_providers(settings(groq_api_key="a"))

    assert provider._reasoning_effort == "low"  # type: ignore[attr-defined]


def test_providers_use_the_configured_model_and_timeout() -> None:
    (provider,) = build_llm_providers(
        settings(groq_api_key="a", groq_model="my-model", llm_timeout_seconds=1.5)
    )

    assert provider.model == "my-model"  # type: ignore[attr-defined]
    assert provider.timeout_seconds == 1.5  # type: ignore[attr-defined]
