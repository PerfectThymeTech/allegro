"""What the inspector header says about the selected agent, before and after a save."""

import asyncio
import copy
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
import reflex as rx

from management_app.services.draft_changes import compare
from management_app.state import agent_history, configuration_editor
from management_app.state.configuration_editor import ConfigurationEditorState
from management_app.state.drafts import DraftState
from management_app.state.inspector import InspectorState
from tests.browser.test_studio import studio_graph


class Server:
    """The configuration endpoints and the saved draft, reduced to one editor."""

    def __init__(self, graph: dict, *, personal: bool):
        self.live, self.saved, self.personal = graph, copy.deepcopy(graph), personal
        self.guard = SimpleNamespace(authorize=lambda sid, token: "editor-one")
        self.reviewed = None

    async def request(self, sid, token, method, *, graph=None, etag=None, path=""):
        if method == "PUT" and self.personal:
            self.saved = graph["graph"]
        elif method == "PUT":
            self.live = graph
        body = {**self.live, "revisionNumber": 1, "publication": {}}
        if self.personal:
            now = datetime.now(UTC)
            changes = compare(self.live, self.saved, actor="editor-one", now=now)
            body = {
                "graph": self.saved,
                "version": "v" * 32,
                "operation": "synthetic-operation",
                "liveEtag": '"etag-one"',
                "revisionNumber": 1,
                "nextRevision": 2,
                "updateRequired": False,
                "changes": [
                    {"key": c.key, "label": c.label, "actor": c.actor, "edited_at": "now"}
                    for c in changes
                ],
            }
        return httpx.Response(200, json=copy.deepcopy(body), headers={"ETag": '"etag-one"'})


@pytest.fixture
def opened(monkeypatch):
    def open_with(*, personal: bool = False, graph: dict | None = None):
        server = Server(graph or studio_graph(), personal=personal)
        monkeypatch.setattr(configuration_editor, "personal_drafts", lambda services: personal)
        monkeypatch.setattr(ConfigurationEditorState, "_services", lambda self: server)
        # Draft state exists only on a personal-draft host, before the session starts.
        assert DraftState in rx.State.get_substates()
        root = rx.State(_reflex_internal_init=True)
        state = root.get_substate(InspectorState.get_full_name().split("."))
        run(state.parent_state, "load")
        assert state.authorized
        return state

    return open_with


def run(editor, event: str, *arguments) -> None:
    async def drain():
        async for _update in getattr(ConfigurationEditorState, event).fn(editor, *arguments):
            pass

    asyncio.run(drain())


def changed(state) -> bool:
    async def read():
        return await state.agent_changed

    return asyncio.run(read())


def edit(state, event: str, *arguments) -> None:
    getattr(ConfigurationEditorState, event).fn(state.parent_state, *arguments)
    assert not state.error


@pytest.mark.parametrize(
    ("agent", "role", "words", "tools", "handovers"),
    [
        ("agent-alpha", "Specialist · Entry agent of alpha", [], "1 tool", "1 handover"),
        ("agent-peer", "Specialist · Agent in alpha", ["Disabled"], "", "1 handover"),
        ("agent-beta", "Specialist · Entry agent of beta", ["Community unreachable"], "", ""),
        (
            "agent-gamma",
            "Specialist · Entry agent of gamma",
            ["Disabled", "Community invalid", "Community disabled"],
            "",
            "",
        ),
        ("agent-welcome", "Pre-defined · Entry agent of Welcome", [], "", ""),
    ],
)
def test_the_header_text_of_each_kind_of_agent(opened, agent, role, words, tools, handovers):
    state = opened()
    state.parent_state.selected_agent_id = agent
    assert state.agent_role == role
    assert state.agent_states == words
    assert (state.agent_tools, state.agent_handovers) == (tools, handovers)
    reason = state.agent_switch_reason
    assert ("pre-defined agent" in reason) if agent == "agent-welcome" else not reason


def test_counts_name_more_than_one_in_the_plural(opened):
    graph = studio_graph()
    link = graph["relationships"][0]
    back = {"sourceAgentId": link["targetAgentId"], "targetAgentId": link["sourceAgentId"]}
    graph["relationships"].append({**link, **back, "relationshipId": "peer-alpha"})
    state = opened(graph=graph)
    state.parent_state.selected_agent_id = "agent-alpha"
    assert state.agent_handovers == "2 handovers"


def test_nothing_is_shown_without_an_authorized_draft(opened):
    state = opened()
    state.parent_state.selected_agent_id = "agent-peer"
    state.parent_state.authorized = False
    assert not any((state.agent_role, state.agent_states, state.agent_tools, changed(state)))


@pytest.mark.parametrize("personal", [False, True], ids=["publish", "personal-draft"])
def test_changed_lasts_until_the_agent_is_published_or_undone(opened, personal):
    state = opened(personal=personal)
    state.parent_state.selected_agent_id = "agent-alpha"
    assert not changed(state)
    edit(state, "edit_agent", "agent-alpha", "prompt", "Edited")
    assert changed(state)
    edit(state, "edit_agent", "agent-alpha", "prompt", "Synthetic approved prompt")
    assert not changed(state)

    edit(state, "edit_agent", "agent-alpha", "prompt", "Edited")
    run(state.parent_state, "save")
    assert not state.error
    # Without personal drafts, saving publishes.
    assert changed(state) is personal
    state.parent_state.selected_agent_id = "agent-peer"
    assert not changed(state)

    state.parent_state.selected_agent_id = "agent-alpha"
    if personal:
        edit(state, "edit_agent", "agent-alpha", "prompt", "Synthetic approved prompt")
        run(state.parent_state, "save")
        assert not changed(state)


def test_changed_covers_own_settings_and_tools_but_not_handovers(opened):
    state = opened()
    state.parent_state.selected_agent_id = "agent-alpha"
    edit(state, "delete_relationship", "alpha-peer")
    assert not changed(state)
    # The graph stores an empty addition; the editor removes the field instead.
    edit(state, "edit_agent", "agent-alpha", "textAddition", "Short")
    edit(state, "edit_agent", "agent-alpha", "textAddition", "")
    assert not changed(state)
    edit(state, "delete_tool", "tool-public")
    assert changed(state)


def test_a_new_agent_is_changed_until_it_is_published(opened):
    state = opened()
    edit(state, "add_agent", {"community": "community-alpha", "name": "New", "prompt": "Help"})
    assert state.selected_agent_id
    assert changed(state)


def test_a_history_row_reads_utc_and_never_guesses_a_missing_author():
    row = agent_history._row(
        {
            "number": 7,
            "publishedAt": "2026-03-05T01:14:09+02:00",
            "author": "",
            "created": False,
        }
    )
    assert row["date"] == "2026-03-04 23:14 UTC"
    assert row["author"] == "Author not recorded"
