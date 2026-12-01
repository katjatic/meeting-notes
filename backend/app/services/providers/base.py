from collections.abc import Callable

from app.services.llm import ProviderError, ProviderRateLimited, ProviderTimeout
from app.services.providers.deadline import run_with_deadline
from app.services.providers.retry_after import parse_retry_after_seconds

# Long enough for many action items, short enough to never matter for latency.
MAX_OUTPUT_TOKENS = 4096


class SDKProvider:
    """Shared behaviour of the SDK based providers.

    Subclasses implement `_request` (one blocking SDK call that returns the raw text),
    `_is_timeout`, and list the SDK error types they translate in `sdk_errors`.
    Any other exception is a bug, not a provider failure, so it is not translated.
    """

    name: str
    sdk_errors: tuple[type[Exception], ...] = ()

    def __init__(self, api_key: str, model: str, timeout_seconds: float) -> None:
        self.model = model
        self.timeout_seconds = timeout_seconds
        self._api_key = api_key

    def complete(self, system_prompt: str, user_message: str) -> str:
        call: Callable[[], str] = lambda: self._request(system_prompt, user_message)  # noqa: E731
        try:
            return run_with_deadline(call, self.timeout_seconds)
        except ProviderError:
            raise
        except self.sdk_errors as error:
            message = self._describe(error)
            if self._is_timeout(error):
                raise ProviderTimeout(message) from error
            if self._is_rate_limit(error):
                raise ProviderRateLimited(message, self._retry_after_seconds(error)) from error
            raise ProviderError(message) from error

    def _request(self, system_prompt: str, user_message: str) -> str:
        raise NotImplementedError

    def _is_timeout(self, error: Exception) -> bool:
        return False

    def _is_rate_limit(self, error: Exception) -> bool:
        return False

    def _retry_after_seconds(self, error: Exception) -> float | None:
        return parse_retry_after_seconds(str(error))

    def _describe(self, error: Exception) -> str:
        # The message is logged, so make sure the API key can never end up in it.
        message = f"{self.name}: {type(error).__name__}: {error}"
        return message.replace(self._api_key, "[redacted]") if self._api_key else message
