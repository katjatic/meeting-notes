import pytest

from app.services.provider_health import (
    DEFAULT_COOLDOWN_SECONDS,
    MAX_COOLDOWN_SECONDS,
    MIN_COOLDOWN_SECONDS,
    ProviderHealth,
)
from app.services.providers.retry_after import parse_retry_after_seconds
from tests.fakes import FakeClock, FakeProvider


def providers(*names: str) -> list[FakeProvider]:
    return [FakeProvider(name, response="{}") for name in names]


def names(items: list[FakeProvider]) -> list[str]:
    return [item.name for item in items]


# ----------------------------------------------------------------------------
# Cooldown
# ----------------------------------------------------------------------------


def test_a_provider_is_available_until_it_is_rate_limited(provider_health: ProviderHealth) -> None:
    assert provider_health.seconds_until_available("groq") == 0


def test_a_rate_limited_provider_is_unavailable_for_the_time_it_asked(
    provider_health: ProviderHealth, clock: FakeClock
) -> None:
    provider_health.mark_rate_limited("groq", retry_after_seconds=300)

    assert provider_health.seconds_until_available("groq") == pytest.approx(300)
    clock.advance(299)
    assert provider_health.seconds_until_available("groq") == pytest.approx(1)
    clock.advance(2)
    assert provider_health.seconds_until_available("groq") == 0


def test_the_cooldown_is_per_provider(provider_health: ProviderHealth) -> None:
    provider_health.mark_rate_limited("groq", 300)

    assert provider_health.seconds_until_available("google") == 0


@pytest.mark.parametrize(
    ("asked", "used"),
    [
        (None, DEFAULT_COOLDOWN_SECONDS),
        (0, MIN_COOLDOWN_SECONDS),
        (-5, MIN_COOLDOWN_SECONDS),
        (120, 120),
        (10 * 3600, MAX_COOLDOWN_SECONDS),
    ],
)
def test_the_cooldown_has_a_default_a_minimum_and_a_maximum(
    provider_health: ProviderHealth, asked: float | None, used: float
) -> None:
    assert provider_health.mark_rate_limited("groq", asked) == used


def test_a_new_limit_replaces_the_old_cooldown(
    provider_health: ProviderHealth, clock: FakeClock
) -> None:
    provider_health.mark_rate_limited("groq", 10)
    provider_health.mark_rate_limited("groq", 500)

    assert provider_health.seconds_until_available("groq") == pytest.approx(500)


def test_marking_a_provider_available_ends_the_cooldown(provider_health: ProviderHealth) -> None:
    provider_health.mark_rate_limited("groq", 500)

    provider_health.mark_available("groq")

    assert provider_health.seconds_until_available("groq") == 0


# ----------------------------------------------------------------------------
# Order
# ----------------------------------------------------------------------------


def test_order_is_unchanged_when_nothing_is_cooling_down(provider_health: ProviderHealth) -> None:
    ordered, cooling = provider_health.order(providers("groq", "google"))

    assert names(ordered) == ["groq", "google"]
    assert cooling == []


def test_the_other_provider_becomes_primary_while_one_is_cooling_down(
    provider_health: ProviderHealth,
) -> None:
    provider_health.mark_rate_limited("groq", 300)

    ordered, cooling = provider_health.order(providers("groq", "google"))

    assert names(ordered) == ["google", "groq"]
    assert cooling == ["groq"]


def test_the_original_order_returns_after_the_cooldown(
    provider_health: ProviderHealth, clock: FakeClock
) -> None:
    provider_health.mark_rate_limited("groq", 300)
    clock.advance(301)

    ordered, cooling = provider_health.order(providers("groq", "google"))

    assert names(ordered) == ["groq", "google"]
    assert cooling == []


def test_when_all_providers_cool_down_they_are_all_still_tried_in_the_original_order(
    provider_health: ProviderHealth,
) -> None:
    provider_health.mark_rate_limited("google", 300)
    provider_health.mark_rate_limited("groq", 300)

    ordered, cooling = provider_health.order(providers("groq", "google"))

    assert names(ordered) == ["groq", "google"]
    assert cooling == ["groq", "google"]


def test_a_single_provider_keeps_working_as_a_last_resort(provider_health: ProviderHealth) -> None:
    provider_health.mark_rate_limited("groq", 300)

    ordered, _ = provider_health.order(providers("groq"))

    assert names(ordered) == ["groq"]


# ----------------------------------------------------------------------------
# Reading "try again in ..."
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "seconds"),
    [
        ("Rate limit reached. Please try again in 8.6325s. Need more tokens?", 8.6325),
        ("Please try again in 5m52.08s.", 352.08),
        ("Please try again in 1h2m3s", 3723),
        ("Please try again in 2h", 7200),
        ("Please try again in 340ms", 0.34),
        ("Please retry in 38.2s.", 38.2),
        ('{"retryDelay": "38s"}', 38),
        ("PLEASE TRY AGAIN IN 10S", 10),
    ],
)
def test_the_wait_is_read_from_the_message(text: str, seconds: float) -> None:
    assert parse_retry_after_seconds(text) == pytest.approx(seconds)


@pytest.mark.parametrize("text", ["", "You exceeded your current quota", "try again later"])
def test_a_message_without_a_wait_gives_none(text: str) -> None:
    assert parse_retry_after_seconds(text) is None


@pytest.mark.parametrize(
    ("text", "seconds"),
    [("3h17m16.8s", 11836.8), ("18.87s", 18.87), ("340ms", 0.34), (" 2m ", 120)],
)
def test_a_bare_duration_is_read(text: str, seconds: float) -> None:
    from app.services.providers.retry_after import parse_duration_seconds

    assert parse_duration_seconds(text) == pytest.approx(seconds)


@pytest.mark.parametrize("text", ["", "soon", "10", "3 hours", "try again in 5s"])
def test_text_that_is_not_a_duration_gives_none(text: str) -> None:
    from app.services.providers.retry_after import parse_duration_seconds

    assert parse_duration_seconds(text) is None
