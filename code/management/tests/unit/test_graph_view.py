"""Default communities, reachability and every refused edit with its rule and named item."""

import copy

import pytest


def test_default_communities_are_projected_from_the_protected_roles(configuration_graph):
    from management_app.services.graph_view import GOODBYE_NOTE, project

    view = project(configuration_graph)
    defaults = [row for row in view["communities"] if row["fixed"]]
    assert [(row["communityId"], row["name"]) for row in defaults] == [
        ("default-welcome", "Welcome"),
        ("default-routing", "Routing"),
        ("default-goodbye", "Goodbye"),
    ]
    for row, agent in zip(
        defaults, ("agent-welcome", "agent-routing", "agent-goodbye"), strict=True
    ):
        assert row["entryAgentId"] == agent and row["agentIds"] == [agent]
    assert defaults[2]["note"] == GOODBYE_NOTE == "Reachable from every community"
    assert view["links"][0] == {
        "id": "fixed-welcome-routing",
        "source": "default-welcome",
        "target": "default-routing",
        "kind": "fixed",
    }
    routed = {link["target"] for link in view["links"] if link["kind"] == "routing"}
    assert routed == {"community-alpha", "community-beta"}
    assert view["errors"] == []
    assert "default-welcome" not in {
        row["communityId"] for row in configuration_graph["communities"]
    }


@pytest.mark.parametrize("role", ["welcome", "routing", "goodbye"])
def test_a_missing_protected_agent_is_a_blocking_error(configuration_graph, role):
    from management_app.services.graph_view import project

    configuration_graph["agents"] = [
        agent for agent in configuration_graph["agents"] if agent["role"] != role
    ]
    view = project(configuration_graph)
    assert view["errors"] == [f"The pre-defined {role.title()} agent is missing."]
    assert not any(link["kind"] == "fixed" for link in view["links"])


def test_reachability_follows_routable_and_connection_chains(configuration_graph):
    from management_app.services.graph_view import project, unreachable

    graph = configuration_graph
    assert unreachable(graph) == []
    graph["communities"][1]["routable"] = False
    assert unreachable(graph) == ["community-beta"]
    graph["communityConnections"] = [
        {
            "connectionId": "alpha-to-beta",
            "sourceCommunityId": "community-alpha",
            "targetCommunityId": "community-beta",
            "allowedContextFields": [],
        }
    ]
    assert unreachable(graph) == []
    graph["communities"][0]["routable"] = False
    assert unreachable(graph) == ["community-alpha", "community-beta"]
    flags = {row["communityId"]: row.get("unreachable") for row in project(graph)["communities"]}
    assert flags["community-alpha"] and flags["community-beta"]


def test_disabled_communities_are_never_reported_unreachable(configuration_graph):
    from management_app.services.graph_view import unreachable

    configuration_graph["communities"][1].update(routable=False, enabled=False)
    assert unreachable(configuration_graph) == []


def test_a_disabled_entry_agent_breaks_reachability_and_marks_invalid(configuration_graph):
    from management_app.services.graph_view import invalid, unreachable

    configuration_graph["agents"][3]["enabled"] = False
    assert invalid(configuration_graph) == ["community-alpha"]
    assert unreachable(configuration_graph) == ["community-alpha"]


@pytest.mark.parametrize(
    "check,arguments,rule,named",
    [
        ("check_community_change", ("default-welcome",), "default_community", "Welcome"),
        ("check_community_change", ("default-routing",), "default_community", "Routing"),
        ("check_community_change", ("default-goodbye",), "default_community", "Goodbye"),
        ("check_link", ("default-welcome", "default-routing"), "default_connection", "Welcome"),
        ("check_link", ("default-routing", "default-goodbye"), "default_connection", "Routing"),
        ("check_link", ("community-alpha", "default-goodbye"), "default_connection", "Goodbye"),
        ("check_agent_change", ("agent-welcome", "delete"), "predefined_agent", "agent-welcome"),
        ("check_agent_change", ("agent-routing", "move"), "predefined_agent", "agent-routing"),
        ("check_agent_change", ("agent-goodbye", "disable"), "predefined_agent", "agent-goodbye"),
        ("check_agent_change", ("agent-goodbye", "tools"), "predefined_agent", "agent-goodbye"),
        ("check_agent_change", ("agent-alpha", "delete"), "entry_agent", "agent-alpha"),
        ("check_agent_change", ("agent-alpha", "disable"), "entry_agent", "alpha"),
        ("check_agent_change", ("agent-alpha", "move"), "entry_agent", "agent-alpha"),
        ("check_handover", ("agent-alpha", "agent-beta"), "handover_scope", "agent-beta"),
        ("check_handover", ("agent-welcome", "agent-routing"), "handover_scope", "Default"),
    ],
)
def test_each_refusal_names_its_rule_and_item(configuration_graph, check, arguments, rule, named):
    from management_app.services import graph_view

    before = copy.deepcopy(configuration_graph)
    refusal = getattr(graph_view, check)(configuration_graph, *arguments)
    assert refusal is not None
    assert refusal[0] == rule and named in refusal[1]
    assert configuration_graph == before


@pytest.mark.parametrize(
    "check,arguments",
    [
        ("check_community_change", ("community-alpha",)),
        ("check_link", ("default-routing", "community-alpha")),
        ("check_link", ("community-alpha", "community-beta")),
        ("check_agent_change", ("agent-alpha", "enable")),
        ("check_agent_change", ("agent-alpha", "tools")),
        ("check_handover", ("agent-alpha", "agent-alpha-peer")),
    ],
)
def test_allowed_edits_are_not_refused(graph_v2, check, arguments):
    from management_app.services import graph_view

    assert getattr(graph_view, check)(graph_v2, *arguments) is None


def test_deleting_a_connected_community_names_the_connections(graph_v2):
    from management_app.services.graph_view import connections_touching

    assert connections_touching(graph_v2, "community-beta") == ["alpha to beta"]
    assert connections_touching(graph_v2, "missing") == []


def test_cards_show_entry_additions_tools_and_the_number_of_routes(capability_graph):
    from management_app.services.graph_view import cards

    graph = capability_graph
    graph["agents"][3].update(voiceAddition="Speak slowly", textAddition="")
    graph["communities"][1]["enabled"] = False
    result = cards(graph)
    assert result["agents"]["agent-alpha"] == {
        "states": [],
        "dim": False,
        "entry": True,
        "voice": True,
        "text": False,
        "tools": 1,
    }
    assert result["agents"]["agent-routing"]["tools"] == 0
    assert result["communities"]["default-routing"] == {
        "states": ["default"],
        "dim": False,
        "routes": 1,
    }
    assert "routes" not in result["communities"]["default-welcome"]


@pytest.mark.parametrize(
    "kind, field, value",
    [
        ("agents", "enabled", False),
        ("agents", "communityId", "community-beta"),
        ("communities", "entryAgentId", "agent-goodbye"),
        ("communities", "entryAgentId", "missing"),
    ],
)
def test_routing_count_requires_a_usable_entry(configuration_graph, kind, field, value):
    from management_app.services.graph_view import cards

    graph = configuration_graph
    row = graph[kind][3 if kind == "agents" else 0]
    original = row[field]
    row[field] = value
    assert cards(graph)["communities"]["default-routing"]["routes"] == 1
    row[field] = original
    assert cards(graph)["communities"]["default-routing"]["routes"] == 2


def test_cards_keep_every_state_and_dim_what_no_caller_reaches(graph_v2):
    from management_app.services.graph_view import cards

    graph_v2["agents"][3]["enabled"] = False
    graph_v2["communities"][1]["enabled"] = False
    result = cards(graph_v2)
    alpha = result["communities"]["community-alpha"]
    assert alpha == {"states": ["unreachable", "invalid"], "dim": True}
    assert result["communities"]["community-beta"] == {"states": ["disabled"], "dim": True}
    assert result["agents"]["agent-alpha"]["states"] == ["disabled"]
    peer = result["agents"]["agent-alpha-peer"]
    assert (peer["states"], peer["dim"], peer["entry"]) == ([], True, False)


@pytest.mark.parametrize("entry_id", ["missing", "agent-beta", "agent-alpha"])
def test_disabled_cards_show_invalid_entries_without_changing_legacy_flags(
    configuration_graph, entry_id
):
    from management_app.services.graph_view import cards, invalid, project

    graph = configuration_graph
    graph["communities"][0].update(enabled=False, entryAgentId=entry_id)
    graph["agents"][3]["enabled"] = False
    alpha = next(
        row for row in project(graph)["communities"] if row["communityId"] == "community-alpha"
    )

    assert invalid(graph) == []
    assert not alpha["invalid"] and not alpha["unreachable"]
    assert cards(graph)["communities"]["community-alpha"] == {
        "states": ["invalid", "disabled"],
        "dim": True,
    }


def test_paths_name_five_kinds_and_only_they_lead_to_goodbye(graph_v2):
    from management_app.services.graph_view import paths, project

    found = {(path["kind"], path["source"], path["target"]) for path in paths(graph_v2)}
    assert found == {
        ("fixed", "default-welcome", "default-routing"),
        ("routing", "default-routing", "community-alpha"),
        ("routing", "default-routing", "community-beta"),
        ("connection", "community-alpha", "community-beta"),
        ("handover", "agent-alpha", "agent-alpha-peer"),
        ("goodbye", "default-routing", "default-goodbye"),
        ("goodbye", "community-alpha", "default-goodbye"),
        ("goodbye", "community-beta", "default-goodbye"),
    }
    assert not any(link["target"] == "default-goodbye" for link in project(graph_v2)["links"])
    graph_v2["agents"] = [agent for agent in graph_v2["agents"] if agent["role"] != "goodbye"]
    assert not any(path["kind"] == "goodbye" for path in paths(graph_v2))
