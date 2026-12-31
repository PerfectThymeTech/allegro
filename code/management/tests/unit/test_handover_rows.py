"""The Handovers tab: its rows, compared with the examples that the call runtime also checks, and
its changes to the draft."""
# ruff: noqa: F811 - pytest injects the fixture imported from test_inspector_state

import copy
import itertools
import runpy
from pathlib import Path
from types import SimpleNamespace

import pytest

from management_app.pages.studio_inspector import handovers
from management_app.pages.studio_inspector.handovers import HandoversState
from management_app.services.handover_rows import handover_rows
from management_app.state import configuration_editor
from management_app.state.configuration_editor import ConfigurationEditorState
from tests.browser.test_studio import studio_graph
from tests.unit.test_inspector_state import opened, run  # noqa: F401 - shared fixture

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
    if agent == "routing":
        # Routing has one row for each community; callers reach every enabled agent of it.
        assert {(row["kind"], row["communityId"]) for row in offered} == {
            (kind, community) for kind, _agent, community, _reaches in expected
        }
        assert {row["agentId"] for row in offered} <= {row[1] for row in expected}
        return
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


OWN_ENTRY = "Entry agent of this community"


def test_the_entry_agent_of_the_community_is_a_fixed_row_unless_an_arrow_leads_there():
    graph, agent = example("way back without an arrow")
    rows = handover_rows(graph, agent)
    assert [(row["name"], row["reason"], row["removable"]) for row in rows] == [
        ("Ana", OWN_ENTRY, False),
        ("Orders", "Connected community", True),
        ("Sales", "Connected community", True),
        ("Routing", "Default for every agent, reaches Travel", False),
        ("Goodbye", "Default for every agent", False),
    ]
    assert (rows[0]["kind"], rows[0]["blocked"], rows[0]["offered"]) == ("peer", "", True)
    with_arrow = handover_rows(*example("way back along an arrow"))
    assert [(row["name"], row["reason"], row["removable"]) for row in with_arrow][:2] == [
        ("Ana", "Same community", True),
        ("Orders", "Connected community", True),
    ]
    # The entry agent itself has no such row.
    assert OWN_ENTRY not in [row["reason"] for row in handover_rows(graph, "ana")]


@pytest.mark.parametrize(
    ("name", "shown", "blocked"),
    [
        ("way back to a disabled entry agent", "Ana", "This agent is disabled"),
        ("way back to a missing entry agent", "Entry agent", "The entry agent is missing"),
        (
            "way back to an entry agent in another community",
            "Tia",
            "This agent is in another community",
        ),
    ],
)
def test_the_fixed_row_of_the_entry_agent_says_why_it_is_not_offered(name, shown, blocked):
    (row,) = [row for row in handover_rows(*example(name)) if row["reason"] == OWN_ENTRY]
    assert (row["name"], row["blocked"], row["offered"], row["removable"]) == (
        shown,
        blocked,
        False,
        False,
    )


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
    ("agent", "names", "blocked"),
    [
        (
            "cleo",
            ["Ana", "Orders", "Sales", "Routing", "Goodbye"],
            "The selected agent is disabled",
        ),
        (
            "cam",
            ["Sales", "Routing", "Goodbye"],
            "The community of the selected agent is disabled",
        ),
        (
            "routing",
            ["Billing", "Closed", "Orders", "Sales", "Travel", "Goodbye"],
            "The selected agent is disabled",
        ),
        ("welcome", ["Routing"], "The selected agent is disabled"),
    ],
)
def test_a_disabled_agent_or_community_keeps_its_rows_and_says_why(agent, names, blocked):
    graph, _agent = example()
    if agent != "cam":
        next(row for row in graph["agents"] if row["agentId"] == agent)["enabled"] = False
    rows = handover_rows(graph, agent)
    assert [row["name"] for row in rows] == names
    assert {(row["blocked"], row["offered"]) for row in rows} == {(blocked, False)}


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
def tab(opened, monkeypatch):
    # A refused rule is recorded through the running application.
    application = SimpleNamespace(app=SimpleNamespace(api_transformer=None))
    monkeypatch.setattr(
        configuration_editor.RegistrationContext, "ensure_context", lambda: application
    )

    def open_tab(agent: str = "agent-alpha", **options):
        editor = opened(**options).parent_state
        editor.selected_agent_id = agent
        return editor.get_substate((HandoversState.get_name(),))

    return open_tab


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
    agents = state.parent_state._draft.graph["agents"]
    routing = next(agent for agent in agents if agent["role"] == "routing")
    state.parent_state.selected_agent_id = routing["agentId"]
    assert not state.closed
    routing["enabled"] = False
    assert state.closed.endswith("The selected agent is disabled.")
    state.parent_state.authorized = False
    assert not state.handovers and not state.closed


def add(state, kind: str, identifier: str) -> None:
    HandoversState.add.fn(state, kind, identifier)


def remove(state, name: str) -> None:
    row = next(row for row in state.handovers if row["name"] == name)
    HandoversState.remove.fn(state, row["kind"], row["id"])


def draft(state) -> dict:
    return copy.deepcopy(state.parent_state._draft.graph)


def three_colleagues() -> dict:
    graph = studio_graph()
    peer = next(agent for agent in graph["agents"] if agent["agentId"] == "agent-peer")
    link = graph["relationships"][0]
    for name in ("Second", "Third"):
        identifier = "agent-" + name.lower()
        graph["agents"].append({**peer, "agentId": identifier, "name": name})
        graph["relationships"].append(
            {**link, "relationshipId": "alpha-" + name.lower(), "targetAgentId": identifier}
        )
    return graph


def test_only_allowed_colleagues_are_offered_and_disabled_ones_say_so(tab):
    state = tab("agent-peer")
    assert [(row["name"], row["note"]) for row in state.colleagues] == [("Alpha entry", "")]
    HandoversState.search.fn(state, "nobody")
    assert not state.colleagues and state.unmatched == "No target matches this filter."
    state = tab()
    assert not state.colleagues
    remove(state, "Peer")
    assert [(row["name"], row["note"]) for row in state.colleagues] == [
        ("Peer", "Disabled, not offered to callers")
    ]
    state.parent_state.authorized = False
    assert not state.colleagues


def test_an_arrow_to_the_entry_agent_replaces_its_fixed_row_until_it_is_removed(tab):
    state = tab("agent-peer")
    before = draft(state)

    def entry_row():
        (row,) = [row for row in state.handovers if row["name"] == "Alpha entry"]
        return row["detail"], bool(row["id"])

    fixed = ("Entry agent of this community · can't be removed", False)
    assert entry_row() == fixed
    add(state, "peer", "agent-alpha")
    assert entry_row() == ("Same community", True)
    remove(state, "Alpha entry")
    assert entry_row() == fixed and draft(state) == before


def test_a_removal_and_an_addition_say_where_the_focus_goes(tab):
    state = tab(graph=three_colleagues())
    remove(state, "Peer")
    assert (state.moves, state.place, state.said) == (1, 0, "Removed the handover to Peer.")
    add(state, "peer", "agent-peer")
    assert (state.moves, state.place, state.said) == (2, 0, "Added a handover to Peer.")


@pytest.mark.parametrize("back", list(itertools.permutations(["Peer", "Second", "Third"])))
def test_removing_and_adding_again_gives_the_same_draft_also_after_a_save(tab, back):
    state = tab(graph=three_colleagues())
    before = draft(state)
    for name in ("Third", "Second", "Peer"):
        remove(state, name)
    run(state.parent_state, "save")
    for name in back:
        add(state, "peer", "agent-" + name.lower())
    assert draft(state) == before


def test_a_connection_belongs_to_the_community_of_the_agent(tab):
    state = tab("agent-peer")
    # A selection from the graph may name another community than the one of the agent.
    state.parent_state.selected_community_id = "community-beta"
    before = draft(state)
    assert [row["name"] for row in state.other_communities] == ["beta"]
    add(state, "direct", "community-beta")
    (added,) = draft(state)["communityConnections"][1:]
    assert (added["sourceCommunityId"], added["targetCommunityId"]) == (
        "community-alpha",
        "community-beta",
    )
    assert (state.place, state.said) == (1, "Added a handover to beta.")
    state.parent_state.selected_agent_id = "agent-alpha"
    assert "beta" in [row["name"] for row in state.handovers]
    assert not state.other_communities

    remove(state, "gamma")
    assert [(row["name"], row["note"]) for row in state.other_communities] == [
        ("gamma", "Disabled, not offered to callers")
    ]
    remove(state, "beta")
    add(state, "direct", "community-gamma")
    assert draft(state) == before
    add(state, "direct", "community-gamma")
    assert state.refusal and draft(state) == before


def test_only_the_confirmed_row_goes_when_a_handover_and_a_connection_share_an_id(tab):
    graph = studio_graph()
    graph["communityConnections"][0]["connectionId"] = graph["relationships"][0]["relationshipId"]
    for name, gone, kept in (
        ("gamma", "communityConnections", "relationships"),
        ("Peer", "relationships", "communityConnections"),
    ):
        state = tab(graph=copy.deepcopy(graph))
        remove(state, name)
        assert state.said == f"Removed the handover to {name}."
        assert (draft(state)[gone], draft(state)[kept]) == ([], graph[kept])


def test_removing_a_connection_warns_that_every_agent_loses_it(tab):
    state = tab()
    row = next(row for row in state.handovers if row["name"] == "gamma")
    assert "Every agent of alpha loses this handover" in row["warning"]
    assert not next(row for row in state.handovers if row["name"] == "Peer")["warning"]


def test_routing_changes_only_the_setting_of_that_community_also_at_the_limit(tab, monkeypatch):
    monkeypatch.setattr(handovers, "MAX_LINKS", 2)
    graph = studio_graph()
    routing = next(row["agentId"] for row in graph["agents"] if row["role"] == "routing")
    state = tab(routing)
    before = draft(state)
    assert state.can_add and not state.limit and not state.colleagues
    assert [row["name"] for row in state.other_communities] == ["beta"]
    assert [row["warning"] for row in state.handovers if row["name"] == "alpha"] == [
        "Routing no longer leads callers of any agent to alpha."
    ]
    add(state, "direct", "community-beta")
    assert (state.moves, state.said) == (1, "Added a handover to beta.")
    assert state.handovers[state.place]["name"] == "beta"
    # A list opened before beta became routable still offers it.
    state.parent_state.status = "Saved"
    generation, shown, added = state.generation, state.handovers, draft(state)
    add(state, "direct", "community-beta")
    assert state.refusal == "This handover is already in the draft."
    assert (state.moves, state.generation, state.status) == (1, generation, "Saved")
    assert (state.handovers, draft(state)) == (shown, added)
    remove(state, "beta")
    assert (state.moves, state.said) == (2, "Removed the handover to beta.")
    assert draft(state) == before
    remove(state, "alpha")
    changed = draft(state)
    assert (
        next(row for row in changed["communities"] if row["name"] == "alpha")["routable"] is False
    )
    add(state, "direct", "community-alpha")
    assert draft(state) == before


@pytest.mark.parametrize("role", ["welcome", "goodbye"])
def test_the_handovers_of_welcome_and_goodbye_never_change(tab, role):
    graph = studio_graph()
    state = tab(next(row["agentId"] for row in graph["agents"] if row["role"] == role))
    before = draft(state)
    assert not (state.can_add or state.colleagues or state.other_communities)
    for kind, target in (("direct", "community-beta"), ("peer", "agent-peer")):
        add(state, kind, target)
        assert state.refusal and draft(state) == before


def test_the_limit_also_applies_to_connections(tab, monkeypatch):
    state = tab()
    monkeypatch.setattr(handovers, "MAX_LINKS", 2)
    before = draft(state)
    add(state, "direct", "community-beta")
    assert state.refusal == state.limit and draft(state) == before


def test_a_refused_change_shows_its_message_until_another_agent_is_selected(tab):
    state = tab()
    before, shown = draft(state), state.handovers
    state.parent_state.error = "An earlier message"
    for identifier in ("agent-gamma", "agent-peer", "agent-deleted"):
        add(state, "peer", identifier)
        assert state.refusal and draft(state) == before
    add(state, "peer", "agent-gamma")
    assert "different communities" in state.refusal
    HandoversState.remove.fn(state, "peer", "already-removed")
    assert state.refusal == "This handover is no longer in the draft."
    assert (state.parent_state.error, state.handovers) == ("An earlier message", shown)
    state.parent_state.selected_agent_id = "agent-peer"
    assert not state.refusal


def test_the_limit_disables_adding_and_refuses_a_late_request(tab, monkeypatch):
    state = tab("agent-peer")
    HandoversState.set_open.fn(state, True)
    assert state.adding
    monkeypatch.setattr(handovers, "MAX_LINKS", 2)
    before = draft(state)
    add(state, "peer", "agent-alpha")
    assert state.refusal == state.limit
    assert state.limit == "The limit of 2 handovers and connections is reached."
    HandoversState.set_open.fn(state, True)
    assert not state.adding and draft(state) == before


def test_a_lost_editor_role_is_refused(tab, monkeypatch):
    state = tab()
    before, row = draft(state), state.handovers[0]

    def revoked(self):
        raise PermissionError

    monkeypatch.setattr(ConfigurationEditorState, "_services", revoked)
    with pytest.raises(PermissionError):
        HandoversState.remove.fn(state, row["kind"], row["id"])
    with pytest.raises(PermissionError):
        add(state, "peer", "agent-peer")
    assert draft(state) == before
