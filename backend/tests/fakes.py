import time

from app.services.llm import ProviderError


class FakeProvider:
    """A fake LLM provider. Records every call and returns text or raises an error."""

    def __init__(
        self,
        name: str,
        response: str | None = None,
        error: ProviderError | None = None,
        delay_seconds: float = 0.0,
    ) -> None:
        self.name = name
        self.response = response
        self.error = error
        self.delay_seconds = delay_seconds
        self.calls: list[tuple[str, str]] = []

    def complete(self, system_prompt: str, user_message: str) -> str:
        self.calls.append((system_prompt, user_message))
        if self.delay_seconds:
            time.sleep(self.delay_seconds)
        if self.error is not None:
            raise self.error
        if self.response is None:
            raise AssertionError(f"FakeProvider {self.name} has no response configured")
        return self.response

    @property
    def call_count(self) -> int:
        return len(self.calls)


class FakeClock:
    """A clock the test moves by hand, so cooldowns can be tested without waiting."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds
