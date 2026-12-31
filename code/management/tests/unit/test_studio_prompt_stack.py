"""The prompt stack of the Instructions tab: what it shows, counts, marks and refuses."""

import asyncio
import copy
import re
from collections import Counter
from types import SimpleNamespace

import pytest

from management_app.components.studio_standard import StandardSystemState
from management_app.models.configuration import DESCRIPTION_LIMIT
from management_app.pages.studio_inspector.instructions import (
    MODES,
    PROMPT_LIMIT,
    PromptStackState,
)
from management_app.services.ai_introduction import AGENT_RULE
from management_app.services.default_prompts import (
    ADDITION_LIMIT,
    ANNOUNCE_RULE,
    COMPOSED_LIMIT,
    TEXT_PLATFORM_RULES,
    VOICE_INSTRUCTIONS,
    compose,
    composed_size,
)
from management_app.state.configuration_editor import ConfigurationEditorState
from tests.browser.test_studio import studio_graph
from tests.unit.test_inspector_state import edit, opened  # noqa: F401 -- shared fixture
from tests.unit.test_studio_toolbar import Background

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
    assert layer(state, "platformRules")["text"] == (
        f"{TEXT_PLATFORM_RULES}\n{ANNOUNCE_RULE}\n{AGENT_RULE}"
    )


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


def composed(state, mode: str) -> str:
    agents = state.parent_state._draft.graph["agents"]
    agent = next(a for a in agents if a["agentId"] == state.parent_state.selected_agent_id)
    return compose(state.parent_state._settings, agent, MODES[mode])


@pytest.mark.parametrize("mode", ["voice", "text"])
def test_total_and_preview_are_the_composed_text_with_unsaved_edits(stack, mode):
    graph = with_settings(voiceGlobalPrompt="Grüße 😀", announceAgentChanges=True)
    state = stack(mode=mode, graph=graph)
    edit(state, "edit_agent", "agent-alpha", "prompt", "Unsaved — not published")
    text = composed(state, mode)
    assert "Unsaved — not published" in text
    assert state.stack_total == f"{composed_size(text):,} of 36,864 bytes"
    assert AGENT_RULE in text and composed_size(text) == len(text.encode()) - len(AGENT_RULE) - 1
    assert state.preview_text == ""
    EVENTS.set_preview.fn(state, True)
    assert state.preview_text == text
    EVENTS.set_preview.fn(state, False)
    assert state.preview_text == ""


@pytest.mark.parametrize("mode", ["voice", "text"])
def test_the_warning_starts_one_byte_over_the_limit_like_publishing(stack, validator, mode):
    # Only full shared texts reach the limit while every text is within its own.
    shared = {mode + key: "g" * 8192 for key in ("PlatformRules", "GlobalPrompt")}
    graph = with_settings(**shared)
    state = stack("agent-peer", "text" if mode == "voice" else "voice", graph=graph)
    edit(state, "edit_agent", "agent-peer", "prompt", "p" * PROMPT_LIMIT)
    rest = COMPOSED_LIMIT - 2 * 8192 - PROMPT_LIMIT - 3 * len("\n\n")
    for extra in (0, 1):
        edit(state, "edit_agent", "agent-peer", mode + "Addition", "a" * (rest + extra))
        assert composed_size(composed(state, mode)) == COMPOSED_LIMIT + extra
        draft = {**copy.deepcopy(state.parent_state._draft.graph), "conversationSettings": shared}
        assert [issue["rule_id"] for issue in validator.validate(draft)] == (
            ["composed_limit"] if extra else []
        )
        # The warning names this mode although the other one is selected.
        assert state.over_limit == (
            f"{mode.capitalize()} has 36,865 of 36,864 bytes. Publishing will be refused."
            if extra
            else ""
        )


def test_the_warning_names_both_modes(stack):
    state = stack("agent-peer")
    edit(state, "edit_agent", "agent-peer", "prompt", "x" * (COMPOSED_LIMIT + 1))
    assert "Voice has " in state.over_limit and "Text has " in state.over_limit


def test_the_preview_closes_for_another_agent_and_without_the_editor_role(stack):
    state = stack()
    EVENTS.set_preview.fn(state, True)
    select(state, "agent-peer")
    assert state.preview_text == "" and not state.preview_open
    EVENTS.set_preview.fn(state, True)
    state.parent_state.authorized = False
    assert state.preview_text == state.stack_total == state.over_limit == ""


@pytest.mark.parametrize(
    ("agent", "entry"), [("agent-peer", False), ("agent-alpha", True), ("agent-welcome", None)]
)
def test_the_handover_description_is_only_for_ordinary_agents(stack, agent, entry):
    state = stack(agent)
    if entry is None:
        assert state.handover_description == []
        return
    edit(state, "edit_agent", agent, "description", "d" * (DESCRIPTION_LIMIT + 1))
    (row,) = state.handover_description
    assert row["entry"] == entry
    assert row["limit"] == "1,025 of 1,024 bytes" and row["over"]
    edit(state, "edit_agent", agent, "description", "d" * DESCRIPTION_LIMIT)
    assert not state.handover_description[0]["over"]
    state.parent_state.authorized = False
    assert state.handover_description == []


def test_try_in_test_lab_opens_it_or_says_which_role_is_missing():
    from management_app.pages.studio import studio_content

    page = str(studio_content().render())
    assert page.count("Try in Test Lab") == 2  # one with the role, one without
    reasons = Counter(re.findall(r'id:"([a-z-]*test-reason)"', page))
    assert reasons == {"studio-test-reason": 1, "prompt-stack-test-reason": 1}


STATUS = {
    "voice": {"model": "gpt-live-1"},
    "supportedVoices": [{"id": "marin", "name": "Marin"}, {"id": "quartz", "name": "Quartz"}],
    "defaults": {"voice": "marin"},
}


@pytest.fixture
def standard(stack, monkeypatch):
    def read(status: int = 200, body=None, failure=None, **settings) -> StandardSystemState:
        async def request(_sid, _token, method, *, path):
            assert (method, path) == ("GET", "/v1/status")
            if failure:
                raise failure
            return SimpleNamespace(status_code=status, json=lambda: body)

        editor = stack(graph=with_settings(**settings)).parent_state
        state = editor.get_substate([StandardSystemState.get_name()])
        services = SimpleNamespace(request=request)
        monkeypatch.setattr(ConfigurationEditorState, "_services", lambda self: services)
        asyncio.run(StandardSystemState.read_standard.fn(Background(state)))
        return state

    return read


def values(state) -> list[str]:
    return [part["value"] for part in state.standard_parts]


def test_the_bar_shows_the_model_the_voice_and_the_shared_texts(standard):
    known = {"runtime": {}, "status": STATUS}
    state = standard(body=known, voice="quartz", textPlatformRules="ä" * 600, textGlobalPrompt="")
    assert values(state) == [
        "gpt-live-1 · voice Quartz",
        f"Rules {1200 + len('\n' + AGENT_RULE):,} B · global prompt empty",
    ]
    assert values(standard(body=known))[0] == "gpt-live-1 · voice Marin"
    # Calls use the default voice when the catalog no longer has the chosen one.
    assert values(standard(body=known, voice="vesper"))[0] == "gpt-live-1 · voice Marin"
    state.parent_state.authorized = False
    assert state.standard_parts == []


@pytest.mark.parametrize(
    "outcome",
    [{"body": {"runtime": {}, "status": None}}, {"status": 503}, {"failure": TimeoutError()}],
)
def test_an_unreadable_status_leaves_the_model_unknown_without_an_error(standard, outcome, caplog):
    caplog.set_level("DEBUG")
    state = standard(**outcome, voice="quartz", textGlobalPrompt="Private global text")
    assert values(state)[0] == "model unknown · voice quartz"
    assert state.error == ""
    ConfigurationEditorState.edit_agent.fn(state, "missing", "prompt", "Private agent text")
    assert state.error
    assert "Private" not in caplog.text
    assert values(standard(**outcome))[0] == "model unknown · default voice"


def test_the_bar_is_between_the_canvas_and_the_warnings():
    from management_app.pages.studio import studio_content

    page = str(studio_content().render())
    order = ("CallerStudioCanvas", 'studio-standard"', 'studio-warnings"')
    places = [page.index(part) for part in order]
    assert places == sorted(places)
