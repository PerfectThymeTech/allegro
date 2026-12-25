"""A draft 503 shows one message on every editor path and reveals nothing about capacity."""

import asyncio
from types import SimpleNamespace

import httpx
import pytest

MESSAGE = "Temporarily unavailable. Reload to check saved changes, then try again."
VIEW = {"version": "v" * 32, "operation": "synthetic-operation", "liveEtag": '"etag-one"'}


@pytest.fixture
def unavailable(monkeypatch):
    from management_app.state import configuration_editor, drafts, settings

    for module in (configuration_editor, drafts, settings):
        monkeypatch.setattr(module, "personal_drafts", lambda services: True)
    requests = []

    async def request(*args, **kwargs):
        requests.append(kwargs)
        return httpx.Response(
            503, json={"code": "configuration_unavailable", "correlationId": "c" * 32}
        )

    guard = SimpleNamespace(authorize=lambda sid, token: None)
    return SimpleNamespace(request=request, guard=guard), requests


def saved_drafts():
    return SimpleNamespace(_save=lambda page, **section: VIEW | {"action": "save"} | section)


async def drain(events):
    async for _update in events:
        pass


def test_studio_save(monkeypatch, unavailable, configuration_graph):
    from management_app.state.configuration_editor import ConfigurationEditorState
    from management_app.state.editor_draft import EditorDraft

    services, requests = unavailable
    draft = EditorDraft.from_revision({**configuration_graph, "id": "revision-one"}, '"etag-one"')

    async def get_state(self, owner):
        return saved_drafts()

    monkeypatch.setattr(ConfigurationEditorState, "_editing", lambda self: draft)
    monkeypatch.setattr(ConfigurationEditorState, "_services", lambda self: services)
    monkeypatch.setattr(ConfigurationEditorState, "get_state", get_state)
    state = ConfigurationEditorState(_reflex_internal_init=True)
    asyncio.run(drain(state.save()))
    assert requests[0]["path"] == "/draft/v1"
    assert state.error == MESSAGE and state.status == "Unsaved" and not state.busy
    assert draft.etag == '"etag-one"' and not state.errors


def test_settings_save(monkeypatch, unavailable, configuration_graph):
    from management_app.state import settings
    from management_app.state.settings import SettingsState

    services, requests = unavailable

    async def get_state(self, owner):
        return saved_drafts()

    monkeypatch.setattr(settings, "check", lambda *args: {})
    monkeypatch.setattr(SettingsState, "_services", lambda self: services)
    monkeypatch.setattr(SettingsState, "get_state", get_state)
    state = SettingsState(_reflex_internal_init=True)
    state.read_only = False
    state._defaults = {
        "voice": state.voice,
        "maxOutputTokens": state.max_tokens or "1",
        "idleTimeoutSeconds": state.idle or "1",
    }
    state.max_tokens = str(state._defaults["maxOutputTokens"])
    state.idle = str(state._defaults["idleTimeoutSeconds"])
    state._revision = {**configuration_graph, "id": "revision-one"}
    asyncio.run(drain(state.publish()))
    assert requests[0]["path"] == "/draft/v1"
    assert state.message == MESSAGE and not state.busy


@pytest.mark.parametrize("outdated", [True, False], ids=["update", "publish"])
def test_review_update_and_publish(monkeypatch, unavailable, outdated):
    from management_app.state.drafts import DraftState

    services, requests = unavailable

    async def draft_services(self):
        return services

    monkeypatch.setattr(DraftState, "_services", draft_services)
    state = DraftState(_reflex_internal_init=True)
    state._review = dict(VIEW)
    state.ready = state.reviewing = True
    state.outdated = outdated
    asyncio.run(state.apply_review())
    assert requests[0]["graph"]["action"] == ("update" if outdated else "publish")
    assert state.blockers == [MESSAGE] and state.reviewing


def test_discard(monkeypatch, unavailable):
    from management_app.state.drafts import DraftState

    services, requests = unavailable
    editor = SimpleNamespace(_services=lambda: services, busy=False, dirty=False)

    async def get_state(self, owner):
        return editor

    monkeypatch.setattr(DraftState, "get_state", get_state)
    state = DraftState(_reflex_internal_init=True)
    state._views = {"studio": dict(VIEW)}
    asyncio.run(state.discard("studio", "all"))
    assert requests[0]["graph"]["action"] == "discard"
    assert state.notice == MESSAGE
