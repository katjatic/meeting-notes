import httpx
from google import genai
from google.genai import errors, types

from app.services.providers.base import MAX_OUTPUT_TOKENS, SDKProvider

TIMEOUT_STATUS_CODES = (408, 504)
RATE_LIMIT_STATUS_CODE = 429


class GoogleProvider(SDKProvider):
    name = "google"
    sdk_errors = (errors.APIError, httpx.HTTPError)

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout_seconds: float,
        client: genai.Client | None = None,
    ) -> None:
        super().__init__(api_key, model, timeout_seconds)
        # attempts=1: no silent retries, see GroqProvider.
        # The timeout is set on the httpx client, not through HttpOptions.timeout: that option
        # is also sent to Google as a server side deadline, and the API rejects deadlines
        # shorter than 10 seconds. The hard 2 second limit is enforced by run_with_deadline.
        self._client = client or genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                httpx_client=httpx.Client(timeout=httpx.Timeout(timeout_seconds)),
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )

    def _request(self, system_prompt: str, user_message: str) -> str:
        response = self._client.models.generate_content(
            model=self.model,
            contents=user_message,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                response_mime_type="application/json",
                temperature=0,
                max_output_tokens=MAX_OUTPUT_TOKENS,
            ),
        )
        return response.text or ""

    def _is_timeout(self, error: Exception) -> bool:
        if isinstance(error, errors.APIError):
            return error.code in TIMEOUT_STATUS_CODES
        return isinstance(error, httpx.TimeoutException)

    def _is_rate_limit(self, error: Exception) -> bool:
        return isinstance(error, errors.APIError) and error.code == RATE_LIMIT_STATUS_CODE
