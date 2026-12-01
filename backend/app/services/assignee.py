"""Showing the assignee of an action item.

The database keeps exactly what the model returned (the items are an audit record of the
model's output and never change). The assignee is only resolved when a response is built:
"Jaz", "I" or "Ich" become the author of the note, or a label such as "Avtor zapisnika"
when the author is unknown.
"""

# A first person word is never a person. When the author is unknown, the shown assignee is a
# label that says so, in the language of the word.
AUTHOR_LABELS = {
    "jaz": "Avtor zapisnika",
    "i": "Notes author",
    "me": "Notes author",
    "myself": "Notes author",
    "ich": "Verfasser des Protokolls",
    "mich": "Verfasser des Protokolls",
}
PLACEHOLDER_ASSIGNEES = frozenset(label.casefold() for label in AUTHOR_LABELS.values())


def resolve_assignee(assignee: str | None, author: str | None) -> str | None:
    """The assignee to show. Names, and no assignee at all, are returned unchanged."""
    word = assignee.strip().casefold() if assignee else ""
    if word in AUTHOR_LABELS:
        return author or AUTHOR_LABELS[word]
    if word in PLACEHOLDER_ASSIGNEES and author:
        # The model wrote a label although the author is known.
        return author
    return assignee
