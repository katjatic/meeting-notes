"""Interface between the extraction service and the LLM providers."""

from typing import Protocol


class LLMProvider(Protocol):
    """A single LLM provider (Groq or Google AI Studio)."""

    name: str

    def complete(self, system_prompt: str, user_message: str) -> str:
        """Return the raw text response of the model.

        Raises ProviderTimeout when the hard timeout is exceeded and ProviderError
        for any other provider failure.
        """
        ...


# ----------------------------------------------------------------------------
# Provider failures: these trigger the fallback provider.
# ----------------------------------------------------------------------------


class ProviderError(Exception):
    """The provider call failed (API error, rate limit, network)."""


class ProviderTimeout(ProviderError):
    """The provider call exceeded the hard timeout."""


# ----------------------------------------------------------------------------
# Unusable responses: these never trigger the fallback or a retry.
# ----------------------------------------------------------------------------


class InvalidLLMResponse(Exception):
    """The provider answered, but the response is unusable."""

    def __init__(self, message: str, raw_response: str) -> None:
        super().__init__(message)
        self.raw_response = raw_response


class InvalidJSONResponse(InvalidLLMResponse):
    """The response is not valid JSON."""


class SchemaMismatchResponse(InvalidLLMResponse):
    """The response is valid JSON but does not match the LLMExtraction schema."""


def get_llm_providers() -> list[LLMProvider]:
    """FastAPI dependency returning the providers in priority order.

    Tests override it with fake providers. The real providers (Groq, Google AI Studio) are
    added in the LLM integration phase. Until then no provider is configured, so an
    extraction fails with a clear error instead of crashing, and request validation still
    runs first.
    """
    return []
