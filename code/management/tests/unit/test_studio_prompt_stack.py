"""The prompt stack of the Instructions tab: what it shows, counts, marks and refuses."""

import pytest

from management_app.pages.studio_inspector.instructions import PromptStackState
from management_app.services.default_prompts import (
    ADDITION_LIMIT,
    ANNOUNCE_RULE,
    TEXT_PLATFORM_RULES,
    VOICE_INSTRUCTIONS,
)
from management_app.state.configuration_editor import ConfigurationEditorState
from tests.browser.test_studio import studio_graph
from tests.unit.test_inspector_state import edit, opened  # noqa: F401 -- shared fixture

EVENTS = PromptStackState


@pytest.fixture
def stack(opened):  # noqa: F811 -- the shared fixture
    def open_with(agent: str = "agent-alpha", mode: str = "voice", **options) -> PromptStackState:
        editor = opened(**options).parent_state
        state = editor.get_substate([PromptStackState.get_name()])
        select(state, agent)
        EVENTS.set_stack_mode.fn(state, mode)
        return state

    return open_with


def select(state, agent: str) -> None:
    state.parent_state.selected_agent_id = agent
    EVENTS.enter_stack.fn(state, agent)


def with_settings(**settings) -> dict:
    return {**studio_graph(), "conversationSettings": settings}


def layer(state, key: str) -> dict:
    return next(row for row in state.stack if row["key"] == key)


def size(text: str) -> str:
    return f"{len(text.encode()):,} bytes"


@pytest.mark.parametrize("agent", ["agent-peer", "agent-alpha", "agent-welcome"])
@pytest.mark.parametrize("mode", ["voice", "text"])
def test_layers_come_in_the_order_the_agent_receives_them_with_their_size(stack, agent, mode):
    state = stack(agent, mode)
    assert [row["key"] for row in state.stack] == [
        "platformRules",
        "globalPrompt",
        "prompt",
        "addition",
    ]
    assert [row["locked"] for row in state.stack] == [True, True, False, False]
    assert layer(state, "prompt")["restorable"] == (agent == "agent-welcome")
    given = agent == "agent-alpha" and mode == "voice"
    assert layer(state, "addition")["size"] == (size("Speak slowly") if given else "empty")
    assert layer(state, "addition")["name"] == f"{mode.capitalize()} addition"
    frontend = [row["size"] for row in state.voice_frontend]
    assert frontend == ([size(VOICE_INSTRUCTIONS)] if mode == "voice" else [])
    # Closed layers send only their size to the browser.
    assert not any(row["text"] for row in state.stack + state.voice_frontend)


@pytest.mark.parametrize("personal", [False, True])
def test_shared_layers_show_the_loaded_settings_and_the_announce_rule(stack, personal):
    graph = with_settings(textGlobalPrompt="Grüße 😀", announceAgentChanges=True)
    state = stack(mode="text", graph=graph, personal=personal)
    assert layer(state, "globalPrompt")["size"] == size("Grüße 😀")
    EVENTS.toggle_layer.fn(state, "platformRules")
    assert layer(state, "platformRules")["text"] == TEXT_PLATFORM_RULES + "\n" + ANNOUNCE_RULE


def test_a_layer_with_only_spaces_is_empty(stack):
    state = stack(mode="text", graph=with_settings(textGlobalPrompt=" \n"))
    assert layer(state, "globalPrompt")["size"] == "empty"
    edit(state, "edit_agent", "agent-alpha", "textAddition", "  ")
    assert layer(state, "addition")["size"] == "empty"
    assert not layer(state, "addition")["mark"]


def test_another_agent_keeps_the_mode_and_closes_the_open_layer(stack):
    state = stack(mode="text")
    EVENTS.toggle_layer.fn(state, "prompt")
    assert [row["key"] for row in state.stack if row["open"]] == ["prompt"]
    for agent in ("agent-peer", "agent-alpha"):
        select(state, agent)
        assert state.stack_mode == "text"
        assert not any(row["open"] for row in state.stack)
    EVENTS.toggle_layer.fn(state, "prompt")
    EVENTS.enter_stack.fn(state, "agent-alpha")
    assert layer(state, "prompt")["open"]


def test_an_addition_is_new_or_changed_until_it_is_back_or_removed(stack):
    state = stack()
    assert not layer(state, "addition")["mark"]
    edit(state, "edit_agent", "agent-alpha", "voiceAddition", "Speak up")
    assert layer(state, "addition")["mark"] == "Changed"
    edit(state, "edit_agent", "agent-alpha", "voiceAddition", "Speak slowly")
    assert not layer(state, "addition")["mark"]
    EVENTS.set_stack_mode.fn(state, "text")
    edit(state, "edit_agent", "agent-alpha", "textAddition", "Write briefly")
    assert layer(state, "addition")["mark"] == "New"


def test_add_opens_an_empty_addition_and_remove_clears_it(stack):
    state = stack(mode="text")
    assert layer(state, "addition")["addable"]
    EVENTS.add_addition.fn(state)
    row = layer(state, "addition")
    assert row["open"] and not row["addable"] and state.status != "Unsaved"

    edit(state, "edit_agent", "agent-alpha", "textAddition", "Write briefly")
    EVENTS.remove_addition.fn(state)
    row = layer(state, "addition")
    assert row["addable"] and not row["open"] and not row["mark"]
    assert (
        "textAddition" not in state.selected_agent_row
        or not (state.selected_agent_row["textAddition"])
    )
    # The other mode has its own addition.
    EVENTS.set_stack_mode.fn(state, "voice")
    assert layer(state, "addition")["size"] == size("Speak slowly")


def test_a_text_over_its_own_limit_stays_counts_and_says_so(stack):
    state = stack()
    edit(state, "edit_agent", "agent-alpha", "voiceAddition", "ä" * (ADDITION_LIMIT // 2))
    row = layer(state, "addition")
    assert (row["size"], row["limit"], row["over"]) == ("4,096 bytes", "4,096 of 4,096 bytes", "")
    edit(state, "edit_agent", "agent-alpha", "voiceAddition", "a" * (ADDITION_LIMIT + 1))
    row = layer(state, "addition")
    assert (row["size"], row["limit"]) == ("4,097 bytes", "4,097 of 4,096 bytes")
    assert "Over the limit" in row["over"]


def test_a_refused_edit_keeps_the_last_text(stack):
    state = stack()
    before = layer(state, "prompt")["size"]
    ConfigurationEditorState.edit_agent.fn(state.parent_state, "missing", "prompt", "Other")
    assert state.error
    assert layer(state, "prompt")["size"] == before


def test_nothing_is_returned_without_the_editor_role(stack):
    state = stack()
    EVENTS.toggle_layer.fn(state, "prompt")
    assert layer(state, "prompt")["text"]
    state.parent_state.authorized = False
    assert state.stack == [] and state.voice_frontend == []
