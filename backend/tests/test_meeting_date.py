from datetime import date

import pytest

from app.services.meeting_date import (
    CALENDAR_DAYS,
    DETAILED_CALENDAR_DAYS,
    build_anchors,
    build_calendar,
    find_meeting_date_in_text,
    reference_date,
)

# ----------------------------------------------------------------------------
# Finding the meeting date in the notes
# ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "line",
    [
        "Datum: 1. 12. 2026",
        "Datum: 1.12.2026",
        "datum: 01.12.2026",
        "Datum sestanka: 1. 12. 2026",
        "Date: 1/12/2026",
        "Meeting date - 2026-12-01",
        "  DATUM:  2026-12-01  ",
    ],
)
def test_labelled_dates_are_found(line: str) -> None:
    assert find_meeting_date_in_text(f"Weekly sync\n{line}\nAna sends the report.") == date(
        2026, 12, 1
    )


@pytest.mark.parametrize(
    "text",
    [
        "No date at all.",
        "Ana pošlje poročilo do 15. 12. 2026.",
        "Sestanek 1. 12. 2026 ob 10h",
        "Datum: naslednji torek",
        "Datum: 31. 2. 2026",
        "Datum: 13. 13. 2026",
        "",
    ],
    ids=[
        "none",
        "due-date-in-sentence",
        "unlabelled",
        "words",
        "no-such-day",
        "no-such-month",
        "empty",
    ],
)
def test_unlabelled_or_invalid_dates_are_ignored(text: str) -> None:
    assert find_meeting_date_in_text(text) is None


def test_the_first_valid_labelled_date_wins() -> None:
    text = "Datum: 31. 2. 2026\nDatum: 5. 12. 2026\nDatum: 6. 12. 2026"

    assert find_meeting_date_in_text(text) == date(2026, 12, 5)


def test_a_due_date_in_a_task_line_is_not_taken_as_the_meeting_date() -> None:
    assert find_meeting_date_in_text("Date for the audit: 1. 12. 2026 is fixed.") is None


# ----------------------------------------------------------------------------
# Calendar
# ----------------------------------------------------------------------------


def test_calendar_lists_the_next_days_with_correct_weekdays() -> None:
    lines = build_calendar(date(2026, 12, 1)).splitlines()

    assert len(lines) == CALENDAR_DAYS
    assert lines[0] == "Tuesday (torek, Dienstag) 2026-12-01 (meeting day)"
    assert lines[3] == "Friday (petek, Freitag) 2026-12-04"
    assert lines[10] == "Friday (petek, Freitag) 2026-12-11"
    assert lines[13] == "Monday (ponedeljek, Montag) 2026-12-14"


def test_calendar_crosses_the_end_of_the_year() -> None:
    lines = build_calendar(date(2026, 12, 30), days=4).splitlines()

    assert lines[-1] == "Saturday (sobota, Samstag) 2027-01-02"


def test_every_weekday_has_all_three_names_in_the_right_order() -> None:
    lines = build_calendar(date(2026, 12, 7), days=7).splitlines()  # a Monday

    assert [line.split(" 2026")[0].split(" (meeting")[0] for line in lines] == [
        "Monday (ponedeljek, Montag)",
        "Tuesday (torek, Dienstag)",
        "Wednesday (sreda, Mittwoch)",
        "Thursday (četrtek, Donnerstag)",
        "Friday (petek, Freitag)",
        "Saturday (sobota, Samstag)",
        "Sunday (nedelja, Sonntag)",
    ]


# ----------------------------------------------------------------------------
# The date that relative due dates are counted from
# ----------------------------------------------------------------------------

TODAY = date(2026, 12, 1)


def test_the_field_is_the_reference_date_first() -> None:
    text = "Datum: 3. 12. 2026"

    assert reference_date(text, date(2026, 12, 8), TODAY) == date(2026, 12, 8)


def test_a_labelled_date_in_the_notes_is_the_second_choice() -> None:
    assert reference_date("Datum: 3. 12. 2026", None, TODAY) == date(2026, 12, 3)


def test_today_is_the_last_resort() -> None:
    assert reference_date("No date anywhere", None, TODAY) == TODAY


# ----------------------------------------------------------------------------
# Long calendar and anchors
# ----------------------------------------------------------------------------


def test_the_calendar_reaches_far_enough_to_find_the_next_14th() -> None:
    lines = build_calendar(date(2026, 12, 15)).splitlines()

    assert any(line.endswith("2027-01-14") for line in lines)


def test_later_days_are_short_to_keep_the_message_small() -> None:
    lines = build_calendar(date(2026, 12, 1)).splitlines()

    assert lines[DETAILED_CALENDAR_DAYS] == "Tue 2026-12-15"
    assert all("(" not in line for line in lines[DETAILED_CALENDAR_DAYS:])
    assert all("(" in line for line in lines[:DETAILED_CALENDAR_DAYS])


def anchor_dates(day: date) -> tuple[str, str, str]:
    """(end of the week, Monday of next week, end of the month) as stated in the anchors."""
    week, next_week, month = (line.rsplit(": ", 1)[1] for line in build_anchors(day).splitlines())
    return week, next_week, month


def test_the_anchors_are_a_dictionary_of_phrases_and_dates() -> None:
    lines = build_anchors(date(2026, 12, 1)).splitlines()

    assert lines == [
        "before next week, by the end of the week (pred naslednjim tednom, do konca tedna, "
        "bis Ende der Woche): 2026-12-06",
        "next week, on its own (naslednji teden, nächste Woche): 2026-12-07",
        "by the end of the month (do konca meseca, bis Ende des Monats): 2026-12-31",
    ]


def test_before_next_week_is_sunday_and_next_week_is_the_monday_after() -> None:
    end_of_week, next_week, _ = anchor_dates(date(2026, 12, 1))  # a Tuesday

    assert (end_of_week, next_week) == ("2026-12-06", "2026-12-07")


def test_on_a_sunday_the_week_ends_that_day_and_next_week_starts_tomorrow() -> None:
    assert anchor_dates(date(2026, 12, 6))[:2] == ("2026-12-06", "2026-12-07")


def test_on_a_monday_next_week_is_a_week_away() -> None:
    assert anchor_dates(date(2026, 12, 7))[:2] == ("2026-12-13", "2026-12-14")


@pytest.mark.parametrize(
    ("day", "end_of_month"),
    [
        (date(2026, 12, 31), "2026-12-31"),
        (date(2026, 2, 10), "2026-02-28"),
        (date(2028, 2, 10), "2028-02-29"),  # a leap year
        (date(2026, 4, 30), "2026-04-30"),
        (date(2026, 1, 1), "2026-01-31"),
    ],
)
def test_the_end_of_the_month(day: date, end_of_month: str) -> None:
    assert anchor_dates(day)[2] == end_of_month


def test_the_week_may_end_in_the_next_month_or_year() -> None:
    assert anchor_dates(date(2026, 12, 30)) == ("2027-01-03", "2027-01-04", "2026-12-31")
