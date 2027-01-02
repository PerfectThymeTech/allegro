"""Pure policy that turns a validated graph into a revision, a pointer and the runtime projection.

`publication` runs the validator, numbers the new revision after the previous one and returns the
documents to commit together; any validation issue raises `ConfigurationRejected` with metadata-only
issues. `runtime_projection` drops layout, credential references, addresses and who allowed a
tool, and adds a policy hash, so the backend receives only what it needs and can check it. No I/O
happens here.
"""

import copy
import hashlib
import re
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from management_app.models.configuration import (
    BRAND_SCHEMA_VERSION,
    EMPTY_LAYOUT,
    HANDOVER_SCHEMA_VERSION,
    INTRODUCTION_SCHEMA_VERSION,
    MCP_SCHEMA_VERSION,
    MODALITY_SCHEMA_VERSION,
    MODEL_SCHEMA_VERSION,
    NOTE_LIMIT,
    SCHEMA_VERSION,
    VOICE_SCHEMA_VERSION,
    ConfigurationGraph,
    ConfigurationRevision,
    PublicationRecord,
    VersionOrigin,
    uses_brand_fields,
    uses_console_servers,
    uses_handover_fields,
    uses_introduction,
    uses_modality_fields,
    uses_model_fields,
    uses_voice_fields,
)
from management_app.models.permissions import AUTHORITY_LIMIT, PermissionAuthority
from management_app.services import default_prompts
from management_app.services.configuration_validation import (
    BATCH_LIMIT,
    GRAPH_FIELDS,
    SNAPSHOT_LIMIT,
    ConfigurationValidator,
    encoded,
)
from management_app.services.secret_detection import Issue

Document = dict[str, Any]


class ConfigurationRejected(ValueError):
    def __init__(self, issues: list[Issue]) -> None:
        super().__init__("configuration_rejected")
        self.issues = copy.deepcopy(issues)


# NUL and lone surrogates: valid JSON input, but no text that can be stored.
UNSTORABLE = re.compile("[\x00\ud800-\udfff]")


def plain_note(text: str) -> str:
    """A release note as it is counted and stored: line feeds only and nothing blank around it."""
    return "\n".join(text.splitlines()).strip()


def _note_issues(validator: ConfigurationValidator, note: str) -> list[Issue]:
    detector = validator.detector
    issues = detector.text(note, "releaseNote")
    if len(note) > NOTE_LIMIT:
        issues.append(detector.issue("releaseNote", "configuration_text_too_large", "text_limit"))
    if UNSTORABLE.search(note):
        issues.append(detector.issue("releaseNote", "invalid_configuration", "schema"))
    return issues


def runtime_projection(snapshot: Document) -> Document:
    """Project an integrity-verified revision without claiming to recompute its full hash.

    Absent 2.2.0 fields are resolved to the shipped defaults (empty additions as `""`) before
    `policyHash` is computed, so the runtime always receives every setting and addition.
    """
    policy = {
        key: copy.deepcopy(value)
        for key, value in snapshot.items()
        if key in GRAPH_FIELDS and key != "layout"
    }
    for connection in policy["mcpConnections"]:
        connection.pop("credentialRef", None)
        connection.pop("address", None)
        for action in connection["reviewedCapabilityCatalog"]:
            allowed = action.pop("allowed", None)
            if allowed is not None:
                action["description"] = allowed["description"]
    policy["conversationSettings"] = default_prompts.resolve_settings(
        policy.get("conversationSettings")
    )
    for agent in policy["agents"]:
        agent.setdefault("voiceAddition", "")
        agent.setdefault("textAddition", "")
    provenance = {
        key: snapshot[key]
        for key in ("id", "organizationId", "revisionNumber", "createdAt", "createdBy", "graphHash")
    }
    return provenance | policy | {"policyHash": hashlib.sha256(encoded(policy)).hexdigest()}


def agent_stamps(
    graph: Document, previous: Document | None, *, number: int, at: str, actor: str, name: str
) -> dict[str, Document]:
    """New stamps for new or changed agents; unchanged agents keep the stamp they had."""
    before = {agent["agentId"]: agent for agent in (previous or {}).get("agents", [])}
    kept = ((previous or {}).get("publication") or {}).get("agentStamps", {})
    stamps: dict[str, Document] = {}
    for agent in graph["agents"]:
        identifier = agent["agentId"]
        if identifier in before and before[identifier] == agent:
            if identifier in kept:
                stamps[identifier] = copy.deepcopy(kept[identifier])
            continue
        stamps[identifier] = {
            "revisionNumber": number,
            "changedAt": at,
            "changedBy": actor,
            "changedByName": name,
        }
    return stamps


def publication(
    validator: ConfigurationValidator,
    payload: Document,
    *,
    actor: str,
    previous: Document | None,
    authority: Document | None,
    actor_name: str = "",
    note: str = "",
    origin: VersionOrigin | None = None,
) -> tuple[Document, Document, Document]:
    note = plain_note(note)
    errors = _note_issues(validator, note) + validator.validate(
        payload,
        previous_revision=previous,
        authority_bytes=len(encoded(authority)) if authority else 0,
        publishing=True,
    )
    if errors:
        raise ConfigurationRejected(errors)
    graph = ConfigurationGraph.model_validate(payload).model_dump(mode="json", by_alias=True)
    # Positions live in the browser now; a revision keeps only the empty layout. Only a revision
    # that carries a field of a later version is written as this version, so earlier releases can
    # still read the rest.
    if uses_brand_fields(graph):
        version = BRAND_SCHEMA_VERSION
    elif uses_console_servers(graph):
        version = MCP_SCHEMA_VERSION
    elif uses_voice_fields(graph):
        version = VOICE_SCHEMA_VERSION
    elif uses_model_fields(graph):
        version = MODEL_SCHEMA_VERSION
    elif uses_introduction(graph):
        version = INTRODUCTION_SCHEMA_VERSION
    elif uses_handover_fields(graph):
        version = HANDOVER_SCHEMA_VERSION
    elif uses_modality_fields(graph):
        version = MODALITY_SCHEMA_VERSION
    else:
        version = SCHEMA_VERSION
    graph |= {"schemaVersion": version, "layout": copy.deepcopy(EMPTY_LAYOUT)}
    now = datetime.now(UTC)
    number = previous["revisionNumber"] + 1 if previous else 1
    stamped_at = now.isoformat().replace("+00:00", "Z")
    name = actor_name[:256]
    snapshot = ConfigurationRevision.model_validate(
        {
            **graph,
            "id": "revision-" + uuid4().hex,
            "organizationId": "default",
            "revisionNumber": number,
            "createdAt": now,
            "createdBy": actor,
            "graphHash": hashlib.sha256(encoded(graph)).hexdigest(),
            "publication": PublicationRecord.model_validate_json(
                encoded(
                    {
                        "publishedAt": stamped_at,
                        "publishedBy": actor,
                        "publishedByName": name,
                        "agentStamps": agent_stamps(
                            graph, previous, number=number, at=stamped_at, actor=actor, name=name
                        ),
                    }
                    | ({"releaseNote": note} if note else {})
                    | ({"origin": origin.model_dump(by_alias=True)} if origin else {})
                )
            ),
        }
    ).model_dump(mode="json", by_alias=True)
    pointer = {
        "id": "active",
        "organizationId": "default",
        "revisionId": snapshot["id"],
        "revisionNumber": number,
        "publishedAt": now.isoformat(),
    }
    metadata = {"_rid", "_self", "_attachments", "_ts", "_etag"}
    old_authority = {key: value for key, value in (authority or {}).items() if key not in metadata}
    # Blocks are security decisions, so publishing keeps them and adds none: each call is also
    # checked against the published revision. The new ETag sends calls being admitted back to it.
    permission = {
        "id": "security-authority",
        "organizationId": "default",
        "policyVersion": old_authority.get("policyVersion", 1),
        "disabledToolIds": old_authority.get("disabledToolIds", []),
        "disabledConnectionIds": old_authority.get("disabledConnectionIds", []),
        "revokedAssignments": old_authority.get("revokedAssignments", []),
        "admissionSequence": old_authority.get("admissionSequence", 0),
        "updatedAt": now.isoformat(),
        "updatedBy": actor,
    }
    permission = PermissionAuthority.model_validate_json(encoded(permission)).model_dump(
        mode="json", by_alias=True
    )
    if len(encoded(snapshot)) > SNAPSHOT_LIMIT or len(encoded(permission)) > AUTHORITY_LIMIT:
        raise ConfigurationRejected(
            [validator.detector.issue("configuration", "configuration_too_large", "snapshot_bytes")]
        )
    if len(encoded([snapshot, pointer, permission])) + 4096 >= BATCH_LIMIT:
        raise ConfigurationRejected(
            [validator.detector.issue("configuration", "publication_too_large", "batch_bytes")]
        )
    return snapshot, pointer, permission
