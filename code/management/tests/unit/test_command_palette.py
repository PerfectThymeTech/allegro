"""What the server returns to the "Jump to" dialog: per role, per open version and on failure."""

import asyncio
import copy
import time
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from reflex.istate.data import RouterData
from reflex.state import State
from reflex_base.registry import RegistrationContext

from management_app.adapters.audit_repository import LocalAuditRepository
from management_app.adapters.configuration_repository import LocalConfigurationRepository
from management_app.api.configuration import create_router
from management_app.page_registry import V2
from management_app.reflex_security import ReflexEventGuard
from management_app.security import (
    EntraPolicy,
    IdentityService,
    Principal,
    SessionStore,
    TokenVerifier,
)
from management_app.services.audit import AuditService
from management_app.state import command_palette
from management_app.state.command_palette import CommandPaletteState, Source
from management_app.state.configuration_editor import ConfigurationEditorState
from management_app.state.editor_draft import EditorDraft, EditorServices
from management_app.state.settings import SECTION_FIELDS, SECTION_LABELS, SETTING_LABELS

EDITOR, TESTER = "Configuration.Manager", "Conversation.Test"


class Tab:
    """One browser tab: a real session with a role, a real API and the tab's Reflex state."""

    def __init__(self, monkeypatch, validator, graph: dict, role: str) -> None:
        policy = EntraPolicy(
            tenant_id=str(uuid4()),
            client_id=str(uuid4()),
            api_audience=str(uuid4()),
            origin="https://localhost:8443",
            manager_role=EDITOR,
            manager_scope="Configuration.ReadWrite",
        )
        sessions = SessionStore(policy=policy)
        identity = IdentityService(
            policy=policy, verifier=TokenVerifier(policy=policy, keys=None), sessions=sessions
        )
        ticket = sessions.issue(
            Principal(str(uuid4()), policy.tenant_id, int(time.time()) + 300, (role,))
        )
        guard = ReflexEventGuard(identity=identity)
        cookie = f"{identity.cookie_name}={ticket.cookie}".encode()
        headers = [(b"origin", policy.origin.encode()), (b"cookie", cookie)]
        guard.connect(
            "tab",
            {
                "QUERY_STRING": "token=tab-token",
                "asgi.scope": {"type": "websocket", "headers": headers},
            },
        )
        store = LocalConfigurationRepository(validator=validator)
        asyncio.run(store.initialize(graph, actor_id="bootstrap"))
        api = FastAPI()
        api.include_router(
            create_router(
                repository=store,
                identity=identity,
                validator=validator,
                audit=AuditService(repository=LocalAuditRepository()),
            )
        )
        services = EditorServices(api=api, guard=guard)
        monkeypatch.setattr(ConfigurationEditorState, "_services", lambda _state: services)
        root = State(_reflex_internal_init=True)
        root.router = RouterData.from_router_data(
            {"pathname": "/", "asPath": "/", "sid": "tab", "token": "tab-token"}
        )
        self.palette = asyncio.run(root.get_state(CommandPaletteState))
        self.editor = asyncio.run(root.get_state(ConfigurationEditorState))

    def open_version(self, graph: dict) -> None:
        self.editor._draft = EditorDraft.from_revision(graph, '"older"')
        self.editor.authorized = True

    def load(self) -> None:
        asyncio.run(CommandPaletteState.load.fn(self.palette, str(uuid4())))

    def rows(self, kind: str) -> list[tuple[str, str]]:
        return [(row["name"], row["href"]) for row in self.palette.results if row["kind"] == kind]


@pytest.fixture
def tab(monkeypatch, validator, graph_v2):
    return lambda role=EDITOR: Tab(monkeypatch, validator, graph_v2, role)


def test_without_the_editor_role_nothing_is_returned(tab, graph_v2) -> None:
    tester = tab(TESTER)
    # Even a version that is still open in the tab stays out of the results.
    tester.open_version(graph_v2)
    tester.load()
    assert tester.palette.results == [] and tester.palette.failed == []
    assert tester.palette.status == "ready"


def test_authorization_ending_during_first_read_discards_results(monkeypatch, tab) -> None:
    resolve_services = ConfigurationEditorState._services
    editor = tab()
    services = editor.editor._services()
    services.api.state.editor_services = services
    context = SimpleNamespace(app=SimpleNamespace(api_transformer=services.api))
    monkeypatch.setattr(RegistrationContext, "ensure_context", lambda: context)
    monkeypatch.setattr(ConfigurationEditorState, "_services", resolve_services)

    read_active = LocalConfigurationRepository.read_active
    read_completed = False

    async def read_then_disconnect(repository):
        nonlocal read_completed
        revision = await read_active(repository)
        services.guard.disconnect("tab")
        read_completed = True
        return revision

    monkeypatch.setattr(LocalConfigurationRepository, "read_active", read_then_disconnect)
    assert editor.editor._draft is None
    editor.load()
    assert read_completed
    assert editor.palette.results == []


def test_an_editor_finds_agents_sections_and_settings(tab, graph_v2) -> None:
    editor = tab()
    # Two agents may share a name while they are being edited; each keeps its own row.
    graph_v2["agents"][3]["name"] = graph_v2["agents"][4]["name"] = "Same name"
    editor.open_version(graph_v2)
    editor.load()
    assert editor.palette.status == "ready"
    agents = [(agent["name"], "/studio?agent=" + agent["agentId"]) for agent in graph_v2["agents"]]
    assert editor.rows("Agent") == agents
    assert editor.rows("Section") == [
        (name, "/channels?section=" + section) for section, name in SECTION_LABELS.items()
    ]
    assert editor.rows("Setting") == [
        (SETTING_LABELS[field], "/channels?section=" + section)
        for section, fields in SECTION_FIELDS.items()
        for field in fields
    ]
    kinds = [row["kind"] for row in editor.palette.results]
    assert kinds == ["Agent"] * len(agents) + ["Section", *["Setting"] * 10] + [
        "Section",
        *["Setting"] * 3,
        "Section",
        "Setting",
        "Section",
        "Setting",
        "Section",
    ]


@pytest.mark.parametrize("personal", [False, True])
def test_agents_come_from_the_version_agent_studio_shows(
    monkeypatch, tab, graph_v2, personal
) -> None:
    """With personal drafts, Agent Studio replaces an open version that has no edits."""
    older = copy.deepcopy(graph_v2)
    older["agents"][3]["name"] = "Older name"
    editor = tab()
    if personal:
        services = editor.editor._services()

        async def request(*_arguments, path: str):
            assert path == "/draft/v1"
            return httpx.Response(200, json={"graph": graph_v2})

        class Drafts:
            guard = services.guard

        Drafts.request = staticmethod(request)
        monkeypatch.setattr(ConfigurationEditorState, "_services", lambda _state: Drafts())
        for module in ("command_palette", "configuration_editor"):
            monkeypatch.setattr(f"management_app.state.{module}.personal_drafts", lambda _s: True)
    names = [agent["name"] for agent in graph_v2["agents"]]
    editor.load()
    assert [name for name, _href in editor.rows("Agent")] == names
    editor.open_version(older)
    editor.load()
    assert ("Older name" in dict(editor.rows("Agent"))) is not personal
    editor.editor.status = "Unsaved"
    editor.load()
    assert "Older name" in dict(editor.rows("Agent"))


def sources(monkeypatch, **reads) -> None:
    rows = tuple(
        Source(name, "overview", read, lambda _state, data: rows_of(data))
        for name, read in reads.items()
    )
    monkeypatch.setattr(command_palette, "SOURCES", rows)


async def rows_of(names: list[str]) -> list[dict[str, str]]:
    return [{"kind": "Synthetic", "name": name, "href": "/"} for name in names]


@pytest.mark.parametrize("problem", ["failure", "timeout"])
def test_a_failed_source_is_named_and_the_others_stay(monkeypatch, tab, problem) -> None:
    async def works(_state):
        return ["Works"]

    async def broken(_state):
        if problem == "failure":
            raise RuntimeError("synthetic-private-detail")
        await asyncio.sleep(5)

    monkeypatch.setattr(command_palette, "READ_SECONDS", 0.05)
    sources(monkeypatch, Broken=broken, Working=works)
    editor = tab()
    editor.load()
    assert editor.palette.status == "failed" and editor.palette.failed == ["Broken"]
    assert editor.rows("Synthetic") == [("Works", "/")]


def test_a_slow_earlier_load_cannot_replace_a_later_one(monkeypatch, tab) -> None:
    editor = tab()

    async def scenario() -> None:
        release = asyncio.Event()
        answers = iter(("Earlier", "Later"))

        async def read(_state):
            answer = next(answers)
            if answer == "Earlier":
                await release.wait()
            return [answer]

        sources(monkeypatch, Synthetic=read)
        earlier = asyncio.create_task(CommandPaletteState.load.fn(editor.palette, "earlier"))
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        await CommandPaletteState.load.fn(editor.palette, "later")
        release.set()
        await earlier

    asyncio.run(scenario())
    assert editor.rows("Synthetic") == [("Later", "/")]
    assert (editor.palette.status, editor.palette.answered) == ("ready", "later")


def test_a_later_page_adds_a_source_without_a_dialog_change(monkeypatch, tab) -> None:
    from management_app.components.command_palette import command_palette as dialog

    async def read(_state):
        return ["Synthetic release"]

    releases = Source("Releases", "overview", read, lambda _state, data: rows_of(data))
    monkeypatch.setattr(command_palette, "SOURCES", (*command_palette.SOURCES, releases))
    tester = tab(TESTER)
    tester.load()
    assert tester.palette.results == [
        {"kind": "Synthetic", "name": "Synthetic release", "href": "/"}
    ]
    assert tester.palette.status == "ready"
    rendered = str(dialog(V2))
    assert '["page"] : "studio"' in rendered
    assert '["name"] : "Releases", ["page"] : "overview"' in rendered
