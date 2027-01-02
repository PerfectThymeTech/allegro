"""Handover destinations (feature 007): which agents each agent may hand over to, and how."""

import ast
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
# What an agent of alpha is told about the other communities of `graph`.
BETA = "Beta: Synthetic beta routing. Agents: b-entry; b-peer"
GAMMA = "Routing can reach:\nGamma: Synthetic gamma routing. Agents: g-entry"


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
    assert routing.description == GAMMA
    assert routing.brief == "Routing can reach: Gamma"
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
    # Other communities are told less; the whole text is kept for a request that is too large.
    told = "Beta: " + "b" * 200 + ". Agents: b-entry; b-peer"
    assert (offered["b-entry"].description, offered["b-entry"].brief) == (told, "b" * 1000)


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
        BETA,
        "Published-policy goodbye",
        GAMMA,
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


def of_r16(graph, agents=2, description="d" * 1000, routing="r" * 1000, others=("Billing",)):
    """alpha, connected to beta, and `others` with this many agents each, all with long texts."""
    keep = {"alpha", "beta", None}
    graph["agents"] = [agent for agent in graph["agents"] if agent.get("communityId") in keep]
    graph["communities"] = graph["communities"][:2]
    pattern = {
        "enabled": True,
        "role": "ordinary",
        "capabilityAssignments": [],
        "prompt": "Synthetic prompt",
        "description": description,
    }
    for index, name in enumerate(others):
        graph["communities"].append(
            {
                "communityId": f"other-{index}",
                "name": name,
                "routingDescription": routing,
                "enabled": True,
                "entryAgentId": f"other-{index}-0",
                "routable": True,
            }
        )
        graph["agents"] += [
            {
                **pattern,
                "agentId": f"other-{index}-{number}",
                "name": f"Agent {number}",
                "communityId": f"other-{index}",
            }
            for number in range(agents)
        ]
    return graph


def told_about(graph, agent="a-source"):
    from caller_runtime.services.handover_rules import destinations

    # Without the snapshot's checks, which limit a configuration to 50 communities.
    offered = destinations(SimpleNamespace(for_runtime=lambda: graph), agent)
    (routing,) = [item for item in offered if item.path == "routing"]
    return routing


@pytest.mark.parametrize(
    ("communities", "agents", "routing", "description"),
    [
        (1, 2, 200, 100),
        (1, 6, 200, 100),
        (1, 7, 200, 50),
        (2, 4, 200, 50),
        (2, 5, 200, None),
        (4, 1, 200, None),
        (5, 1, 100, None),
        (8, 1, 100, None),
        (9, 1, 50, None),
        (15, 1, 50, None),
        (17, 1, None, None),
    ],
)
def test_the_first_lengths_that_keep_the_limit_count_for_every_other_community(
    graph, communities, agents, routing, description
):
    names = [f"Team {index:02}" for index in range(communities)]
    told = told_about(of_r16(graph, agents, others=names))
    if routing is None:
        expected = "Routing can reach: " + ", ".join(names)
    else:
        end = ""
        if description is not None:
            end = ". Agents: " + "; ".join(
                f"Agent {number}: " + "d" * description for number in range(agents)
            )
        lines = [f"{name}: " + "r" * routing + end for name in names]
        expected = "\n".join(["Routing can reach:", *lines])
    assert told.description == expected and len(expected) <= 1000
    assert told.brief == "Routing can reach: " + ", ".join(names)
    assert len(told.community_choices) == communities


def test_the_text_of_r16_has_at_most_500_characters_with_long_descriptions(graph):
    graph = of_r16(graph, others=("Technical Support",))
    for name, agent in zip(("Tech Desk", "Device Repair"), graph["agents"][-2:], strict=True):
        agent["name"] = name
    told = told_about(graph).description
    assert "Tech Desk: " + "d" * 100 in told and "Device Repair: " + "d" * 100 in told
    assert len(told) <= 500


def test_names_that_are_longer_than_the_limit_end_there_and_can_still_be_chosen(graph):
    names = [f"{index:02}" + "n" * 100 for index in range(12)]
    told = told_about(of_r16(graph, others=names))
    assert told.description == told.brief == ("Routing can reach: " + ", ".join(names))[:1000]
    assert told.community_choices == tuple(f"other-{index}" for index in range(12))


@pytest.mark.parametrize("routable", [True, False])
def test_a_connected_community_is_described_like_one_that_routing_reaches(graph, routable):
    from caller_runtime.services.handover_rules import destinations

    graph = of_r16(graph, others=("Billing",))
    through_routing = told_about(graph).description
    graph["communityConnections"] = [
        {
            "connectionId": "alpha-to-billing",
            "sourceCommunityId": "alpha",
            "targetCommunityId": "other-0",
            "allowedContextFields": [],
        }
    ]
    graph["communities"][-1]["routable"] = routable
    (direct,) = [
        item for item in destinations(snapshot_of(graph), "a-source") if item.path == "direct"
    ]
    assert "Routing can reach:\n" + direct.description == through_routing
    assert direct.brief == "r" * 1000 and direct.community_choices == ()


def test_only_agents_and_communities_that_can_be_reached_are_described(graph):
    graph = of_r16(graph, agents=3, description="Synthetic", routing="First\n  second.")
    disabled, nameless = graph["agents"][-2:]
    disabled["enabled"] = False
    del nameless["description"]
    graph["communities"].append(
        {**graph["communities"][-1], "communityId": "other-1", "name": "Off", "enabled": False}
    )
    graph["communities"].append(
        {**graph["communities"][-2], "communityId": "other-2", "name": "No entry agent"}
    )
    graph["communities"].append(
        {**graph["communities"][-3], "communityId": "other-3", "name": "Hid", "routable": False}
    )
    # One line for each community; an agent without a description has only its name.
    assert told_about(graph).description == (
        "Routing can reach:\nBilling: First second. Agents: Agent 0: Synthetic; Agent 2"
    )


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


def test_not_sure_is_the_last_choice_of_a_handover_to_routing_and_of_no_other(graph):
    from caller_runtime.services.conversation_agents import handoff_schema
    from caller_runtime.services.handover_rules import destinations

    for agent in ("a-source", "a-entry", "b-peer", "routing"):
        for item in destinations(snapshot_of(graph), agent):
            schema = handoff_schema(item)
            assert item.not_sure == (item.agent_id == "routing")
            if not item.not_sure:
                assert schema["properties"] == {} and schema["required"] == []
                continue
            assert schema["required"] == ["community_id"]
            assert schema["properties"]["community_id"] == {
                "type": "string",
                "enum": [*item.community_choices, "not sure"],
                "description": (
                    "One of the communities, in the order in which they are described. "
                    "Choose \"not sure\" for a request that you can't handle if you aren't sure "
                    "which of them can."
                ),
            }
            assert "not sure" not in item.community_choices


def test_no_community_can_have_not_sure_as_its_id(graph):
    from caller_runtime.services.handover_rules import destinations

    # An ID that only looks like it is a community like any other.
    graph["communities"][-2]["communityId"] = "not_sure"
    for agent in graph["agents"]:
        if agent["communityId"] == "gamma":
            agent["communityId"] = "not_sure"
    (told,) = [item for item in destinations(snapshot_of(graph), "a-source") if item.not_sure]
    assert told.community_choices == ("not_sure",)
    graph["communities"][-2]["communityId"] = "not sure"
    with pytest.raises(ValueError):
        snapshot_of(graph)


def test_after_not_sure_routing_enables_only_what_the_agent_could_have_named(graph):
    from caller_runtime.services.handover_rules import (
        choices_through_routing,
        destinations,
        enabled,
    )

    def reached(own):
        snapshot = snapshot_of(graph)
        choices = choices_through_routing(snapshot, own)
        offered = destinations(snapshot, "routing")
        return [item.agent_id for item in offered if enabled(item, own, choices)]

    # Beta is connected to alpha, and delta isn't routable.
    assert reached("alpha") == ["g-entry"]
    graph["communityConnections"] = []
    assert reached("alpha") == ["b-entry", "g-entry", "b-peer"]
    for community in graph["communities"]:
        community["routable"] = community["communityId"] == "alpha"
    assert reached("alpha") == []


def test_the_review_of_a_prompt_tells_the_same_fixed_texts():
    """The management app has copies. Its file is only read, because it belongs to another app."""
    from caller_runtime.services import handover_rules

    source = Path(__file__).parents[3] / "management/management_app/services/prompt_review.py"
    copies = {
        node.target.id: node.value
        for node in ast.parse(source.read_text()).body
        if isinstance(node, ast.AnnAssign)
    }
    for name in ("GOODBYE_DESCRIPTION", "FALLBACK", "WAY_BACK"):
        assert ast.literal_eval(copies[name]) == getattr(handover_rules, name)
