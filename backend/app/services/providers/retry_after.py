"""Reading "try again in ..." from provider errors."""

import re

_DURATION = r"(?:\d+(?:\.\d+)?(?:ms|h|m|s))+"  # the hint regex ignores case
# "Please try again in 5m52.08s", "Please retry in 38.2s", '"retryDelay": "38s"'
_RETRY_HINT = re.compile(
    rf"(?:try again in|retry in|retryDelay['\"]?\s*:\s*['\"]?)\s*(?P<duration>{_DURATION})",
    re.IGNORECASE,
)
_PART = re.compile(r"(?P<amount>\d+(?:\.\d+)?)(?P<unit>ms|h|m|s)", re.IGNORECASE)
_SECONDS_PER_UNIT = {"ms": 0.001, "s": 1, "m": 60, "h": 3600}


def parse_retry_after_seconds(text: str) -> float | None:
    """Seconds the provider asks us to wait, or None if the text says nothing about it."""
    match = _RETRY_HINT.search(text)
    if match is None:
        return None
    return sum(
        float(part["amount"]) * _SECONDS_PER_UNIT[part["unit"].lower()]
        for part in _PART.finditer(match["duration"])
    )


def parse_duration_seconds(text: str) -> float | None:
    """A duration such as "3h17m16.8s" or "18.87s" (the format of the rate limit headers)."""
    if re.fullmatch(_DURATION, text.strip(), re.IGNORECASE) is None:
        return None
    return sum(
        float(part["amount"]) * _SECONDS_PER_UNIT[part["unit"].lower()]
        for part in _PART.finditer(text)
    )
