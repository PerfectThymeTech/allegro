"""The file of a published version, as docs/version-file.md describes it.

It has the complete content without what belongs to one environment: of addresses and sign-ins
only fingerprints. The same version always gives the same bytes.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import TYPE_CHECKING, Annotated, Any, Final, Literal

from pydantic import Field, JsonValue, StringConstraints

from management_app.models.capabilities import ConfigurationModel, Identifier
from management_app.models.configuration import ConfigurationGraph
from management_app.services.configuration_validation import GRAPH_FIELDS, encoded
from management_app.services.draft_changes import COLLECTIONS

if TYPE_CHECKING:
    from management_app.adapters.configuration_repository import Document

# Raise it for every field that is added, removed or changes its meaning, except on a server.
FORMAT: Final = 1
FILE_LIMIT: Final = 2 * 1024 * 1024
# Texts of several lines; the file has them as lists of lines.
TEXTS: Final = {
    "agents": ("prompt", "voiceAddition", "textAddition", "description"),
    "communities": ("routingDescription",),
}
SETTING_TEXTS: Final = (
    "voiceInstructions",
    "voicePlatformRules",
    "voiceGlobalPrompt",
    "textPlatformRules",
    "textGlobalPrompt",
)
# What belongs to one environment: its name in the file, and the field of the graph.
VALUES: Final = {
    "tools": {"address": "approvedDestinationRef"},
    "mcpConnections": {"address": "approvedEndpointRef", "signIn": "credentialRef"},
}

Fingerprint = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{16}$")]
Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Environment = Literal["DEV", "TST", "INT", "PRD"]
RevisionNumber = Annotated[int, Field(ge=1, le=1_000_000_000)]


class ToolValues(ConfigurationModel):
    address: Fingerprint


class ServerValues(ToolValues):
    sign_in: Fingerprint = Field(alias="signIn")


class EnvironmentValues(ConfigurationModel):
    tools: dict[Identifier, ToolValues]
    mcp_connections: dict[Identifier, ServerValues] = Field(alias="mcpConnections")


class VersionFile(ConfigurationModel):
    format_version: Literal[1] = Field(alias="formatVersion")
    environment: Environment
    revision_number: RevisionNumber = Field(alias="revisionNumber")
    release_note: list[str] | None = Field(
        default=None, alias="releaseNote", exclude_if=lambda value: value is None
    )
    configuration: dict[str, JsonValue]
    environment_values: EnvironmentValues = Field(alias="environmentValues")
    checksum: Digest


def digest(value: object) -> str:
    return hashlib.sha256(encoded(value)).hexdigest()


def fingerprint(name: str) -> str:
    return hashlib.sha256(name.encode()).hexdigest()[:16]


def with_texts(content: Document, change: Callable[[Any], Any]) -> Document:
    """The content with every text of several lines changed, split or joined."""

    def changed(row: Document, fields: tuple[str, ...]) -> Document:
        return {key: change(value) if key in fields else value for key, value in row.items()}

    result = dict(content)
    for collection, fields in TEXTS.items():
        result[collection] = [changed(row, fields) for row in content[collection]]
    if "conversationSettings" in content:
        result["conversationSettings"] = changed(content["conversationSettings"], SETTING_TEXTS)
    return result


def split(text: str) -> list[str]:
    return text.split("\n")


def portable(graph: Document) -> Document:
    """The content that is the same in every environment, with whole texts."""
    content = ConfigurationGraph.model_validate(graph).model_dump(mode="json", by_alias=True)
    del content["schemaVersion"], content["layout"]
    for collection, (_kind, field) in COLLECTIONS.items():
        foreign = VALUES.get(collection, {}).values()
        content[collection] = [
            {key: value for key, value in row.items() if key not in foreign}
            for row in sorted(content[collection], key=lambda row: row[field])
        ]
    return content


def portable_digest(content: Document) -> str:
    return digest(with_texts(content, split))


def written(revision: Document, environment: str) -> bytes:
    graph = {key: revision[key] for key in revision.keys() & GRAPH_FIELDS}
    note = (revision.get("publication") or {}).get("releaseNote")
    file = {
        "formatVersion": FORMAT,
        "environment": environment,
        "revisionNumber": revision["revisionNumber"],
        **({"releaseNote": split(note)} if note else {}),
        "configuration": with_texts(portable(graph), split),
        "environmentValues": {
            collection: {
                row[COLLECTIONS[collection][1]]: {
                    name: fingerprint(row[field]) for name, field in fields.items()
                }
                for row in sorted(
                    graph[collection], key=lambda row: row[COLLECTIONS[collection][1]]
                )
            }
            for collection, fields in VALUES.items()
        },
    }
    file["checksum"] = digest(file)
    VersionFile.model_validate(file)
    return (json.dumps(file, ensure_ascii=False, indent=2) + "\n").encode()
