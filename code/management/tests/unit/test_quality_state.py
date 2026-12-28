"""The Quality page: whose result it shows, and that no answer for the other choice gets in."""

import asyncio

import pytest
import reflex as rx
from reflex.istate.data import RouterData

from management_app.page_registry import V2
from management_app.services.caller_runs import Estimate
from management_app.services.quality_runs import Parts, QualityOverview
from management_app.services.run_reading import Latest
from management_app.services.run_summary import ConversationSummary, RunSummary
from management_app.services.run_target import Target
from management_app.state import evaluation_page
from management_app.state.quality import QualityState
from tests.integration.test_live_composition import reflex_environment  # noqa: F401  (fixture)
from tests.unit.test_overview_state import EDITOR, composed, connect
from tests.unit.test_single_run_state import run_of

DRAFT, LIVE = Target("draft", "made-up", 14), Target("live", "made-up", 13)


def result(*standings, draft=True, scored=True):
    """A finished run whose conversations ended like this."""
    found = [
        ConversationSummary(place, None, standing, "Made-up judge")
        for place, standing in enumerate(standings)
    ]
    verdict = "failed" if "failed" in standings else "passed"
    summary = RunSummary(verdict if scored else "scoring", scored, found, [], {})
    return Latest(run_of(1 if draft else 2, draft=draft), [], summary)


def seen(target=DRAFT, latest=None, *, draft=DRAFT, going_on=None, comparison=None):
    parts = Parts([], [], 1, [], 0, Estimate(1, 60, 0))
    busy = "quality" if going_on else None
    return QualityOverview(
        target, draft, LIVE, parts, going_on, busy, latest, False, [], comparison
    )


class Page:
    """The state of the page. Its service answers what a test sets for each choice."""

    def __init__(self, monkeypatch) -> None:
        app = composed(monkeypatch, V2)
        app.quality_runs = lambda _digest, wish="draft": self.service(wish)
        monkeypatch.setattr(evaluation_page, "app_state", lambda: app)
        root = rx.State(_reflex_internal_init=True, init_substates=True)
        self.state = root.get_substate(QualityState.get_full_name().split("."))
        connect_to(app, root)
        self.answers = {
            "draft": seen(DRAFT, result("failed")),
            "live": seen(LIVE, result("passed", draft=False)),
        }
        self.slow: asyncio.Event | None = None

    def service(self, wish):
        page = self

        class Service:
            async def overview(self, _actor, _known=None):
                answer, slow = page.answers[wish], page.slow
                if slow:
                    await slow.wait()
                if answer is None:
                    raise RuntimeError("made up")
                return answer

        return Service()

    async def open(self):
        self.state.load()
        await self.read()

    async def read(self):
        await QualityState.read_runs.fn(self.state)


def connect_to(app, root) -> None:
    sid, token = connect(app, EDITOR)
    headers = {"origin": "https://made-up.example"}
    address = {"pathname": "/quality", "asPath": "/quality"}
    root.router = RouterData.from_router_data(
        {"sid": sid, "token": token, "headers": headers} | address
    )


@pytest.fixture
def opened(monkeypatch):
    async def enter(self):
        return self

    async def leave(self, *_):
        return None

    monkeypatch.setattr(QualityState, "__aenter__", enter, raising=False)
    monkeypatch.setattr(QualityState, "__aexit__", leave, raising=False)
    return Page(monkeypatch)


def test_the_page_starts_with_the_draft_each_time_and_shows_the_choice(opened):
    async def scenario():
        state = opened.state
        await opened.open()
        assert state.choices == {"draft": "Draft R14", "live": "Live R13"}
        assert state.banner["title"] == "Draft R14 fails the gate"
        state.choose("live")
        # Until the other result is there, the page shows neither of them and starts nothing.
        assert (state.banner["title"], state.run_label) == ("Live R13", "Run all on R13")
        assert state.run_busy and not state.has_result and "rate" not in state.banner
        state.act_on_run("start")
        assert not state.asks_to_start
        await opened.read()
        assert state.banner["title"] == "R13 passes the gate" and not state.run_busy
        await opened.open()
        assert (state.target, state.banner["title"]) == ("draft", "Draft R14 fails the gate")

    asyncio.run(scenario())


def test_a_late_answer_for_the_earlier_choice_is_lost(opened):
    async def scenario():
        state = opened.state
        await opened.open()
        opened.slow = asyncio.Event()
        late = asyncio.create_task(opened.read())
        await asyncio.sleep(0)
        slow, opened.slow = opened.slow, None
        state.choose("live")
        slow.set()
        await late
        assert state.run_busy and state.banner["title"] == "Live R13"
        await opened.read()
        assert state.banner["title"] == "R13 passes the gate"

    asyncio.run(scenario())


def test_after_a_failed_reading_the_choice_goes_back(opened):
    async def scenario():
        state = opened.state
        await opened.open()
        opened.answers["live"] = None
        state.choose("live")
        await opened.read()
        assert (state.target, state.banner["title"]) == ("draft", "Draft R14 fails the gate")
        assert "Try again" in state.unread and not state.run_busy

    asyncio.run(scenario())


@pytest.mark.parametrize("why", ["no draft", "going on", "unknown", "starting"])
def test_there_is_nothing_to_choose(opened, why):
    async def scenario():
        state = opened.state
        if why == "no draft":
            opened.answers["draft"] = seen(LIVE, result("passed", draft=False), draft=None)
        if why == "going on":
            opened.answers["draft"] = seen(going_on=run_of(state="active", item="waiting"))
        await opened.open()
        state._runs_doing = "start" if why == "starting" else ""
        state.choose("other" if why == "unknown" else "live")
        assert state.target == "draft"
        if why == "no draft":
            assert state.choices["draft"] == "" and state.run_label == "Run all on R13"
        if why == "going on":
            assert state.run_action == "cancel"

    asyncio.run(scenario())
