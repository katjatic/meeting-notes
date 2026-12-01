from datetime import date

import pytest

from app.services.meeting_date import CALENDAR_DAYS, build_calendar, find_meeting_date_in_text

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
    assert lines[-1] == "Monday (ponedeljek, Montag) 2026-12-14"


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
