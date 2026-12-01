import pytest

from app.services.assignee import resolve_assignee


@pytest.mark.parametrize(
    ("assignee", "author", "shown"),
    [
        ("Jaz", "Mojca", "Mojca"),
        ("jaz", None, "Avtor zapisnika"),
        ("I", None, "Notes author"),
        (" me ", None, "Notes author"),
        ("Ich", None, "Verfasser des Protokolls"),
        ("Avtor zapisnika", "Mojca", "Mojca"),
        ("Notes author", "Mojca", "Mojca"),
        ("Avtor zapisnika", None, "Avtor zapisnika"),
        ("Ana", "Mojca", "Ana"),
        ("Ich-Ana", None, "Ich-Ana"),
        (None, "Mojca", None),
        (None, None, None),
    ],
)
def test_resolve_assignee(assignee: str | None, author: str | None, shown: str | None) -> None:
    assert resolve_assignee(assignee, author) == shown
