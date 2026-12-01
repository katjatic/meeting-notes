import re

import groq
import httpx

from app.services.providers.base import MAX_OUTPUT_TOKENS, SDKProvider
from app.services.providers.retry_after import parse_duration_seconds


class GroqProvider(SDKProvider):
    name = "groq"
    sdk_errors = (groq.GroqError, httpx.HTTPError)

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout_seconds: float,
        client: groq.Groq | None = None,
        reasoning_effort: str | None = None,
    ) -> None:
        super().__init__(api_key, model, timeout_seconds)
        self._reasoning_effort = reasoning_effort
        # max_retries=0: the SDK would retry silently, which breaks the hard timeout and the
        # rule that the fallback provider is used once.
        self._client = client or groq.Groq(
            api_key=api_key, timeout=httpx.Timeout(timeout_seconds), max_retries=0
        )

    def _request(self, system_prompt: str, user_message: str) -> str:
        response = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            response_format={"type": "json_object"},
            temperature=0,
            max_completion_tokens=MAX_OUTPUT_TOKENS,
            # Less reasoning means a faster answer, which matters for the 2 second limit.
            **({"reasoning_effort": self._reasoning_effort} if self._reasoning_effort else {}),
        )
        if not response.choices:
            return ""
        return response.choices[0].message.content or ""

    def _is_timeout(self, error: Exception) -> bool:
        return isinstance(error, groq.APITimeoutError | httpx.TimeoutException)

    def _is_rate_limit(self, error: Exception) -> bool:
        return isinstance(error, groq.RateLimitError)

    def _retry_after_seconds(self, error: Exception) -> float | None:
        """When the limit that refused the call ends.

        Order: the `retry-after` header (the standard), the text of the message, and only for
        a limit on the number of requests (RPD, RPM) the `x-ratelimit-reset-requests` header.
        The reset headers must not be used for token limits: `x-ratelimit-reset-requests`
        is the reset of the daily request limit (hours, even when a token limit is hit) and
        `x-ratelimit-reset-tokens` is the per-minute token bucket, not the daily one.
        """
        headers = error.response.headers if isinstance(error, groq.APIStatusError) else {}
        try:
            return float(headers.get("retry-after", ""))
        except ValueError:
            pass
        from_message = super()._retry_after_seconds(error)
        if from_message is not None:
            return from_message
        if re.search(r"\((?:RPD|RPM)\)", str(error)):
            return parse_duration_seconds(headers.get("x-ratelimit-reset-requests", ""))
        return None
