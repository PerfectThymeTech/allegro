"""Handover destinations (feature 007): which agents each agent may hand over to, and how."""

import copy
import hashlib
import json
import runpy
from pathlib import Path
from types import SimpleNamespace

import pytest

EXAMPLES = runpy.run_path(str(Path(__file__).parents[3] / "contracts/handover_vectors.py"))[
    "EXAMPLES"
]


def snapshot_of(document: dict):
    from caller_runtime.domain.configuration import (
        GRAPH_FIELDS,
        OPTIONAL_GRAPH_FIELDS,
        RevisionSnapshot,
        encoded,
    )

    document["schemaVersion"] = "2.3.0"
    policy = {key: document[key] for key in GRAPH_FIELDS} | {
        key: document[key] for key in OPTIONAL_GRAPH_FIELDS if key in document
    }
    document["policyHash"] = hashlib.sha256(encoded(policy)).hexdigest()
    return RevisionSnapshot.validate(json.loads(json.dumps(document)), etag='"rules"')


@pytest.fixture
def graph(runtime_revision_v2):
    """alpha (a-entry, a-source, a-peer) connects to beta (b-entry, b-peer); gamma is routable
    and unconnected; delta is not routable."""
    document = copy.deepcopy(runtime_revision_v2())
    for identifier, community in (("g-entry", "gamma"), ("d-entry", "delta")):
        document["agents"].append(
            {
                "agentId": identifier,
                "name": identifier,
                "prompt": "Synthetic prompt for " + identifier,
                "enabled": True,
                "role": "ordinary",
                "communityId": community,
                "capabilityAssignments": [],
            }
        )
    document["communities"] += [
        {
            "communityId": "gamma",
            "name": "Gamma",
            "routingDescription": "Synthetic gamma routing",
            "enabled": True,
            "entryAgentId": "g-entry",
            "routable": True,
        },
        {
            "communityId": "delta",
            "name": "Delta",
            "routingDescription": "Synthetic delta routing",
            "enabled": True,
            "entryAgentId": "d-entry",
            "routable": False,
        },
    ]
    return document


def rows(destinations):
    return [
        (item.name, item.path, item.agent_id, item.community_id, item.community_choices)
        for item in destinations
    ]


@pytest.mark.parametrize("example", EXAMPLES)
def test_the_shared_examples_get_exactly_their_expected_handovers(graph, example):
    from caller_runtime.services.handover_rules import destinations

    changes, agent, expected = copy.deepcopy(EXAMPLES[example])
    # Without the snapshot's checks, which refuse to publish an unusable entry agent.
    offered = destinations(SimpleNamespace(for_runtime=lambda: graph | changes), agent)
    assert {row[1:] for row in rows(offered)} == expected
    assert len(offered) == len(expected)


def test_routing_offers_entry_agents_and_goodbye_first_and_then_every_other_enabled_agent(graph):
    from caller_runtime.services.handover_rules import destinations

    offered = destinations(snapshot_of(graph), "routing")
    assert rows(offered) == [
        ("handover_0", "routing", "a-entry", "alpha", ()),
        ("handover_1", "routing", "b-entry", "beta", ()),
        ("handover_2", "routing", "g-entry", "gamma", ()),
        ("handover_3", "lifecycle", "goodbye", None, ()),
        # By name; a-disabled isn't offered.
        ("handover_4", "routing", "a-peer", "alpha", ()),
        ("handover_5", "routing", "a-source", "alpha", ()),
        ("handover_6", "routing", "b-peer", "beta", ()),
    ]
    assert [item.optional for item in offered] == [False] * 4 + [True] * 3
    assert [item.description for item in offered[:3]] == [
        "Synthetic alpha routing",
        "Synthetic beta routing",
        "Synthetic gamma routing",
    ]


def test_routing_reaches_agents_without_a_link_but_only_enabled_ones_of_routable_communities(
    graph,
):
    from caller_runtime.services.handover_rules import destinations

    graph["relationships"] = []
    for agent in graph["agents"]:
        if agent["agentId"] == "a-peer":
            agent["enabled"] = False
        if agent["agentId"] == "a-source":
            agent["description"] = "Handles synthetic source requests"
    helper = next(agent for agent in graph["agents"] if agent["agentId"] == "b-peer")
    helper = {**helper, "capabilityAssignments": []}
    graph["agents"] += [
        {**helper, "agentId": "d-peer", "communityId": "delta"},
        {**helper, "agentId": "g-peer", "name": "Another helper", "communityId": "gamma"},
    ]
    further = [item for item in destinations(snapshot_of(graph), "routing") if item.optional]
    # By name; an agent without a description shows its name.
    assert [(item.agent_id, item.description) for item in further] == [
        ("a-source", "Handles synthetic source requests"),
        ("g-peer", "Another helper"),
        ("b-peer", "b-peer"),
    ]
    graph["communities"][1]["enabled"] = False
    further = [item for item in destinations(snapshot_of(graph), "routing") if item.optional]
    assert [item.agent_id for item in further] == ["a-source", "g-peer"]


def test_only_an_entry_agent_with_offered_colleagues_is_named_as_the_fallback(graph):
    from caller_runtime.services.handover_rules import FALLBACK, destinations, with_fallback

    graph["communities"][1]["routingDescription"] = "b" * 1500
    offered = destinations(snapshot_of(graph), "routing")
    described = {item.agent_id: item.description for item in with_fallback(offered)}
    assert described["a-entry"] == "Alpha: Synthetic alpha routing" + FALLBACK
    # The name and the sentence survive the cut to 1,000 characters.
    assert described["b-entry"] == ("Beta: " + "b" * 1000)[: 1000 - len(FALLBACK)] + FALLBACK
    assert described["g-entry"] == "Gamma: Synthetic gamma routing"
    assert described["goodbye"] == "Published-policy goodbye"
    assert described["b-peer"] == "Beta: b-peer"
    # Left out from the end: b-peer goes first, and beta's entry agent has its own text again.
    described = {item.agent_id: item.description for item in with_fallback(offered[:-1])}
    assert described["a-entry"].endswith(FALLBACK) and described["b-entry"] == "Beta: " + "b" * 994
    # Without any further agent the offer has the same texts as before feature 587.
    assert with_fallback(offered[:4]) == offered[:4]
    for agent in ("a-source", "b-entry"):
        others = destinations(snapshot_of(graph), agent)
        assert with_fallback(others) == others and not any(item.optional for item in others)


def test_routing_can_tell_agents_with_the_same_name_in_two_communities_apart(graph):
    from caller_runtime.services.handover_rules import destinations, with_fallback

    for agent in graph["agents"]:
        if agent["agentId"] in {"a-peer", "b-peer"}:
            agent["name"], agent["description"] = "Order status", "Says where an order is"
    offered = with_fallback(destinations(snapshot_of(graph), "routing"))
    assert {item.agent_id: item.description for item in offered if item.optional} == {
        "a-source": "Alpha: a-source",
        "a-peer": "Alpha: Says where an order is",
        "b-peer": "Beta: Says where an order is",
    }


def test_ordinary_agents_get_colleagues_connected_entries_routing_and_goodbye(graph):
    from caller_runtime.services.handover_rules import destinations

    snapshot = snapshot_of(graph)
    assert rows(destinations(snapshot, "a-source")) == [
        ("handover_0", "peer", "a-entry", "alpha", ()),
        ("handover_1", "peer", "a-peer", "alpha", ()),
        ("handover_2", "direct", "b-entry", "beta", ()),
        ("handover_3", "lifecycle", "goodbye", None, ()),
        ("handover_4", "routing", "routing", None, ("gamma",)),
    ]
    routing = destinations(snapshot, "a-source")[4]
    assert routing.description == "Routing can reach: Gamma"
    # beta has no connection back to alpha, so Routing can reach both other routable ones.
    assert rows(destinations(snapshot, "b-entry")) == [
        ("handover_0", "peer", "b-peer", "beta", ()),
        ("handover_1", "lifecycle", "goodbye", None, ()),
        ("handover_2", "routing", "routing", None, ("alpha", "gamma")),
    ]
    assert destinations(snapshot, "welcome") == [] == destinations(snapshot, "goodbye")


def test_routing_is_offered_only_when_a_routable_community_is_neither_own_nor_connected(graph):
    from caller_runtime.services.handover_rules import destinations

    graph["communityConnections"].append(
        {
            "connectionId": "alpha-to-gamma",
            "sourceCommunityId": "alpha",
            "targetCommunityId": "gamma",
            "allowedContextFields": [],
        }
    )
    offered = destinations(snapshot_of(graph), "a-peer")
    assert [item.path for item in offered] == ["peer", "direct", "direct", "lifecycle", "peer"]
    assert all(item.agent_id != "routing" for item in offered)


def test_descriptions_are_the_agent_description_or_name_cut_to_1000_characters(graph):
    from caller_runtime.services.handover_rules import WAY_BACK, destinations

    for agent in graph["agents"]:
        if agent["agentId"] == "a-entry":
            agent["description"] = "Handles synthetic alpha requests"
    graph["communities"][1]["routingDescription"] = "b" * 1500
    offered = {item.agent_id: item for item in destinations(snapshot_of(graph), "a-source")}
    assert offered["a-entry"].description == "Handles synthetic alpha requests" + WAY_BACK
    assert offered["a-peer"].description == "a-peer"
    assert offered["b-entry"].description == "b" * 1000


def test_the_way_back_is_the_last_and_optional_entry_and_changes_no_other_one(graph):
    from caller_runtime.services.handover_rules import WAY_BACK, destinations, with_fallback

    graph["relationships"] = [
        edge for edge in graph["relationships"] if edge["targetAgentId"] != "a-entry"
    ]
    snapshot = snapshot_of(graph)
    offered = destinations(snapshot, "a-peer")
    assert rows(offered) == [
        ("handover_0", "peer", "a-source", "alpha", ()),
        ("handover_1", "direct", "b-entry", "beta", ()),
        ("handover_2", "lifecycle", "goodbye", None, ()),
        ("handover_3", "routing", "routing", None, ("gamma",)),
        ("handover_4", "peer", "a-entry", "alpha", ()),
    ]
    assert [item.optional for item in offered] == [False, False, False, False, True]
    assert [item.description for item in offered] == [
        "a-source",
        "Synthetic beta routing",
        "Published-policy goodbye",
        "Routing can reach: Gamma",
        "a-entry" + WAY_BACK,
    ]
    assert with_fallback(offered) == offered
    # The entry agent is never offered to itself.
    assert all(item.agent_id != "a-entry" for item in destinations(snapshot, "a-entry"))


@pytest.mark.parametrize("arrow", [True, False])
def test_the_sentence_of_the_way_back_stays_when_a_long_description_is_cut(graph, arrow):
    from caller_runtime.services.handover_rules import WAY_BACK, destinations

    graph["relationships"] = [
        edge for edge in graph["relationships"] if arrow or edge["targetAgentId"] != "a-entry"
    ]
    entry = next(agent for agent in graph["agents"] if agent["agentId"] == "a-entry")
    entry["description"] = "a" * 1000
    (back,) = [
        item for item in destinations(snapshot_of(graph), "a-source") if item.agent_id == "a-entry"
    ]
    assert back.description == "a" * (1000 - len(WAY_BACK)) + WAY_BACK
    assert (back.path, back.optional) == ("peer", not arrow)


def test_disabled_agents_and_communities_are_never_offered(graph):
    from caller_runtime.services.handover_rules import destinations

    for agent in graph["agents"]:
        if agent["agentId"] == "a-peer":
            agent["enabled"] = False
    graph["communities"][1]["enabled"] = False
    offered = destinations(snapshot_of(graph), "a-source")
    assert [item.agent_id for item in offered] == ["a-entry", "goodbye", "routing"]
    assert offered[2].community_choices == ("gamma",)


def test_during_a_transfer_routing_enables_only_agents_of_the_pending_destination(graph):
    from caller_runtime.services.handover_rules import destinations, enabled

    offered = destinations(snapshot_of(graph), "routing")
    assert [item.agent_id for item in offered if enabled(item, None)] == [
        "a-entry",
        "b-entry",
        "g-entry",
        "goodbye",
        "a-peer",
        "a-source",
        "b-peer",
    ]
    assert [item.agent_id for item in offered if enabled(item, "gamma")] == ["g-entry"]
    assert [item.agent_id for item in offered if enabled(item, "beta")] == ["b-entry", "b-peer"]


def test_names_follow_the_sorted_destination_names(graph):
    from caller_runtime.services.handover_rules import destinations

    for agent in graph["agents"]:
        if agent["agentId"] == "a-entry":
            agent["name"] = "Zeta entry"
    offered = destinations(snapshot_of(graph), "a-source")
    assert [(item.name, item.agent_id) for item in offered] == [
        ("handover_0", "a-peer"),
        ("handover_1", "b-entry"),
        ("handover_2", "goodbye"),
        ("handover_3", "routing"),
        ("handover_4", "a-entry"),
    ]


@pytest.mark.parametrize("mode", ["speech", "text"])
@pytest.mark.parametrize("announce", [True, False, None])
def test_the_announce_rule_follows_the_platform_rules_only_when_enabled(graph, mode, announce):
    # FR-026: quiet by default; with announceAgentChanges the receiving agent says who helps.
    from caller_runtime.domain.ai_introduction import AGENT_RULE
    from caller_runtime.domain.configuration import compose_instructions
    from caller_runtime.services.modality_defaults import (
        ANNOUNCE_RULE,
        TEXT_PLATFORM_RULES,
        VOICE_PLATFORM_RULES,
    )

    assert ANNOUNCE_RULE == (
        "- After a handover, the receiving agent says briefly who is now helping."
    )
    if announce is not None:
        graph["conversationSettings"] = {"announceAgentChanges": announce}
    projection = snapshot_of(graph).for_runtime()
    agent = next(item for item in projection["agents"] if item["agentId"] == "a-entry")
    composed = compose_instructions(projection, agent, mode)
    rules = VOICE_PLATFORM_RULES if mode == "speech" else TEXT_PLATFORM_RULES
    if announce:
        assert composed.startswith(f"{rules}\n{ANNOUNCE_RULE}\n{AGENT_RULE}\n\n")
    else:
        assert (
            composed.startswith(f"{rules}\n{AGENT_RULE}\n\n")
            and "who is now helping" not in composed
        )
