"""The choice between the two text models of an agent, as an editor sees and changes it."""

import asyncio
import copy
from types import SimpleNamespace

import pytest

from management_app.models.configuration import ConfigurationGraph
from management_app.page_registry import LEGACY, V2
from management_app.state.configuration_editor import ConfigurationEditorState
from tests.browser.test_studio import studio_graph
from tests.unit.test_inspector_state import opened  # noqa: F401 - a fixture
from tests.unit.test_studio_toolbar import Background

FAST = {"runtime": {}, "status": {"text": {}, "fastText": {"deployment": "gpt-fixture-fast"}}}
STRONG_ONLY = {"runtime": {}, "status": {"text": {}}}


def row(editor, identifier: str) -> dict:
    return next(row for row in editor.agent_rows if row["agentId"] == identifier)


def choose(editor, identifier: str, value) -> None:
    ConfigurationEditorState.edit_agent.fn(editor, identifier, "model", value)


def read_models(monkeypatch, editor, *, status=200, body=None, failure=None, during=None):
    async def request(_sid, _token, method, *, path):
        assert (method, path) == ("GET", "/v1/status")
        if during:
            during()
        if failure:
            raise failure
        return SimpleNamespace(status_code=status, json=lambda: body)

    services = SimpleNamespace(request=request)
    with monkeypatch.context() as patch:
        patch.setattr(ConfigurationEditorState, "_services", lambda self: services)
        asyncio.run(ConfigurationEditorState.read_models.fn(Background(editor)))


@pytest.mark.parametrize(
    ("agent", "suggested"),
    [
        ("agent-welcome", "Fast"),
        ("agent-routing", "Fast"),
        ("agent-goodbye", "Thorough"),
        ("agent-alpha", "Thorough"),
    ],
)
def test_each_role_has_a_suggestion_that_chooses_nothing(opened, agent, suggested):  # noqa: F811
    shown = row(opened().parent_state, agent)
    assert f"{suggested} is suggested for this agent" in shown["modelHint"]
    assert shown["model"] == "thorough"


def test_fast_and_back_leaves_the_draft_as_it_was(opened):  # noqa: F811
    editor = opened().parent_state
    before = copy.deepcopy(editor._draft.graph)
    choose(editor, "agent-routing", "fast")
    assert not editor.error and row(editor, "agent-routing")["model"] == "fast"
    changed = [agent for agent in editor._draft.graph["agents"] if "model" in agent]
    assert [(agent["agentId"], agent["model"]) for agent in changed] == [("agent-routing", "fast")]
    ConfigurationGraph.model_validate(editor._draft.graph | {"schemaVersion": "2.5.0"})

    choose(editor, "agent-routing", "thorough")
    assert editor._draft.graph == before


@pytest.mark.parametrize("value", ["", "strong", "Fast", True])
def test_another_value_is_refused(opened, value):  # noqa: F811
    editor = opened().parent_state
    before = copy.deepcopy(editor._draft.graph)
    choose(editor, "agent-routing", value)
    assert editor.error and editor._draft.graph == before


def test_only_people_who_may_edit_can_change_it(opened, monkeypatch):  # noqa: F811
    editor = opened().parent_state
    before = copy.deepcopy(editor._draft.graph)

    def refuse(_self):
        raise PermissionError("editor_required")

    monkeypatch.setattr(ConfigurationEditorState, "_services", refuse)
    with pytest.raises(PermissionError, match="editor_required"):
        choose(editor, "agent-routing", "fast")
    assert editor._draft.graph == before


@pytest.mark.parametrize(
    ("answer", "shown"),
    [
        ({"body": FAST}, True),
        ({"body": STRONG_ONLY}, False),
        ({"body": {"runtime": {}, "status": None}}, False),
        ({"status": 503, "body": FAST}, False),
        ({"failure": TimeoutError()}, False),
    ],
    ids=["fast", "no-fast-model", "no-status", "unavailable", "timeout"],
)
def test_the_choice_is_shown_only_with_a_fast_model(opened, monkeypatch, answer, shown):  # noqa: F811
    graph = studio_graph() | {"schemaVersion": "2.5.0"}
    graph["agents"][1]["model"] = "fast"
    chosen = graph["agents"][1]["agentId"]
    editor = opened(graph=graph).parent_state
    before = copy.deepcopy(editor._draft.graph)
    editor.has_fast_model = not shown
    read_models(monkeypatch, editor, **answer)
    assert editor.has_fast_model is shown
    assert editor.error == ""
    # The stored choice stays, also while it is hidden.
    assert editor._draft.graph == before and row(editor, chosen)["model"] == "fast"


def test_a_late_answer_does_not_replace_a_newer_one(opened, monkeypatch):  # noqa: F811
    editor = opened().parent_state

    def newer():
        editor._models_request += 1
        editor.has_fast_model = True

    read_models(monkeypatch, editor, body=STRONG_ONLY, during=newer)
    assert editor.has_fast_model


def test_both_pages_read_the_models_after_the_configuration():
    for registry, route, enter in (
        (V2, "/studio", ConfigurationEditorState.enter_studio),
        (LEGACY, "/communities", ConfigurationEditorState.enter_view),
    ):
        page = next(page for page in registry.pages if page.route == route)
        assert page.bind(registry)[1] == [enter, ConfigurationEditorState.read_models]
