"""The tools of one agent as the Tools tab shows them: name, connection, state and actions.

The state combines the draft with the permission record and follows the rules of
`CapabilityPolicy`, which decides each call: "Reviewed" means that no permitted action is refused
for another reason than its input. A test compares both for every combination of problems. It is
pure: no I/O, and nothing here allows a call.
"""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

from management_app.models.capabilities import (
    ApprovedCapabilities,
    CapabilityAssignment,
    MCPConnection,
    ToolDefinition,
)
from management_app.services.configuration_validation import invalid_schema

UNKNOWN: Final = "State unknown"
BLOCKED: Final = "Blocked"
NOT_REVIEWED: Final = "Not reviewed"
OFF: Final = "Off"
REVIEWED: Final = "Reviewed"

Document = dict[str, Any]


@dataclass(frozen=True, slots=True)
class Blocks:
    """What the permission record blocks for one agent; actions are (tool, action) pairs."""

    tools: frozenset[str] = frozenset()
    connections: frozenset[str] = frozenset()
    actions: frozenset[tuple[str, str]] = frozenset()


def _find(items: Iterable[Document], key: str, identifier: str | None) -> Document | None:
    return next((item for item in items if item[key] == identifier), None)


def shown_name(items: Iterable[Document], key: str, identifier: str) -> str:
    """The name of a tool or connection, or its identifier when it is missing."""
    item = _find(items, key, identifier)
    return str(item["name"]) if item is not None else identifier


def choosable_actions(
    reviewed: ApprovedCapabilities, tool_id: str, connection: Mapping[str, Any] | None
) -> list[str]:
    """The reviewed actions that the configured connection lists; none without a review."""
    try:
        actions = reviewed.actions(tool_id)
    except ValueError:
        return []
    if connection is None:
        return actions
    declared = {item["actionName"] for item in connection["reviewedCapabilityCatalog"]}
    return [action for action in actions if action in declared]


def is_on(tool: Mapping[str, Any] | None, connection: Mapping[str, Any] | None) -> bool:
    """Whether the configured tool and the connection it needs are both turned on."""
    if tool is None or not tool["enabled"]:
        return False
    return tool["mcpConnectionId"] is None or bool(connection and connection["enabled"])


def _matches_review(
    assignment: Document,
    tool: Document,
    connection: Document | None,
    reviewed: ApprovedCapabilities,
    destinations: Collection[str],
) -> bool:
    """Whether the runtime accepts the definitions, actions, schemas, output and destination."""
    try:
        grant = CapabilityAssignment.model_validate(assignment)
        definition = ToolDefinition.model_validate(tool)
        permitted = set(grant.permitted_action_names)
        schemas = [definition.input_schema, grant.allowed_input_constraints]
        destination = definition.approved_destination_ref
        outputs = [set(definition.output_allowlist)]
        if not reviewed.permits_tool(definition) or not permitted <= set(
            reviewed.actions(definition.tool_id)
        ):
            return False
        if definition.mcp_connection_id is not None:
            link = MCPConnection.model_validate(connection)
            actions = {item.action_name: item for item in link.reviewed_capability_catalog}
            if not reviewed.permits_connection(link) or not permitted <= set(actions):
                return False
            destination = link.approved_endpoint_ref
            schemas += [actions[name].input_schema for name in permitted]
            outputs = [outputs[0] & set(actions[name].output_allowlist) for name in permitted]
        return (
            destination in destinations
            and all(outputs)
            and not any(invalid_schema(schema) for schema in schemas)
        )
    except ValueError, KeyError, TypeError, RecursionError:
        return False


def _state(
    assignment: Document,
    tool: Document | None,
    connection: Document | None,
    *,
    reviewed: ApprovedCapabilities,
    destinations: Collection[str],
    blocks: Blocks | None,
) -> tuple[str, str]:
    """The first state that applies, and a sentence that says why."""
    if blocks is None:
        return UNKNOWN, "The permission record can't be read, so its calls may be refused."
    tool_id = assignment["toolId"]
    connection_id = tool["mcpConnectionId"] if tool is not None else None
    if tool_id in blocks.tools:
        return BLOCKED, "Calls are refused because the tool is blocked."
    if connection_id in blocks.connections:
        return BLOCKED, "Calls are refused because the connection is blocked."
    refused = [
        name for name in assignment["permittedActionNames"] if (tool_id, name) in blocks.actions
    ]
    if refused:
        return BLOCKED, "Calls are refused for a blocked action: " + ", ".join(refused) + "."
    if tool is None or not _matches_review(assignment, tool, connection, reviewed, destinations):
        return (
            NOT_REVIEWED,
            "The tool, its constraints or its destination don't pass the runtime's checks. "
            "Calls are refused.",
        )
    if not tool["enabled"]:
        return OFF, "The tool is turned off."
    if connection is not None and not connection["enabled"]:
        return OFF, "The connection is turned off."
    return REVIEWED, ""


def rows(
    graph: Document,
    agent_id: str,
    *,
    reviewed: ApprovedCapabilities,
    destinations: Collection[str],
    blocks: Blocks | None,
    published: Collection[str],
) -> list[Document]:
    """One row for each tool of the agent, in the order of the draft."""
    agent = _find(graph["agents"], "agentId", agent_id)
    assignments: Sequence[Document] = agent["capabilityAssignments"] if agent is not None else ()
    result = []
    for assignment in assignments:
        tool_id = assignment["toolId"]
        tool = _find(graph["tools"], "toolId", tool_id)
        connection_id = tool["mcpConnectionId"] if tool is not None else None
        connection = _find(graph["mcpConnections"], "connectionId", connection_id)
        state, detail = _state(
            assignment,
            tool,
            connection,
            reviewed=reviewed,
            destinations=destinations,
            blocks=blocks,
        )
        choosable = choosable_actions(reviewed, tool_id, connection)
        permitted = assignment["permittedActionNames"]
        blocked = blocks.actions if blocks is not None else frozenset()
        result.append(
            {
                "id": tool_id,
                "name": shown_name(graph["tools"], "toolId", tool_id),
                "connection": shown_name(graph["mcpConnections"], "connectionId", connection_id)
                if connection_id is not None
                else "",
                "state": state,
                "detail": detail,
                "available": is_on(tool, connection),
                "published": tool_id in published,
                "actions": [
                    {
                        "name": name,
                        "permitted": name in permitted,
                        "blocked": (tool_id, name) in blocked,
                        "reviewed": name in choosable,
                    }
                    for name in [*choosable, *(item for item in permitted if item not in choosable)]
                ],
            }
        )
    return result
