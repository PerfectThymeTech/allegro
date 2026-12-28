"""Personal drafts in the container and partition of the live version.

Publishing changes the draft and the live version in one transaction, which works only within one
partition. Every query stays in it, has a limit and gives up in time.
"""

import asyncio
import hmac
from collections.abc import AsyncIterable, Callable
from datetime import UTC, datetime

from azure.core.exceptions import AzureError
from azure.cosmos.exceptions import CosmosBatchOperationError, CosmosResourceNotFoundError

from management_app.adapters.configuration_repository import (
    COMMAND_PREFIX,
    COSMOS_METADATA,
    MARKER,
    PENDING_CAPACITY,
    REVISION_ID,
    BatchOperation,
    ContainerPort,
    Document,
    DraftStore,
    PendingEntry,
    committed_metadata,
)
from management_app.observability import draft_alert

STORE_SECONDS = 5
OVERLAP_SECONDS = 1
OPEN_DRAFTS = 100
# One more than a page can ask for, so that it knows whether there are more.
RECEIPTS = 1001
VERSION_KEY_LABEL = b"allegro-draft-view-version-v1"
UNREADABLE_SECONDS = 86400

OPEN_FILTER = 'WHERE c.kind = "draft-v1" AND c.namespace = @group AND c.expires > @now'
DRAFTS_QUERY = f"SELECT TOP @limit * FROM c {OPEN_FILTER}"
OVERLAPS_QUERY = (
    "SELECT TOP @limit c.kind, c.namespace, c.owner, c.stamps, c.expires FROM c "
    f"{OPEN_FILTER} AND c.owner != @own"
)
RECEIPTS_BY_DRAFT = (
    f'SELECT TOP @limit * FROM c WHERE STARTSWITH(c.id, "{COMMAND_PREFIX}") AND c.draftId = @draft'
)
RECEIPTS_QUERY = RECEIPTS_BY_DRAFT + " ORDER BY c.receipt.timestamp DESC"
ENDED_QUERY = RECEIPTS_BY_DRAFT + " AND c.ended = true"
WAITING_RECEIPTS = (
    "SELECT TOP @limit c.id, c.owner, c.receipt.audit_deadline AS deadline FROM c "
    f'WHERE STARTSWITH(c.id, "{COMMAND_PREFIX}") AND NOT IS_DEFINED(c.acknowledged)'
)
WAITING_QUERY = WAITING_RECEIPTS + " AND c.id > @after ORDER BY c.id"
URGENT_QUERY = (
    WAITING_RECEIPTS + " AND c.receipt.audit_deadline >= @start AND c.receipt.audit_deadline < @end"
    " ORDER BY c.receipt.audit_deadline"
)
OWNER_WAITING_QUERY = WAITING_QUERY.replace(" ORDER BY", " AND c.owner = @owner ORDER BY")


class _DraftQueryUnavailable(RuntimeError):
    pass


def _own_fields(document: Document) -> Document:
    """The item as it was written, with its ETag and without the store's other fields."""
    return {
        key: value
        for key, value in document.items()
        if key == "_etag" or key not in COSMOS_METADATA
    }


class DraftPartition(DraftStore):
    """Answers the questions of the draft services with queries instead of memory."""

    scans = False

    def __init__(
        self,
        container: ContainerPort,
        *,
        environment_ref: str,
        signing_key: bytes,
        clock: Callable[[], float],
    ) -> None:
        self._container = container
        self._environment_ref = environment_ref
        self.clock = clock
        # The same after a restart, so that a page from before it can still save.
        self.version_key = hmac.digest(signing_key, VERSION_KEY_LABEL, "sha256")
        self.setup = asyncio.Lock()
        self.initialized = False
        self.guarded = False
        # Where the next look for waiting receipts goes on, for the host and for each owner.
        self._after: dict[str | None, str] = {}

    @property
    def environment_ref(self) -> str:
        return self._environment_ref

    async def read_item(
        self, *, item: str, partition_key: str, initial_headers: dict[str, str]
    ) -> Document:
        async with asyncio.timeout(STORE_SECONDS):
            document = await self._container.read_item(
                item=item, partition_key=partition_key, initial_headers=initial_headers
            )
        return _own_fields(document)

    async def execute_item_batch(
        self, *, batch_operations: list[BatchOperation], partition_key: str, retry_write: int
    ) -> list[Document]:
        ids = {
            args[0]["id"] if action == "create" else args[0]
            for action, args, *_ in batch_operations
        }
        if self.guarded and "active" in ids and MARKER not in ids:
            raise RuntimeError("unguarded_publication")
        try:
            async with asyncio.timeout(STORE_SECONDS):
                return await self._container.execute_item_batch(
                    batch_operations=batch_operations,
                    partition_key=partition_key,
                    retry_write=retry_write,
                )
        except CosmosBatchOperationError:
            raise
        except AzureError:
            # The batch may be stored all the same: the caller looks for its own receipt.
            raise ConnectionError("draft_store_unavailable") from None

    def query_items(
        self,
        *,
        query: str,
        parameters: list[dict[str, object]],
        partition_key: str,
        max_item_count: int,
    ) -> AsyncIterable[Document]:
        return self._container.query_items(
            query=query,
            parameters=parameters,
            partition_key=partition_key,
            max_item_count=max_item_count,
        )

    async def _query(
        self, query: str, limit: int, values: dict[str, object], seconds: float = STORE_SECONDS
    ) -> list[Document]:
        try:
            async with asyncio.timeout(seconds):
                return [
                    row
                    async for row in self.query_items(
                        query=query,
                        parameters=[
                            {"name": f"@{key}", "value": value}
                            for key, value in {"limit": limit, **values}.items()
                        ],
                        partition_key="default",
                        max_item_count=limit,
                    )
                ]
        except AzureError:
            raise _DraftQueryUnavailable("draft_store_unavailable") from None

    async def draft_rows(self, group: str) -> list[Document]:
        now = datetime.fromtimestamp(self.clock(), UTC).isoformat()
        return self._all_open(
            await self._query(DRAFTS_QUERY, OPEN_DRAFTS + 1, {"group": group, "now": now})
        )

    async def overlap_rows(self, group: str, own: str) -> list[Document]:
        now = datetime.fromtimestamp(self.clock(), UTC).isoformat()
        return self._all_open(
            await self._query(
                OVERLAPS_QUERY,
                OPEN_DRAFTS + 1,
                {"group": group, "own": own, "now": now},
                OVERLAP_SECONDS,
            )
        )

    @staticmethod
    def _all_open(rows: list[Document]) -> list[Document]:
        if len(rows) > OPEN_DRAFTS:
            raise RuntimeError("draft_limit_reached")
        return [_own_fields(row) for row in rows]

    async def receipt_rows(self, draft_id: str, *, ended_only: bool = False) -> list[Document]:
        if ended_only:
            rows = await self._query(ENDED_QUERY, 1, {"draft": draft_id})
            return [_own_fields(row) for row in rows]
        rows = await self._query(RECEIPTS_QUERY, RECEIPTS, {"draft": draft_id})
        # The reader sorts by time. This decides between equal times: the end of a draft is last.
        rows.sort(
            key=lambda row: (row.get("ended") is True, row.get("_ts", 0), row["id"]), reverse=True
        )
        return [_own_fields(row) for row in rows]

    async def revision_metadata(self, identifier: str) -> Document | None:
        if not REVISION_ID.fullmatch(identifier):
            return None
        try:
            item = await self.read_item(
                item=identifier,
                partition_key="default",
                initial_headers={"x-ms-consistency-level": "Strong"},
            )
        except CosmosResourceNotFoundError:
            return None
        return committed_metadata(item, identifier)

    async def _waiting(self, limit: int, owner: str | None) -> tuple[list[PendingEntry], bool]:
        """At most `limit` waiting receipts by ID, and whether there are more.

        A look goes on behind the last one and then from the start, so a receipt that can't be
        delivered never holds up the others.
        """
        query = WAITING_QUERY if owner is None else OWNER_WAITING_QUERY
        filters: dict[str, object] = {} if owner is None else {"owner": owner}
        after = self._after.pop(owner, COMMAND_PREFIX)
        rows = await self._query(query, limit + 1, {"after": after} | filters)
        if after != COMMAND_PREFIX and (left := limit + 1 - len(rows)) > 0:
            first = await self._query(query, left, {"after": COMMAND_PREFIX} | filters)
            rows += [row for row in first if row["id"] <= after]
        more = len(rows) > limit
        if more:
            self._after[owner] = rows[limit - 1]["id"]
        return self._pending_entries(rows[:limit]), more

    def _pending_entries(self, rows: list[Document]) -> list[PendingEntry]:
        now = self.clock()
        entries = []
        for row in rows:
            try:
                deadline = datetime.fromisoformat(row["deadline"]).timestamp()
            except KeyError, TypeError, ValueError:
                # Stays in the pass, which reads the receipt and reports it as a conflict.
                deadline = now + UNREADABLE_SECONDS
            # A receipt expires at the whole second of its deadline.
            if int(deadline) > now:
                operation = row["id"].removeprefix(COMMAND_PREFIX)
                entries.append(PendingEntry(str(row.get("owner")), operation, deadline))
        return entries

    async def owner_pending(self, owner: str, limit: int) -> tuple[list[str], bool]:
        entries, more = await self._waiting(limit, owner)
        return [entry.operation for entry in entries], more

    async def pending_snapshot(
        self, limit: int = PENDING_CAPACITY, *, urgent_window: tuple[int, int] | None = None
    ) -> list[PendingEntry]:
        # The ID scan (including wraparound) and urgency lookup each get five seconds;
        # together they fit in the recovery pass's 12-second overhead.
        async with asyncio.timeout(STORE_SECONDS):
            entries, more = await self._waiting(limit, None)
        if more and urgent_window is not None:
            start, end = urgent_window
            # Whole UTC second prefixes match with or without fractional seconds or a suffix.
            values: dict[str, object] = {
                key: datetime.fromtimestamp(bound, UTC).isoformat(timespec="seconds")[:19]
                for key, bound in (("start", start), ("end", end))
            }
            try:
                rows = await self._query(URGENT_QUERY, limit, values)
            except _DraftQueryUnavailable, TimeoutError:
                draft_alert("priority_unavailable")
            else:
                urgent = {
                    entry.operation: entry
                    for entry in self._pending_entries(rows)
                    if start <= int(entry.deadline) < end
                }
                # Keep the ID cursor moving for the rest, including receipts with damaged dates.
                for entry in sorted(entries, key=lambda entry: (entry.deadline, entry.operation)):
                    urgent.setdefault(entry.operation, entry)
                entries = list(urgent.values())[:limit]
        return sorted(entries, key=lambda entry: (entry.deadline, entry.operation))

    async def pending_count(self) -> int:
        """How many receipts wait, at most one more than a pass takes."""
        entries, more = await self._waiting(PENDING_CAPACITY, None)
        return len(entries) + more
