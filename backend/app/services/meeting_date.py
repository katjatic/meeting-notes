"""Dates around the meeting, worked out in code.

A small LLM cannot be trusted to work out which date "Friday" is, so the application finds
the meeting date and prepares a calendar, and the model only has to read it.
"""

import re
from datetime import date, timedelta

CALENDAR_DAYS = 14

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


def build_calendar(meeting_date: date, days: int = CALENDAR_DAYS) -> str:
    """One line per day from the meeting day on: "Friday (petek, Freitag) 2026-12-04"."""
    lines = []
    for offset in range(days):
        day = meeting_date + timedelta(days=offset)
        marker = " (meeting day)" if offset == 0 else ""
        english, slovenian, german = WEEKDAY_NAMES[day.weekday()]
        lines.append(f"{english} ({slovenian}, {german}) {day.isoformat()}{marker}")
    return "\n".join(lines)
