"""Dates around the meeting, worked out in code.

A small LLM cannot be trusted to work out which date "Friday" is, so the application finds
the meeting date and prepares a calendar, and the model only has to read it.
"""

import re
from datetime import date, timedelta

# The first days list all names (weekday words are mostly used for the next days); the rest only
# gives dates, so that "the 14th" can be found without making every request much longer.
CALENDAR_DAYS = 32
DETAILED_CALENDAR_DAYS = 14

# English, Slovenian and German names, Monday first (like date.weekday()). A small model does
# not reliably map an inflected "do ponedeljka" to "Monday", so every day lists all names.
# A fixed table instead of strftime: the result must not depend on the system locale.
WEEKDAY_NAMES = (
    ("Monday", "ponedeljek", "Montag"),
    ("Tuesday", "torek", "Dienstag"),
    ("Wednesday", "sreda", "Mittwoch"),
    ("Thursday", "četrtek", "Donnerstag"),
    ("Friday", "petek", "Freitag"),
    ("Saturday", "sobota", "Samstag"),
    ("Sunday", "nedelja", "Sonntag"),
)

# Only a labelled date counts ("Datum: 1. 12. 2026"). A date somewhere in the text could
# just as well be a due date.
_LABEL = r"(?:datum(?:\s+sestanka)?|date|meeting\s+date)"
_DAY_FIRST = r"(?P<day>\d{1,2})\s*[./]\s*(?P<month>\d{1,2})\s*[./]\s*(?P<year>\d{4})"
_ISO = r"(?P<iso_year>\d{4})-(?P<iso_month>\d{2})-(?P<iso_day>\d{2})"
_LABELLED_DATE = re.compile(
    rf"^\s*{_LABEL}\s*[:\-]\s*(?:{_DAY_FIRST}|{_ISO})\s*$", re.IGNORECASE | re.MULTILINE
)


def find_meeting_date_in_text(text: str) -> date | None:
    """The first labelled, valid date in the notes, or None."""
    for match in _LABELLED_DATE.finditer(text):
        groups = match.groupdict()
        try:
            if groups["year"]:
                return date(int(groups["year"]), int(groups["month"]), int(groups["day"]))
            return date(int(groups["iso_year"]), int(groups["iso_month"]), int(groups["iso_day"]))
        except ValueError:
            continue  # for example 31. 2. 2026: look at the next labelled date
    return None


def reference_date(text: str, meeting_date: date | None, today: date) -> date:
    """The day that relative due dates ("Friday") are counted from.

    In this order: the meeting date field, a labelled date inside the notes, and otherwise
    today, the day the notes are submitted. Without a reference the model cannot turn
    "by Friday" into a date, and the list could not be sorted by date.
    """
    return meeting_date or find_meeting_date_in_text(text) or today


def build_calendar(meeting_date: date, days: int = CALENDAR_DAYS) -> str:
    """One line per day from the meeting day on.

    The first days: "Friday (petek, Freitag) 2026-12-04". The later days are short:
    "Tue 2026-12-15".
    """
    lines = []
    for offset in range(days):
        day = meeting_date + timedelta(days=offset)
        english, slovenian, german = WEEKDAY_NAMES[day.weekday()]
        if offset < DETAILED_CALENDAR_DAYS:
            marker = " (meeting day)" if offset == 0 else ""
            lines.append(f"{english} ({slovenian}, {german}) {day.isoformat()}{marker}")
        else:
            lines.append(f"{english[:3]} {day.isoformat()}")
    return "\n".join(lines)


def build_anchors(meeting_date: date) -> str:
    """Dates for phrases that are not a weekday, as a small dictionary: phrase(s): date.

    The week runs from Monday to Sunday. A small model gets these wrong when it has to work
    them out, and mixes up "before next week" (the end of this week) with "next week" (the
    Monday of next week). So the application states the dates, together with the Slovenian
    and German forms of the phrases.
    """
    end_of_week = meeting_date + timedelta(days=6 - meeting_date.weekday())
    monday_of_next_week = end_of_week + timedelta(days=1)
    first_of_next_month = (meeting_date.replace(day=28) + timedelta(days=4)).replace(day=1)
    end_of_month = first_of_next_month - timedelta(days=1)
    return "\n".join(
        [
            "before next week, by the end of the week (pred naslednjim tednom, do konca tedna, "
            f"bis Ende der Woche): {end_of_week.isoformat()}",
            "next week, on its own (naslednji teden, nächste Woche): "
            f"{monday_of_next_week.isoformat()}",
            "by the end of the month (do konca meseca, bis Ende des Monats): "
            f"{end_of_month.isoformat()}",
        ]
    )
