"""The Tools tab: the state of a row against the rules a call uses, and the edits it offers."""

import copy
import itertools
import time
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


def rows(graph, reviewed, blocks, destinations=frozenset({REF})):
    from management_app.services import agent_tools

    return agent_tools.rows(
        graph,
        "agent-alpha",
        reviewed=reviewed,
        destinations=destinations,
        blocks=blocks,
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


@pytest.mark.parametrize("flaw", ["constraints", "output"])
def test_a_tool_that_can_be_published_but_not_called_says_only_that(
    capability_graph, validator, flaw
):
    from management_app.models.capabilities import ApprovedCapabilities

    graph = copy.deepcopy(capability_graph)
    if flaw == "constraints":
        assignment(graph)["allowedInputConstraints"] = INVALID
    else:
        graph["mcpConnections"][0]["reviewedCapabilityCatalog"][0]["outputAllowlist"] = ["other"]
    reviewed = validator.reviewed = ApprovedCapabilities.from_reviewed(graph)
    assert validator.validate(graph, publishing=True) == []
    [row] = rows(graph, reviewed, blocks())
    assert row["state"] == "Not reviewed"
    assert "Calls are refused." in row["detail"]
    assert "ublish" not in row["detail"]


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
    [row] = rows(graph, reviewed, blocks(action=True))
    assert (row["name"], row["connection"]) == ("Public lookup", "Reviewed connection")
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
    assert (row["name"], row["connection"]) == ("tool-public", "")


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
        )


@pytest.fixture
def editor(capability_graph):
    """The tab's state with the capability draft of the v2 page, for an authorized editor."""
    import reflex as rx

    from management_app.models.capabilities import ApprovedCapabilities
    from management_app.state.agent_tools import AgentToolsState
    from management_app.state.editor_draft import EditorDraft

    graph = two_actions(capability_graph)
    root = rx.State(_reflex_internal_init=True)
    state = root.get_substate(AgentToolsState.get_full_name().split("."))
    reviewed = ApprovedCapabilities.from_reviewed(graph)
    draft = EditorDraft(graph, '"etag"', listed=reviewed, v2=True)
    state._draft, state.authorized, state.selected_agent_id = draft, True, "agent-alpha"
    return state


@pytest.fixture
def allowed(monkeypatch):
    from management_app.state.configuration_editor import ConfigurationEditorState

    monkeypatch.setattr(ConfigurationEditorState, "_services", lambda self: None)


def change(editor, event, *arguments):
    from management_app.state.agent_tools import AgentToolsState

    return getattr(AgentToolsState, event).fn(editor, *arguments)


def test_the_rows_follow_the_selection(editor):
    editor._blocked = {"toolIds": [], "connectionIds": [], "assignments": []}
    editor.states_agent, editor._destinations = "agent-alpha", [REF]
    # The state wraps the draft in proxies, which the rows must see through.
    [row] = editor.agent_tool_rows
    assert (row["state"], row["constraints"], row["open"]) == ("Reviewed", "{}", False)

    editor.selected_agent_id = editor.states_agent = ""
    editor._blocked = {}
    assert editor.agent_tool_rows == []


def test_with_the_setting_off_a_tool_of_a_console_server_is_off(editor):
    from tests.conftest import with_console_server

    editor._draft.graph = with_console_server(editor._draft.graph)
    editor._blocked = {"toolIds": [], "connectionIds": [], "assignments": []}
    editor.states_agent, editor._destinations = "agent-alpha", [REF]
    assert not editor.mcp_servers
    assert [row["state"] for row in editor.agent_tool_rows] == ["Reviewed", "Off"]


def test_removing_a_tool_that_left_the_catalog_only_changes_this_agent(editor, allowed):
    from management_app.models.capabilities import ApprovedCapabilities

    editor._draft.listed = ApprovedCapabilities()
    change(editor, "remove_tool", "tool-public")
    assert editor._draft.graph["agents"][3]["capabilityAssignments"] == []
    assert [tool["toolId"] for tool in editor._draft.graph["tools"]] == ["tool-public"]
    assert editor.generation == 1


def test_removing_a_tool_moves_the_focus_to_the_next_row(editor, allowed):
    given = editor._draft.graph["agents"][3]["capabilityAssignments"]
    given += [{**given[0], "toolId": "second"}, {**given[0], "toolId": "third"}]
    for tool, focus in (("second", "third"), ("third", "tool-public")):
        change(editor, "remove_tool", tool)
        assert editor.focus.endswith(f":agent-tool-{focus}")
    change(editor, "remove_tool", "tool-public")
    assert editor.focus.endswith(":agent-tools-add")


def catalog(graph, **tools):
    """A catalog of the fixture tool plus others: name -> connection."""
    from management_app.models.capabilities import ApprovedCapabilities

    graph = two_actions(graph)
    tool, connection = graph["tools"][0], graph["mcpConnections"][0]
    single = connection["reviewedCapabilityCatalog"][:1]
    for name, link in tools.items():
        graph["tools"].append({**tool, "toolId": name, "name": name, "mcpConnectionId": link})
        if link not in {item["connectionId"] for item in graph["mcpConnections"]}:
            graph["mcpConnections"].append(
                {
                    **connection,
                    "connectionId": link,
                    "name": f"The {link}",
                    "reviewedCapabilityCatalog": single,
                }
            )
    return graph, ApprovedCapabilities.from_reviewed(graph)


def test_an_added_tool_is_on_and_a_configured_one_that_is_off_stays_off(
    editor, allowed, capability_graph
):
    graph, editor._draft.listed = catalog(capability_graph, solo="extra")
    editor._draft.graph["mcpConnections"].append(graph["mcpConnections"][1])
    change(editor, "toggle_adding")
    change(editor, "choose_tool", "solo")
    added = editor._draft.graph["tools"][-1]
    assert (added["toolId"], added["enabled"]) == ("solo", True)
    assert editor._assignments()[-1]["permittedActionNames"] == ["lookup"]
    assert (editor.open_tool, editor.adding) == ("solo", False)
    assert editor.focus.endswith(":agent-tool-solo")

    added["enabled"] = False
    change(editor, "remove_tool", "solo")
    change(editor, "choose_tool", "solo")
    assert editor._assignments()[-1]["toolId"] == "solo"
    assert editor._draft.graph["tools"][-1]["enabled"] is False


def test_a_tool_with_several_actions_waits_for_a_choice(editor, allowed):
    change(editor, "remove_tool", "tool-public")
    change(editor, "toggle_adding")
    change(editor, "choose_tool", "tool-public")
    assert editor._assignments() == []
    assert editor.pending == {"name": "Public lookup", "actions": ["lookup", "search"]}
    change(editor, "close_tools")
    assert editor.pending_tool == ""
    change(editor, "choose_tool", "tool-public")
    change(editor, "choose_action", "search", True)
    assert editor._assignments()[0]["permittedActionNames"] == ["search"]


def test_only_actions_that_the_configured_connection_lists_can_be_added(editor, allowed):
    change(editor, "remove_tool", "tool-public")
    change(editor, "toggle_adding")
    [connection] = editor._draft.graph["mcpConnections"]
    listed = connection["reviewedCapabilityCatalog"]
    search = listed.pop()
    assert search["actionName"] == "search"
    with pytest.raises(ValueError, match="unreviewed_capability"):
        editor._draft.assign_tool("agent-alpha", "tool-public", "search")
    # One action is left, so it needs no question.
    assert editor.offered_tools[0]["refusal"] == ""
    change(editor, "choose_tool", "tool-public")
    assert editor._assignments()[0]["permittedActionNames"] == ["lookup"]
    change(editor, "change_action", "tool-public", "search", True)
    assert editor._assignments()[0]["permittedActionNames"] == ["lookup"]

    change(editor, "remove_tool", "tool-public")
    change(editor, "toggle_adding")
    listed.clear()
    assert "no reviewed action" in editor.offered_tools[0]["refusal"]
    change(editor, "choose_tool", "tool-public")
    assert (editor._assignments(), editor.pending_tool) == ([], "")

    # The connection can go while the question is open.
    listed.append(search)
    editor.pending_tool = "tool-public"
    assert editor.pending["actions"] == ["search"]
    editor._draft.graph["mcpConnections"] = []
    assert editor.pending["actions"] == []
    change(editor, "choose_action", "search", True)
    assert editor._assignments() == []


@pytest.mark.parametrize("off", ["tools", "mcpConnections"])
def test_no_action_is_added_while_the_tool_or_its_connection_is_off(editor, allowed, off):
    given = assignment(editor._draft.graph)
    change(editor, "change_action", "tool-public", "search", False)
    editor._draft.graph[off][0]["enabled"] = False
    change(editor, "change_action", "tool-public", "search", True)
    assert given["permittedActionNames"] == ["lookup"]
    assert editor.error
    editor._draft.graph[off][0]["enabled"] = True
    change(editor, "change_action", "tool-public", "search", True)
    assert given["permittedActionNames"] == ["lookup", "search"]
    # Taking an action away stays possible.
    editor._draft.graph[off][0]["enabled"] = False
    change(editor, "change_action", "tool-public", "search", False)
    assert given["permittedActionNames"] == ["lookup"]


def test_a_tool_that_cannot_be_added_says_why_and_is_refused(editor, allowed, capability_graph):
    _, editor._draft.listed = catalog(capability_graph, solo="extra", other="connection-one")
    change(editor, "toggle_adding")
    assert {item["id"]: item["refusal"] for item in editor.offered_tools} == {
        "solo": "Add the connection The extra first.",
        "other": "",
    }
    change(editor, "filter_tools", "SOL")
    assert [item["id"] for item in editor.offered_tools] == ["solo"]
    before = copy.deepcopy(editor._draft.graph)
    for shown in (True, False):
        editor.adding = shown
        change(editor, "choose_tool", "solo")
        change(editor, "choose_tool", "unknown")
        assert editor._draft.graph == before

    # A full configuration has no room for a tool that isn't configured yet.
    editor.adding, editor.tool_filter = True, "other"
    given = editor._draft.graph["tools"]
    given += [{**given[0], "toolId": f"filler-{number}"} for number in range(255)]
    assert "limit of 256" in editor.offered_tools[0]["refusal"]
    with pytest.raises(ValueError, match="too_many_tools"):
        editor._draft.assign_tool("agent-alpha", "other", "lookup")

    # An agent at its limit gets nothing.
    del given[1:]
    assignment(editor._draft.graph)["permittedActionNames"] = [f"a{n}" for n in range(128)]
    assert "limit of 128" in editor.add_refusal
    with pytest.raises(ValueError, match="effective_tool_count"):
        editor._draft.assign_tool("agent-alpha", "other", "lookup")


def test_the_tool_limit_is_the_one_of_publishing():
    from management_app.models.configuration import ConfigurationGraph
    from management_app.services.configuration_validation import TOOL_LIMIT

    [limit] = ConfigurationGraph.model_fields["tools"].metadata
    assert limit.max_length == TOOL_LIMIT


def test_refused_constraints_keep_the_previous_ones(editor, allowed):
    before = copy.deepcopy(assignment(editor._draft.graph))
    for text in ("no JSON", "[]", '{"type": "no-such-type"}', '{"title": "' + "x" * 4096 + '"}'):
        change(editor, "apply_constraints", {"tool": "tool-public", "constraints": text})
        assert editor.constraints_error
        assert assignment(editor._draft.graph) == before
        assert editor.generation == 0
    # A valid schema is accepted, even when no input can meet it: each call checks its input.
    text = '{"type": "string"}'
    change(editor, "apply_constraints", {"tool": "tool-public", "constraints": text})
    assert assignment(editor._draft.graph)["allowedInputConstraints"] == {"type": "string"}
    assert not editor.constraints_error
    assert editor.generation == 1


def test_the_last_action_stays_and_the_limit_holds(editor, allowed):
    change(editor, "change_action", "tool-public", "search", False)
    assert assignment(editor._draft.graph)["permittedActionNames"] == ["lookup"]
    change(editor, "change_action", "tool-public", "lookup", False)
    assert assignment(editor._draft.graph)["permittedActionNames"] == ["lookup"]
    assert "Remove the tool" in editor.action_message

    full = [f"action-{number}" for number in range(127)]
    others = editor._draft.graph["agents"][3]["capabilityAssignments"]
    others.append({**assignment(editor._draft.graph), "toolId": "other"})
    others[1]["permittedActionNames"] = full
    change(editor, "change_action", "tool-public", "search", True)
    assert assignment(editor._draft.graph)["permittedActionNames"] == ["lookup"]
    assert "128" in editor.action_message


@pytest.mark.parametrize(
    ("event", "arguments"),
    [
        ("change_action", ("tool-public", "search", False)),
        ("choose_tool", ("tool-public",)),
        ("apply_constraints", ({"tool": "tool-public", "constraints": "{}"},)),
        ("remove_tool", ("tool-public",)),
    ],
)
def test_without_the_editor_role_nothing_changes(editor, monkeypatch, event, arguments):
    from management_app.state.configuration_editor import ConfigurationEditorState

    def refuse(self):
        raise PermissionError("editor_required")

    monkeypatch.setattr(ConfigurationEditorState, "_services", refuse)
    before = copy.deepcopy(editor._draft.graph)
    with pytest.raises(PermissionError):
        change(editor, event, *arguments)
    assert editor._draft.graph == before


@pytest.mark.parametrize(
    ("known", "on", "enabled", "state"),
    [
        ("Changed", False, True, "Off"),
        ("Changed", True, False, "Off"),
        ("Not reachable", True, False, "Off"),
        ("Off", True, True, "Off"),
        ("Not reachable", True, True, "Not reachable"),
        ("Changed", True, True, "Changed"),
        ("OK", True, True, "OK"),
        (None, True, True, "Checking"),
    ],
)
def test_a_server_has_the_first_state_that_applies_and_its_tools_show_it(
    capability_graph, known, on, enabled, state
):
    from management_app.models.capabilities import ApprovedCapabilities, allowed_offer
    from management_app.services import agent_tools
    from management_app.state.editor_draft import EditorDraft
    from tests.conftest import with_console_server

    graph = with_console_server(capability_graph)
    server = graph["mcpConnections"][-1]
    server["enabled"] = enabled
    offer = allowed_offer(server["reviewedCapabilityCatalog"][0])
    offers = {"OK": [offer], "Changed": [offer | {"description": "New"}]}
    found = {server["connectionId"]: offers.get(known, known)} if known else {}
    states = agent_tools.server_states(graph, found, on)
    # A server from the list in the program has no such state.
    assert states == dict.fromkeys((server["connectionId"], graph["tools"][-1]["toolId"]), state)

    listed = ApprovedCapabilities.from_reviewed(capability_graph)
    shown = agent_tools.rows(
        graph,
        "agent-alpha",
        reviewed=EditorDraft(graph, "", listed=listed, v2=True).reviewed,
        destinations=frozenset({REF}),
        blocks=blocks(),
        servers=states,
    )
    assert [row["state"] for row in shown] == ["Reviewed", "Reviewed" if state == "OK" else state]


def test_the_rows_of_many_large_tools_are_read_quickly(capability_graph):
    from management_app.models.capabilities import ApprovedCapabilities
    from tests.conftest import with_console_server

    names = {f"t{n}": "Reads" for n in range(100)}
    graph = with_console_server(capability_graph, **names)
    server = graph["mcpConnections"][-1]
    fields = {f"field_{n}": {"type": "string", "description": "x" * 40} for n in range(40)}
    for action in server["reviewedCapabilityCatalog"]:
        action["inputSchema"] = {"type": "object", "properties": fields}
    reviewed = ApprovedCapabilities().including(graph)
    started = time.perf_counter()
    found = rows(graph, reviewed, blocks())
    assert [row["state"] for row in found if row["name"] in names] == ["Reviewed"] * 100
    assert time.perf_counter() - started < 2
