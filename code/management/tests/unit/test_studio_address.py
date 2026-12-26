"""Agent Studio opened with an agent in its address."""

import asyncio
from types import SimpleNamespace

import pytest
from reflex.istate.data import RouterData

from management_app.page_registry import LEGACY, V2
from management_app.state.configuration_editor import ConfigurationEditorState
from management_app.state.editor_draft import EditorDraft


def address(state, query: str) -> None:
    state.router = RouterData.from_router_data({"pathname": "/studio", "asPath": "/studio" + query})


@pytest.fixture
def studio(monkeypatch, configuration_graph):
    """The editor state, with a read that returns the synthetic graph."""

    async def load(state):
        state._draft = EditorDraft.from_revision(
            {**configuration_graph, "id": "revision-one"}, '"etag-one"'
        )
        state.authorized = True
        yield

    monkeypatch.setattr(ConfigurationEditorState, "load", SimpleNamespace(fn=load))
    monkeypatch.setattr(ConfigurationEditorState, "_services", lambda _state: None)
    return ConfigurationEditorState(_reflex_internal_init=True)


def enter(state, query: str = "") -> list:
    """Run the v2 page's load handler; returns the browser events it sends."""
    address(state, query)
    entry = next(page.bind(V2)[1] for page in V2.pages if page.route == "/studio")

    async def run() -> list:
        return [event async for event in entry.fn(state) if event is not None]

    return asyncio.run(run())


def test_a_known_agent_is_selected_and_leaves_the_address(studio) -> None:
    (cleanup,) = enter(studio, "?agent=agent-alpha&other=agent-beta")
    assert (studio.selected_agent_id, studio.selected_community_id) == (
        "agent-alpha",
        "community-alpha",
    )
    assert studio.selection_error == ""
    assert "history.replaceState" in str(cleanup.args) and "agent-alpha" not in str(cleanup.args)

    # A reconnect loads the page again, now without the parameter.
    ConfigurationEditorState.pick.fn(studio, "a-agent-beta")
    assert enter(studio) == []
    assert studio.selected_agent_id == "agent-beta"


@pytest.mark.parametrize("unknown", ["agent-gone", "community-alpha", "%3Cscript%3E"])
def test_an_unknown_agent_replaces_an_earlier_selection_with_a_message(studio, unknown) -> None:
    enter(studio, "?agent=agent-alpha")
    enter(studio, "?agent=" + unknown)
    assert (studio.selected_agent_id, studio.selected_community_id) == ("", "")
    assert studio.selection_error == "Item unavailable"


def test_an_empty_agent_counts_as_none(studio) -> None:
    enter(studio, "?agent=agent-alpha")
    assert enter(studio, "?agent=") == []
    assert studio.selected_agent_id == "agent-alpha" and studio.selection_error == ""


def test_unpublished_edits_stay(studio) -> None:
    enter(studio)
    studio._draft.edit_agent("agent-beta", "prompt", "Synthetic unpublished edit")
    enter(studio, "?agent=agent-alpha")
    assert studio.selected_agent_id == "agent-alpha"
    prompts = {agent["prompt"] for agent in studio._draft.graph["agents"]}
    assert "Synthetic unpublished edit" in prompts


def test_a_refused_read_selects_nothing(studio, monkeypatch) -> None:
    async def refuse(state):
        state.authorized, state._draft = False, None
        yield

    monkeypatch.setattr(ConfigurationEditorState, "load", SimpleNamespace(fn=refuse))
    assert enter(studio, "?agent=agent-alpha") == []
    assert studio.selected_agent_id == ""


def test_the_legacy_page_keeps_its_load_handler() -> None:
    entries = [page.bind(LEGACY)[1] for page in LEGACY.pages if page.route == "/communities"]
    assert entries == [ConfigurationEditorState.enter_view]
