"""Servers and tools that an editor allowed are part of a version, with every rule checked."""

import copy
import hashlib

import pytest

from tests.conftest import CONSOLE_ADDRESS, with_console_server


def issues(validator, graph, **kwargs):
    return validator.validate(graph, publishing=True, **kwargs)


def publish(validator, graph):
    from management_app.services.configuration_publication import publication

    return publication(validator, graph, actor="editor-fixture", previous=None, authority=None)[0]


def test_a_console_server_is_published_as_2_7_0(validator, console_graph):
    assert issues(validator, console_graph) == []
    snapshot = publish(validator, console_graph)
    (connection,) = snapshot["mcpConnections"]
    assert snapshot["schemaVersion"] == "2.7.0"
    assert connection["address"] == CONSOLE_ADDRESS and "credentialRef" not in connection
    assert connection["reviewedCapabilityCatalog"][0]["allowed"]["allowedBy"] == "editor-fixture"


def test_a_version_without_a_console_server_keeps_number_and_hash(validator, capability_graph):
    from management_app.services.configuration_validation import encoded

    snapshot = publish(validator, capability_graph)
    expected = {
        **capability_graph,
        "schemaVersion": "2.1.0",
        "layout": {"communities": [], "agentsByCommunity": {}},
    }
    for community in expected["communities"]:
        community.setdefault("routable", True)
    assert snapshot["schemaVersion"] == "2.1.0"
    assert snapshot["graphHash"] == hashlib.sha256(encoded(expected)).hexdigest()
    assert "address" not in snapshot["mcpConnections"][0]


def test_a_mark_that_the_server_does_not_set_stays_absent(validator, console_graph):
    action = console_graph["mcpConnections"][0]["reviewedCapabilityCatalog"][0]
    del action["allowed"]["readOnly"]
    stored = publish(validator, console_graph)["mcpConnections"][0]
    assert "readOnly" not in stored["reviewedCapabilityCatalog"][0]["allowed"]


def _connection(graph):
    return graph["mcpConnections"][0]


def _action(graph):
    return _connection(graph)["reviewedCapabilityCatalog"][0]


BROKEN = {
    "a credential too": lambda g: _connection(g).update(
        credentialRef="secret://fixture-connection"
    ),
    "neither": lambda g: _connection(g).pop("address"),
    "another identifier": lambda g: _connection(g).update(connectionId="mcp-other"),
    "another endpoint": lambda g: _connection(g).update(approvedEndpointRef="mcp-other"),
    "another address": lambda g: _connection(g).update(address="https://x.example.invalid/mcp"),
    "not allowed": lambda g: _action(g).pop("allowed"),
    "a changing tool": lambda g: _action(g)["allowed"].update(readOnly=False),
    "a long description": lambda g: _action(g)["allowed"].update(description="x" * 4097),
    "no person": lambda g: _action(g)["allowed"].pop("allowedBy"),
    "a wrong time": lambda g: _action(g)["allowed"].update(allowedAt="yesterday"),
    "an unknown field": lambda g: _action(g)["allowed"].update(extra="x"),
    "large inputs": lambda g: _action(g).update(
        inputSchema={"type": "object", "description": "x" * 16 * 1024}
    ),
    "invalid inputs": lambda g: _action(g).update(inputSchema={"type": "nonsense"}),
    "other results": lambda g: _action(g).update(outputAllowlist=["result", "private"]),
    "another tool name": lambda g: _action(g).update(actionName="other"),
    "a forged tool": lambda g: g["tools"][-1].update(toolId="tool-forged"),
    "the same tool twice": lambda g: _connection(g)["reviewedCapabilityCatalog"].append(
        copy.deepcopy(_action(g))
    ),
    "a name that nobody can see": lambda g: _action(g)["inputSchema"].update(
        properties={"que\u200bry": {"type": "string"}}
    ),
    "no tool": lambda g: (
        _connection(g).update(reviewedCapabilityCatalog=[]),
        g.update(tools=[]),
        g["agents"][3].update(capabilityAssignments=[]),
    ),
}


@pytest.mark.parametrize("change", BROKEN.values(), ids=BROKEN)
def test_each_broken_rule_is_refused(validator, console_graph, change):
    change(console_graph)
    assert issues(validator, console_graph)


@pytest.mark.parametrize(
    "address",
    [
        "http://docs.example.invalid/mcp",
        "https://10.60.0.4/mcp",
        "https://Docs.example.invalid/mcp",
    ],
)
def test_an_address_that_is_not_public_is_refused_in_a_draft(
    validator, configuration_graph, address
):
    found = issues(validator, with_console_server(configuration_graph, address))
    assert "public_address" in {item["rule_id"] for item in found}
    from management_app.services.issue_wording import SENTENCES

    assert "public" in SENTENCES["public_address"]


def test_a_tool_of_the_program_list_cannot_say_that_an_editor_allowed_it(
    validator, capability_graph, console_graph
):
    """The runtime would take it for a tool from the console."""
    assert issues(validator, capability_graph) == []
    _action(capability_graph)["allowed"] = copy.deepcopy(_action(console_graph)["allowed"])
    found = issues(validator, capability_graph)
    assert "capability_review" in {item["rule_id"] for item in found}


def test_one_server_has_at_most_128_tools(validator, configuration_graph):
    names = {f"tool-{number}": "" for number in range(129)}
    graph = with_console_server(configuration_graph, **names)
    graph["agents"][3]["capabilityAssignments"] = []
    assert issues(validator, graph)
    graph["tools"].pop()
    _connection(graph)["reviewedCapabilityCatalog"].pop()
    assert issues(validator, graph) == []


def test_an_agent_can_use_only_the_action_of_its_tool(validator, configuration_graph):
    graph = with_console_server(configuration_graph, search="", fetch="")
    assert issues(validator, graph) == []
    graph["agents"][3]["capabilityAssignments"][0]["permittedActionNames"] = ["fetch"]
    assert issues(validator, graph)


def test_the_program_list_cannot_hold_a_console_server(console_graph):
    from management_app.models.capabilities import ApprovedCapabilities

    with pytest.raises(ValueError):
        ApprovedCapabilities.from_reviewed(console_graph)


def allowed(graph, index=0):
    return _connection(graph)["reviewedCapabilityCatalog"][index]["allowed"]


def test_only_unchanged_tools_keep_who_allowed_them_and_when(configuration_graph):
    from management_app.models.capabilities import stamp_allowed

    earlier = with_console_server(configuration_graph, kept="Same text", changed="Old text")
    graph = copy.deepcopy(earlier)
    allowed(graph, 1)["description"] = "New text"
    for index in (0, 1):
        allowed(graph, index).update(allowedBy="forged", allowedAt="2020-01-01T00:00:00Z")
    stamp_allowed(graph, ({}, earlier), "editor-two")
    assert allowed(graph) == allowed(earlier)
    assert allowed(graph, 1)["allowedBy"] == "editor-two"
    assert allowed(graph, 1)["allowedAt"] > "2027-01-02T09:00:00Z"


@pytest.mark.parametrize(
    "graph",
    [
        None,
        {"mcpConnections": "x"},
        {"mcpConnections": [None, {"reviewedCapabilityCatalog": {}}]},
        {"mcpConnections": [{"reviewedCapabilityCatalog": [None, {"allowed": 1}]}]},
    ],
)
def test_a_malformed_version_is_left_for_the_validation(graph):
    from management_app.models.capabilities import stamp_allowed

    before = copy.deepcopy(graph)
    stamp_allowed(graph, (graph,), "editor-two")
    assert graph == before


def test_with_the_setting_off_only_unchanged_servers_are_accepted(validator, configuration_graph):
    from management_app.services.issue_wording import sentences

    validator.console_servers = False
    live = with_console_server(configuration_graph, search="Search", read="Read")
    (issue,) = issues(validator, live)
    assert issue["rule_id"] == "servers_off"
    assert sentences([issue], live) == [
        'Connection "Synthetic docs" can\'t be added or changed in this environment. '
        "Undo the change."
    ]
    fewer = copy.deepcopy(live)
    _connection(fewer).update(name="Renamed", enabled=False)
    removed = _connection(fewer)["reviewedCapabilityCatalog"].pop()["actionName"]
    tool = next(tool for tool in fewer["tools"] if tool["name"] == removed)
    fewer["tools"].remove(tool)
    for agent in fewer["agents"]:
        agent["capabilityAssignments"] = [
            item for item in agent["capabilityAssignments"] if item["toolId"] != tool["toolId"]
        ]
    for graph in (live, fewer):
        assert issues(validator, graph, previous_revision=live) == []
        assert validator.validate(graph, saved=live) == []
    changed = copy.deepcopy(live)
    allowed(changed)["description"] = "Another text"
    assert [item["rule_id"] for item in issues(validator, changed, previous_revision=live)] == [
        "servers_off"
    ]


def offer(name, description="Text", mark="reads"):
    schema = {"type": "object", "properties": {"query": {"type": "string"}}}
    return {"name": name, "description": description, "inputSchema": schema, "mark": mark}


def test_saving_the_same_address_replaces_what_is_allowed(validator, configuration_graph):
    from management_app.state.editor_draft import EditorDraft

    draft = EditorDraft.from_revision(configuration_graph, '"etag"', v2=True)
    draft.save_server("Docs", CONSOLE_ADDRESS, [offer("search"), offer("read", mark="unknown")])
    search, read = draft.graph["tools"]
    assert "readOnly" not in allowed(draft.graph, 1) and allowed(draft.graph)["readOnly"] is True
    draft.edit_tool(search["toolId"], "name", "Find")
    draft.set_action("agent-alpha", search["toolId"], "search", True)
    draft.set_action("agent-alpha", read["toolId"], "read", True)
    assert validator.validate(draft.graph) == []

    draft.save_server("Other name", CONSOLE_ADDRESS, [offer("search", "New text")])
    (tool,), (connection,) = draft.graph["tools"], draft.graph["mcpConnections"]
    assert (tool["toolId"], tool["name"], tool["description"], connection["name"]) == (
        search["toolId"],
        "Find",
        "New text",
        "Docs",
    )
    given = draft.graph["agents"][3]["capabilityAssignments"]
    assert [item["toolId"] for item in given] == [search["toolId"]]
    assert validator.validate(draft.graph) == []


def test_too_many_tools_change_nothing(configuration_graph, monkeypatch):
    from management_app.state import editor_draft

    monkeypatch.setattr(editor_draft, "TOOL_LIMIT", 1)
    draft = editor_draft.EditorDraft.from_revision(configuration_graph, '"etag"')
    before = copy.deepcopy(draft.graph)
    with pytest.raises(ValueError, match="too_many_tools"):
        draft.save_server("Docs", CONSOLE_ADDRESS, [offer("search"), offer("read")])
    assert draft.graph == before


def test_the_list_of_changes_names_the_server_and_the_tool(configuration_graph, console_graph):
    from management_app.services.revision_changes import compare

    shown = str(compare(configuration_graph, console_graph))
    assert "Synthetic docs" in shown and "search" in shown and "Allowed tools" in shown
