"""The Tools tab: the state of a row against the rules a call uses, and the edits it offers."""

import copy
import itertools
from datetime import UTC, datetime, timedelta

import pytest

REF = "fixture-public-endpoint"
DESTINATIONS = {REF: "https://public.example.invalid/rpc"}
INVALID = {"type": "no-such-type"}


def two_actions(graph):
    """The fixture tool with a second reviewed action, both permitted."""
    graph = copy.deepcopy(graph)
    catalog = graph["mcpConnections"][0]["reviewedCapabilityCatalog"]
    catalog.append({**copy.deepcopy(catalog[0]), "actionName": "search"})
    assignment(graph)["permittedActionNames"] = ["lookup", "search"]
    return graph


def assignment(graph):
    return graph["agents"][3]["capabilityAssignments"][0]


def rows(graph, reviewed, blocks, destinations=frozenset({REF}), published=None):
    from management_app.services import agent_tools

    return agent_tools.rows(
        graph,
        "agent-alpha",
        reviewed=reviewed,
        destinations=destinations,
        blocks=blocks,
        published=published or set(),
    )


def blocks(*, tool=False, connection=False, action=False):
    from management_app.services.agent_tools import Blocks

    return Blocks(
        tools=frozenset({"tool-public"} if tool else ()),
        connections=frozenset({"connection-one"} if connection else ()),
        actions=frozenset({("tool-public", "search")} if action else ()),
    )


def call_allowed(policy, graph, blocked):
    """Whether the runtime's own policy refuses none of the permitted actions."""
    from management_app.models.permissions import CapabilityAttempt, PermissionAuthority

    authority = PermissionAuthority.model_validate(
        {
            "policyVersion": 1,
            "admissionSequence": 0,
            "disabledToolIds": sorted(blocked.tools),
            "disabledConnectionIds": sorted(blocked.connections),
            "revokedAssignments": [
                {"agentId": "agent-alpha", "toolId": tool, "actionName": action}
                for tool, action in blocked.actions
            ],
            "updatedAt": datetime.now(UTC),
            "updatedBy": "manager-fixture",
        }
    )
    revision = {"id": "revision-fixture", **graph}
    for action in assignment(graph)["permittedActionNames"]:
        attempt = CapabilityAttempt.model_validate(
            {
                "requestId": "request-fixture",
                "sessionId": "session-fixture",
                "agentId": "agent-alpha",
                "agentEpoch": 1,
                "pinnedRevisionId": "revision-fixture",
                "toolId": "tool-public",
                "actionId": action,
                "inputs": {},
                "deadlineAt": datetime.now(UTC) + timedelta(seconds=10),
            }
        )
        try:
            policy.authorize(attempt, pinned=revision, current=revision, authority=authority)
        except Exception:
            return False
    return True


@pytest.mark.parametrize("flaw", ["", "output", "tool schema", "action schema"])
def test_a_row_is_reviewed_exactly_when_the_runtime_allows_its_calls(capability_graph, flaw):
    from management_app.models.capabilities import ApprovedCapabilities
    from management_app.services.capability_policy import CapabilityPolicy

    base = two_actions(capability_graph)
    if flaw == "output":
        base["mcpConnections"][0]["reviewedCapabilityCatalog"][1]["outputAllowlist"] = ["other"]
    elif flaw == "tool schema":
        base["tools"][0]["inputSchema"] = INVALID
    elif flaw == "action schema":
        base["mcpConnections"][0]["reviewedCapabilityCatalog"][1]["inputSchema"] = INVALID
    reviewed = ApprovedCapabilities.from_reviewed(base)
    policies = {
        known: CapabilityPolicy(reviewed=reviewed, destinations=DESTINATIONS if known else {})
        for known in (True, False)
    }
    kinds = ("", "off", "changed", "missing")
    for tool, connection in itertools.product(kinds, kinds):
        for unreviewed, invalid, known, *blocked in itertools.product((False, True), repeat=6):
            graph = copy.deepcopy(base)
            if unreviewed:
                assignment(graph)["permittedActionNames"].append("gone")
            if invalid:
                assignment(graph)["allowedInputConstraints"] = INVALID
            for name, kind in (("tools", tool), ("mcpConnections", connection)):
                if kind == "off":
                    graph[name][0]["enabled"] = False
                elif kind == "missing":
                    graph[name] = []
            if tool == "changed":
                graph["tools"][0]["outputAllowlist"].append("more")
            if connection == "changed":
                changed = graph["mcpConnections"][0]["reviewedCapabilityCatalog"][0]
                changed["inputSchema"] = {"type": "object", "title": "Changed"}
            on_tool, on_connection, on_action = blocked
            blocked = blocks(tool=on_tool, connection=on_connection, action=on_action)
            broken = {"changed", "missing"} & {tool, connection}
            if on_tool or on_action or (on_connection and tool != "missing"):
                expected = "Blocked"
            elif broken or unreviewed or invalid or not known or flaw:
                expected = "Not reviewed"
            elif "off" in {tool, connection}:
                expected = "Off"
            else:
                expected = "Reviewed"
            destinations = frozenset({REF} if known else ())
            [row] = rows(graph, reviewed, blocked, destinations)
            case = (tool, connection, unreviewed, invalid, known, blocked)
            assert row["state"] == expected, case
            allowed = call_allowed(policies[known], graph, blocked)
            assert (row["state"] == "Reviewed") is allowed, case


@pytest.mark.parametrize("constraints", [{"type": "string"}, {"$ref": "#/$defs/nowhere"}])
def test_constraints_that_no_input_meets_can_show_reviewed(capability_graph, constraints):
    from management_app.models.capabilities import ApprovedCapabilities
    from management_app.services.capability_policy import CapabilityPolicy

    graph = copy.deepcopy(capability_graph)
    assignment(graph)["allowedInputConstraints"] = constraints
    reviewed = ApprovedCapabilities.from_reviewed(capability_graph)
    [row] = rows(graph, reviewed, blocks())
    assert row["state"] == "Reviewed"
    policy = CapabilityPolicy(reviewed=reviewed, destinations=DESTINATIONS)
    assert not call_allowed(policy, graph, blocks())


def test_unreadable_blocks_make_every_state_unknown(capability_graph):
    from management_app.models.capabilities import ApprovedCapabilities

    reviewed = ApprovedCapabilities.from_reviewed(capability_graph)
    for enabled in (True, False):
        capability_graph["tools"][0]["enabled"] = enabled
        [row] = rows(capability_graph, reviewed, None)
        assert row["state"] == "State unknown"
        assert not any(action["blocked"] for action in row["actions"])


def test_a_tool_without_a_connection_uses_its_own_destination_and_actions(capability_graph):
    from management_app.models.capabilities import ApprovedCapabilities
    from management_app.services.capability_policy import CapabilityPolicy

    graph = copy.deepcopy(capability_graph)
    graph["tools"][0]["mcpConnectionId"] = None
    graph["mcpConnections"] = []
    reviewed = ApprovedCapabilities.from_reviewed(
        graph, direct_actions={"tool-public": ["lookup", "search"]}
    )
    policy = CapabilityPolicy(reviewed=reviewed, destinations=DESTINATIONS)
    [row] = rows(graph, reviewed, blocks(connection=True))
    assert (row["state"], row["connection"]) == ("Reviewed", "")
    assert [action["name"] for action in row["actions"]] == ["lookup", "search"]
    assert call_allowed(policy, graph, blocks())
    assert rows(graph, reviewed, blocks(), frozenset())[0]["state"] == "Not reviewed"


def test_a_row_names_its_tool_connection_and_actions(capability_graph):
    from management_app.models.capabilities import ApprovedCapabilities

    graph = two_actions(capability_graph)
    reviewed = ApprovedCapabilities.from_reviewed(graph)
    assignment(graph)["permittedActionNames"] = ["gone", "search"]
    [row] = rows(graph, reviewed, blocks(action=True), published={"tool-public"})
    assert (row["name"], row["connection"]) == ("Public lookup", "Reviewed connection")
    assert row["published"] is True
    assert row["actions"] == [
        {"name": "lookup", "permitted": False, "blocked": False, "reviewed": True},
        {"name": "search", "permitted": True, "blocked": True, "reviewed": True},
        {"name": "gone", "permitted": True, "blocked": False, "reviewed": False},
    ]
    assert "search" in row["detail"] and "gone" not in row["detail"]
    graph["mcpConnections"] = []
    assert rows(graph, reviewed, blocks())[0]["connection"] == "connection-one"
    graph["tools"] = []
    [row] = rows(graph, reviewed, blocks())
    assert (row["name"], row["connection"], row["published"]) == ("tool-public", "", False)


def test_a_tool_that_left_the_catalog_keeps_its_name_and_is_not_reviewed(capability_graph):
    from management_app.models.capabilities import ApprovedCapabilities

    [row] = rows(capability_graph, ApprovedCapabilities(), blocks())
    assert (row["name"], row["state"]) == ("Public lookup", "Not reviewed")
    assert row["actions"] == [
        {"name": "lookup", "permitted": True, "blocked": False, "reviewed": False}
    ]


def test_other_and_unknown_agents_have_no_rows(capability_graph):
    from management_app.models.capabilities import ApprovedCapabilities
    from management_app.services import agent_tools

    reviewed = ApprovedCapabilities.from_reviewed(capability_graph)
    for agent in ("agent-beta", "agent-nobody", ""):
        assert not agent_tools.rows(
            capability_graph,
            agent,
            reviewed=reviewed,
            destinations=frozenset({REF}),
            blocks=blocks(),
            published=set(),
        )
