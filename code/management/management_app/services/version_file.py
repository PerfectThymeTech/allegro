"""The file of a published version, as docs/version-file.md describes it.

It has the complete content without what belongs to one environment: of addresses and sign-ins
only fingerprints. The public address of a server from the console is content, but not who allowed
its tools. The same version always gives the same bytes.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Callable
from typing import TYPE_CHECKING, Annotated, Any, Final

from pydantic import Field, JsonValue, StringConstraints

from management_app.models.capabilities import (
    ConfigurationModel,
    Identifier,
    MCPConnection,
    ToolDefinition,
    console_servers,
    stamp_allowed,
)
from management_app.models.configuration import (
    EMPTY_LAYOUT,
    NOTE_LIMIT,
    ConfigurationGraph,
    Environment,
    RevisionNumber,
    RunAddress,
    VersionOrigin,
)
from management_app.services.configuration_publication import UNSTORABLE, plain_note
from management_app.services.configuration_validation import (
    GRAPH_FIELDS,
    SNAPSHOT_LIMIT,
    ConfigurationValidator,
    encoded,
)
from management_app.services.draft_changes import COLLECTIONS, reconcile, targets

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
WORDS: Final = {"address": "address", "signIn": "sign-in"}
# The field that names the server of an item.
SERVER: Final = {"tools": "mcpConnectionId", "mcpConnections": "connectionId"}
# Who allowed a tool, until an import becomes a draft. The file doesn't have it.
NOBODY: Final = {"allowedBy": "import", "allowedAt": "2000-01-01T00:00:00Z"}
# What a file leaves out of the graph.
REST: Final = {"schemaVersion": "2.6.0", "layout": EMPTY_LAYOUT}

Fingerprint = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{16}$")]
Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]


class FileRefused(Exception):
    """Why a file can't be read: `file_damaged`, `file_newer` or `configuration_too_large`."""


class ToolValues(ConfigurationModel):
    address: Fingerprint


class ServerValues(ToolValues):
    sign_in: Fingerprint = Field(alias="signIn")


class EnvironmentValues(ConfigurationModel):
    tools: dict[Identifier, ToolValues]
    mcp_connections: dict[Identifier, ServerValues] = Field(alias="mcpConnections")


class VersionFile(ConfigurationModel):
    format_version: Annotated[int, Field(ge=FORMAT, le=FORMAT)] = Field(alias="formatVersion")
    environment: Environment
    revision_number: RevisionNumber = Field(alias="revisionNumber")
    release_note: list[str] | None = Field(
        default=None, alias="releaseNote", exclude_if=lambda value: value is None
    )
    configuration: dict[str, JsonValue]
    environment_values: EnvironmentValues = Field(alias="environmentValues")
    checksum: Digest


class DraftOrigin(ConfigurationModel):
    """Which file a draft came from, without the content."""

    environment: Environment
    revision_number: RevisionNumber = Field(alias="revisionNumber")
    # Absent for a file that was changed by hand, because its content was never published.
    content: Digest | None = Field(default=None, exclude_if=lambda value: value is None)
    note: str | None = Field(default=None, exclude_if=lambda value: value is None)
    run: RunAddress | None = Field(default=None, exclude_if=lambda value: value is None)

    def version(self, graph: Document) -> VersionOrigin:
        """The origin of a version with this content."""
        return VersionOrigin(
            environment=self.environment,
            revisionNumber=self.revision_number,
            changed=self.content != portable_digest(portable(graph)),
            run=self.run,
        )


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


def from_console(content: Document) -> set[str]:
    """The servers from the console. Their items have no value that belongs to one environment."""
    return {server["connectionId"] for server in console_servers(content)}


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
    for server in console_servers(content):
        for action in server["reviewedCapabilityCatalog"]:
            allowed = action["allowed"]
            action["allowed"] = {key: allowed[key] for key in allowed if key not in NOBODY}
    return content


def portable_digest(content: Document) -> str:
    return digest(with_texts(content, split))


def written(revision: Document, environment: str) -> bytes:
    graph = {key: revision[key] for key in revision.keys() & GRAPH_FIELDS}
    console = from_console(graph)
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
                if row[SERVER[collection]] not in console
            }
            for collection, fields in VALUES.items()
        },
    }
    file["checksum"] = digest(file)
    VersionFile.model_validate(file)
    return (json.dumps(file, ensure_ascii=False, indent=2) + "\n").encode()


def joined(lines: object) -> str:
    if not isinstance(lines, list) or not lines or any("\n" in line for line in lines):
        raise ValueError("invalid_lines")
    return "\n".join(lines)


def unique(pairs: list[tuple[str, Any]]) -> Document:
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate_json_property")
    return dict(pairs)


def read(data: bytes) -> tuple[Document, set[str]]:
    """The file with whole texts and `changed`, and the servers with a field from later."""
    if len(data) > FILE_LIMIT:
        raise FileRefused("configuration_too_large")
    try:
        file = json.loads(data.decode(), object_pairs_hook=unique)
        if type(file["formatVersion"]) is int and file["formatVersion"] > FORMAT:
            raise FileRefused("file_newer")
        VersionFile.model_validate(file)
        changed = file.pop("checksum") != digest(file)
        note = joined(file["releaseNote"]) if "releaseNote" in file else ""
        plain = note == plain_note(note) and not UNSTORABLE.search(note)
        if not plain or len(note) > NOTE_LIMIT or (not note and "releaseNote" in file):
            raise ValueError("invalid_note")
        if any(file["configuration"][collection] == {} for collection in COLLECTIONS):
            raise ValueError("invalid_collection")
        content = with_texts(file["configuration"], joined)
        known = {field.alias or name for name, field in MCPConnection.model_fields.items()}
        later = {row["connectionId"] for row in content["mcpConnections"] if row.keys() - known}
        content["mcpConnections"] = [
            {key: row[key] for key in row.keys() & known} for row in content["mcpConnections"]
        ]
        # The model needs these values. One that the file has already is a duplicate.
        console = from_console(content)
        for server in console_servers(content):
            if server["address"] is None:
                raise ValueError("invalid_address")
            for action in server["reviewedCapabilityCatalog"]:
                action["allowed"] = unique([*action["allowed"].items(), *NOBODY.items()])
        for collection, fields in VALUES.items():
            rows, identifier = content[collection], COLLECTIONS[collection][1]
            valued = {row[identifier] for row in rows if row[SERVER[collection]] not in console}
            if valued != file["environmentValues"][collection].keys():
                raise ValueError("invalid_values")
            unset = dict.fromkeys(fields.values(), "unset")
            for position, row in enumerate(rows):
                own = dict.fromkeys(unset) | {fields["address"]: row[SERVER[collection]]}
                values = unset if row[identifier] in valued else own
                rows[position] = unique([*row.items(), *values.items()])
        if len(encoded(content)) > SNAPSHOT_LIMIT:
            raise FileRefused("configuration_too_large")
        content = portable(unique([*content.items(), *REST.items()]))
        targets(content)
    except AttributeError, KeyError, RecursionError, TypeError, ValueError:
        raise FileRefused("file_damaged") from None
    return file | {"releaseNote": note, "configuration": content, "changed": changed}, later


def fit_voices(content: Document, live: Document, validator: ConfigurationValidator) -> list[str]:
    """Keep live's voice or language where the file has one that isn't offered here; name it."""
    settings, current = (graph.get("conversationSettings") or {} for graph in (content, live))
    voices, current_voices = (row.get("languageVoices") or {} for row in (settings, current))
    limits = validator.conversation_limits()
    offered = limits.voices if limits else {}
    missing = []
    for own, here, key, what, choices in (
        (settings, current, "voice", 'voice "{}"', set(offered)),
        (settings, current, "expectedLanguage", 'language "{}"', set(offered.values())),
        *(
            (voices, current_voices, key, f'voice "{{}}" for {key}', known)
            for key in list(voices)
            for known in [{voice for voice, language in offered.items() if language == key}]
        ),
    ):
        value = own.get(key)
        if not value or value == here.get(key):
            continue
        if limits is None:
            raise RuntimeError("conversation_limits_unavailable")
        if value not in choices:
            missing.append(
                f"The {what.format(value)} in Channels isn't offered here. "
                "The setting of this environment stays."
            )
            del own[key]
            if key in here:
                own[key] = here[key]
    if not voices:
        settings.pop("languageVoices", None)
    return missing


def fitted(
    file: Document, later: set[str], live: Document, validator: ConfigurationValidator
) -> tuple[Document, list[str], list[str]]:
    """The graph for this environment, what is missing here, and which values differ.

    Addresses and sign-ins come from live or else from the approved entry, never from the file. A
    server from the console comes from the file, if such servers are allowed here.
    """
    content, reviewed = copy.deepcopy(file["configuration"]), validator.reviewed
    approved = {"tools": reviewed.tools, "mcpConnections": reviewed.connections}
    known = {
        name: {row[COLLECTIONS[name][1]]: row for row in (*rows, *live[name])}
        for name, rows in approved.items()
    }
    catalogs = {
        row["connectionId"]: row["reviewedCapabilityCatalog"] for row in approved["mcpConnections"]
    }
    missing: dict[str, list[str]] = {}  # with the agents that use it
    differs: list[str] = []
    # The name and the remaining actions of each server and tool that stays.
    servers: dict[str, tuple[str, list[str]]] = {}
    tools: dict[str, tuple[str, list[str]]] = {}
    # A server that is missing, and a tool that is missing with its server.
    absent: dict[str, str] = {}
    gone: dict[str, list[str]] = {}

    def fits(collection: str, row: Document, what: str) -> bool:
        identifier = row[COLLECTIONS[collection][1]]
        own = known[collection].get(identifier)
        if own is None:
            return False
        row |= {field: own.get(field) for field in VALUES[collection].values()}
        if collection == "tools":
            permitted = reviewed.permits_tool(ToolDefinition.model_validate(row))
        else:
            permitted = reviewed.permits_connection(MCPConnection.model_validate(row))
        if not permitted or row[VALUES[collection]["address"]] not in validator.destinations:
            return False
        values = file["environmentValues"][collection][identifier]
        differs.extend(
            f"The {WORDS[name]} of the {what} differs. This environment's is used."
            for name, field in VALUES[collection].items()
            if fingerprint(row[field]) != values[name]
        )
        return True

    console = from_console(content) - later if validator.console_servers else set()
    for row in list(content["mcpConnections"]):
        identifier, what = row["connectionId"], f'MCP server "{row["name"]}"'
        catalog, offered = row["reviewedCapabilityCatalog"], catalogs.get(identifier, [])
        if identifier in console:
            row["approvedEndpointRef"] = identifier
            servers[identifier] = row["name"], [item["actionName"] for item in catalog]
            continue
        row["reviewedCapabilityCatalog"] = [item for item in catalog if item in offered]
        if identifier in later or not fits("mcpConnections", row, what):
            missing[what], absent[identifier] = [], what
            content["mcpConnections"].remove(row)
            continue
        names = [item["actionName"] for item in row["reviewedCapabilityCatalog"]]
        servers[identifier] = row["name"], names
        for item in catalog:
            if item["actionName"] not in names:
                missing[f'action "{item["actionName"]}" of "{row["name"]}"'] = []
    for row in list(content["tools"]):
        identifier, what, server = row["toolId"], f'tool "{row["name"]}"', row["mcpConnectionId"]
        if server in console:
            row["approvedDestinationRef"] = server
            tools[identifier] = servers[server]
        elif (server is None or server in servers) and fits("tools", row, what):
            tools[identifier] = servers.get(server) or (row["name"], reviewed.actions(identifier))
        else:
            missing[what], gone[identifier] = [], [what, *filter(None, [absent.get(server)])]
            content["tools"].remove(row)
    for agent in content["agents"]:
        uses, agent["capabilityAssignments"] = agent["capabilityAssignments"], []
        for use in uses:
            tool, wanted = use["toolId"], use["permittedActionNames"]
            # A tool that the file itself doesn't have stays, and the check of a publish finds it.
            name, allowed = tools.get(tool, ("", [] if tool in gone else wanted))
            for action in wanted:
                if action not in allowed:
                    for what in gone.get(tool, [f'action "{action}" of "{name}"']):
                        missing.setdefault(what, []).append(agent["name"])
            if kept := [action for action in wanted if action in allowed]:
                agent["capabilityAssignments"].append(use | {"permittedActionNames": kept})
    sentences = [
        f"The {what} isn't approved here."
        + (f" Used by {', '.join(dict.fromkeys(agents))}." if agents else "")
        for what, agents in missing.items()
    ]
    sentences += fit_voices(content, live, validator)
    stamp_allowed(content, [live], *NOBODY.values())
    for connection in console_servers(content):
        unstated = [
            action["actionName"]
            for action in connection["reviewedCapabilityCatalog"]
            if NOBODY.items() <= action["allowed"].items() and "readOnly" not in action["allowed"]
        ]
        if unstated:
            sentences.append(
                f'The MCP server "{connection["name"]}" doesn\'t say whether these tools '
                f"only read: {', '.join(unstated)}. Check that before you use this version."
            )
    graph = content | REST | {"schemaVersion": live["schemaVersion"]}
    return reconcile(live, graph, live)[0], sentences, differs
