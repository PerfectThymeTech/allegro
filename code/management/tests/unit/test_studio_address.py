"""Agent Studio opened with an agent in its address."""

import asyncio
import json
import subprocess
from types import SimpleNamespace
from urllib.parse import quote

import pytest
from reflex.istate.data import RouterData

from management_app.page_registry import LEGACY, V2
from management_app.state.configuration_editor import ConfigurationEditorState
from management_app.state.editor_draft import EditorDraft, forget_parameter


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
    entry, _models = next(page.bind(V2)[1] for page in V2.pages if page.route == "/studio")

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
    script = str(cleanup.args)
    assert "history.replaceState" in script
    # Only the value that was used is removed.
    assert "agent-alpha" in script and "agent-beta" not in script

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


def test_a_crafted_agent_is_only_text_in_the_clean_up(studio) -> None:
    crafted = '"); alert(1); ("<reflex.Var>1</reflex.Var>'
    (cleanup,) = enter(studio, "?agent=" + quote(crafted))
    assert studio.selection_error == "Item unavailable"
    script = cleanup.args[0][1]._var_value
    literal = json.dumps(crafted).replace("<", "\\u003c")
    assert json.loads(literal) == crafted and literal in script
    assert "alert" not in script.replace(literal, "")


@pytest.mark.parametrize(
    ("path", "parameter", "used", "query", "keep_query"),
    [
        ("/studio", "agent", "old", "agent=new&agent=old", True),
        ("/channels", "section", "voice", "section=voice&section=text", True),
        ("/studio", "agent", "old", "agent=old&agent=old", False),
    ],
    ids=["new-first", "new-last", "all-consumed"],
)
def test_address_cleanup_preserves_a_different_parameter_value(
    path: str, parameter: str, used: str, query: str, keep_query: bool
) -> None:
    cleanup = forget_parameter(path, parameter, used).args[0][1]._var_value
    script = f"""
        globalThis.location = {{href: process.argv[1]}};
        globalThis.history = {{replaceState: (_state, _title, address) => {{
            location.href = address.href;
        }}}};
        {cleanup}
        console.log(location.href);
    """
    base = f"https://example.test{path}?other=kept"
    result = subprocess.run(
        ["node", "-e", script, f"{base}&{query}#fragment"],
        capture_output=True,
        check=True,
        text=True,
        timeout=10,
    )
    expected = f"{base}&{query}" if keep_query else base
    assert result.stdout.strip() == f"{expected}#fragment"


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
    assert entries == [[ConfigurationEditorState.enter_view, ConfigurationEditorState.read_models]]
