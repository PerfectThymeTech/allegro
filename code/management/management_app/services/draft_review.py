"""What an editor sees of a draft: its row, its changes against live now, and its history.

Any editor of the host may read any draft, so nothing returned here lets a reader change one: no
version, account ID or owner value. Only an approver who may decide on a colleague's request also
gets that request and an operation. The caller must not log the result.
"""

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Final
from uuid import uuid4

from management_app.adapters.configuration_repository import Document
from management_app.adapters.draft_reader import DraftReader, OpenDraft, saved_at
from management_app.adapters.draft_repository import StoredDraft, owner_key
from management_app.security import DraftAccess, DraftScope
from management_app.services.draft_changes import reconcile
from management_app.services.release_approval import NO_APPROVAL, ApprovalPolicy, status
from management_app.services.revision_changes import compare_items

HISTORY_SIZE: Final = 20
HISTORY_MAX: Final = 1000
ACTIONS: Final = {
    "draft.save": "Saved",
    "draft.discard": "Discarded",
    "draft.update": "Updated",
    "draft.load": "Loaded",
    "draft.import": "Imported",
    "draft.publish": "Published",
    "draft.request": "Review requested",
    "draft.approve": "Approved",
    "draft.reject": "Rejected",
    "draft.approval_ended": "Review ended",
}


def _time(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")


def _row(scope: DraftScope, stored: StoredDraft) -> Document:
    return {
        "id": stored.draftId,
        "mine": stored.owner == owner_key(scope),
        "author": stored.author,
        "items": len(stored.stamps),
        "savedAt": _time(saved_at(stored)),
    }


def _join(key: str, changes: list[Document]) -> Document:
    """One change per item: a line that names each changed field precedes that field's lines."""
    first = changes[0]
    title, lines = first["title"], first["lines"]
    if first["summary"] == "Changed" and first["kind"] != "Channel":
        # Titles of changed fields read "object · field", and field names contain no separator.
        title, lines = first["title"].rpartition(" · ")[0], []
        for change in changes:
            field = change["title"].rpartition(" · ")[2]
            lines.append({"kind": "gap", "old": None, "new": None, "text": field})
            lines += change["lines"]
    return {
        "key": key,
        "kind": first["kind"],
        "title": title,
        "summary": first["summary"],
        "added": sum(change["added"] for change in changes),
        "removed": sum(change["removed"] for change in changes),
        "lines": lines,
    }


def _changes(draft: OpenDraft) -> list[Document]:
    """Only the items that the draft changed; one that now reads the same as live has no row."""
    live, live_etag = draft.live
    preview = draft.graph
    if draft.stored.base_etag != live_etag:
        preview, conflicts = reconcile(draft.base, draft.graph, live)
        if conflicts:
            preview, _ = reconcile(draft.base, draft.graph, live, dict.fromkeys(conflicts, "mine"))
    return [
        _join(key, changes)
        for key, changes in compare_items(live, preview)
        if key in draft.stored.stamps
    ]


@dataclass(frozen=True, slots=True)
class DraftReview:
    """Both answers read everything first, then drop what has ended, then recheck the session."""

    access: DraftAccess
    reader: DraftReader
    approval: ApprovalPolicy = NO_APPROVAL

    def _approval(self, scope: DraftScope, stored: StoredDraft) -> Document:
        if not self.approval.required:
            return {}
        may_decide = (
            stored.approval is not None
            and stored.approval.state == "requested"
            and stored.owner != owner_key(scope)
            and self.access.is_approver(scope, self.approval.role)
        )
        today = datetime.fromtimestamp(self.reader.now(), UTC).date()
        operation = f"{today}-{uuid4().hex}" if may_decide else None
        return {"approval": status(stored.approval, operation=operation)}

    def _state(self, stored: StoredDraft) -> Document:
        if not self.approval.required:
            return {}
        return {"state": stored.approval.state if stored.approval else "none"}

    async def list(self, scope: DraftScope) -> Document:
        found = await self.reader.drafts(scope)
        rows = [
            _row(scope, stored) | self._state(stored)
            for stored in found
            if not self.reader.expired(stored)
        ]
        self.access.recheck(scope)
        return {"drafts": rows}

    async def read(self, scope: DraftScope, draft_id: str, *, limit: int) -> Document:
        draft = await self.reader.read(scope, draft_id)
        answer = await self._open(scope, draft, limit) if draft is not None else {}
        if draft is None or not await self.reader.is_open(draft.stored):
            answer = await self.reader.outcome(scope, draft_id)
        self.access.recheck(scope)
        return answer

    async def _open(self, scope: DraftScope, draft: OpenDraft, limit: int) -> Document:
        changes = await asyncio.to_thread(_changes, draft)
        try:
            overlaps = await self.reader.overlaps(draft.stored)
        except Exception:
            overlaps = None
        history = await self.reader.history(scope, draft.stored.draftId)
        return {
            "state": "open",
            "draft": _row(scope, draft.stored),
            "base": draft.base["revisionNumber"],
            "live": draft.live[0]["revisionNumber"],
            "outdated": draft.stored.base_etag != draft.live[1],
            "changes": [row | {"overlap": row["key"] in (overlaps or [])} for row in changes],
            "overlapUnavailable": overlaps is None,
            "history": [
                {"action": ACTIONS[receipt.action], "at": _time(receipt.timestamp)}
                for receipt in history[:limit]
            ],
            "more": len(history) > limit,
        } | self._approval(scope, draft.stored)
