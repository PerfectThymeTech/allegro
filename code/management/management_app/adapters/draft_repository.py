"""Owner-bound reads and conditional writes in the partition of the live version."""

import asyncio
import hashlib
import hmac
import re
from collections.abc import Callable, Set
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from time import monotonic
from typing import Literal, NamedTuple
from uuid import uuid4

from azure.cosmos.exceptions import CosmosBatchOperationError
from pydantic import Field

from management_app.adapters.configuration_repository import (
    COMMAND_PREFIX,
    CONFLICTS,
    COSMOS_METADATA,
    NEEDS_DRAFT,
    BatchOperation,
    Document,
    DraftCapacityExceeded,
    DraftConflict,
    GuardedConfigurationRepository,
    PendingEntry,
    Publication,
    graph_document,
    marker,
)
from management_app.models.capabilities import ConfigurationModel
from management_app.models.configuration import ConfigurationGraph
from management_app.security import DraftScope
from management_app.services.audit import DraftAction, DraftReceipt, validate_retention
from management_app.services.configuration_validation import BATCH_LIMIT, SNAPSHOT_LIMIT, encoded
from management_app.services.draft_changes import compare
from management_app.services.release_approval import (
    OPEN,
    Approval,
    Decision,
    after_change,
    content_digest,
    decided,
    ended_operation,
    requested,
)
from management_app.services.version_file import DraftOrigin

VIEW_SECONDS = 900
OVERLAP_SCAN_LIMIT = 1024
OVERLAP_SCAN_SECONDS = 0.1


class DraftReceiptConflict(Exception):
    """A pending index entry does not bind to one valid, unexpired receipt of its owner."""


class StoredDraft(ConfigurationModel):
    id: str
    organizationId: Literal["default"]
    kind: Literal["draft-v1"]
    owner: str
    draftId: str = Field(pattern=r"^[0-9a-f]{32}$")
    author: str = Field(max_length=256)
    namespace: str
    base_id: str = Field(pattern=r"^revision-[0-9a-f]{32}$")
    base_etag: str = Field(pattern=r'^"[^"]+"$')
    graph: ConfigurationGraph
    stamps: dict[str, datetime]
    created: datetime
    expires: datetime
    ttl: int = Field(gt=0)
    approval: Approval | None = None
    origin: DraftOrigin | None = None
    etag: str = Field(alias="_etag", pattern=r'^"[^"]+"$')

    @property
    def content(self) -> str:
        """What an approval of this draft covers."""
        graph = self.graph.model_dump(mode="json", by_alias=True)
        return content_digest(self.draftId, self.base_id, self.base_etag, graph)


class StoredCommand(ConfigurationModel):
    id: str
    organizationId: Literal["default"]
    owner: str
    draftId: str = Field(pattern=r"^[0-9a-f]{32}$")
    ended: bool
    receipt: DraftReceipt
    ttl: int = Field(gt=0)
    acknowledged: bool = False
    etag: str = Field(alias="_etag", pattern=r'^"[^"]+"$')


@dataclass(frozen=True, slots=True, repr=False)
class DraftView:
    scope: DraftScope
    live: Publication
    marker_tag: str
    base: Document
    base_etag: str
    graph: Document
    stamps: dict[str, datetime]
    created: datetime | None
    expires: datetime | None
    draft_id: str | None
    item_tag: str | None
    owner_tag: str | None
    version: str
    approval: Approval | None = None
    origin: DraftOrigin | None = None

    @property
    def approved(self) -> bool:
        """Whether another person approved exactly what publishing this view sends."""
        if self.approval is None or self.approval.state != "approved" or self.draft_id is None:
            return False
        content = content_digest(self.draft_id, self.base["id"], self.base_etag, self.graph)
        return self.approval.content == content


class DecisionCommand(NamedTuple):
    """One approver's answer to one request."""

    decision: Decision
    operation: str
    request: str
    reason: str

    @property
    def action(self) -> DraftAction:
        return "draft.approve" if self.decision == "approve" else "draft.reject"


def owner_digest(environment_ref: str, tenant_id: str, actor_id: str) -> str:
    return hashlib.sha256(encoded([environment_ref, tenant_id, actor_id])).hexdigest()


def owner_key(scope: DraftScope) -> str:
    return owner_digest(scope.environment_ref, scope.tenant_id, scope.actor_id)


def namespace(scope: DraftScope) -> str:
    return hashlib.sha256(encoded([scope.environment_ref, scope.tenant_id])).hexdigest()


def conditional(document: Document, tag: str | None) -> BatchOperation:
    if tag is None:
        return ("create", (document,))
    return ("replace", (document["id"], document), {"if_match_etag": tag})


class DraftRepository:
    def __init__(
        self,
        writer: GuardedConfigurationRepository,
        clock: Callable[[], float],
        lifetime: int,
        audit_seconds: int,
    ):
        if not isinstance(writer, GuardedConfigurationRepository) or not callable(clock):
            raise ValueError("draft_host_required")
        if type(lifetime) is not int or not 0 < lifetime <= 2147483647:
            raise ValueError("draft_retention_required")
        validate_retention(audit_seconds)
        self.writer = writer
        self.clock = clock
        self.lifetime = lifetime
        self.audit_seconds = audit_seconds

    def _version(self, key: str, owner_tag: str | None, item_tag: str | None, issued: int) -> str:
        data = encoded([key, owner_tag, item_tag, issued])
        digest = hmac.digest(self.writer.container.version_key, data, "sha256")
        return f"{issued:08x}" + digest.hex()[:24]

    def review_version(self, view: DraftView, issued: int) -> str:
        key = "review:" + owner_key(view.scope) + view.live[1]
        return self._version(key, view.owner_tag, view.item_tag, issued)

    def check_version(self, view: DraftView, version: str, *, reviewed: bool = False) -> None:
        if not re.fullmatch("[0-9a-f]{32}", version):
            raise DraftConflict
        issued = int(version[:8], 16)
        expected = (
            self.review_version(view, issued)
            if reviewed
            else self._version(owner_key(view.scope), view.owner_tag, view.item_tag, issued)
        )
        if not 0 <= self.clock() - issued < VIEW_SECONDS or not hmac.compare_digest(
            version, expected
        ):
            raise DraftConflict

    async def overlaps(self, view: DraftView) -> list[str]:
        return await self.overlapping(
            owner_key(view.scope), namespace(view.scope), view.stamps.keys()
        )

    async def overlapping(self, own: str, group: str, keys: Set[str]) -> list[str]:
        """The given items that an unexpired draft of another owner in the group also changes."""
        if not keys:
            return []
        container = self.writer.container
        rows = await container.overlap_rows(group, own)
        now = self.clock()
        matches: set[str] = set()
        deadline = monotonic() + OVERLAP_SCAN_SECONDS
        for index, item in enumerate(rows):
            if container.scans and (index >= OVERLAP_SCAN_LIMIT or monotonic() >= deadline):
                raise TimeoutError("draft_overlap_unavailable")
            if (
                item.get("kind") == "draft-v1"
                and item["namespace"] == group
                and item["owner"] != own
                and datetime.fromisoformat(item["expires"]).timestamp() > now
            ):
                matches.update(keys & item["stamps"].keys())
                if len(matches) == len(keys):
                    break
        return sorted(matches)

    def check_deadline(self, view: DraftView) -> None:
        """Refuse a saved draft from its expiry on, however long the reads took."""
        if view.expires is not None and view.expires.timestamp() <= self.clock():
            raise DraftConflict

    def check_stored(self, item: Document, key: str, group: str) -> StoredDraft:
        """Validate a stored draft's own fields; its expiry is the caller's decision."""
        now = self.clock()
        lifetime = timedelta(seconds=self.lifetime)
        stored = StoredDraft.model_validate_json(encoded(item))
        if (
            stored.id != "draft-v1-" + key
            or stored.owner != key
            or stored.namespace != group
            or stored.created.utcoffset() != timedelta(0)
            # Each change of the content renews the expiry, never beyond a whole lifetime from now.
            or stored.expires.utcoffset() != timedelta(0)
            or stored.expires < stored.created + lifetime
            or stored.expires > datetime.fromtimestamp(now, UTC) + lifetime
            or stored.created.timestamp() > now
            or stored.ttl > self.lifetime + 1
            or len(encoded(item)) > SNAPSHOT_LIMIT
        ):
            raise ValueError("invalid_draft")
        return stored

    def check_stamps(self, stored: StoredDraft) -> None:
        now = self.clock()
        if not stored.stamps or any(
            s.utcoffset() != timedelta(0) or not stored.created <= s or s.timestamp() > now
            for s in stored.stamps.values()
        ):
            raise ValueError("invalid_draft")

    async def check_graph(
        self, stored: StoredDraft, live: Publication
    ) -> tuple[Document, Document]:
        """Validate a stored draft against its base; returns the base and the draft's graph."""
        self.check_stamps(stored)
        base = await self.writer.read_revision(stored.base_id)
        graph = stored.graph.model_dump(mode="json", by_alias=True)
        if (
            base is None
            or (stored.base_id == live[0]["id"] and stored.base_etag != live[1])
            or self.writer.validator.validate(graph, previous_revision=base, saved=graph)
        ):
            raise ValueError("invalid_draft")
        changes = compare(base, graph, actor=stored.owner, now=stored.created)
        if {c.key for c in changes} != stored.stamps.keys():
            raise ValueError("invalid_draft")
        return base, graph

    async def load(self, scope: DraftScope) -> DraftView:
        key = owner_key(scope)
        live, tag = await self.writer.observe()
        owner = await self.writer._read("draft-owner-v1-" + key)
        item = await self.writer._read("draft-v1-" + key)
        owner_tag = None
        if owner is not None:
            owner_tag = owner.get("_etag")
            if (
                not isinstance(owner_tag, str)
                or not re.fullmatch(r'"[^"]+"', owner_tag)
                or owner
                != {
                    "id": "draft-owner-v1-" + key,
                    "organizationId": "default",
                    "ttl": self.lifetime + VIEW_SECONDS,
                    "_etag": owner_tag,
                }
            ):
                raise RuntimeError("invalid_draft_owner")
        now = self.clock()
        if item is None:
            return DraftView(
                scope,
                live,
                tag,
                *live,
                graph_document(live[0]),
                {},
                None,
                None,
                None,
                None,
                owner_tag,
                self._version(key, owner_tag, None, int(now)),
            )
        try:
            stored = self.check_stored(item, key, namespace(scope))
            if stored.expires.timestamp() <= now:
                try:
                    await self.writer.container.execute_item_batch(
                        batch_operations=[("delete", (stored.id,), {"if_match_etag": stored.etag})],
                        partition_key="default",
                        retry_write=0,
                    )
                except CosmosBatchOperationError as error:
                    # Storage expiry or another tab may have removed or replaced it first.
                    if error.status_code not in CONFLICTS:
                        raise RuntimeError("draft_store_unavailable") from None
                raise DraftConflict
            base, graph = await self.check_graph(stored, live)
        except ValueError, TypeError, KeyError:
            raise RuntimeError("invalid_draft") from None
        return DraftView(
            scope,
            live,
            tag,
            base,
            stored.base_etag,
            graph,
            stored.stamps,
            stored.created,
            stored.expires,
            stored.draftId,
            stored.etag,
            owner_tag,
            self._version(key, owner_tag, stored.etag, int(now)),
            stored.approval,
            stored.origin,
        )

    async def pending(self, scope: DraftScope, limit: int) -> tuple[list[str], bool]:
        return await self.writer.container.owner_pending(owner_key(scope), limit)

    async def command(self, scope: DraftScope, operation: str) -> StoredCommand:
        identifier = COMMAND_PREFIX + operation
        item = await self.writer._read(identifier)
        if item is None:
            raise RuntimeError("draft_receipt_unavailable")
        try:
            stored = StoredCommand.model_validate_json(encoded(item))
            receipt = stored.receipt
            if (
                stored.id != identifier
                or stored.owner != owner_key(scope)
                or receipt.actor_ref != scope.actor_id
                or receipt.operation_id != operation
                or receipt.outcome != "success"
                or stored.ttl > self.audit_seconds
            ):
                raise ValueError
            receipt.remaining_ttl(self.clock(), self.audit_seconds)
        except ValueError, TypeError:
            raise RuntimeError("invalid_draft_receipt") from None
        return stored

    async def host_command(
        self, environment_ref: str, tenant_id: str, entry: PendingEntry
    ) -> StoredCommand:
        """Read one indexed receipt for host recovery; binds the stored owner to its actor."""
        identifier = COMMAND_PREFIX + entry.operation
        item = await self.writer._read(identifier)
        if item is None:
            raise RuntimeError("draft_receipt_unavailable")
        try:
            stored = StoredCommand.model_validate_json(encoded(item))
            receipt = stored.receipt
            owner = owner_digest(environment_ref, tenant_id, str(receipt.actor_ref))
            if (
                stored.id != identifier
                or receipt.operation_id != entry.operation
                or receipt.outcome != "success"
                or stored.ttl > self.audit_seconds
                or stored.owner != owner
                or entry.owner != owner
                or entry.deadline != receipt.audit_deadline.timestamp()
            ):
                raise ValueError
            receipt.remaining_ttl(self.clock(), self.audit_seconds)
        except ValueError, TypeError:
            raise DraftReceiptConflict from None
        return stored

    async def acknowledge(self, stored: StoredCommand) -> None:
        now = self.clock()
        # The store stamps expiry when the write lands, so reserve the second it may cross.
        ttl = stored.receipt.remaining_ttl(now, self.audit_seconds) - 1
        if ttl <= 0:
            raise ValueError("draft_audit_outside_retention")
        item = stored.model_dump(mode="json", exclude={"etag"}) | {"acknowledged": True, "ttl": ttl}
        async with asyncio.timeout(int(now) + 2 - now):
            responses = await self.writer.container.execute_item_batch(
                batch_operations=[conditional(item, stored.etag)],
                partition_key="default",
                retry_write=0,
            )
        if len(responses) != 1 or not isinstance(responses[0].get("eTag"), str):
            raise RuntimeError("invalid_draft_acknowledgement")

    def _receipt(
        self,
        scope: DraftScope,
        version: str,
        operation: str,
        action: DraftAction,
        revision_id: str,
        now: datetime,
        draft_id: str | None = None,
    ) -> DraftReceipt:
        # A view issued before UTC midnight must reload: the operation ID fixes the audit day.
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}-[0-9a-f]{32}", operation) and not operation.startswith(
            now.date().isoformat() + "-"
        ):
            raise DraftConflict
        return DraftReceipt(
            operation_id=operation,
            actor_ref=scope.actor_id,
            expected_version=version,
            action=action,
            timestamp=now,
            outcome="success",
            correlation_id=str(uuid4()),
            revision_id=revision_id,
            audit_deadline=now + timedelta(seconds=self.audit_seconds),
            draft_id=draft_id,
        )

    def _outbox(
        self, key: str, draft_id: str | None, receipt: DraftReceipt, *, ended: bool = False
    ) -> BatchOperation:
        outbox = {
            "id": COMMAND_PREFIX + receipt.operation_id,
            "organizationId": "default",
            "owner": key,
            "draftId": draft_id,
            "ended": ended,
            "receipt": receipt.model_dump(mode="json"),
            "ttl": self.audit_seconds,
        }
        return ("create", (outbox,))

    def _mutation(
        self, view: DraftView, receipt: DraftReceipt, item: Document | None
    ) -> list[BatchOperation]:
        key = owner_key(view.scope)
        owner: Document = {
            "id": "draft-owner-v1-" + key,
            "organizationId": "default",
            # Outlives every page that was open when the draft ended, so none can bring it back.
            "ttl": self.lifetime + VIEW_SECONDS,
        }
        operations = [conditional(owner, view.owner_tag)]
        if item is not None:
            operations.append(conditional(item, view.item_tag))
        elif view.item_tag is not None:
            operations.append(("delete", ("draft-v1-" + key,), {"if_match_etag": view.item_tag}))
        else:
            raise ValueError("empty_draft")
        draft_id = view.draft_id if item is None else item["draftId"]
        operations.append(self._outbox(key, draft_id, receipt, ended=item is None))
        return operations

    async def _write(
        self,
        scope: DraftScope,
        receipt: DraftReceipt,
        operations: list[BatchOperation],
        recheck: Callable[[DraftScope], None] | None,
    ) -> None:
        """Write one command. After an unclear answer, only its own receipt proves the commit."""
        if len(encoded(operations)) + 4096 >= BATCH_LIMIT:
            raise ValueError("draft_batch_too_large")
        if recheck is not None:
            recheck(scope)
        try:
            await self.writer.container.execute_item_batch(
                batch_operations=operations, partition_key="default", retry_write=0
            )
        except DraftCapacityExceeded:
            raise
        except CosmosBatchOperationError as error:
            if error.status_code in CONFLICTS:
                raise DraftConflict from None
            raise RuntimeError("draft_store_unavailable") from None
        except OSError, RuntimeError:
            if recheck is not None:
                recheck(scope)
            if (await self.command(scope, receipt.operation_id)).receipt != receipt:
                raise DraftConflict from None

    async def _with_approval(
        self, identifier: str, tag: str | None, approval: Approval, now: datetime
    ) -> Document:
        """The stored draft with nothing but its approval changed; it still ends when it did."""
        item = await self.writer._read(identifier)
        if item is None or item.get("_etag") != tag:
            raise DraftConflict
        ttl = int(datetime.fromisoformat(item["expires"]).timestamp()) - int(now.timestamp())
        if ttl <= 0:
            raise DraftConflict
        item = {key: value for key, value in item.items() if key not in COSMOS_METADATA}
        item |= {"approval": approval.document(), "ttl": ttl + 1}
        if len(encoded(item)) + 256 > SNAPSHOT_LIMIT:
            raise ValueError("draft_too_large")
        return item

    async def request_review(
        self, view: DraftView, operation: str, *, recheck: Callable[[DraftScope], None]
    ) -> DraftReceipt:
        self.check_version(view, view.version, reviewed=True)
        if view.draft_id is None or (view.approval and view.approval.state in OPEN):
            raise DraftConflict
        now = datetime.fromtimestamp(self.clock(), UTC)
        content = content_digest(view.draft_id, view.base["id"], view.base_etag, view.graph)
        receipt = self._receipt(
            view.scope,
            view.version,
            operation,
            "draft.request",
            view.base["id"],
            now,
            view.draft_id,
        )
        item = await self._with_approval(
            "draft-v1-" + owner_key(view.scope),
            view.item_tag,
            requested(operation, now, content),
            now,
        )
        operations = [conditional(marker(view.live[0]["id"]), view.marker_tag)]
        operations.extend(self._mutation(view, receipt, item))
        await self._write(view.scope, receipt, operations, recheck)
        return receipt

    async def was_decided(self, scope: DraftScope, draft_id: str, command: DecisionCommand) -> bool:
        """Whether this approver's operation already is this decision, so that it counts once."""
        if await self.writer._read(COMMAND_PREFIX + command.operation) is None:
            return False
        receipt = (await self.command(scope, command.operation)).receipt
        if receipt.action != command.action or receipt.draft_id != draft_id:
            raise DraftConflict
        return True

    async def requester(self, stored: StoredDraft, request: str) -> str:
        """The account ID of the owner. The draft holds only its digest, the receipt the ID."""
        item = await self.writer._read(COMMAND_PREFIX + request)
        command = StoredCommand.model_validate_json(encoded(item or {}))
        if command.owner != stored.owner or command.receipt.action != "draft.request":
            raise DraftReceiptConflict
        return str(command.receipt.actor_ref)

    async def decide(
        self,
        scope: DraftScope,
        stored: StoredDraft,
        command: DecisionCommand,
        *,
        recheck: Callable[[DraftScope], None],
    ) -> None:
        """Write a decision on a colleague's draft; the first of two conditional writes counts."""
        approval = stored.approval
        if (
            approval is None
            or approval.state != "requested"
            or approval.request != command.request
            or approval.content != stored.content
        ):
            raise DraftConflict
        now = datetime.fromtimestamp(self.clock(), UTC)
        key = owner_key(scope)
        receipt = self._receipt(
            scope,
            self._version(key, None, stored.etag, int(now.timestamp())),
            command.operation,
            command.action,
            stored.base_id,
            now,
            stored.draftId,
        )
        approval = decided(approval, command.decision, scope.author, now, command.reason)
        item = await self._with_approval(stored.id, stored.etag, approval, now)
        operations = [conditional(item, stored.etag), self._outbox(key, stored.draftId, receipt)]
        await self._write(scope, receipt, operations, recheck)

    async def publish(
        self,
        view: DraftView,
        operation: str,
        *,
        recheck: Callable[[DraftScope], None],
        note: str = "",
        quality_refusal: str | None = NEEDS_DRAFT,
    ) -> tuple[Document, str | None]:
        def check() -> None:
            recheck(view.scope)
            self.check_version(view, view.version, reviewed=True)
            if not view.stamps or view.created is None or view.base_etag != view.live[1]:
                raise DraftConflict
            self.check_deadline(view)

        now = datetime.fromtimestamp(self.clock(), UTC)
        receipt = self._receipt(
            view.scope,
            view.version,
            operation,
            "draft.publish",
            view.base["id"],
            now,
            view.draft_id,
        )
        expected: Document | None = None

        def consume(snapshot: Document) -> list[BatchOperation]:
            nonlocal receipt, expected
            check()
            expected = snapshot
            receipt = receipt.model_copy(update={"revision_id": snapshot["id"]})
            return self._mutation(view, receipt, None)

        check()
        try:
            publication = await self.writer.publish_reviewed(
                view.graph,
                actor_id=view.scope.actor_id,
                actor_name=view.scope.author,
                if_match=view.live[1],
                marker_tag=view.marker_tag,
                consume=consume,
                note=note,
                origin=view.origin.version(view.graph) if view.origin else None,
                approved=view.approved,
                quality_refusal=quality_refusal,
            )
        except DraftCapacityExceeded:
            raise
        except RuntimeError:
            # The configuration writer masks adapter exceptions. Reauthorize the owner, but
            # reconcile a possible commit even if the review or draft expired meanwhile.
            recheck(view.scope)
            stored = await self.command(view.scope, operation)
            if expected is None or stored.receipt != receipt:
                raise DraftConflict from None
            if await self.writer.read_revision(receipt.revision_id) != expected:
                raise DraftConflict from None
            # A later writer may already own the active pointer and its ETag.
            return expected, None
        if publication is None:
            raise DraftConflict
        return publication

    async def commit(
        self,
        view: DraftView,
        graph: Document,
        operation: str,
        action: Literal[
            "draft.save", "draft.discard", "draft.update", "draft.load", "draft.import"
        ],
        *,
        recheck: Callable[[DraftScope], None] | None = None,
        whole: bool = False,
    ) -> DraftReceipt:
        """Store the draft, or delete it if nothing differs any more.

        An open request or an approval that ends gets its own audit record, unless the owner
        discards the `whole` draft.
        """
        self.check_version(view, view.version, reviewed=action == "draft.update")
        scope = view.scope
        key = owner_key(scope)
        if self.writer.validator.validate(graph, previous_revision=view.base, saved=view.graph):
            raise ValueError("invalid_draft")
        graph = ConfigurationGraph.model_validate(graph).model_dump(mode="json", by_alias=True)
        now = datetime.fromtimestamp(self.clock(), UTC)
        created = view.created or now
        self.check_deadline(view)
        changes = compare(
            view.base,
            graph,
            actor=scope.actor_id,
            now=now,
            previous=view.graph if action == "draft.save" else None,
            stamps=view.stamps,
        )
        receipt = self._receipt(scope, view.version, operation, action, view.base["id"], now)
        operations = [conditional(marker(view.live[0]["id"]), view.marker_tag)]
        identifier = "draft-v1-" + key
        draft_id = view.draft_id or uuid4().hex
        approval, lost = view.approval, None
        if view.approval is not None and not whole:
            content = content_digest(draft_id, view.base["id"], view.base_etag, graph)
            approval = after_change(
                view.approval,
                # An import always ends it, also with the same content.
                "" if action == "draft.import" else content,
                updated=action == "draft.update",
            )
            if approval.state != view.approval.state:
                lost = self._receipt(
                    scope,
                    view.version,
                    ended_operation(operation),
                    "draft.approval_ended",
                    view.base["id"],
                    now,
                    draft_id,
                )
        item: Document | None = None
        if changes:
            expires = (
                view.expires
                if action == "draft.save" and graph == view.graph and view.expires is not None
                else now + timedelta(seconds=self.lifetime)
            )
            item = {
                "id": identifier,
                "organizationId": "default",
                "kind": "draft-v1",
                "owner": key,
                "draftId": draft_id,
                "author": scope.author,
                "namespace": namespace(scope),
                "base_id": view.base["id"],
                "base_etag": view.base_etag,
                "graph": graph,
                "stamps": {c.key: c.edited_at.isoformat() for c in changes},
                "created": created.isoformat(),
                "expires": expires.isoformat(),
                # The store counts whole seconds and must not delete it before the deadline.
                "ttl": int(expires.timestamp()) - int(now.timestamp()) + 1,
            }
            if approval is not None:
                item["approval"] = approval.document()
            if view.origin is not None:
                item["origin"] = view.origin.model_dump(mode="json", by_alias=True)
            if len(encoded(item)) + 256 > SNAPSHOT_LIMIT:
                raise ValueError("draft_too_large")
        operations.extend(self._mutation(view, receipt, item))
        if lost is not None:
            operations.append(self._outbox(key, draft_id, lost))
        await self._write(scope, receipt, operations, recheck)
        return receipt
