"""The revision choice of Test Lab: the rows of its list and the sentences about a choice."""

from collections.abc import Iterable
from typing import Any, Final, NamedTuple, TypedDict

from management_app.services.revision_changes import revision_row

PAGE_SIZE: Final = 20
# Not a revision id: a colon is outside their pattern.
MORE: Final = ":more"
REJECTED: Final = "{} can't be tested, because it no longer passes today's checks."


class RevisionRow(TypedDict):
    id: str
    name: str
    at: str
    title: str
    live: bool


class Tested(NamedTuple):
    """What the server found out about the picked revision."""

    unreadable: bool = False
    rejected: bool = False
    # The reasons, for an editor only.
    issues: list[str] = []
    limited: list[str] = []


def revision_rows(
    live: dict[str, Any], earlier: Iterable[dict[str, Any]], *, editor: bool
) -> list[RevisionRow]:
    rows = (revision_row(document, live["id"]) for document in (live, *earlier))
    return [
        RevisionRow(
            id=row["id"],
            name=f"R{row['number']}",
            at=row["publishedAt"],
            title=row["title"] if editor else "",
            live=row["live"],
        )
        for row in rows
    ]


def unreadable(name: str) -> str:
    return (
        f"{name} can't be read right now, so a test on it won't start. "
        "The live revision isn't used instead."
    )


def limited_sentence(tools: list[str]) -> str:
    if not tools:
        return ""
    names = " and ".join(filter(None, (", ".join(tools[:-1]), tools[-1])))
    them = "it" if len(tools) == 1 else "them"
    return f"{names} can't run in this test for agents that may not use {them} live."
