"""The revision choice of Test Lab: the rows of its list and the sentences about a choice."""

from collections.abc import Iterable
from typing import Any, Final, NamedTuple, TypedDict

from management_app.adapters.draft_repository import DraftView
from management_app.services.configuration_validation import (
    ConfigurationValidator,
    unconfirmed_platform_changes,
)
from management_app.services.issue_wording import sentences
from management_app.services.revision_changes import revision_row
from management_app.services.test_revisions import limited_tools

PAGE_SIZE: Final = 20
# Not a revision id: a colon is outside their pattern.
MORE: Final = ":more"
DRAFT: Final = ":draft"
MY_DRAFT: Final = "My draft"
REJECTED: Final = "{} can't be tested, because it no longer passes today's checks."
DRAFT_REJECTED: Final = "My draft can't be tested or published yet."
DRAFT_GONE: Final = (
    "My draft was published or discarded, or it has expired. Tests use the live revision."
)
NO_DRAFTS: Final = "You can't test drafts any more. Tests use the live revision."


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
    # What doesn't stop a test on a draft, but changes what the test shows.
    notes: list[str] = []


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


def draft_row(draft: DraftView) -> RevisionRow:
    count = len(draft.stamps)
    saved = max(draft.stamps.values()).isoformat() if count else ""
    changes = f"{count} change" + ("" if count == 1 else "s")
    return RevisionRow(id=DRAFT, name=MY_DRAFT, at=saved, title=changes, live=False)


def tested_draft(draft: DraftView, validator: ConfigurationValidator) -> Tested:
    """The publish checks of a ticket, which run again when the test starts."""
    live, etag = draft.live
    notes = []
    if draft.base_etag != etag:
        notes.append(
            f"My draft is based on R{draft.base['revisionNumber']}, but R{live['revisionNumber']} "
            "is live. The test doesn't include what was published since."
        )
    if unconfirmed_platform_changes(draft.graph, live):
        notes.append("My draft changes the platform rules or voice instructions of every agent.")
    issues = validator.validate(
        draft.graph, previous_revision=live, saved=draft.graph, publishing=True
    )
    if issues:
        return Tested(rejected=True, issues=sentences(issues, draft.graph), notes=notes)
    return Tested(limited=limited_tools(draft.graph, live), notes=notes)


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
