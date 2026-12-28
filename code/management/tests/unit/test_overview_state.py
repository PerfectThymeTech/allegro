"""The Overview's own reads: who may read the live revision and the drafts, and what is shown."""

import asyncio
import json
import logging
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI, HTTPException

from management_app.page_registry import LEGACY, V2
from management_app.security import Principal
from management_app.services.attention import FAILED, LATE, VOICE, Check
from management_app.services.attention import checked as check_of
from management_app.state import editor_draft
from management_app.state import overview as module
from management_app.state.overview import OverviewState
from management_app.state.status import StatusState
from tests.conftest import configuration_graph_document
from tests.integration.test_live_composition import (  # noqa: F401  (fixture and helpers)
    TENANT,
    compose,
    reflex_environment,
    settings_for,
)
from tests.unit.test_live_settings import INT_SHELL
from tests.unit.test_release_card_state import checked

EDITOR, TESTER = "Caller.Editor", "Caller.Tester"
MINE = {"id": "a" * 32, "mine": True, "author": "Ada Example", "items": 1}
THEIRS = {"id": "c" * 32, "mine": False, "author": "Grace Example", "items": 1}
DRAFTS, REVIEW = "/draft/v1/drafts", "/draft/v1/review"
PROBLEM = {"path": "/communities/0", "rule_id": "community_description_required"}


class Page:
    """The Overview's state behind the lock that Reflex gives a background event."""

    def __init__(self, sid, token):
        session = SimpleNamespace(session_id=sid, client_token=token)
        self.__dict__.update(
            state=OverviewState(_reflex_internal_init=True),
            router=SimpleNamespace(session=session),
            written=asyncio.Event(),
            shown=[],
        )

    def __getattr__(self, name):
        return getattr(self.state, name)

    def __setattr__(self, name, value):
        setattr(self.state, name, value)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        self.shown.append(attention(self))
        self.written.set()

    async def until_incomplete(self):
        async with asyncio.timeout(5):
            while not self.attention_incomplete and not self.attention_error:
                self.written.clear()
                await self.written.wait()

    async def run(self, event=OverviewState.load):
        """Finish a background event and return what it sent to the browser."""
        return [sent async for sent in event.fn(self)]


class Host:
    """The composed services with a live graph and scripted answers of the draft routes."""

    def __init__(self, monkeypatch, *, drafts=True):
        self.state = composed(monkeypatch, V2)
        self.graph = configuration_graph_document() | {"revisionNumber": 13}
        self.answers = {DRAFTS: {"drafts": []}}
        self.requests = []
        self.reading = asyncio.Event()
        self.during = lambda path: None
        existing = self.state.overview_services
        self.state.overview_services = type(existing)(
            existing.guard, existing.test_role, self.read_active
        )
        if drafts:
            monkeypatch.setattr(editor_draft, "personal_drafts", lambda _services: True)
            self.state.editor_services = SimpleNamespace(request=self.request, guard=existing.guard)
        api = FastAPI()
        api.state = self.state
        context = SimpleNamespace(app=SimpleNamespace(api_transformer=api))
        registration = SimpleNamespace(ensure_context=lambda: context)
        monkeypatch.setattr(module, "RegistrationContext", registration)

    async def _reply(self, path, answer):
        self.requests.append(path)
        self.reading.set()
        if waits := self.during(path):
            await waits
        if isinstance(answer, Exception):
            raise answer
        return answer

    async def read_active(self):
        found = await self._reply("live", self.graph)
        return found and (found, '"etag"')

    async def request(self, _sid, _token, method, *, path):
        body = await self._reply(path, self.answers.get(path))
        return httpx.Response(200 if body else 503, json=body, request=httpx.Request(method, "/"))

    def draft(self, *, others=(), **review):
        """The person has a draft, and its check answers with these values."""
        self.answers = {DRAFTS: {"drafts": [MINE, *others]}, REVIEW: checked(**review)}

    def open(self, *roles):
        self.page = Page(*connect(self.state, *roles))
        asyncio.run(self.page.run())
        return self.page

    def end(self, page):
        self.state.overview_services.guard.disconnect(page.router.session.session_id)


@pytest.fixture
def host(monkeypatch):
    return Host(monkeypatch)


async def reached(host):
    """Wait until a read has started."""
    async with asyncio.timeout(5):
        await host.reading.wait()


def attention(page):
    titles = [item["title"] for item in page.attention_items]
    return titles, page.attention_loading, page.attention_error, page.attention_incomplete


def release(page):
    return page.draft, page.changes, page.result


def composed(monkeypatch, registry):
    settings = settings_for(monkeypatch, INT_SHELL if registry.v2 else {})
    return asyncio.run(compose(settings, registry=registry)).api.state


def connect(state, *roles: str, person: str = "") -> tuple[str, str]:
    identity = state.management_identity
    principal = Principal(person or str(uuid4()), TENANT, int(time.time()) + 300, roles)
    ticket = identity.sessions.issue(principal)
    sid, token = uuid4().hex, uuid4().hex
    state.overview_services.guard.connect(
        sid,
        {
            "QUERY_STRING": "token=" + token,
            "asgi.scope": {
                "type": "websocket",
                "headers": [
                    (b"origin", identity.policy.origin.encode()),
                    (b"cookie", f"{identity.cookie_name}={ticket.cookie}".encode()),
                ],
            },
        },
    )
    return sid, token


def test_only_an_editor_reads_more_than_two_values_and_nobody_else_reads_any(monkeypatch):
    state = composed(monkeypatch, V2)
    services = state.overview_services
    document = configuration_graph_document() | {"revisionNumber": 13}
    for row in document["communities"]:
        row["routable"] = False
    document["communities"][0]["name"] = ""
    names = tuple(row["name"] or "Unnamed community" for row in document["communities"])
    services = type(services)(
        services.guard, services.test_role, AsyncMock(return_value=(document, '"etag"'))
    )
    for role, unreachable in ((EDITOR, names), (TESTER, ())):
        found = asyncio.run(services.live_revision(*connect(state, role)))
        assert found == (document["revisionNumber"], True, unreachable)
        assert services.authorize(*connect(state, role)) is (role == EDITOR)
        assert services.person(*connect(state, role, person="p-1")) == "p-1"
    for roles in ((), ("Caller.Runtime",)):
        with pytest.raises(HTTPException) as refused:
            asyncio.run(services.live_revision(*connect(state, *roles)))
        assert refused.value.status_code == 403
        with pytest.raises(HTTPException) as refused:
            services.person(*connect(state, *roles))
        assert refused.value.status_code == 403


@pytest.mark.parametrize(
    ("graph", "text"),
    [
        (None, "Nothing is live yet"),
        (RuntimeError("synthetic"), "Live revision can't be read"),
    ],
)
def test_nothing_published_and_a_failed_read_are_told_apart(host, graph, text):
    host.graph = graph
    assert host.open(TESTER).headline == text


def test_the_legacy_shell_has_no_live_revision_reader(monkeypatch):
    assert not hasattr(composed(monkeypatch, LEGACY), "overview_services")


def test_dataset_agents_authorizes_before_returning_the_role_limited_projection(monkeypatch):
    state = composed(monkeypatch, V2)
    existing = state.overview_services
    read_active = AsyncMock(
        return_value=({"agents": [{"name": "Current"}, {"name": "Unrelated"}]}, '"etag"')
    )
    services = type(existing)(existing.guard, existing.test_role, read_active)
    expected = {"Current", "Retired"}

    with pytest.raises(HTTPException) as refused:
        asyncio.run(services.dataset_agents(*connect(state), expected))
    assert refused.value.status_code == 403
    read_active.assert_not_awaited()

    assert asyncio.run(services.dataset_agents(*connect(state, TESTER), expected)) == (
        [],
        {"Retired"},
    )
    assert asyncio.run(services.dataset_agents(*connect(state, EDITOR), expected)) == (
        ["Current", "Unrelated"],
        {"Retired"},
    )


@pytest.mark.parametrize(
    ("review", "result"),
    [
        ({}, "Passed"),
        ({"blockers": [PROBLEM, PROBLEM | {"rule_id": "schema"}]}, "2 problems"),
        ({"unreachable": ["billing"]}, "1 warning"),
        ({"blockers": [PROBLEM], "unreachable": ["billing"]}, "1 problem"),
        ({"updateRequired": True, "blockers": [PROBLEM]}, "Update your draft first"),
    ],
)
def test_an_editor_sees_the_own_draft_with_the_result_of_its_check(host, review, result):
    host.draft(nextRevision=14, **review)
    page = host.open(EDITOR)
    assert (page.headline, page.live) == ("Live on revision R13", "R13 live")
    assert release(page) == ("Draft R14", "1 change", result)
    assert (page.can_release, page.live_loading, page.draft_loading) == (True, False, False)
    assert page.announcement == f"Release: R13 live. Draft R14, 1 change, {result}."


def test_a_draft_without_changes_counts_as_no_draft(host):
    assert release(host.open(EDITOR)) == ("", "", "")
    assert host.page.announcement == "Release: R13 live. You have no draft."
    host.draft(changes=[])
    assert release(host.open(EDITOR)) == ("", "", "")


def test_of_a_colleagues_draft_only_the_number_reaches_the_page(host):
    host.answers[DRAFTS] = {"drafts": [THEIRS]}
    page = host.open(EDITOR)
    assert (page.colleagues, release(page)) == ("1 colleague has a draft", ("", "", ""))
    assert REVIEW not in host.requests
    host.draft(others=[THEIRS, THEIRS | {"id": "d" * 32}])
    page = host.open(EDITOR)
    assert page.colleagues == "2 colleagues have drafts"
    sent = json.dumps(page.state.dict(), default=str)
    assert "Grace" not in sent
    assert "Example" not in sent


def test_without_drafts_per_user_nothing_reads_or_mentions_them(monkeypatch):
    host = Host(monkeypatch, drafts=False)
    page = host.open(EDITOR)
    assert (page.live, page.has_drafts, page.can_release) == ("R13 live", False, True)
    assert host.requests == ["live"]
    assert page.announcement == "Release: R13 live."


def test_a_tester_sees_only_the_live_revision_and_no_button(host):
    host.draft(others=[THEIRS])
    page = host.open(TESTER)
    assert (page.live, page.has_drafts, page.can_release) == ("R13 live", False, False)
    assert (host.requests, page.colleagues) == (["live"], "")


def test_nothing_published_and_nothing_enabled_are_not_errors(host):
    for row in host.graph["communities"]:
        row["enabled"] = False
    for graph in (host.graph, None):
        host.graph = graph
        page = host.open(EDITOR)
        assert (page.headline, page.live) == ("Nothing is live yet", "Nothing live")
        assert page.live_error == ""


def test_a_failed_read_leaves_the_other_one_on_the_card(host):
    host.draft()
    host.graph = RuntimeError("synthetic")
    page = host.open(EDITOR)
    assert page.headline == page.live_error == "Live revision can't be read"
    assert (page.live, page.draft, page.draft_error) == ("", "Draft R4", "")
    host.graph = configuration_graph_document() | {"revisionNumber": 13}
    del host.answers[REVIEW]
    page = host.open(EDITOR)
    assert (page.live, page.live_error, page.can_release) == ("R13 live", "", True)
    assert (page.draft, page.draft_error) == ("", "Your draft can't be read")


def test_a_role_that_ends_during_a_read_leaves_nothing_on_the_page(host):
    host.draft(others=[THEIRS])
    page = Page(*connect(host.state, EDITOR))
    host.during = lambda path: host.end(page) if path in ("live", REVIEW) else None
    asyncio.run(page.run())
    assert (page.live, page.live_error) == ("", "Live revision can't be read")
    assert (release(page), page.colleagues) == (("", "", ""), "")
    asyncio.run(page.run(OverviewState.refresh))
    assert (page.has_drafts, page.can_release) == (False, False)


def test_an_older_load_that_ends_last_writes_nothing(host):
    async def overtaken():
        page, gate = Page(*connect(host.state, EDITOR)), asyncio.Event()
        host.during = lambda path: gate.wait() if path == "live" else None
        older = asyncio.create_task(page.run())
        await reached(host)
        host.during, host.graph = lambda path: None, host.graph | {"revisionNumber": 14}
        await page.run()
        gate.set()
        await older
        return page

    assert asyncio.run(overtaken()).live == "R14 live"


def test_a_silent_refresh_keeps_the_values_and_moves_the_focus_only_from_a_lost_control(host):
    host.draft()
    page = host.open(EDITOR)

    async def refreshed():
        gate = asyncio.Event()
        host.reading = asyncio.Event()
        host.during = lambda path: gate.wait()
        running = asyncio.create_task(page.run(OverviewState.refresh))
        await reached(host)
        kept = (page.live, page.draft, page.live_loading, page.draft_loading)
        gate.set()
        return kept, await running

    kept, sent = asyncio.run(refreshed())
    assert kept == ("R13 live", "Draft R4", False, False)
    assert (sent, page.announcement) == ([], "")
    host.answers = {DRAFTS: {"drafts": []}}
    _kept, sent = asyncio.run(refreshed())
    assert ("overview-release" in str(sent), page.draft) == (True, "")


def test_the_logs_hold_no_name_or_content_of_the_configuration(host, caplog):
    caplog.set_level(logging.DEBUG)
    host.draft(others=[THEIRS], unreachable=["billing"])
    host.open(EDITOR)
    host.answers[REVIEW] = ValueError("Billing desk")
    host.graph = ValueError("alpha")
    assert host.open(EDITOR).draft_error
    for text in ("Billing", "alpha", "Synthetic", "Example"):
        assert text not in caplog.text


ONE = ["1 community can't be reached"]
NO_CALL = Check(True, {"key": VOICE, "title": "No voice call yet"})


def test_the_own_draft_comes_before_the_live_revision(host):
    for row in host.graph["communities"]:
        row["routable"] = False
    count = len(host.graph["communities"])
    page = host.open(EDITOR)
    assert page.attention_items[0]["title"].startswith(str(count))
    assert page.attention_items[0]["detail"].endswith(" · Live")
    host.draft(unreachable=["billing"])
    page = host.open(EDITOR)
    assert attention(page) == (ONE, False, "", False)
    assert page.attention_items[0]["detail"] == "Billing · In your draft"
    assert page.attention_said == "Needs attention: 1 community can't be reached."
    host.draft()
    assert attention(host.open(EDITOR)) == ([], False, "", False)
    assert host.page.attention_said == "Needs attention: Nothing needs attention."
    assert attention(host.open(TESTER)) == ([], False, "", False)


def test_a_failed_check_never_hides_the_other_one(host):
    host.answers = {}
    assert attention(host.open(EDITOR)) == ([], False, "Checks unavailable", False)
    page = host.open(EDITOR, TESTER)
    assert attention(page) == ([], True, "", False)
    page._look(VOICE, NO_CALL, announce=True)
    assert attention(page) == (["No voice call yet"], False, "", True)
    page._look(VOICE, Check(problem=FAILED), announce=True)
    assert attention(page) == ([], False, "Checks unavailable", False)


@pytest.mark.parametrize("event", ["load", "refresh"])
def test_the_list_and_the_review_share_one_limit_and_a_late_answer_still_counts(
    host, monkeypatch, event
):
    host.draft(unreachable=["billing"])
    page = host.open(EDITOR)
    limits = []

    async def late():
        passed = asyncio.Event()
        page.__dict__["written"] = asyncio.Event()

        async def limit():
            limits.append(event)
            await passed.wait()

        async def review():
            passed.set()
            await page.until_incomplete()

        monkeypatch.setattr(module.attention, "limit", limit)
        host.during = lambda path: review() if path == REVIEW else None
        host.answers[REVIEW] = checked(unreachable=[])
        page.shown.clear()
        await page.run(getattr(OverviewState, event))

    asyncio.run(late())
    assert limits == [event]
    # A refresh keeps the earlier item beside the note; a load has none to show.
    missing = (
        (ONE, False, "", True) if event == "refresh" else ([], False, "Checks unavailable", False)
    )
    assert missing in page.shown
    assert attention(page) == ([], False, "", False)


def test_retry_checks_the_status_again_only_when_the_voice_check_has_failed(host):
    page = host.open(EDITOR, TESTER)
    for check, again in (
        (check_of(VOICE, None), [OverviewState.load, StatusState.refresh]),
        (Check(problem=LATE), [OverviewState.load]),
        (NO_CALL, [OverviewState.load]),
    ):
        page._look(VOICE, check, announce=True)
        assert OverviewState.retry.fn(page) == again
    page = host.open(EDITOR)
    page._look(VOICE, Check(problem=FAILED), announce=True)
    assert OverviewState.retry.fn(page) == [OverviewState.load]


UNREAD = RuntimeError("made-up")


@pytest.mark.parametrize(
    ("live", "draft", "titles", "incomplete"),
    [
        ("failed", "passed", ["The live version fails the gate"], False),
        ("passed", "failed", ["Your draft fails the gate"], False),
        ("failed", "failed", ["The live version and your draft fail the gate"], False),
        ("outdated", "none", [], False),
        (UNREAD, "failed", ["Your draft fails the gate"], True),
        ("failed", "unavailable", ["The live version fails the gate"], True),
        ("damaged", "failed", ["Your draft fails the gate"], True),
        ("failed", "damaged", ["The live version fails the gate"], True),
        ("damaged", "damaged", [], True),
        (UNREAD, "passed", [], True),
    ],
)
def test_one_line_says_whether_the_live_version_or_the_own_draft_fails(
    host, monkeypatch, live, draft, titles, incomplete
):
    async def live_result(runs, actor):
        assert runs is host.state.evaluation_runs and actor.key
        if isinstance(live, Exception):
            raise live
        return 13, SimpleNamespace(state=live)

    monkeypatch.setattr(module, "live_result", live_result)
    host.state.evaluation_runs = object()
    host.draft(quality={"state": draft, "required": False})
    assert attention(host.open(EDITOR)) == (titles, False, "", incomplete)
    # A tester learns of the live version only.
    if live == "failed":
        host.requests.clear()
        said = attention(host.open(TESTER))
        assert said == (["The live version fails the gate"], False, "", False)
        assert host.requests == ["live"]
    elif live == "damaged":
        host.requests.clear()
        assert attention(host.open(TESTER)) == ([], False, "Checks unavailable", False)
        assert host.requests == ["live"]


def test_nothing_published_is_no_failed_quality_check(host, monkeypatch):
    monkeypatch.setattr(module, "live_result", AsyncMock(side_effect=UNREAD))
    host.state.evaluation_runs = object()
    host.graph = None
    assert attention(host.open(TESTER)) == ([], False, "", False)
