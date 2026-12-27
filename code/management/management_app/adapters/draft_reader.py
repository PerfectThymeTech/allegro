"""Read every editor's drafts of one disposable host. Nothing here writes.

Unlike `DraftRepository.load`, an expired draft is left for its owner or for storage expiry to
remove. The scans suit only the disposable in-memory partition: a live store needs a query.
"""

from collections.abc import Iterable, Iterator
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime
from time import monotonic

from management_app.adapters import draft_repository
from management_app.adapters.configuration_repository import (
    COMMAND_PREFIX,
    Document,
    Publication,
)
from management_app.adapters.draft_repository import (
    DraftRepository,
    StoredCommand,
    StoredDraft,
    namespace,
    owner_digest,
    owner_key,
)
from management_app.security import DraftScope
from management_app.services.audit import DraftReceipt
from management_app.services.configuration_validation import encoded


def _bounded_scan[Item](items: Iterable[Item]) -> Iterator[Item]:
    deadline = monotonic() + draft_repository.OVERLAP_SCAN_SECONDS
    for index, item in enumerate(items):
        if index >= draft_repository.OVERLAP_SCAN_LIMIT or monotonic() >= deadline:
            raise RuntimeError("draft_scan_limit_reached")
        yield item
    if monotonic() >= deadline:
        raise RuntimeError("draft_scan_limit_reached")


@dataclass(frozen=True, slots=True)
class OpenDraft:
    stored: StoredDraft = field(repr=False)
    live: Publication = field(repr=False)
    base: Document = field(repr=False)
    graph: Document = field(repr=False)


class DraftReader:
    def __init__(self, repository: DraftRepository) -> None:
        self._repository = repository

    def now(self) -> float:
        return self._repository.clock()

    def expired(self, stored: StoredDraft) -> bool:
        return stored.expires.timestamp() <= self._repository.clock()

    def is_open(self, stored: StoredDraft) -> bool:
        """Whether a draft read earlier still exists: not published, discarded or expired since."""
        item = self._repository.writer.container.items.get(stored.id)
        return (
            item is not None and item.get("draftId") == stored.draftId and not self.expired(stored)
        )

    def drafts(self, scope: DraftScope) -> list[StoredDraft]:
        """The unexpired drafts of the caller's environment and tenant: own first, then newest."""
        group, own = namespace(scope), owner_key(scope)
        found = []
        for item in _bounded_scan(self._repository.writer.container.items.values()):
            if item.get("kind") != "draft-v1" or item.get("namespace") != group:
                continue
            try:
                stored = self._repository.check_stored(item, item["owner"], group)
                if self.expired(stored):
                    continue
                self._repository.check_stamps(stored)
            except ValueError, TypeError, KeyError:
                raise RuntimeError("invalid_draft") from None
            found.append(stored)
        return sorted(
            found, key=lambda stored: (stored.owner == own, saved_at(stored)), reverse=True
        )

    async def read(self, scope: DraftScope, draft_id: str) -> OpenDraft | None:
        live, _ = await self._repository.writer.observe()
        stored = next((item for item in self.drafts(scope) if item.draftId == draft_id), None)
        if stored is None:
            return None
        try:
            base, graph = await self._repository.check_graph(stored, live)
        except ValueError, TypeError, KeyError:
            raise RuntimeError("invalid_draft") from None
        return OpenDraft(stored, live, base, graph)

    def overlaps(self, stored: StoredDraft) -> list[str]:
        return self._repository.overlapping(stored.owner, stored.namespace, stored.stamps.keys())

    def _commands(self, scope: DraftScope, draft_id: str) -> list[StoredCommand]:
        """The draft's unexpired command records, newest first."""
        found = []
        for key, item in _bounded_scan(self._repository.writer.container.items.items()):
            if not key.startswith(COMMAND_PREFIX) or item.get("draftId") != draft_id:
                continue
            try:
                stored = StoredCommand.model_validate_json(encoded(item))
            except ValueError:
                raise RuntimeError("invalid_draft_receipt") from None
            actor = str(stored.receipt.actor_ref)
            if stored.owner == owner_digest(scope.environment_ref, scope.tenant_id, actor):
                found.append(stored)
        now = self._repository.clock()
        found = [item for item in found if item.receipt.audit_deadline.timestamp() > now]
        # The store keeps the order of writing, which decides between equal times.
        return sorted(reversed(found), key=lambda item: item.receipt.timestamp, reverse=True)

    def history(self, scope: DraftScope, draft_id: str) -> list[DraftReceipt]:
        return [stored.receipt for stored in self._commands(scope, draft_id)]

    async def outcome(self, scope: DraftScope, draft_id: str) -> Document:
        """How a draft that isn't open any more ended, and as which revision it was published."""
        for stored in self._commands(scope, draft_id):
            if not stored.ended:
                continue
            if stored.receipt.action != "draft.publish":
                return {"state": "discarded"}
            answer: Document = {"state": "published"}
            # Without its number, the draft was published all the same.
            with suppress(Exception):
                revision = await self._repository.writer.read_revision(stored.receipt.revision_id)
                if revision is not None:
                    answer["revision"] = revision["revisionNumber"]
            return answer
        return {"state": "gone"}


def saved_at(stored: StoredDraft) -> datetime:
    return max(stored.stamps.values())
