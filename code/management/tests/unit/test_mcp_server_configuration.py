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
