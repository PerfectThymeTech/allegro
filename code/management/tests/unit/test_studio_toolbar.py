"""The Agent Studio toolbar adds items through the existing editor actions and their rules."""

import copy
from types import SimpleNamespace

import pytest
import reflex as rx
from fastapi import HTTPException

from management_app.components import studio_menu
from management_app.components.studio_menu import StudioMenuState
from management_app.state import configuration_editor
from management_app.state.configuration_editor import ConfigurationEditorState
from management_app.state.editor_draft import EditorDraft

COMMUNITY = {"name": "Billing", "description": "Invoices", "entry": "Desk", "prompt": "Help"}


@pytest.fixture
def editor(monkeypatch):
    """The state of the toolbar with a loaded draft and an editor signed in."""
    context = SimpleNamespace(app=SimpleNamespace(api_transformer=None))
    monkeypatch.setattr(
        configuration_editor,
        "RegistrationContext",
        SimpleNamespace(ensure_context=lambda: context),
    )
    monkeypatch.setattr(ConfigurationEditorState, "_services", lambda self: None)

    def build(graph, *, community="", agent="", state=StudioMenuState):
        root = rx.State(_reflex_internal_init=True)
        value = root.get_substate(state.get_full_name().split("."))
        value._draft = EditorDraft.from_revision(graph, '"etag-one"')
        value.authorized = True
        value.selected_community_id, value.selected_agent_id = community, agent
        return value

    return build


def add(state, kind, data):
    StudioMenuState.open_add.fn(state, kind)
    assert state.adding == kind
    StudioMenuState.save_add.fn(state, data)


@pytest.mark.parametrize("kind", ["community", "agent", "handover", "connection", "routing"])
def test_each_add_changes_the_draft_and_selects_its_item(editor, graph_v2, kind):
    graph_v2["communities"][1]["routable"] = False
    graph_v2["relationships"], graph_v2["communityConnections"] = [], []
    agent = "agent-alpha" if kind in {"handover", "connection"} else ""
    state = editor(graph_v2, community="community-alpha", agent=agent)
    data = {
        "community": COMMUNITY,
        "agent": {"name": "Peer two", "prompt": "Help"},
        "handover": {"target": "agent-alpha-peer"},
        "connection": {"target": "community-beta"},
        "routing": {"target": "community-beta"},
    }[kind]
    add(state, kind, data)
    assert (state.adding, state.add_error, state.status) == ("", "", "Unsaved")
    graph, selected = state._draft.graph, (state.selected_community_id, state.selected_agent_id)
    if kind == "community":
        added = graph["communities"][-1]
        assert (added["name"], added["routingDescription"]) == ("Billing", "Invoices")
        assert selected == (added["communityId"], "")
    elif kind == "agent":
        assert graph["agents"][-1]["name"] == "Peer two"
        assert selected == ("community-alpha", graph["agents"][-1]["agentId"])
    elif kind == "handover":
        assert graph["relationships"][0]["targetAgentId"] == "agent-alpha-peer"
        assert selected == ("community-alpha", "agent-alpha")
    elif kind == "connection":
        assert graph["communityConnections"][0]["targetCommunityId"] == "community-beta"
        assert selected == ("community-alpha", "")
    else:
        assert graph["communities"][1]["routable"] is True
        assert selected == ("community-beta", "")


@pytest.mark.parametrize(
    "kind,data,message",
    [
        ("community", COMMUNITY | {"name": "Welcome"}, "Welcome is the name of a default"),
        ("handover", {"target": "agent-beta"}, "are in different communities"),
        ("connection", {"target": "default-goodbye"}, "are fixed"),
        ("connection", {"target": "community-beta"}, "already exists"),
        ("connection", {}, "unavailable"),
        ("routing", {"target": "community-gone"}, "not allowed"),
    ],
)
def test_a_refused_add_keeps_the_dialog_open_and_changes_nothing(
    editor, graph_v2, kind, data, message
):
    graph_v2["communities"][1]["routable"] = False
    graph_v2["relationships"] = []
    third = {**graph_v2["communities"][1], "communityId": "community-third", "name": "third"}
    graph_v2["communities"].append(third)
    state = editor(graph_v2, community="community-alpha", agent="agent-alpha")
    state.error = "Publishing failed"
    before = copy.deepcopy(state._draft.graph)
    add(state, kind, data)
    assert state.adding == kind and message in state.add_error
    assert state._draft.graph == before and state.status == ""
    assert (state.selected_community_id, state.selected_agent_id) == (
        "community-alpha",
        "agent-alpha",
    )
    assert state.error == "Publishing failed"
    StudioMenuState.close_add.fn(state)
    assert state.adding == state.add_error == "" and state._draft.graph == before


@pytest.mark.parametrize("kind", ["community", "agent"])
def test_an_add_without_a_loaded_configuration_keeps_the_dialog_open(editor, graph_v2, kind):
    state = editor(graph_v2, community="community-alpha")
    StudioMenuState.open_add.fn(state, kind)
    state._draft = None
    StudioMenuState.save_add.fn(state, COMMUNITY)
    assert (state.adding, state.add_error) == (kind, "Community change unavailable")


@pytest.mark.parametrize("kind", ["community", "agent", "handover", "connection", "routing"])
def test_an_add_after_the_editor_role_ended_changes_nothing(editor, graph_v2, monkeypatch, kind):
    graph_v2["communities"][1]["routable"] = False
    graph_v2["relationships"], graph_v2["communityConnections"] = [], []
    state = editor(graph_v2, community="community-alpha", agent="agent-alpha")
    before = copy.deepcopy(state._draft.graph)

    def denied(self):
        raise HTTPException(401)

    monkeypatch.setattr(ConfigurationEditorState, "_services", denied)
    target = {"handover": "agent-alpha-peer"}.get(kind, "community-beta")
    with pytest.raises(HTTPException):
        add(state, kind, COMMUNITY | {"target": target})
    assert state._draft.graph == before


@pytest.mark.parametrize(
    "kind,community,agent,limit,reason",
    [
        ("community", "", "", "MAX_COMMUNITIES", "limit of 2 communities"),
        ("community", "", "", "MAX_AGENTS", "limit of 6 agents"),
        ("agent", "", "", None, "Select a custom community"),
        ("agent", "default-routing", "", None, "Select a custom community"),
        ("agent", "community-alpha", "", "MAX_AGENTS", "limit of 6 agents"),
        ("handover", "community-alpha", "", None, "Select an agent"),
        ("handover", "default-routing", "agent-routing", None, "no possible handover target"),
        ("handover", "community-alpha", "agent-alpha", None, "no possible handover target"),
        ("handover", "community-alpha", "agent-alpha-peer", "MAX_LINKS", "limit of 2 handovers"),
        ("connection", "", "", None, "Select a custom community"),
        ("connection", "community-alpha", "", None, "no possible connection target"),
        ("connection", "community-beta", "", "MAX_LINKS", "limit of 2 handovers"),
        ("routing", "", "", None, "without a link from Routing"),
    ],
)
def test_an_entry_that_cannot_be_used_says_why_and_does_not_open(
    editor, graph_v2, monkeypatch, kind, community, agent, limit, reason
):
    if limit is not None:
        reached = {"MAX_COMMUNITIES": 2, "MAX_AGENTS": 6, "MAX_LINKS": 2}[limit]
        monkeypatch.setattr(studio_menu, limit, reached)
    state = editor(graph_v2, community=community, agent=agent)
    entry = next(row for row in state.add_entries if row["kind"] == kind)
    assert reason in entry["reason"]
    StudioMenuState.open_add.fn(state, kind)
    assert state.adding == ""


def test_the_limits_are_those_of_the_configuration_model():
    limits = (studio_menu.MAX_COMMUNITIES, studio_menu.MAX_AGENTS, studio_menu.MAX_LINKS)
    assert limits == (50, 200, 1000)
