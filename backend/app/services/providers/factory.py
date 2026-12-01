from functools import lru_cache

from app.config import Settings, get_settings
from app.services.llm import LLMProvider
from app.services.providers.google_provider import GoogleProvider
from app.services.providers.groq_provider import GroqProvider


def build_llm_providers(settings: Settings) -> list[LLMProvider]:
    """The configured providers in priority order: Groq first, then Google as fallback.

    A provider is only included if its API key is set. With no key at all the list is
    empty and an extraction fails with a clear error instead of crashing.
    """
    providers: list[LLMProvider] = []
    if settings.groq_api_key:
        providers.append(
            GroqProvider(
                settings.groq_api_key,
                settings.groq_model,
                settings.llm_timeout_seconds,
                reasoning_effort=settings.groq_reasoning_effort or None,
            )
        )
    if settings.google_api_key:
        providers.append(
            GoogleProvider(
                settings.google_api_key, settings.google_model, settings.llm_timeout_seconds
            )
        )
    return providers


@lru_cache
def get_configured_providers() -> list[LLMProvider]:
    # Cached so the SDK clients (and their connection pools) are created once per process.
    return build_llm_providers(get_settings())
