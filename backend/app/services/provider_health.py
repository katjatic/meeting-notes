"""Remembers which providers hit a usage limit, so the other one is used first.

A provider that answers "rate limited" (for example the daily token limit) is put on a
cooldown for as long as it asked. While it is cooling down, requests go to the other
provider first. After the cooldown the original order applies again, so the primary
provider comes back by itself.

The state is only in memory: after a restart the first request finds out again.
"""

import threading
import time
from collections.abc import Callable, Sequence
from functools import lru_cache

from app.services.llm import LLMProvider

DEFAULT_COOLDOWN_SECONDS = 60.0
MIN_COOLDOWN_SECONDS = 1.0
# Even if a provider asks for hours, look again after an hour (the answer may be wrong).
MAX_COOLDOWN_SECONDS = 3600.0


class ProviderHealth:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._available_again_at: dict[str, float] = {}
        # Requests run in several threads at once.
        self._lock = threading.Lock()

    def mark_rate_limited(self, name: str, retry_after_seconds: float | None) -> float:
        """Start a cooldown for the provider. Returns its length in seconds."""
        wanted = DEFAULT_COOLDOWN_SECONDS if retry_after_seconds is None else retry_after_seconds
        cooldown = min(max(wanted, MIN_COOLDOWN_SECONDS), MAX_COOLDOWN_SECONDS)
        with self._lock:
            self._available_again_at[name] = self._clock() + cooldown
        return cooldown

    def mark_available(self, name: str) -> None:
        with self._lock:
            self._available_again_at.pop(name, None)

    def seconds_until_available(self, name: str) -> float:
        with self._lock:
            remaining = self._available_again_at.get(name, 0.0) - self._clock()
            if remaining <= 0:
                self._available_again_at.pop(name, None)
                return 0.0
            return remaining

    def order(self, providers: Sequence[LLMProvider]) -> tuple[list[LLMProvider], list[str]]:
        """The providers to try, in order, and the names that are cooling down.

        Providers that are available come first (in their configured order). Those that
        are cooling down come last: if nothing else is left they are still tried, because
        a limit can be lifted earlier than announced.
        """
        available = [p for p in providers if self.seconds_until_available(p.name) == 0]
        cooling = [p for p in providers if p not in available]
        return available + cooling, [p.name for p in cooling]


@lru_cache
def get_provider_health() -> ProviderHealth:
    """One shared instance per process (FastAPI dependency; tests override it)."""
    return ProviderHealth()
