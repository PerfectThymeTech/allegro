"""Declarative public read-only capability configuration, never executable grants.

The models describe tools, MCP connections and per-agent assignments as strict, frozen, bounded
data that rejects unknown fields and hides submitted values from errors. `ApprovedCapabilities`
is the server-side reviewed catalog: it is built only from trusted input (never from a manager's
submitted graph), checks sizes, duplicates, credential references and that every tool's
connection exists, and then answers whether a tool or connection a manager submits is allowed.
Only public, read-only actions are expressible. A server that an editor added in the console has an
address instead of a credential, and each of its tools says who allowed it; `including` adds these
servers of one version to the reviewed catalog.
"""

import hashlib
import json
import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints, TypeAdapter

Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]


class ConfigurationModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, populate_by_name=True, hide_input_in_errors=True
    )


# The fields of every result of a tool from the console.
RESULT_FIELDS = ("result", "note")
SERVER_TOOL_LIMIT = 128
TOOL_INPUT_LIMIT = 16 * 1024
TOOL_DESCRIPTION_LIMIT = 4096
RESULT_LENGTH, RESULT_BYTES = 16_000, 48 * 1024


# One spelling for each host: small ASCII labels, and a last label that can't be a number.
HOST = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]")


def public_destination(value: str) -> str:
    """Return the address unchanged if it is the one spelling of a public HTTPS address."""
    host, _, path = value.removeprefix("https://").partition("/")
    if (
        not value.startswith("https://")
        or len(host) > 253
        or not HOST.fullmatch(host)
        or host.endswith((".localhost", ".local", ".internal"))
        or any(character in "?#\\" or not "!" <= character <= "~" for character in path)
        or any(part.lower().replace("%2e", ".") in {".", ".."} for part in path.split("/"))
    ):
        raise ValueError("invalid_capability_destination")
    return value


def _absent(value: object) -> bool:
    return value is None


class CapabilityAssignment(ConfigurationModel):
    agent_id: Identifier = Field(alias="agentId")
    tool_id: Identifier = Field(alias="toolId")
    permitted_action_names: list[Name] = Field(alias="permittedActionNames", min_length=1)
    allowed_input_constraints: dict[str, JsonValue] = Field(alias="allowedInputConstraints")


class AllowedTool(ConfigurationModel):
    """What an editor allowed (schema 2.7.0): the text on the server, its mark, who and when."""

    description: str = Field(max_length=TOOL_DESCRIPTION_LIMIT)
    read_only: Literal[True] | None = Field(default=None, alias="readOnly", exclude_if=_absent)
    allowed_by: Identifier = Field(alias="allowedBy")
    allowed_at: str = Field(alias="allowedAt", pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


class ReviewedCapability(ConfigurationModel):
    action_name: Name = Field(alias="actionName")
    input_schema: dict[str, JsonValue] = Field(alias="inputSchema")
    output_allowlist: list[Name] = Field(alias="outputAllowlist", min_length=1)
    effect: Literal["read_only"]
    classification: Literal["public"]
    allowed: AllowedTool | None = Field(default=None, exclude_if=_absent)


class ToolDefinition(ConfigurationModel):
    tool_id: Identifier = Field(alias="toolId")
    name: Name
    description: str
    schema_version: Literal["1.0.0"] = Field(alias="schemaVersion")
    input_schema: dict[str, JsonValue] = Field(alias="inputSchema")
    output_allowlist: list[Name] = Field(alias="outputAllowlist", min_length=1)
    enabled: bool
    approved_destination_ref: Identifier = Field(alias="approvedDestinationRef")
    mcp_connection_id: Identifier | None = Field(default=None, alias="mcpConnectionId")
    effect: Literal["read_only"]
    classification: Literal["public"]


class MCPConnection(ConfigurationModel):
    connection_id: Identifier = Field(alias="connectionId")
    name: Name
    approved_endpoint_ref: Identifier = Field(alias="approvedEndpointRef")
    enabled: bool
    # Either a credential from the reviewed catalog or, for a server from the console, an address.
    credential_ref: str | None = Field(default=None, alias="credentialRef", exclude_if=_absent)
    address: str | None = Field(default=None, max_length=2048, exclude_if=_absent)
    reviewed_capability_catalog: list[ReviewedCapability] = Field(alias="reviewedCapabilityCatalog")


def server_identifier(address: str) -> str:
    return "mcp-" + hashlib.sha256(address.encode()).hexdigest()[:32]


def tool_identifier(address: str, name: str) -> str:
    return "mcp-tool-" + hashlib.sha256(f"{address}\n{name}".encode()).hexdigest()[:32]


def allowed_action(
    name: str, input_schema: dict[str, Any], allowed: dict[str, Any]
) -> dict[str, Any]:
    return {
        "actionName": name,
        "inputSchema": input_schema,
        "outputAllowlist": list(RESULT_FIELDS),
        "effect": "read_only",
        "classification": "public",
        "allowed": allowed,
    }


def allowed_offer(action: Mapping[str, Any]) -> dict[str, Any]:
    """An allowed tool in the form in which a server offers one, so that both can be compared."""
    allowed = action["allowed"]
    return {
        "name": action["actionName"],
        "description": allowed["description"],
        "inputSchema": action["inputSchema"],
        "mark": "reads" if allowed.get("readOnly") else "unknown",
    }


# Shown as a code, because an editor can't see them but a model reads them.
UNSEEN = re.compile(
    "[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u2800\u3164\ufe00-\ufe0f\uffa0\U000e0000-\U000e0fff]"
)


def shown(text: str) -> str:
    return "".join(
        char
        if char == "\n" or (char.isprintable() and not UNSEEN.match(char))
        else f"\\u{{{ord(char):x}}}"
        for char in text
    )


def hides_names(tool: str, input_schema: Mapping[str, Any]) -> bool:
    """Whether the name of a tool or of one of its inputs has a character that nobody can see."""
    properties = input_schema.get("properties")
    names = "".join((tool, *(properties if isinstance(properties, dict) else ())))
    return shown(names) != names


def same_offer(first: object, second: object) -> bool:
    """Whether both are equal. For Python alone, `True` is 1 and `False` is 0."""
    if isinstance(first, dict) and isinstance(second, dict):
        return first.keys() == second.keys() and all(
            same_offer(value, second[key]) for key, value in first.items()
        )
    if isinstance(first, list) and isinstance(second, list):
        return len(first) == len(second) and all(
            same_offer(*pair) for pair in zip(first, second, strict=True)
        )
    return isinstance(first, bool) == isinstance(second, bool) and first == second


def console_tool(connection: Mapping[str, Any], action: Mapping[str, Any]) -> dict[str, Any]:
    """The tool for one allowed action; its inputs are checked against those of the action."""
    name = action["actionName"]
    return {
        "toolId": tool_identifier(connection["address"], name),
        "name": name,
        "description": action["allowed"]["description"],
        "schemaVersion": "1.0.0",
        "inputSchema": {"type": "object"},
        "outputAllowlist": list(RESULT_FIELDS),
        "enabled": True,
        "approvedDestinationRef": connection["connectionId"],
        "mcpConnectionId": connection["connectionId"],
        "effect": "read_only",
        "classification": "public",
    }


def _items(holder: object, name: str) -> list[Any]:
    value = holder.get(name) if isinstance(holder, dict) else None
    return value if isinstance(value, list) else []


def console_servers(version: object) -> list[dict[str, Any]]:
    """The servers with an address in a version that may be malformed."""
    rows = _items(version, "mcpConnections")
    return [row for row in rows if isinstance(row, dict) and "address" in row]


def _allowed_tools(version: object) -> Iterator[tuple[str, dict[str, Any]]]:
    """Each allowed tool of a version that may be malformed: what was allowed, and its record."""
    for connection in _items(version, "mcpConnections"):
        for action in _items(connection, "reviewedCapabilityCatalog"):
            allowed = action.get("allowed") if isinstance(action, dict) else None
            if isinstance(allowed, dict):
                content = action | {"allowed": allowed | {"allowedBy": "", "allowedAt": ""}}
                yield json.dumps([connection.get("address"), content], sort_keys=True), allowed


def stamp_allowed(
    graph: object, earlier: Iterable[object], editor: str, now: str | None = None
) -> None:
    """Record who allowed each tool and when; one that is the same as before keeps its record."""
    known = {key: allowed for version in earlier for key, allowed in _allowed_tools(version)}
    now = now or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    for key, allowed in _allowed_tools(graph):
        before = known.get(key, {"allowedBy": editor, "allowedAt": now})
        allowed |= {name: before[name] for name in ("allowedBy", "allowedAt")}


def console_server_issue(connection: MCPConnection) -> str | None:
    """The rule that a server from the console breaks, if any."""
    try:
        address = public_destination(connection.address or "")
    except ValueError:
        return "public_address"
    catalog = connection.reviewed_capability_catalog
    valid = (
        connection.credential_ref is None
        and connection.connection_id == server_identifier(address)
        and connection.approved_endpoint_ref == connection.connection_id
        and 0 < len(catalog) <= SERVER_TOOL_LIMIT
        and all(
            item.allowed is not None
            and item.output_allowlist == list(RESULT_FIELDS)
            and not hides_names(item.action_name, item.input_schema)
            and len(json.dumps(item.input_schema, ensure_ascii=False).encode()) <= TOOL_INPUT_LIMIT
            for item in catalog
        )
    )
    return None if valid else "console_server"


@dataclass(frozen=True, slots=True)
class ApprovedCapabilities:
    """Trusted server review input, never constructed from a manager's submitted graph."""

    _tools: bytes = field(default=b"[]", repr=False)
    _connections: bytes = field(default=b"[]", repr=False)
    _direct_actions: bytes = field(default=b"{}", repr=False)
    credential_refs: tuple[str, ...] = ()

    @classmethod
    def from_reviewed(
        cls,
        graph: dict[str, Any],
        *,
        direct_actions: Mapping[str, Sequence[str]] | None = None,
        credential_refs: Sequence[str] | None = None,
    ) -> Self:
        tools = [
            ToolDefinition.model_validate(item).model_dump(mode="json", by_alias=True)
            for item in graph.get("tools", [])
        ]
        connections = [
            MCPConnection.model_validate(item).model_dump(mode="json", by_alias=True)
            for item in graph.get("mcpConnections", [])
        ]
        if any("address" in row or "credentialRef" not in row for row in connections):
            raise ValueError("unreviewed_capability")
        if len(tools) > 256 or len(connections) > 128:
            raise ValueError("reviewed_catalog_too_large")
        for rows, key in ((tools, "toolId"), (connections, "connectionId")):
            if len({row[key] for row in rows}) != len(rows):
                raise ValueError("duplicate_reviewed_capability")
        connection_ids = {row["connectionId"] for row in connections}
        if any(
            tool["mcpConnectionId"] is not None and tool["mcpConnectionId"] not in connection_ids
            for tool in tools
        ):
            raise ValueError("unreviewed_capability")
        refs = tuple(
            sorted(
                set(
                    credential_refs
                    if credential_refs is not None
                    else [row["credentialRef"] for row in connections]
                )
            )
        )
        if any(not re.fullmatch(r"secret://[a-z][a-z0-9-]{2,62}", ref) for ref in refs):
            raise ValueError("invalid_reviewed_credential_reference")
        if any(row["credentialRef"] not in refs for row in connections):
            raise ValueError("unreviewed_credential_reference")
        direct = {
            key: TypeAdapter(list[Name]).validate_python(list(values))
            for key, values in (direct_actions or {}).items()
        }
        direct_ids = {tool["toolId"] for tool in tools if tool["mcpConnectionId"] is None}
        if not direct.keys() <= direct_ids or any(
            len(values) != len(set(values)) for values in direct.values()
        ):
            raise ValueError("unreviewed_capability")
        documents = [
            json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
            for value in (tools, connections, direct)
        ]
        if sum(map(len, documents)) > 512 * 1024:
            raise ValueError("reviewed_catalog_too_large")
        return cls(documents[0], documents[1], documents[2], refs)

    def including(self, graph: Mapping[str, Any]) -> Self:
        """This list plus the servers from the console of a version that follow every rule."""
        tools, connections = self.tools, self.connections
        actions: dict[str, list[str]] = json.loads(self._direct_actions)
        for connection in graph.get("mcpConnections", []):
            if (
                "address" not in connection
                # The name decides nothing and can be empty while an editor types.
                or console_server_issue(MCPConnection.model_validate(connection | {"name": "-"}))
                is not None
            ):
                continue
            connections.append(connection)
            for action in connection["reviewedCapabilityCatalog"]:
                tool = console_tool(connection, action)
                tools.append(tool)
                actions[tool["toolId"]] = [action["actionName"]]
        documents = [json.dumps(value).encode() for value in (tools, connections, actions)]
        return replace(
            self, _tools=documents[0], _connections=documents[1], _direct_actions=documents[2]
        )

    @property
    def tools(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = json.loads(self._tools)
        return rows

    @property
    def connections(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = json.loads(self._connections)
        return rows

    def tool(self, identifier: str) -> dict[str, Any]:
        for item in self.tools:
            if item["toolId"] == identifier:
                return item
        raise ValueError("unreviewed_capability")

    def connection(self, identifier: str) -> dict[str, Any]:
        for item in self.connections:
            if item["connectionId"] == identifier:
                return item
        raise ValueError("unreviewed_capability")

    def actions(self, tool_id: str) -> list[str]:
        tool = self.tool(tool_id)
        direct: dict[str, list[str]] = json.loads(self._direct_actions)
        if tool["mcpConnectionId"] is not None and tool_id not in direct:
            connection = self.connection(tool["mcpConnectionId"])
            return [item["actionName"] for item in connection["reviewedCapabilityCatalog"]]
        return list(direct.get(tool_id, []))

    def permits_tool(self, tool: ToolDefinition) -> bool:
        try:
            approved = self.tool(tool.tool_id)
        except ValueError:
            return False
        submitted = tool.model_dump(mode="json", by_alias=True)
        return all(
            submitted[key] == value
            for key, value in approved.items()
            if key not in {"name", "description", "enabled"}
        )

    def permits_connection(self, connection: MCPConnection) -> bool:
        try:
            approved = self.connection(connection.connection_id)
        except ValueError:
            return False
        submitted = connection.model_dump(mode="json", by_alias=True)
        return (
            submitted.get("address") == approved.get("address")
            and (
                connection.address is not None or connection.credential_ref in self.credential_refs
            )
            and all(
                item in approved["reviewedCapabilityCatalog"]
                for item in submitted["reviewedCapabilityCatalog"]
            )
            and all(
                submitted[key] == value
                for key, value in approved.items()
                if key not in {"name", "enabled", "credentialRef", "reviewedCapabilityCatalog"}
            )
        )
