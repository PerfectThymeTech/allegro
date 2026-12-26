"""The Handovers tab: its rows, compared with the examples that the call runtime also checks, and
its changes to the draft."""
# ruff: noqa: F811 - pytest injects the fixture imported from test_inspector_state

import copy
import runpy
from pathlib import Path

import pytest

from management_app.pages.studio_inspector.handovers import HandoversState
from management_app.services.handover_rows import handover_rows
from tests.unit.test_inspector_state import opened  # noqa: F401 - shared fixture

EXAMPLES = runpy.run_path(str(Path(__file__).parents[3] / "contracts/handover_vectors.py"))[
    "EXAMPLES"
]
EVERY_KIND = "every kind of handover"


def example(name: str = EVERY_KIND):
    graph, agent, _expected = copy.deepcopy(EXAMPLES[name])
    return graph, agent


@pytest.mark.parametrize("name", EXAMPLES)
def test_the_offered_rows_are_the_handovers_of_the_call_runtime(name):
    graph, agent, expected = EXAMPLES[name]
    offered = [row for row in handover_rows(graph, agent) if row["offered"]]
    assert {
        (row["kind"], row["agentId"], row["communityId"], tuple(row["reaches"])) for row in offered
    } == expected
    assert len(offered) == len(expected)


def test_an_ordinary_agent_lists_every_handover_in_order_with_its_reason():
    rows = handover_rows(*example())
    assert [(row["name"], row["reason"], row["blocked"], row["itemId"]) for row in rows] == [
        ("Ben", "Same community", "", "ana-ben"),
        ("Cleo", "Same community", "This agent is disabled", "ana-cleo"),
        ("Orders", "Connected community", "Its entry agent is disabled", "billing-orders"),
        ("Sales", "Connected community", "", "billing-sales"),
        ("Routing", "Default for every agent, reaches Travel", "", ""),
        ("Goodbye", "Default for every agent", "", ""),
    ]
    assert [row["entry"] for row in rows] == ["", "", "Oli", "Sam", "", ""]
    assert [row["removable"] for row in rows] == [True, True, True, True, False, False]


def test_predefined_agents_list_their_fixed_handovers_and_the_routed_communities():
    graph, _agent = example()
    routing = handover_rows(graph, "routing")
    assert [(row["name"], row["entry"], row["blocked"], row["removable"]) for row in routing] == [
        ("Billing", "Ana", "", True),
        ("Closed", "Cam", "This community is disabled", True),
        ("Orders", "Oli", "Its entry agent is disabled", True),
        ("Sales", "Sam", "", True),
        ("Travel", "Tia", "", True),
        ("Goodbye", "", "", False),
    ]
    (welcome,) = handover_rows(graph, "welcome")
    assert (welcome["name"], welcome["reason"], welcome["offered"], welcome["removable"]) == (
        "Routing",
        "Happens automatically after the greeting",
        False,
        False,
    )
    assert handover_rows(graph, "goodbye") == [] == handover_rows(graph, "unknown")


@pytest.mark.parametrize(
    ("agent", "blocked"),
    [
        ("cleo", "The selected agent is disabled"),
        ("cam", "The community of the selected agent is disabled"),
    ],
)
def test_a_disabled_agent_or_community_keeps_its_rows_and_says_why(agent, blocked):
    rows = handover_rows(example()[0], agent)
    assert {"Routing", "Goodbye"} <= {row["name"] for row in rows}
    assert {row["blocked"] for row in rows} == {blocked}


@pytest.mark.parametrize(
    ("entry", "blocked"),
    [("tia", "Its entry agent is in another community"), ("gone", "Its entry agent is missing")],
)
def test_a_connection_without_a_usable_entry_agent_stays_and_says_why(entry, blocked):
    graph, agent = example()
    graph["communities"][1]["entryAgentId"] = entry
    rows = {row["name"]: row for row in handover_rows(graph, agent)}
    assert rows["Sales"]["blocked"] == blocked


def test_routing_stays_without_a_community_to_reach():
    rows = {row["name"]: row for row in handover_rows(*example("nothing left for Routing"))}
    assert rows["Routing"]["reason"] == "Default for every agent"
    assert rows["Routing"]["blocked"] == "It can reach no other community from here"


def test_a_colleague_that_moved_to_another_community_stays_and_says_why():
    graph, agent = example()
    graph["agents"][4]["communityId"] = "travel"
    assert handover_rows(graph, agent)[0]["blocked"] == "This agent is in another community"


@pytest.fixture
def tab(opened):
    def open_tab(agent: str = "agent-alpha", **options):
        editor = opened(**options).parent_state
        editor.selected_agent_id = agent
        return editor.get_substate((HandoversState.get_name(),))

    return open_tab


def names(state) -> list[str]:
    return [row["name"] for row in state.handovers]


def test_the_tab_says_what_each_row_is_and_returns_nothing_without_the_editor_role(tab):
    state = tab()
    assert [(row["name"], row["detail"], row["blocked"]) for row in state.handovers] == [
        ("Peer", "Same community", "this agent is disabled"),
        ("gamma", "Connected community · entry agent Gamma", "this community is disabled"),
        (
            "Routing",
            "Default for every agent · can't be removed",
            "it can reach no other community from here",
        ),
        ("Goodbye", "Default for every agent · can't be removed", ""),
    ]
    assert not state.closed
    state.parent_state.selected_agent_id = "agent-gamma"
    assert state.closed == (
        "None of these handovers is offered to callers. The selected agent is disabled."
    )
    state.parent_state.authorized = False
    assert not state.handovers and not state.closed
