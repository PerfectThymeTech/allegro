"""Save one editor section or restore a confirmed target, never a client-selected owner."""

import asyncio
import copy
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException

from management_app.adapters.audit_repository import AuditIdentityConflict, DraftAuditRepository
from management_app.adapters.configuration_repository import (
    Document,
    DraftConflict,
    graph_document,
)
from management_app.adapters.draft_reader import DraftReader
from management_app.adapters.draft_repository import (
    DecisionCommand,
    DraftRepository,
    DraftView,
    StoredDraft,
    owner_key,
)
from management_app.adapters.test_copies import DraftCopies
from management_app.models.capabilities import stamp_allowed
from management_app.observability import draft_alert
from management_app.security import DraftAccess, DraftScope
from management_app.services.audit import AuditRecord, AuditService
from management_app.services.configuration_publication import ConfigurationRejected
from management_app.services.configuration_validation import (
    GRAPH_FIELDS,
    unconfirmed_platform_changes,
)
from management_app.services.draft_changes import COLLECTIONS, compare, reconcile
from management_app.services.draft_review import _join
from management_app.services.graph_view import unreachable
from management_app.services.issue_wording import named, sentences
from management_app.services.notifications import (
    Sender,
    send_decided,
    send_published,
    send_requested,
)
from management_app.services.quality_gate import QualityGate, refusal, told
from management_app.services.quality_result import QualityResult, TestedDraft
from management_app.services.release_approval import (
    NO_APPROVAL,
    OPEN,
    ApprovalPolicy,
    checked_reason,
    ended_operation,
    status,
)
from management_app.services.revision_changes import compare_items
from management_app.services.test_revisions import checked_graph
from management_app.services.version_file import (
    FILE_LIMIT,
    DraftOrigin,
    FileRefused,
    digest,
    fitted,
    portable,
    portable_digest,
    read,
    written,
)

COMMON = {"operation", "version", "liveEtag", "action"}
PUBLISH = COMMON | {"draftId"}
RECOVERY_LIMIT = 8
DELIVERY_SECONDS = 2


def restore(view: DraftView, target: str) -> Document:
    if not view.stamps:
        raise ValueError("empty_draft")
    if target == "all":
        return graph_document(view.base)
    if target not in view.stamps:
        raise ValueError("unknown_target")
    graph = copy.deepcopy(view.graph)
    _, collection, identifier = target.split(":", 2)
    if collection == "conversationSettings":
        settings = graph.setdefault(collection, {})
        original = view.base.get(collection) or {}
        if identifier in original:
            settings[identifier] = original[identifier]
        else:
            settings.pop(identifier)
        if not settings:
            graph.pop(collection)
    else:
        _, field = COLLECTIONS[collection]
        rows = graph[collection]
        index = next((i for i, row in enumerate(rows) if row[field] == identifier), len(rows))
        original_row = next(
            (row for row in view.base[collection] if row[field] == identifier), None
        )
        rows[index : index + 1] = [original_row] if original_row else []
        if collection == "agents":
            restore_position(graph, view.base, identifier)
    return graph


def restore_position(graph: Document, base: Document, identifier: str) -> None:
    """Return only this agent's saved position to base; other layout edits stay."""
    positions = graph["layout"]["agentsByCommunity"]
    original = base["layout"]["agentsByCommunity"]
    for community in list(positions):
        positions[community] = [row for row in positions[community] if row["nodeId"] != identifier]
        if not positions[community] and community not in original:
            del positions[community]
    for community, rows in original.items():
        for index, row in enumerate(rows):
            if row["nodeId"] == identifier:
                positions.setdefault(community, []).insert(index, copy.deepcopy(row))


def section(view: DraftView, command: Document) -> Document:
    if command.keys() == COMMON | {"graph"}:
        graph = command["graph"]
        if not isinstance(graph, dict) or graph.keys() != GRAPH_FIELDS - {"conversationSettings"}:
            raise ValueError("invalid_graph_section")
        if "conversationSettings" in view.graph:
            graph = graph | {"conversationSettings": view.graph["conversationSettings"]}
        return graph
    if command.keys() == COMMON | {"conversationSettings"}:
        settings = command["conversationSettings"]
        if isinstance(settings, dict):
            return view.graph | {"conversationSettings": settings}
    raise ValueError("invalid_section")


@dataclass(frozen=True, slots=True)
class DraftService:
    access: DraftAccess
    repository: DraftRepository
    audit: DraftAuditRepository
    notifications: Sender | None = None
    approval: ApprovalPolicy = NO_APPROVAL
    # None without the evaluation setting.
    quality: QualityGate | None = None
    # The code of this environment in exported files, and the log that names each export.
    environment: str = ""
    log: AuditService | None = None
    # The run of the workflow that acts here. None for an editor.
    run: str | None = None

    def _scan(self, note: str, content: Document) -> None:
        # Whole texts, because a secret can have several lines.
        issues = self.repository.writer.validator.detector.scan({"releaseNote": note} | content)
        if issues:
            raise ConfigurationRejected(issues)

    def _file(self, revision: Document) -> bytes:
        note = (revision.get("publication") or {}).get("releaseNote", "")
        self._scan(note, portable(graph_document(revision)))
        file = written(revision, self.environment)
        if len(file) > FILE_LIMIT:
            detector = self.repository.writer.validator.detector
            issue = detector.issue("file", "configuration_too_large", "file_limit")
            raise ConfigurationRejected([issue])
        return file

    async def record(
        self, scope: DraftScope, identifier: str, correlation: str, *, checked: bool = False
    ) -> None:
        """Record an export or a check of the workflow before anybody gets its answer."""
        if self.log is None:
            raise RuntimeError("audit_store_unavailable")
        self.access.recheck(scope)
        await self.log.record(
            AuditRecord(
                id="audit-version-" + uuid4().hex,
                timestamp=datetime.fromtimestamp(self.repository.clock(), UTC),
                action="configuration.check" if checked else "configuration.export",
                outcome="success",
                actor_ref=scope.actor_id,
                revision_id=identifier,
                correlation_id=correlation,
                reason_code="version_checked" if checked else "version_exported",
            )
        )
        self.access.recheck(scope)

    async def export(self, scope: DraftScope, identifier: str, correlation: str) -> Document:
        revision = await self.repository.writer.read_revision(identifier)
        if revision is None:
            raise ValueError("unknown_revision")
        file = await asyncio.to_thread(self._file, revision)
        await self.record(scope, identifier, correlation)
        name = f"allegro-{self.environment}-r{revision['revisionNumber']}.json".lower()
        return {"name": name, "file": file.decode()}

    def _imported(
        self, text: str, live: Document, editor: str
    ) -> tuple[Document, Document, DraftOrigin]:
        """A file's graph for this environment, what the page shows of the check, and its origin."""
        validator = self.repository.writer.validator
        try:
            file, later = read(text.encode())
        except FileRefused as refused:
            issue = validator.detector.issue("file", str(refused), "file")
            raise ConfigurationRejected([issue]) from None
        self._scan(file["releaseNote"], file["configuration"])
        graph, missing, differs = fitted(file, later, live, validator)
        issues = validator.validate(graph, previous_revision=live, publishing=True)
        shown = {
            "environment": file["environment"],
            "revisionNumber": file["revisionNumber"],
            "note": file["releaseNote"],
            "changedByHand": file["changed"],
            "missing": missing,
            "environmentValues": differs,
            "blockers": sentences(issues, graph),
        }
        origin = DraftOrigin(
            environment=file["environment"],
            revisionNumber=file["revisionNumber"],
            content=None if file["changed"] else portable_digest(file["configuration"]),
            note=file["releaseNote"] or None,
            run=self.run,
        )
        shown |= {"result": digest([graph, shown])}
        # After the digest, because the time differs at the next check.
        stamp_allowed(graph, [live], editor)
        return graph, shown, origin

    async def import_file(self, scope: DraftScope, command: Document) -> tuple[Document, bool]:
        """Check a file, which stores nothing, or make the checked file the user's draft."""
        confirmed = command.keys() == COMMON - {"action"} | {"file", "result", "replace"}
        if not isinstance(command.get("file"), str) or not (confirmed or len(command) == 1):
            raise ValueError("invalid_command")
        if confirmed:
            return await self.execute(scope, command | {"action": "import"}, imported=True)
        view = await self.repository.load(scope)
        live, etag = view.live
        graph, shown, _ = await asyncio.to_thread(
            self._imported, command["file"], live, scope.actor_id
        )
        body = self.response(replace(view, base=live, base_etag=etag, graph=graph, stamps={}))
        shown |= {key: body[key] for key in ("version", "operation", "liveEtag")}
        changes = await asyncio.to_thread(lambda: [_join(*c) for c in compare_items(live, graph)])
        self.access.recheck(scope)
        return shown | {"changes": changes, "draft": view.created is not None}, False

    async def _deliver(self, scope: DraftScope, operation: str) -> bool:
        correlation = None
        try:
            async with asyncio.timeout(DELIVERY_SECONDS):
                stored = await self.repository.command(scope, operation)
                if stored.acknowledged:
                    return True
                receipt = stored.receipt
                correlation = receipt.correlation_id
                revision = None
                if receipt.action == "draft.publish":
                    revision = await self.repository.writer.read_revision(receipt.revision_id)
                    if revision is None:
                        raise AuditIdentityConflict()
                self.access.recheck(scope)
                await self.audit.append(receipt, revision=revision)
                self.access.recheck(scope)
                await self.repository.acknowledge(stored)
                return True
        except AuditIdentityConflict:
            draft_alert("conflict", correlation)
        except HTTPException:
            raise
        except Exception:
            draft_alert("pending", correlation)
        return False

    async def _recover(self, scope: DraftScope) -> bool:
        pending = False
        try:
            async with asyncio.timeout(1):
                operations, pending = await self.repository.pending(scope, RECOVERY_LIMIT)
                for operation in operations:
                    self.access.recheck(scope)
                    if not await self._deliver(scope, operation):
                        pending = True
        except TimeoutError, RuntimeError:
            pending = True
        if pending:
            draft_alert("backlog")
        return pending

    def response(self, view: DraftView) -> Document:
        now = datetime.fromtimestamp(self.repository.clock(), UTC)
        changes = compare(
            view.base,
            view.graph,
            actor=view.scope.actor_id,
            now=now,
            stamps=view.stamps,
        )
        return {
            "graph": view.graph,
            "version": view.version,
            "operation": f"{now.date()}-{uuid4().hex}",
            "base": view.base["id"],
            "revisionNumber": view.base["revisionNumber"],
            "nextRevision": view.live[0]["revisionNumber"] + 1,
            "liveEtag": view.live[1],
            "updateRequired": view.base_etag != view.live[1],
            "note": view.origin.note if view.origin else None,
            "changes": [
                asdict(c) | {"edited_at": c.edited_at.isoformat(), "label": c.label}
                for c in changes
            ],
        }

    async def review(self, scope: DraftScope, shown: tuple[str, str] | None = None) -> Document:
        """Check the user's open draft, or only the one with the shown ID and version."""
        view = await self.repository.load(scope)
        if shown is not None:
            draft_id, version = shown
            if draft_id != view.draft_id:
                raise DraftConflict
            self.repository.check_version(view, version)
        body = self.response(view)
        conflicts: Document = {}
        if body["updateRequired"]:
            _, conflicts = reconcile(view.base, view.graph, view.live[0])
        try:
            overlaps = await self.repository.overlaps(view)
        except Exception:
            overlaps = None
        blockers = self.repository.writer.validator.validate(
            view.graph, previous_revision=view.live[0], publishing=True
        )
        quality = await self._quality(self.quality, view) if self.quality else None
        self.access.recheck(scope)
        self.repository.check_deadline(view)
        return (
            body
            | {
                "version": self.repository.review_version(view, int(self.repository.clock())),
                "conflicts": conflicts,
                "overlaps": overlaps or [],
                "overlapUnavailable": overlaps is None,
                "unreachable": unreachable(view.graph),
                "blockers": blockers,
                "confirmations": unconfirmed_platform_changes(view.graph, view.live[0]),
            }
            | ({"approval": status(view.approval)} if self.approval.required else {})
            | ({"quality": told(quality, required=self.quality.required)} if self.quality else {})
        )

    async def _quality(self, gate: QualityGate, view: DraftView) -> QualityResult | None:
        """The result for exactly this content, or None if it can't be read now."""
        if view.created is None:
            return QualityResult()
        # What is published can be written in a newer format, so only the draft is compared.
        try:
            content = DraftCopies(self.access, self.repository).fingerprint(view)
        except Exception:
            return None
        return await gate.result(TestedDraft(view.scope.actor_id, view.created, content))

    async def request_review(self, scope: DraftScope, command: Document) -> tuple[Document, bool]:
        """Ask for the approval of a draft that could be published as it is."""
        if (
            not self.approval.required
            or command.keys() != COMMON
            or not all(isinstance(value, str) for value in command.values())
        ):
            raise ValueError("invalid_command")
        view = await self.repository.load(scope)
        self.repository.check_version(view, command["version"], reviewed=True)
        if command["liveEtag"] != view.live[1]:
            raise DraftConflict
        if not view.stamps or view.base_etag != view.live[1]:
            raise ValueError("draft_not_ready")
        issues = self.repository.writer.validator.validate(
            view.graph, previous_revision=view.live[0], publishing=True
        )
        if issues:
            raise ConfigurationRejected(issues)
        await self.repository.request_review(
            replace(view, version=command["version"]),
            command["operation"],
            recheck=self.access.recheck,
        )
        send_requested(
            self.notifications,
            command["operation"],
            str(view.draft_id),
            scope.author,
            scope.actor_id,
        )
        pending = not await self._deliver(scope, command["operation"])
        view = await self.repository.load(scope)
        self.access.recheck(scope)
        return {"approval": status(view.approval)}, pending

    async def decide(
        self, scope: DraftScope, draft_id: str, body: Document
    ) -> tuple[Document, bool]:
        """Approve or reject a colleague's request. Nobody decides on their own draft."""

        def recheck(scope: DraftScope) -> None:
            self.access.require_approver(scope, self.approval.role)

        recheck(scope)
        if (
            not self.approval.required
            or body.keys() - {"reason"} != {"decision", "operation", "request"}
            or not all(isinstance(value, str) for value in body.values())
            or body["decision"] not in ("approve", "reject")
            or ("reason" in body and body["decision"] == "approve")
        ):
            raise ValueError("invalid_command")
        reason = checked_reason(self.repository.writer.validator, body.get("reason", ""))
        command = DecisionCommand(body["decision"], body["operation"], body["request"], reason)
        reader = DraftReader(self.repository)

        async def find() -> StoredDraft:
            drafts = await reader.drafts(scope)
            stored = next((draft for draft in drafts if draft.draftId == draft_id), None)
            if stored is None:
                raise DraftConflict
            return stored

        stored = await find()
        if stored.owner == owner_key(scope):
            raise HTTPException(403, "draft_permission_denied")
        if not await self.repository.was_decided(scope, draft_id, command):
            await self.repository.decide(scope, stored, command, recheck=recheck)
        await self._notify_owner(stored, command, scope.author)
        pending = not await self._deliver(scope, command.operation)
        stored = await find()
        self.access.recheck(scope)
        return {"approval": status(stored.approval)}, pending

    async def _notify_owner(
        self, stored: StoredDraft, command: DecisionCommand, person: str
    ) -> None:
        if self.notifications is None:
            return
        try:
            async with asyncio.timeout(DELIVERY_SECONDS):
                owner = await self.repository.requester(stored, command.request)
        except Exception:
            # The decision counts. Without an owner, the sender logs the failure and stores nothing.
            owner = ""
        send_decided(
            self.notifications,
            "draft-approved" if command.decision == "approve" else "draft-rejected",
            command.request,
            stored.draftId,
            person,
            owner,
        )

    async def publish(
        self, scope: DraftScope, command: Document, *, if_match: str, confirmed: bool
    ) -> tuple[Document, bool]:
        if command.keys() - {"note"} != PUBLISH or not all(
            isinstance(v, str) for v in command.values()
        ):
            raise ValueError("invalid_command")
        view = await self.repository.load(scope)
        if command["draftId"] != view.draft_id:
            raise DraftConflict
        self.repository.check_version(view, command["version"], reviewed=True)
        if (
            command["liveEtag"] != if_match
            or if_match != view.live[1]
            or view.base_etag != if_match
        ):
            raise DraftConflict
        if not confirmed:
            issues = self.repository.writer.validator.confirmation_issues(view.graph, view.live[0])
            if issues:
                raise ConfigurationRejected(issues)
        refused = None
        if self.quality is not None and self.quality.required:
            refused = refusal(await self._quality(self.quality, view))
        revision, etag = await self.repository.publish(
            replace(view, version=command["version"]),
            command["operation"],
            recheck=self.access.recheck,
            note=command.get("note", ""),
            quality_refusal=refused,
        )
        send_published(self.notifications, revision, scope.author)
        pending = not await self._deliver(scope, command["operation"])
        self.access.recheck(scope)
        result = {"publishedRevision": revision["revisionNumber"]}
        if etag is not None:
            result["liveEtag"] = etag
        return result, pending

    async def _revision(self, identifier: str, live: Document) -> Document:
        """An earlier revision's content, once it passes today's checks and differs from live."""
        revision = await self.repository.writer.read_revision(identifier)
        if revision is None:
            raise ValueError("unknown_revision")
        validator = self.repository.writer.validator
        graph = checked_graph(revision, live, validator)
        if not compare(live, graph, actor="", now=datetime.now(UTC)):
            raise ConfigurationRejected(
                [validator.detector.issue("revision", "revision_matches_live", "revision")]
            )
        return graph

    async def execute(
        self, scope: DraftScope, command: Document | None, *, imported: bool = False
    ) -> tuple[Document, bool]:
        if command is None:
            # Deliver committed receipts before load() can clean up an expired draft.
            pending = await self._recover(scope)
            view = await self.repository.load(scope)
        else:
            view = await self.repository.load(scope)
            if not all(isinstance(command.get(key), str) for key in COMMON):
                raise ValueError("invalid_command")
            self.repository.check_version(
                view, command["version"], reviewed=command["action"] == "update"
            )
            if command["liveEtag"] != view.live[1]:
                raise DraftConflict
            view = replace(view, version=command["version"])
            action: Literal[
                "draft.save", "draft.discard", "draft.update", "draft.load", "draft.import"
            ]
            if command["action"] == "save":
                action = "draft.save"
                graph = section(view, command)
                stamp_allowed(graph, (view.base, view.graph), view.scope.actor_id)
            elif (
                command["action"] == "update"
                and command.keys() == COMMON | {"choices"}
                and isinstance(command["choices"], dict)
                and view.stamps
                and view.base_etag != view.live[1]
            ):
                action = "draft.update"
                graph, _ = reconcile(view.base, view.graph, view.live[0], command["choices"])
                view = replace(view, base=view.live[0], base_etag=view.live[1])
            elif (
                command["action"] == "discard"
                and command.keys() == COMMON | {"target", "confirm"}
                and isinstance(command["target"], str)
                and command["target"] == command["confirm"]
            ):
                action = "draft.discard"
                graph = restore(view, command["target"])
            elif (
                command["action"] == "load"
                and command.keys() == COMMON | {"revision", "replace"}
                and isinstance(command["revision"], str)
                and isinstance(command["replace"], bool)
            ):
                action = "draft.load"
                if command["replace"] != (view.created is not None):
                    raise DraftConflict
                graph = await self._revision(command["revision"], view.live[0])
                # The whole revision replaces the draft, so every change dates from now.
                view = replace(
                    view, base=view.live[0], base_etag=view.live[1], stamps={}, origin=None
                )
            elif imported and isinstance(command["replace"], bool):
                action, text, live = "draft.import", command["file"], view.live[0]
                graph, shown, origin = await asyncio.to_thread(
                    self._imported, text, live, scope.actor_id
                )
                agreed = (shown["result"], view.created is not None)
                if (command["result"], command["replace"]) != agreed:
                    raise DraftConflict
                if shown["blockers"] or not compare(live, graph, actor="", now=datetime.now(UTC)):
                    raise ValueError("unusable_file")
                view = replace(view, base=live, base_etag=view.live[1], stamps={}, origin=origin)
            else:
                raise ValueError("invalid_command")
            issues = self.repository.writer.validator.validate(
                graph, previous_revision=view.base, saved=view.graph
            )
            if issues:
                # The page doesn't know the configuration that an update makes, so name its items.
                raise ConfigurationRejected(
                    named(issues, graph) if action == "draft.update" else issues
                )
            whole = command.get("target") == "all"
            receipt = await self.repository.commit(
                view,
                graph,
                command["operation"],
                action,
                recheck=self.access.recheck,
                whole=whole,
            )
            pending = not await self._deliver(scope, receipt.operation_id)
            before = view.approval
            view = await self.repository.load(scope)
            if (
                before is not None
                and before.state in OPEN
                and not whole
                # Without its last change the draft is gone, and the approval with it.
                and (view.approval is None or view.approval.state == "ended")
            ):
                lost = ended_operation(receipt.operation_id)
                pending = not await self._deliver(scope, lost) or pending
        self.access.recheck(scope)
        self.repository.check_deadline(view)
        return self.response(view), pending
