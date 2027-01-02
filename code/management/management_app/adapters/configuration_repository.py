"""Cosmos persistence for configuration revisions, the permission authority and security audit.

Publication, capability admission, revocation and the lifting of blocks each commit as one
transactional batch in a single partition, so readers never see a half-published revision or a
change of blocks without its audit outbox entry. Writes are ETag-conditioned and a conflict raises
`PermissionConflict` or a rejected publication instead of overwriting. The container is injected
by the reviewed composition; this module never builds a client or looks for credentials. Storage
errors surface as fixed codes without document content.
"""

import asyncio
import copy
import hashlib
import json
import re
import time
from abc import ABC, abstractmethod
from collections import OrderedDict
from collections.abc import AsyncIterable, AsyncIterator, Callable, Iterable
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, ClassVar, Protocol
from uuid import uuid4

from azure.cosmos.exceptions import (
    CosmosBatchOperationError,
    CosmosHttpResponseError,
    CosmosResourceNotFoundError,
)

from management_app.models.configuration import (
    ActiveConfiguration,
    ConfigurationRevision,
    RevisionDamaged,
    VersionOrigin,
)
from management_app.models.permissions import (
    AUTHORITY_LIMIT,
    CapabilityAdmission,
    CapabilityAttempt,
    LiftRefused,
    PermissionAuthority,
    PermissionConflict,
    RevocationRequest,
    block_lists,
    block_sets,
)
from management_app.services.audit import (
    SECURITY_ACTIONS,
    AuditRecord,
    publication_record,
    revocation_record,
    validate_retention,
)
from management_app.services.configuration_publication import (
    ConfigurationRejected as ConfigurationRejected,
)
from management_app.services.configuration_publication import (
    publication as publication,
)
from management_app.services.configuration_validation import (
    BATCH_LIMIT,
    GRAPH_FIELDS,
    SNAPSHOT_LIMIT,
    ConfigurationValidator,
    encoded,
)
from management_app.services.secret_detection import Issue

Document = dict[str, Any]
Publication = tuple[Document, str]
BatchOperation = tuple[str, tuple[Any, ...]] | tuple[str, tuple[Any, ...], dict[str, Any]]
COPY_KIND = "test-copy-v1"
NEEDS_DRAFT = "quality_needs_draft"
COSMOS_METADATA = frozenset({"_rid", "_self", "_attachments", "_ts", "_etag"})
# What a history list shows; only revisions have a graph hash. Prompts and settings stay behind.
REVISIONS_QUERY = (
    "SELECT TOP @limit c.id, c.revisionNumber, c.createdAt, c.publication, "
    'ARRAY(SELECT VALUE {"agentId": a.agentId, "name": a.name} FROM a IN c.agents) AS agents '
    "FROM c "
    "WHERE IS_DEFINED(c.graphHash) AND c.id != @exclude AND c.revisionNumber < @before "
    "ORDER BY c.revisionNumber DESC"
)


def security_audit_document(authority: Document, lifted: Document | None = None) -> Document:
    record = revocation_record(authority, lifted).model_dump(mode="json")
    return {
        "id": record["id"],
        "organizationId": "default",
        "recordType": "security-audit-outbox-v1",
        "record": record,
        "ttl": -1,
    }


def security_audit_record(document: Document | None, identifier: str) -> Document:
    if document is None:
        raise RuntimeError("security_audit_unavailable")
    clean = {key: value for key, value in document.items() if key not in COSMOS_METADATA}
    if (
        set(clean) != {"id", "organizationId", "recordType", "record", "ttl"}
        or clean["id"] != identifier
        or clean["organizationId"] != "default"
        or clean["recordType"] != "security-audit-outbox-v1"
        or type(clean["ttl"]) is not int
        or (clean["ttl"] != -1 and not 3600 <= clean["ttl"] <= 2147483647)
    ):
        raise RuntimeError("security_audit_invalid")
    record = AuditRecord.model_validate_json(encoded(clean["record"]))
    if (
        record.id != identifier
        or record.action not in SECURITY_ACTIONS
        or record.outcome != "success"
    ):
        raise RuntimeError("security_audit_invalid")
    return record.model_dump(mode="json")


class ContainerPort(Protocol):
    async def read_item(
        self, *, item: str, partition_key: str, initial_headers: dict[str, str]
    ) -> Document: ...

    async def execute_item_batch(
        self, *, batch_operations: list[BatchOperation], partition_key: str, retry_write: int
    ) -> list[Document]: ...

    def query_items(
        self,
        *,
        query: str,
        parameters: list[dict[str, object]],
        partition_key: str,
        max_item_count: int,
    ) -> AsyncIterable[Document]: ...


def authority_change(
    document: Document,
    *,
    if_match: str,
    actor_id: str,
    request: CapabilityAttempt | None = None,
    revocations: Document | None = None,
    lift: bool = False,
) -> tuple[Document, CapabilityAdmission | None]:
    """Admit one call, or add the named blocks, or lift them, under the ETag that was read."""
    if document.get("_etag") != if_match:
        raise PermissionConflict("permission_authority_conflict")
    clean = {key: value for key, value in document.items() if key not in COSMOS_METADATA}
    authority = PermissionAuthority.model_validate_json(encoded(clean))
    values = authority.model_dump(mode="json", by_alias=True)
    admission = None
    now = datetime.now(UTC)
    if request is not None:
        values["admissionSequence"] += 1
        admission = CapabilityAdmission.model_validate(
            request.model_dump(exclude={"inputs", "deadline_at"})
            | {
                "admission_id": "admission-" + uuid4().hex,
                "admission_sequence": values["admissionSequence"],
                "policy_version": authority.policy_version,
                "admitted_at": now,
                "actor_id": actor_id,
            }
        )
    elif revocations is not None:
        update = RevocationRequest.model_validate(revocations)
        stored, named = block_sets(authority), block_sets(update)
        missing = named[0] - stored[0], named[1] - stored[1], named[2] - stored[2]
        if lift and (not any(named) or any(missing)):
            raise LiftRefused("block_not_stored")
        values.update(
            block_lists(
                (stored[0] - named[0], stored[1] - named[1], stored[2] - named[2])
                if lift
                else (stored[0] | named[0], stored[1] | named[1], stored[2] | named[2])
            )
        )
        values["policyVersion"] += 1
    else:
        raise ValueError("permission_mutation_required")
    values.update(updatedAt=now.isoformat(), updatedBy=actor_id)
    return PermissionAuthority.model_validate_json(encoded(values)).model_dump(
        mode="json", by_alias=True
    ), admission


def graph_document(revision: Document) -> Document:
    return {key: copy.deepcopy(value) for key, value in revision.items() if key in GRAPH_FIELDS}


def verified_revision(document: Document) -> Document:
    clean = {key: value for key, value in document.items() if key not in COSMOS_METADATA}
    model = ConfigurationRevision.model_validate_json(encoded(clean))
    # Keep the stored shape: added defaults (routable) would break re-verifying this output.
    snapshot = model.model_dump(mode="json", by_alias=True, exclude_unset=True)
    if len(encoded(snapshot)) > SNAPSHOT_LIMIT:
        raise ValueError("invalid_snapshot")
    # A later field default changes the normalized graph; the graph as stored also counts.
    if model.graph_hash not in {
        hashlib.sha256(encoded(graph_document(snapshot))).hexdigest(),
        hashlib.sha256(encoded(graph_document(clean))).hexdigest(),
    }:
        raise ValueError("invalid_snapshot")
    return snapshot


def listed_revisions(
    documents: Iterable[Document], *, before: int, limit: int, exclude: str
) -> list[Document]:
    """Answer `REVISIONS_QUERY` in memory."""
    rows = [
        {
            **{key: item[key] for key in ("id", "revisionNumber", "createdAt")},
            "publication": copy.deepcopy(item.get("publication")),
            "agents": [
                {key: agent[key] for key in ("agentId", "name")} for agent in item["agents"]
            ],
        }
        for item in documents
        if "graphHash" in item and item["revisionNumber"] < before and item["id"] != exclude
    ]
    return sorted(rows, key=lambda row: -row["revisionNumber"])[:limit]


class LocalConfigurationRepository:
    def __init__(self, *, validator: ConfigurationValidator) -> None:
        self.validator = validator
        self._lock = asyncio.Lock()
        self._state: tuple[bytes, bytes, bytes] | None = None
        self._revisions: dict[str, bytes] = {}
        self._admissions: list[bytes] = []
        self._security_audits: dict[str, bytes] = {}

    async def read_active(self) -> Publication | None:
        state = self._state
        if state is None:
            return None
        return json.loads(state[0]), json.loads(state[1])["_etag"]

    async def read_authority(self) -> Document:
        if self._state is None:
            raise RuntimeError("configuration_not_initialized")
        authority: Document = json.loads(self._state[2])
        return authority

    def _commit(
        self, payload: Document, actor: str, actor_name: str = "", note: str = ""
    ) -> Publication:
        previous = json.loads(self._state[0]) if self._state else None
        authority = json.loads(self._state[2]) if self._state else None
        snapshot, pointer, permission = publication(
            self.validator,
            payload,
            actor=actor,
            previous=previous,
            authority=authority,
            actor_name=actor_name,
            note=note,
        )
        pointer["_etag"] = '"local-' + uuid4().hex + '"'
        permission["_etag"] = '"local-' + uuid4().hex + '"'
        self._state = encoded(snapshot), encoded(pointer), encoded(permission)
        self._revisions[snapshot["id"]] = self._state[0]
        return copy.deepcopy(snapshot), pointer["_etag"]

    async def read_revision(self, revision_id: str) -> Document | None:
        document = self._revisions.get(revision_id)
        return json.loads(document) if document is not None else None

    async def list_revisions(self, *, before: int, limit: int, exclude: str = "") -> list[Document]:
        """Return the newest revisions below a number, with agent names instead of the graph."""
        documents = [json.loads(body) for body in self._revisions.values()]
        return listed_revisions(documents, before=before, limit=limit, exclude=exclude)

    async def admit_capability(
        self, request: CapabilityAttempt, *, if_match: str, actor_id: str
    ) -> CapabilityAdmission:
        async with self._lock:
            document, admission = authority_change(
                await self.read_authority(), if_match=if_match, actor_id=actor_id, request=request
            )
            assert admission is not None and self._state is not None
            document["_etag"] = '"local-' + uuid4().hex + '"'
            self._state = self._state[0], self._state[1], encoded(document)
            self._admissions.append(encoded(admission.model_dump(mode="json", by_alias=True)))
            return admission

    async def revoke_capabilities(
        self, revocations: Document, *, if_match: str, actor_id: str
    ) -> Document:
        return await self._change_blocks(revocations, if_match=if_match, actor_id=actor_id)

    async def lift_blocks(self, lifted: Document, *, if_match: str, actor_id: str) -> Document:
        return await self._change_blocks(lifted, if_match=if_match, actor_id=actor_id, lift=True)

    async def _change_blocks(
        self, blocks: Document, *, if_match: str, actor_id: str, lift: bool = False
    ) -> Document:
        async with self._lock:
            document, _ = authority_change(
                await self.read_authority(),
                if_match=if_match,
                actor_id=actor_id,
                revocations=blocks,
                lift=lift,
            )
            assert self._state is not None
            audit = security_audit_document(document, blocks if lift else None)
            document["_etag"] = '"local-' + uuid4().hex + '"'
            self._state = self._state[0], self._state[1], encoded(document)
            self._security_audits[audit["id"]] = encoded(audit)
            return copy.deepcopy(document)

    async def read_revocation_audit(self, identifier: str) -> Document:
        if not re.fullmatch(r"audit-security-[1-9][0-9]{0,18}", identifier):
            raise ValueError("invalid_security_audit_reference")
        body = self._security_audits.get(identifier)
        return security_audit_record(json.loads(body) if body is not None else None, identifier)

    async def acknowledge_revocation_audit(
        self, identifier: str, *, retention_seconds: int
    ) -> None:
        validate_retention(retention_seconds)
        async with self._lock:
            await self.read_revocation_audit(identifier)
            body = json.loads(self._security_audits[identifier])
            if body["ttl"] not in {-1, retention_seconds}:
                raise ValueError("security_audit_retention_binding_conflict")
            if body["ttl"] == -1:
                body["ttl"] = retention_seconds
                self._security_audits[identifier] = encoded(body)

    async def initialize(self, payload: Document, *, actor_id: str) -> Publication:
        async with self._lock:
            current = await self.read_active()
            return current if current is not None else self._commit(payload, actor_id)

    async def publish(
        self,
        payload: Document,
        *,
        if_match: str,
        actor_id: str,
        actor_name: str = "",
        note: str = "",
    ) -> Publication | None:
        async with self._lock:
            current = await self.read_active()
            if current is None or current[1] != if_match:
                return None
            return self._commit(payload, actor_id, actor_name, note)


class CosmosConfigurationRepository:
    def __init__(
        self,
        *,
        container: ContainerPort,
        validator: ConfigurationValidator,
        approval_required: bool = False,
        quality_required: bool = False,
    ) -> None:
        self.container = container
        self.validator = validator
        self.approval_required = approval_required
        self.quality_required = quality_required

    def _approved(self) -> bool:
        """Only a publisher that compared an approval with the content can answer yes."""
        return False

    def _quality_refusal(self) -> str | None:
        """Only a publisher that read the result of a draft can answer None, which allows it."""
        return NEEDS_DRAFT

    def _unmet(self) -> list[Issue]:
        """One issue for each condition of this environment that the publish doesn't meet."""
        issue, unmet = self.validator.detector.issue, []
        if self.approval_required and not self._approved():
            unmet.append(issue("configuration", "approval_required", "approval"))
        if self.quality_required and (code := self._quality_refusal()) is not None:
            unmet.append(issue("configuration", code, "quality_gate"))
        return unmet

    async def _read(self, identifier: str) -> Document | None:
        try:
            return await self.container.read_item(
                item=identifier,
                partition_key="default",
                initial_headers={"x-ms-consistency-level": "Strong"},
            )
        except CosmosHttpResponseError as error:
            if error.status_code == 404:
                return None
            raise

    async def _revision_item(self, identifier: str) -> Document | None:
        return await self._read(identifier)

    async def _active(self) -> Publication | None:
        pointer = await self._read("active")
        if pointer is None:
            return None
        clean = {
            key: value
            for key, value in pointer.items()
            if key not in COSMOS_METADATA or key == "_etag"
        }
        active = ActiveConfiguration.model_validate_json(encoded(clean))
        document = await self._revision_item(active.revision_id)
        if document is None:
            raise ValueError("invalid_active_revision")
        snapshot = verified_revision(document)
        if snapshot["revisionNumber"] != active.revision_number:
            raise ValueError("invalid_active_revision")
        return snapshot, active.etag

    async def read_active(self) -> Publication | None:
        try:
            async with asyncio.timeout(5):
                return await self._active()
        except Exception:
            raise RuntimeError("configuration_store_unavailable") from None

    async def _authority(self) -> Document:
        document = await self._read("security-authority")
        if document is None or not isinstance(document.get("_etag"), str):
            raise ValueError("invalid_permission_authority")
        clean = {key: value for key, value in document.items() if key not in COSMOS_METADATA}
        if len(encoded(clean)) > AUTHORITY_LIMIT:
            raise ValueError("invalid_permission_authority")
        authority = PermissionAuthority.model_validate_json(encoded(clean)).model_dump(
            mode="json", by_alias=True
        )
        if authority["id"] != "security-authority" or authority["organizationId"] != "default":
            raise ValueError("invalid_permission_authority")
        return {**authority, "_etag": document["_etag"]}

    async def read_authority(self) -> Document:
        try:
            async with asyncio.timeout(5):
                return await self._authority()
        except Exception:
            raise RuntimeError("configuration_store_unavailable") from None

    async def read_revision(self, revision_id: str) -> Document | None:
        try:
            async with asyncio.timeout(5):
                document = await self._revision_item(revision_id)
        except Exception:
            raise RuntimeError("configuration_store_unavailable") from None
        try:
            return verified_revision(document) if document is not None else None
        except Exception:
            raise RevisionDamaged from None

    async def list_revisions(self, *, before: int, limit: int, exclude: str = "") -> list[Document]:
        """Return the newest revisions below a number, with agent names instead of the graph."""
        try:
            async with asyncio.timeout(5):
                rows = self.container.query_items(
                    query=REVISIONS_QUERY,
                    parameters=[
                        {"name": "@limit", "value": limit},
                        {"name": "@exclude", "value": exclude},
                        {"name": "@before", "value": before},
                    ],
                    partition_key="default",
                    max_item_count=limit,
                )
                return [row async for row in rows]
        except Exception:
            raise RuntimeError("configuration_store_unavailable") from None

    async def _mutate_authority(
        self,
        *,
        if_match: str,
        actor_id: str,
        request: CapabilityAttempt | None = None,
        revocations: Document | None = None,
        lift: bool = False,
    ) -> tuple[Document, CapabilityAdmission | None]:
        try:
            async with asyncio.timeout(5):
                document, admission = authority_change(
                    await self._authority(),
                    if_match=if_match,
                    actor_id=actor_id,
                    request=request,
                    revocations=revocations,
                    lift=lift,
                )
                operations: list[BatchOperation] = [
                    ("replace", ("security-authority", document), {"if_match_etag": if_match})
                ]
                if admission is not None:
                    body = admission.model_dump(mode="json", by_alias=True)
                    operations.append(
                        (
                            "create",
                            ({"id": admission.admission_id, "organizationId": "default", **body},),
                        )
                    )
                if revocations is not None:
                    audit = security_audit_document(document, revocations if lift else None)
                    operations.append(("create", (audit,)))
                responses = await self.container.execute_item_batch(
                    batch_operations=operations, partition_key="default", retry_write=0
                )
                etag = responses[0].get("eTag")
                if len(responses) != len(operations) or not isinstance(etag, str) or not etag:
                    raise ValueError("invalid_authority_response")
                return {**document, "_etag": etag}, admission
        except PermissionConflict, LiftRefused:
            raise
        except CosmosBatchOperationError as error:
            if error.status_code == 412:
                raise PermissionConflict("permission_authority_conflict") from None
            raise RuntimeError("permission_authority_unavailable") from None
        except Exception:
            raise RuntimeError("permission_authority_unavailable") from None

    async def admit_capability(
        self, request: CapabilityAttempt, *, if_match: str, actor_id: str
    ) -> CapabilityAdmission:
        _, admission = await self._mutate_authority(
            if_match=if_match, actor_id=actor_id, request=request
        )
        assert admission is not None
        return admission

    async def revoke_capabilities(
        self, revocations: Document, *, if_match: str, actor_id: str
    ) -> Document:
        document, _ = await self._mutate_authority(
            if_match=if_match, actor_id=actor_id, revocations=revocations
        )
        return document

    async def lift_blocks(self, lifted: Document, *, if_match: str, actor_id: str) -> Document:
        document, _ = await self._mutate_authority(
            if_match=if_match, actor_id=actor_id, revocations=lifted, lift=True
        )
        return document

    async def read_revocation_audit(self, identifier: str) -> Document:
        if not re.fullmatch(r"audit-security-[1-9][0-9]{0,18}", identifier):
            raise ValueError("invalid_security_audit_reference")
        try:
            async with asyncio.timeout(5):
                return security_audit_record(await self._read(identifier), identifier)
        except Exception:
            raise RuntimeError("security_audit_unavailable") from None

    async def acknowledge_revocation_audit(
        self, identifier: str, *, retention_seconds: int
    ) -> None:
        validate_retention(retention_seconds)
        if not re.fullmatch(r"audit-security-[1-9][0-9]{0,18}", identifier):
            raise ValueError("invalid_security_audit_reference")
        try:
            async with asyncio.timeout(5):
                stored = await self._read(identifier)
                security_audit_record(stored, identifier)
                assert stored is not None
                if stored["ttl"] not in {-1, retention_seconds}:
                    raise ValueError("security_audit_retention_binding_conflict")
                if stored["ttl"] == retention_seconds:
                    return
                if not isinstance(stored.get("_etag"), str):
                    raise ValueError("security_audit_etag_required")
                body = {key: value for key, value in stored.items() if key not in COSMOS_METADATA}
                body["ttl"] = retention_seconds
                responses = await self.container.execute_item_batch(
                    batch_operations=[
                        ("replace", (identifier, body), {"if_match_etag": stored["_etag"]})
                    ],
                    partition_key="default",
                    retry_write=0,
                )
                if len(responses) != 1 or not isinstance(responses[0].get("eTag"), str):
                    raise ValueError("invalid_security_audit_acknowledgement")
        except Exception:
            raise RuntimeError("security_audit_unavailable") from None

    async def _publication_batch(self, operations: list[BatchOperation]) -> list[Document]:
        return await self.container.execute_item_batch(
            batch_operations=operations, partition_key="default", retry_write=0
        )

    async def initialize(self, payload: Document, *, actor_id: str) -> Publication:
        try:
            async with asyncio.timeout(5):
                current = await self._active()
                if current is not None:
                    return current
                snapshot, pointer, authority = publication(
                    self.validator, payload, actor=actor_id, previous=None, authority=None
                )
                operations: list[BatchOperation] = [
                    ("create", (snapshot,)),
                    ("create", (pointer,)),
                    ("create", (authority,)),
                ]
                try:
                    responses = await self._publication_batch(operations)
                except CosmosBatchOperationError as error:
                    if error.status_code != 409:
                        raise
                    current = await self._active()
                    if current is None:
                        raise ValueError("invalid_initialization") from None
                    return current
                return copy.deepcopy(snapshot), str(responses[1]["eTag"])
        except ConfigurationRejected:
            raise
        except Exception:
            raise RuntimeError("configuration_store_unavailable") from None

    async def publish(
        self,
        payload: Document,
        *,
        if_match: str,
        actor_id: str,
        actor_name: str = "",
        note: str = "",
        origin: VersionOrigin | None = None,
    ) -> Publication | None:
        if unmet := self._unmet():
            raise ConfigurationRejected(unmet)
        try:
            async with asyncio.timeout(5):
                for _attempt in range(3):
                    current = await self._active()
                    if current is None or current[1] != if_match:
                        return None
                    authority = await self._authority()
                    snapshot, pointer, permission = publication(
                        self.validator,
                        payload,
                        actor=actor_id,
                        previous=current[0],
                        authority=authority,
                        actor_name=actor_name,
                        note=note,
                        origin=origin,
                    )
                    operations: list[BatchOperation] = [
                        ("create", (snapshot,)),
                        ("replace", ("active", pointer), {"if_match_etag": if_match}),
                        (
                            "replace",
                            ("security-authority", permission),
                            {"if_match_etag": authority["_etag"]},
                        ),
                    ]
                    try:
                        responses = await self._publication_batch(operations)
                    except CosmosBatchOperationError as error:
                        if error.status_code == 412 and error.error_index == 2:
                            continue
                        if (error.status_code == 412 and error.error_index == 1) or (
                            # 404: storage expiry or another tab removed a draft item first.
                            error.status_code in (404, 409, 412)
                            and 3 <= error.error_index < len(operations)
                        ):
                            return None
                        raise
                    return copy.deepcopy(snapshot), str(responses[1]["eTag"])
                raise ValueError("authority_conflict_exhausted")
        except ConfigurationRejected, DraftCapacityExceeded:
            raise
        except Exception:
            raise RuntimeError("configuration_store_unavailable") from None


MARKER = "draft-publication-v1"
COMMAND_PREFIX = "draft-command-v1-"
PENDING_CAPACITY = 24
REVISION_ID = re.compile(r"^revision-[0-9a-f]{32}$")


# The store refused a conditional write: gone, there already, or changed.
CONFLICTS = (404, 409, 412)
# How often a marker that is missing or behind is set to the live version before it is a conflict.
MARKER_REPAIRS = 3


class DraftConflict(Exception):
    """Reload before attempting another command."""


class DraftCapacityExceeded(Exception):
    """The disposable partition already holds `PENDING_CAPACITY` unexpired receipts.

    Not a `RuntimeError`, so the store-unavailable masking handlers never absorb it.
    """


@dataclass(frozen=True)
class PendingEntry:
    """Metadata-only index entry: owner digest, operation ID and stored audit deadline."""

    owner: str
    operation: str
    deadline: float


@dataclass(frozen=True, eq=False, slots=True)
class SyntheticBinding:
    """One disposable host's environment, compared by object identity and never by value.

    The fixture that owns a host creates one and gives the same object to its authority,
    partition and audit sink. The draft builder accepts only that exact object in all three,
    so two hosts that reuse an `environment_ref` string still never compose.
    """

    environment_ref: str


def committed_metadata(item: object, identifier: str) -> Document | None:
    """When and by whom a revision was published, or None if the item isn't that revision."""
    if not isinstance(item, dict) or item.get("id") != identifier:
        return None
    # Fields every committed revision has; anything else must not become an audit record.
    number = item.get("revisionNumber")
    if item.get("organizationId") != "default" or type(number) is not int or number < 1:
        return None
    metadata = {key: item.get(key) for key in ("id", "createdAt", "createdBy")}
    if not all(isinstance(value, str) for value in metadata.values()):
        return None
    try:
        publication_record(metadata)
    except KeyError, TypeError, ValueError:
        return None
    return metadata


class DraftStore(ABC):
    """What the draft services ask of the partition that holds drafts and the live version."""

    # Rows are the whole partition in memory: the caller filters them and limits its scan.
    scans: ClassVar[bool]
    clock: Callable[[], float]
    version_key: bytes
    guarded: bool
    initialized: bool
    setup: asyncio.Lock

    @property
    @abstractmethod
    def environment_ref(self) -> str | None: ...

    @abstractmethod
    async def read_item(
        self, *, item: str, partition_key: str, initial_headers: dict[str, str]
    ) -> Document: ...

    @abstractmethod
    async def execute_item_batch(
        self, *, batch_operations: list[BatchOperation], partition_key: str, retry_write: int
    ) -> list[Document]: ...

    @abstractmethod
    def query_items(
        self,
        *,
        query: str,
        parameters: list[dict[str, object]],
        partition_key: str,
        max_item_count: int,
    ) -> AsyncIterable[Document]: ...

    @abstractmethod
    async def draft_rows(self, group: str) -> Iterable[Document]:
        """The open drafts of one environment and tenant."""

    @abstractmethod
    async def overlap_rows(self, group: str, own: str) -> Iterable[Document]:
        """Which items the drafts of the other owners in the group change."""

    @abstractmethod
    async def receipt_rows(self, draft_id: str, *, ended_only: bool = False) -> Iterable[Document]:
        """The receipts of a draft; among equal times, the last written first."""

    @abstractmethod
    async def owner_pending(self, owner: str, limit: int) -> tuple[list[str], bool]:
        """Operations of an owner whose audit record still waits, and whether there are more."""

    @abstractmethod
    async def pending_snapshot(
        self, limit: int = PENDING_CAPACITY, *, urgent_window: tuple[int, int] | None = None
    ) -> list[PendingEntry]:
        """Waiting receipts of all owners, the oldest deadline first."""

    @abstractmethod
    async def pending_count(self) -> int: ...

    @abstractmethod
    async def revision_metadata(self, identifier: str) -> Document | None:
        """Committed revision metadata only; never validates the configuration graph."""


@dataclass
class SyntheticPartition(DraftStore):
    """Disposable, single-partition local storage. Never wraps a client or live container."""

    scans: ClassVar[bool] = True
    items: dict[str, Document] = field(default_factory=dict, repr=False)
    clock: Callable[[], float] = field(default=time.time, repr=False)
    # The disposable environment this partition belongs to; the draft host must match it.
    binding: SyntheticBinding | None = None
    guarded: bool = field(default=False, init=False)
    initialized: bool = field(default=False, init=False)
    setup: asyncio.Lock = field(default_factory=asyncio.Lock, init=False)
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock, init=False)
    version_key: bytes = field(default_factory=lambda: uuid4().bytes, init=False, repr=False)
    pending_receipts: dict[str, OrderedDict[str, float]] = field(
        default_factory=dict, init=False, repr=False
    )
    # Approved deadline of each stored draft (with its overlap stamps) and receipt.
    _deadlines: dict[str, float] = field(default_factory=dict, init=False, repr=False)

    @property
    def environment_ref(self) -> str | None:
        return None if self.binding is None else self.binding.environment_ref

    async def read_item(
        self, *, item: str, partition_key: str, initial_headers: dict[str, str]
    ) -> Document:
        if item not in self.items:
            raise CosmosResourceNotFoundError(status_code=404)  # type: ignore[no-untyped-call]
        return copy.deepcopy(self.items[item])

    async def query_items(
        self,
        *,
        query: str,
        parameters: list[dict[str, object]],
        partition_key: str,
        max_item_count: int,
    ) -> AsyncIterator[Document]:
        if query != REVISIONS_QUERY:
            raise ValueError("unknown_query")
        values: dict[str, Any] = {str(item["name"])[1:]: item["value"] for item in parameters}
        for row in listed_revisions(self.items.values(), **values):
            yield row

    def _prune(self) -> int:
        """Drop index entries at or past their deadline (`floor` cutoff, as receipts expire).

        Also models storage expiry: deletes drafts and receipts by the deadline recorded when
        they were written, without reading them. Every batch and host pass runs this, so an
        inactive or revoked owner's records go without an owner read. A draft keeps its exact
        deadline, as owner reads do.
        """
        now = self.clock()
        for key in [
            key
            for key, deadline in self._deadlines.items()
            if (int(deadline) if key.startswith(COMMAND_PREFIX) else deadline) <= now
        ]:
            del self._deadlines[key]
            self.items.pop(key, None)
        removed = 0
        for owner in list(self.pending_receipts):
            pending = self.pending_receipts[owner]
            for key in [key for key, deadline in pending.items() if int(deadline) <= now]:
                del pending[key]
                removed += 1
            if not pending:
                del self.pending_receipts[owner]
        return removed

    async def pending_count(self) -> int:
        async with self._lock:
            self._prune()
            return sum(len(pending) for pending in self.pending_receipts.values())

    async def pending_snapshot(
        self, limit: int = PENDING_CAPACITY, *, urgent_window: tuple[int, int] | None = None
    ) -> list[PendingEntry]:
        async with self._lock:
            self._prune()
            entries = [
                PendingEntry(owner, key.removeprefix(COMMAND_PREFIX), deadline)
                for owner, pending in self.pending_receipts.items()
                for key, deadline in pending.items()
            ]
        entries.sort(key=lambda entry: (entry.deadline, entry.operation))
        return entries[: max(limit, 0)]

    def _admit(self, batch_operations: list[BatchOperation]) -> None:
        """Refuse new receipts beyond capacity; every `_batch` calls this after its preconditions.

        Runs under `_lock` after `_prune`, so the check and the index update cannot interleave.
        """
        created = sum(
            action == "create" and str(args[0].get("id", "")).startswith(COMMAND_PREFIX)
            for action, args, *_ in batch_operations
        )
        pending = sum(len(receipts) for receipts in self.pending_receipts.values())
        if created and pending + created > PENDING_CAPACITY:
            raise DraftCapacityExceeded

    async def revision_metadata(self, identifier: str) -> Document | None:
        """Committed revision metadata only; never fetches or validates the configuration graph."""
        if not isinstance(identifier, str) or not REVISION_ID.fullmatch(identifier):
            return None
        return committed_metadata(self.items.get(identifier), identifier)

    async def draft_rows(self, group: str) -> Iterable[Document]:
        return self.items.values()

    async def overlap_rows(self, group: str, own: str) -> Iterable[Document]:
        return self.items.values()

    async def receipt_rows(self, draft_id: str, *, ended_only: bool = False) -> Iterable[Document]:
        # The partition keeps the order of writing, which decides between equal times.
        return reversed(self.items.values())

    async def owner_pending(self, owner: str, limit: int) -> tuple[list[str], bool]:
        index = self.pending_receipts.get(owner)
        now = int(self.clock())
        # Same `floor` cutoff as `_prune`, without writing or pruning on a read.
        due = [key for key, deadline in (index or {}).items() if int(deadline) > now]
        if not index or not due:
            return [], False
        keys = due[:limit]
        # Rotate even if the first delivery consumes the whole recovery budget.
        index.move_to_end(keys[0])
        return [key.removeprefix(COMMAND_PREFIX) for key in keys], len(due) > limit

    async def execute_item_batch(
        self, *, batch_operations: list[BatchOperation], partition_key: str, retry_write: int
    ) -> list[Document]:
        async with self._lock:
            self._prune()
            ids = {
                args[0]["id"] if action == "create" else args[0]
                for action, args, *_ in batch_operations
            }
            if self.guarded and "active" in ids and MARKER not in ids:
                raise RuntimeError("unguarded_publication")
            results = await self._batch(
                batch_operations=batch_operations,
                partition_key=partition_key,
                retry_write=retry_write,
            )
            # Model a metadata-only pending index under the same lock as the synthetic batch.
            for key in ids:
                item = self.items.get(key)
                if item is None:
                    self._deadlines.pop(key, None)
                elif item.get("kind") == "draft-v1":
                    self._deadlines[key] = datetime.fromisoformat(item["expires"]).timestamp()
                elif item.get("kind") == COPY_KIND:
                    self._deadlines[key] = datetime.fromisoformat(item["expiresAt"]).timestamp()
                elif key.startswith(COMMAND_PREFIX):
                    self._deadlines[key] = datetime.fromisoformat(
                        item["receipt"]["audit_deadline"]
                    ).timestamp()
                    pending = self.pending_receipts.setdefault(item["owner"], OrderedDict())
                    if item.get("acknowledged"):
                        pending.pop(key, None)
                        if not pending:
                            del self.pending_receipts[item["owner"]]
                    else:
                        pending[key] = self._deadlines[key]
            return results

    async def _batch(
        self, *, batch_operations: list[BatchOperation], partition_key: str, retry_write: int
    ) -> list[Document]:
        candidate = self.items.copy()
        results: list[Document] = []
        for index, operation in enumerate(batch_operations):
            action, args, *options = operation
            key = args[0]["id"] if action == "create" else args[0]
            current = candidate.get(key)
            if action == "create":
                conflict, status = current is not None, 409
            else:
                conflict = current is None or current["_etag"] != options[0]["if_match_etag"]
                status = 404 if current is None else 412
            if conflict:
                raise CosmosBatchOperationError(  # type: ignore[no-untyped-call]
                    error_index=index,
                    headers={},
                    status_code=status,
                    message="conflict",
                )
            if action == "delete":
                del candidate[key]
                results.append({"statusCode": 204})
            else:
                etag = f'"local-{uuid4().hex}"'
                candidate[key] = copy.deepcopy(args[-1]) | {"_etag": etag}
                results.append({"eTag": etag, "resourceBody": copy.deepcopy(candidate[key])})
        self._admit(batch_operations)
        self.items = candidate
        return results


def marker(revision_id: str) -> Document:
    return {"id": MARKER, "organizationId": "default", "revisionId": revision_id}


class GuardedConfigurationRepository(CosmosConfigurationRepository):
    """Only the publishers of a store with drafts participate in the shared marker protocol."""

    container: DraftStore

    def __init__(
        self,
        container: DraftStore,
        validator: ConfigurationValidator,
        *,
        approval_required: bool = False,
        quality_required: bool = False,
    ):
        if not isinstance(container, DraftStore):
            raise ValueError("synthetic_partition_required")
        super().__init__(
            container=container,
            validator=validator,
            approval_required=approval_required,
            quality_required=quality_required,
        )
        container.guarded = True
        self._observed: ContextVar[tuple[str, str] | None] = ContextVar("observed", default=None)
        self._consume: ContextVar[Callable[[Document], list[BatchOperation]] | None] = ContextVar(
            "consume", default=None
        )
        self._approval: ContextVar[bool] = ContextVar("approval", default=False)
        self._quality: ContextVar[str | None] = ContextVar("quality", default=NEEDS_DRAFT)

    def _approved(self) -> bool:
        return self._approval.get()

    def _quality_refusal(self) -> str | None:
        return self._quality.get()

    async def publish_reviewed(
        self,
        graph: Document,
        *,
        actor_id: str,
        if_match: str,
        marker_tag: str,
        consume: Callable[[Document], list[BatchOperation]],
        actor_name: str = "",
        note: str = "",
        origin: VersionOrigin | None = None,
        approved: bool = False,
        quality_refusal: str | None = NEEDS_DRAFT,
    ) -> Publication | None:
        # Preserve the original conditions across authority-only retries.
        observed = self._observed.set((if_match, marker_tag))
        pending = self._consume.set(consume)
        approval = self._approval.set(approved)
        quality = self._quality.set(quality_refusal)
        try:
            return await self.publish(
                graph,
                if_match=if_match,
                actor_id=actor_id,
                actor_name=actor_name,
                note=note,
                origin=origin,
            )
        finally:
            self._quality.reset(quality)
            self._approval.reset(approval)
            self._consume.reset(pending)
            self._observed.reset(observed)

    async def _revision_item(self, identifier: str) -> Document | None:
        if not re.fullmatch(r"revision-[0-9a-f]{32}", identifier):
            return None
        item = await self._read(identifier)
        if item is not None and item.get("id") != identifier:
            raise ValueError("invalid_revision")
        return item

    async def observe(self) -> tuple[Publication, str]:
        repairs = 0 if self.container.scans else MARKER_REPAIRS
        while True:
            document = await self._read(MARKER)
            current = await super().read_active()
            strict = self.container.scans
            if not current or (strict and not (document and self.container.initialized)):
                raise RuntimeError("publication_marker_unavailable")
            etag = document.get("_etag") if document else None
            if document is not None:
                if not isinstance(etag, str) or not re.fullmatch(r'"[^"]+"', etag):
                    raise RuntimeError("publication_marker_invalid")
                if document == marker(current[0]["id"]) | {"_etag": etag}:
                    return current, etag
                # Only a marker that a direct publish left behind may be repaired.
                behind = marker(str(document.get("revisionId"))) | {"_etag": etag}
                if strict or document != behind:
                    raise RuntimeError("publication_marker_invalid")
            if repairs == 0:
                raise DraftConflict
            repairs -= 1
            await self._repair_marker(marker(current[0]["id"]), etag)

    async def _repair_marker(self, value: Document, etag: str | None) -> None:
        """Set the marker to the live version, unless another writer just changed it."""
        write: BatchOperation = (
            ("create", (value,))
            if etag is None
            else ("replace", (MARKER, value), {"if_match_etag": etag})
        )
        try:
            await self.container.execute_item_batch(
                batch_operations=[write], partition_key="default", retry_write=0
            )
        except CosmosBatchOperationError as error:
            if error.status_code not in CONFLICTS:
                raise RuntimeError("configuration_store_unavailable") from None
        except OSError:
            raise RuntimeError("configuration_store_unavailable") from None

    async def read_active(self) -> Publication:
        self._observed.set(None)
        current, tag = await self.observe()
        self._observed.set((current[1], tag))
        return current

    async def seed(self) -> Publication:
        async with self.container.setup:
            if self.container.scans and not self.container.initialized:
                current = await super().read_active()
                if current is None:
                    raise RuntimeError("configuration_not_initialized")
                await super()._publication_batch([("create", (marker(current[0]["id"]),))])
                self.container.initialized = True
            return await self.read_active()

    async def initialize(self, payload: Document, *, actor_id: str) -> Publication:
        async with self.container.setup:
            if not self.container.initialized:
                if await super().read_active() is not None:
                    raise RuntimeError("publication_marker_seed_required")
                await super().initialize(payload, actor_id=actor_id)
                self.container.initialized = True
            return await self.read_active()

    async def _publication_batch(self, operations: list[BatchOperation]) -> list[Document]:
        snapshot = operations[0][1][0]
        value = marker(snapshot["id"])
        if operations[1][0] == "create":
            operations.append(("create", (value,)))
        else:
            observed = self._observed.get()
            pointer = operations[1]
            if not observed or len(pointer) != 3 or pointer[2]["if_match_etag"] != observed[0]:
                raise RuntimeError("publication_read_required")
            operations.append(("replace", (MARKER, value), {"if_match_etag": observed[1]}))
            consume = self._consume.get()
            if consume is not None:
                operations.extend(consume(snapshot))
        if len(encoded(operations)) + 4096 >= BATCH_LIMIT:
            raise ConfigurationRejected(
                [
                    self.validator.detector.issue(
                        "configuration", "publication_too_large", "batch_bytes"
                    )
                ]
            )
        return await super()._publication_batch(operations)
