"""The content of one test: a published revision or a frozen draft by its id, as the runtime
receives it, and the decision whether a tester may start a test on it.

Only the id of a revision or a copy is ever looked up, because the store also holds the pointer
to the live revision and the permission authority. The runtime projection carries no layout,
credential reference, author name or release note, and its `policyHash` is the fingerprint that a
start permit signs.
"""

import asyncio
import re
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any, Final, Literal, Protocol
from uuid import uuid4

from fastapi import HTTPException

from management_app.adapters.configuration_repository import (
    Document,
    DraftConflict,
    graph_document,
    verified_revision,
)
from management_app.adapters.draft_repository import (
    DraftView,
)
from management_app.adapters.test_copies import COPY, COPY_SECONDS, DraftCopies
from management_app.models.configuration import VOICE_SETTINGS, ConfigurationGraph
from management_app.models.test_session import NamedRevision, RevisionChoice
from management_app.services.audit import AuditRecord
from management_app.services.configuration_publication import (
    ConfigurationRejected,
    runtime_projection,
)
from management_app.services.configuration_validation import ConfigurationValidator
from management_app.services.issue_wording import named, sentences

REVISION = re.compile(r"revision-[A-Za-z0-9-]{1,64}")
# Leaves time in the ten-second start limit for the audit record of a store that doesn't answer.
READ_SECONDS = 6


class RevisionPort(Protocol):
    async def read_revision(self, revision_id: str) -> Document | None: ...


class NamedRevisions:
    def __init__(self, repository: RevisionPort, copies: DraftCopies | None = None) -> None:
        self._repository, self._copies = repository, copies

    async def published(self, identifier: str) -> Document | None:
        """The verified revision, or None; a store failure or invalid content raises."""
        if not REVISION.fullmatch(identifier):
            return None
        document = await self._repository.read_revision(identifier)
        return verified_revision(document) if document is not None else None

    async def pinned(self, identifier: str) -> Document | None:
        """The revision, or the frozen draft, that a running test session names."""
        if COPY.fullmatch(identifier):
            return await self._copies.read(identifier) if self._copies is not None else None
        return await self.published(identifier)

    async def content(self, identifier: str) -> Document | None:
        """What the runtime reads for the session whose permit names this id."""
        snapshot = await self.pinned(identifier)
        return runtime_projection(snapshot) if snapshot is not None else None


def checked_graph(
    revision: Document, live: Document, validator: ConfigurationValidator
) -> Document:
    """An earlier revision's content, once it passes today's checks."""
    graph = graph_document(revision)
    issues = validator.validate(graph, previous_revision=live)
    if issues:
        # The page has no copy of that revision to look the names up in.
        raise ConfigurationRejected(named(issues, graph))
    return ConfigurationGraph.model_validate(graph).model_dump(mode="json", by_alias=True)


def tested_graph(revision: Document, live: Document, validator: ConfigurationValidator) -> Document:
    """The same for a test on it: its languages and voices are published already.

    The runtime replaces those that the catalog no longer has, as in a call.
    """
    own, current = (item.get("conversationSettings") or {} for item in (revision, live))
    settings = {key: value for key, value in current.items() if key not in VOICE_SETTINGS}
    settings |= {key: own[key] for key in ("voice", *VOICE_SETTINGS) if key in own}
    return checked_graph(revision, live | {"conversationSettings": settings}, validator)


def _grants(graph: Document) -> dict[tuple[str, str, str], tuple[str, str | None, set[str]]]:
    """What each agent may call, where the call goes and what it returns.

    These are the conditions of `CapabilityPolicy` that depend on the graph alone.
    """
    communities = {item["communityId"] for item in graph["communities"] if item["enabled"]}
    tools = {item["toolId"]: item for item in graph["tools"] if item["enabled"]}
    connections = {
        item["connectionId"]: {
            action["actionName"]: (item["approvedEndpointRef"], action["outputAllowlist"])
            for action in item["reviewedCapabilityCatalog"]
        }
        for item in graph["mcpConnections"]
        if item["enabled"]
    }
    found: dict[tuple[str, str, str], tuple[str, str | None, set[str]]] = {}
    for agent in graph["agents"]:
        if (
            agent["role"] != "ordinary"
            or not agent["enabled"]
            or agent["communityId"] not in communities
        ):
            continue
        for grant in agent["capabilityAssignments"]:
            tool = tools.get(grant["toolId"])
            if tool is None:
                continue
            for action in grant["permittedActionNames"]:
                connection = tool.get("mcpConnectionId")
                destination = tool["approvedDestinationRef"]
                output = set(tool["outputAllowlist"])
                if connection is not None:
                    if action not in connections.get(connection, {}):
                        continue
                    destination, allowed = connections[connection][action]
                    output &= set(allowed)
                found[agent["agentId"], tool["toolId"], action] = destination, connection, output
    return found


def limited_tools(tested: Document, live: Document) -> list[str]:
    """The names of the tools that the tested content allows and the rule refuses because of live.

    This only informs the tester. The rule itself decides on every call.
    """
    current = _grants(live)
    refused = {
        key[1]
        for key, (*target, output) in _grants(tested).items()
        if output
        and (key not in current or [*current[key][:2]] != target or not output & current[key][2])
    }
    return [tool["name"] for tool in tested["tools"] if tool["toolId"] in refused]


class ChoiceStore(RevisionPort, Protocol):
    validator: ConfigurationValidator

    async def read_active(self) -> tuple[Document, Any] | None: ...


class AuditPort(Protocol):
    async def record(self, record: AuditRecord) -> bool: ...


@dataclass(frozen=True, slots=True)
class Verdict:
    outcome: Literal["success", "denied", "error"]
    reason: Literal[
        "test_allowed",
        "test_not_permitted",
        "test_not_found",
        "test_content_rejected",
        "request_rejected",
        "dependency_unavailable",
    ]
    status: int = 200
    code: str = ""
    named: NamedRevision | None = None
    # A draft's frozen copy, not stored yet.
    copy: Document | None = field(default=None, repr=False)
    # What is wrong with a rejected draft, for its owner.
    problems: tuple[str, ...] = field(default=(), repr=False)


NOT_PERMITTED: Final = Verdict("denied", "test_not_permitted", 403, "test_permission_denied")
NOT_FOUND: Final = Verdict("denied", "test_not_found", 422, "test_revision_not_found")
REJECTED: Final = Verdict("denied", "test_content_rejected", 422, "test_revision_rejected")
CONFLICT: Final = Verdict("denied", "request_rejected", 409, "test_request_conflict")
UNAVAILABLE: Final = Verdict("error", "dependency_unavailable", 503, "test_unavailable")


class RevisionChoices:
    """Decides on a picked revision and records the decision, before anything is signed."""

    def __init__(
        self, store: ChoiceStore, audit: AuditPort, copies: DraftCopies | None = None
    ) -> None:
        self._store, self._audit, self._copies = store, audit, copies
        self._revisions = NamedRevisions(store)

    async def check(
        self,
        choice: RevisionChoice,
        *,
        application: bool,
        editor: bool,
        session: str,
        copy_seconds: int = COPY_SECONDS,
        snapshot: DraftView | None = None,
    ) -> Verdict:
        if application or choice.kind == "draft" and not editor:
            return NOT_PERMITTED
        if choice.revision_id is None:
            return await self._check_draft(session, copy_seconds, snapshot)
        try:
            async with asyncio.timeout(READ_SECONDS):
                revision = await self._revisions.published(choice.revision_id)
                if revision is None:
                    return NOT_FOUND
                active = await self._store.read_active()
            if active is None:
                return UNAVAILABLE
            tested_graph(revision, active[0], self._store.validator)
        except ConfigurationRejected:
            return REJECTED
        except Exception:
            return UNAVAILABLE
        fingerprint = runtime_projection(revision)["policyHash"]
        signed = NamedRevision(id=revision["id"], fingerprint=fingerprint)
        return Verdict("success", "test_allowed", named=signed)

    async def draft(self, session: str) -> tuple[DraftView, str] | None:
        """The person's own draft and the fingerprint of its content now, if there is one."""
        if self._copies is None:
            return None
        async with asyncio.timeout(READ_SECONDS):
            view = await self._copies.own(session)
        return None if view is None else (view, self.fingerprint(view))

    def fingerprint(self, view: DraftView) -> str:
        """The fingerprint of a loaded draft, as a frozen copy of it has."""
        assert self._copies is not None
        return self._copies.fingerprint(view)

    async def _check_draft(
        self, session: str, copy_seconds: int, snapshot: DraftView | None
    ) -> Verdict:
        """The publish checks. Being behind live or changing platform rules doesn't stop a test."""
        if self._copies is None:
            return UNAVAILABLE
        try:
            view = snapshot
            if view is None:
                async with asyncio.timeout(READ_SECONDS):
                    view = await self._copies.own(session)
            if view is None:
                return NOT_FOUND
            issues = self._store.validator.validate(
                view.graph, previous_revision=view.live[0], saved=view.graph, publishing=True
            )
            if issues:
                return replace(REJECTED, problems=tuple(sentences(issues, view.graph)))
            copy = self._copies.frozen(view, copy_seconds)
            fingerprint = runtime_projection(verified_revision(copy["revision"]))["policyHash"]
        except HTTPException as error:
            return NOT_PERMITTED if error.status_code in {401, 403} else UNAVAILABLE
        except DraftConflict:
            return NOT_FOUND  # The draft has just expired.
        except Exception:
            return UNAVAILABLE
        signed = NamedRevision(id=copy["id"], fingerprint=fingerprint)
        return Verdict("success", "test_allowed", named=signed, copy=copy)

    async def freeze(self, copy: Document, session: str) -> None:
        """Store the copy that the audit record names, right before its permit is signed."""
        self.require_editor(session)
        assert self._copies is not None
        await self._copies.write(copy)

    def require_editor(self, session: str) -> None:
        """Raises once the person may no longer edit, whoever else may run tests."""
        if self._copies is None:
            raise PermissionError("test_permission_denied")
        self._copies.require(session)

    async def discard(self, identifier: str) -> None:
        if self._copies is not None:
            await self._copies.discard(identifier)

    async def record(
        self, verdict: Verdict, choice: RevisionChoice, actor: str, correlation: str
    ) -> None:
        """Raises when the record can't be written, so that no test starts without one."""
        await self._audit.record(
            AuditRecord(
                id="audit-" + uuid4().hex,
                timestamp=datetime.now(UTC),
                action="test.revision",
                outcome=verdict.outcome,
                actor_ref=actor,
                revision_id=verdict.named.id if verdict.named else choice.revision_id,
                correlation_id=correlation,
                reason_code=verdict.reason,
            )
        )
