"""The Overview cards' page state: which result may be shown for the selected range."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from management_app.components.configuration_graph import Interval
from management_app.services.overview_kpis import KpisOff, KpisUnavailable, figures, periods
from management_app.state import overview_kpis as module
from management_app.state.live_now import LiveNow, LiveNowState
from management_app.state.overview_kpis import EMPTY, NO_LATENCY, OverviewKpiState
from management_app.state.overview_traffic import OverviewTrafficState
from tests.unit.test_overview_kpis import NOON, answer, with_latency


class Page:
    """The state behind the lock that Reflex gives a background event."""

    def __init__(self):
        state = OverviewKpiState(_reflex_internal_init=True)
        session = SimpleNamespace(session_id="sid", client_token="token")
        cards = OverviewTrafficState(_reflex_internal_init=True)
        self.__dict__.update(state=state, cards=cards, router=SimpleNamespace(session=session))

    def __getattr__(self, name):
        return getattr(self.state, name)

    def __setattr__(self, name, value):
        setattr(self.state, name, value)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    async def get_state(self, _):
        return self.cards

    def shown(self):
        return self.conversations["value"], self.resolved["value"], self.error, self.loading


async def run(event, page):
    """Finish a background event and return what it sent to the browser."""
    return [sent async for sent in event.fn(page)]


class Reader:
    """Answers each range when the test says so."""

    def __init__(self):
        self.asked = []
        self.answers = {}

    def _answer(self, key):
        return self.answers.setdefault(key, asyncio.get_running_loop().create_future())

    async def read(self, sid, token, key):
        assert (sid, token) == ("sid", "token")
        self.asked.append(key)
        result = await self._answer(key)
        if isinstance(result, Exception):
            raise result
        return result

    def answer(self, key, result):
        self._answer(key).set_result(result)


def result(key, total, seconds=60, *, waits=True, turns=4321):
    current, earlier = periods(key, NOON)
    counts = (total, 4, 3) if total else (0, 0, 0)
    rows = (answer(current.params, counts), answer(earlier.params, (10, 4, 2)))
    if waits:
        with_latency(rows[0], turns)
        with_latency(rows[1], turns, 2200)
    return figures(key, NOON, *rows), rows[0], seconds


@pytest.fixture
def reader(monkeypatch):
    double = Reader()
    monkeypatch.setattr(module, "_reader", lambda: double)
    return double


FAILED = ("", "", "Metrics unavailable", False)


def test_records_off_stay_until_another_answer_and_move_the_focus_once(monkeypatch):
    replies = [KpisOff(), KpisOff(), KpisUnavailable(), KpisOff(), result("24h", 11)]
    double = Mock(read=AsyncMock(side_effect=replies))
    monkeypatch.setattr(module, "_reader", lambda: double)
    page, seen = Page(), []
    for _ in range(5):
        page._clear()
        before = page.off
        sent = asyncio.run(run(OverviewKpiState.refresh, page))
        seen.append((before, page.off, any("overview-records" in str(event) for event in sent)))
    assert seen == [
        (False, True, True),
        (True, True, False),
        (True, False, False),
        (False, True, True),
        (True, False, False),
    ]


class Live:
    """The state of Live now beside the cards of `page`, with the answers of its reads."""

    def __init__(self, page, *answers):
        self.page, self.router, self.live = page, page.router, LiveNow()
        self.read = AsyncMock(side_effect=answers)

    def _services(self):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    async def get_state(self, _):
        return self.page

    async def refresh(self):
        return [sent async for sent in LiveNowState.refresh.fn(self, 1)]


def test_no_earlier_figure_comes_back_when_live_now_finds_records_off_first(reader):
    async def scenario():
        page = Page()
        live = Live(page, LiveNow(off=True), LiveNow(off=True), LiveNow(total=1))
        reader.answer("24h", result("24h", 10))
        await run(OverviewKpiState.load, page)
        reader.answers.clear()
        late = asyncio.create_task(run(OverviewKpiState.refresh, page))
        await asyncio.sleep(0)
        assert (page.shown()[0], page.cards.shown_for) == ("10", "24h")
        assert [len(await live.refresh()) for _ in range(3)] == [1, 0, 0]
        reader.answer("24h", result("24h", 11))
        await late
        assert live.live.total == 1 and page.off
        assert (page.shown(), page.cards.shown_for) == (("", "", "", True), "")
        reader.answers.clear()
        reader.answer("24h", result("24h", 12))
        await run(OverviewKpiState.refresh, page)
        assert not page.off and page.shown() == ("12", "75%", "", False)

    asyncio.run(scenario())


@pytest.mark.parametrize("late", [result("24h", 11), KpisUnavailable()], ids=["result", "failure"])
def test_a_late_answer_of_the_earlier_range_changes_nothing(reader, late):
    async def scenario():
        page = Page()
        first = asyncio.create_task(run(OverviewKpiState.load, page))
        await asyncio.sleep(0)
        assert OverviewKpiState.choose.fn(page.state, "1h") is not None
        second = asyncio.create_task(run(OverviewKpiState.load, page))
        await asyncio.sleep(0)
        reader.answer("24h", late)
        await first
        assert page.shown() == ("", "", "", True) and page.latency == NO_LATENCY
        reader.answer("1h", result("1h", 22, 17))
        await second
        assert (page.shown(), page.seconds) == (("22", "75%", "", False), 17)
        assert page.announcement == (
            "Conversations, last hour: 22, up 120% vs. previous hour. "
            "Resolved by agents: 75%, up 25 pts, better vs. previous hour. "
            "Audible latency, p95: 1.9 s, down 0.3 s, better vs. previous hour."
        )

    asyncio.run(scenario())


def test_an_automatic_refresh_keeps_the_figures_and_announces_nothing(reader):
    async def scenario():
        page = Page()
        reader.answer("24h", result("24h", 10))
        await run(OverviewKpiState.load, page)
        said = page.announcement
        assert "Conversations today: 10, No change vs. yesterday." in said
        reader.answers.clear()
        refresh = asyncio.create_task(run(OverviewKpiState.refresh, page))
        await asyncio.sleep(0)
        assert page.shown() == ("10", "75%", "", False)
        reader.answer("24h", result("24h", 12, 42))
        await refresh
        assert (page.shown(), page.seconds) == (("12", "75%", "", False), 42)
        assert page.announcement == ""
        reader.answers.clear()
        reader.answer("24h", KpisUnavailable())
        await run(OverviewKpiState.refresh, page)
        assert (page.shown(), page.seconds, page.announcement) == (FAILED, 60, "")

    asyncio.run(scenario())


def test_only_a_refresh_that_ends_a_failure_moves_the_focus_from_retry(reader):
    async def scenario():
        page = Page()
        sent = []
        for answered in (
            KpisUnavailable(),
            KpisUnavailable(),
            result("24h", 10),
            result("24h", 11),
        ):
            reader.answers.clear()
            reader.answer("24h", answered)
            sent.append(len(await run(OverviewKpiState.refresh, page)))
        assert sent == [0, 0, 1, 0]
        assert page.shown() == ("11", "75%", "", False)

    asyncio.run(scenario())


def test_missing_waits_fail_only_their_card_and_only_it_takes_the_focus_back(reader):
    async def scenario():
        page = Page()
        reader.answer("24h", result("24h", 10, waits=False))
        assert not await run(OverviewKpiState.load, page)
        assert page.shown() == ("10", "75%", "", False)
        assert (page.latency["value"], page.latency_error) == ("—", "Latency data unavailable")
        assert "Audible latency" not in page.announcement
        reader.answers.clear()
        reader.answer("24h", result("24h", 10))
        (sent,) = await run(OverviewKpiState.refresh, page)
        assert "#kpi-latency" in str(sent) and "#kpi-resolved" not in str(sent)
        assert (page.latency["value"], page.latency_error) == ("1.9 s", "")

        # After a full failure, a refresh without waits leaves the Retry of their card alone.
        for answered in (KpisUnavailable(), result("24h", 10, waits=False)):
            reader.answers.clear()
            reader.answer("24h", answered)
            sent = await run(OverviewKpiState.refresh, page)
        assert "#kpi-resolved" in str(sent) and "#kpi-latency" not in str(sent)

    asyncio.run(scenario())


def test_the_page_never_holds_the_number_of_turns(reader):
    async def scenario():
        page = Page()
        reader.answer("24h", result("24h", 10))
        await run(OverviewKpiState.load, page)
        assert page.latency["note"] == "vs. yesterday"
        assert "4321" not in str(page.state.dict())

    asyncio.run(scenario())


def test_a_refused_user_sees_no_figures_and_a_refused_range_starts_no_read(reader):
    async def scenario():
        page = Page()
        reader.answer("24h", HTTPException(403, "permission_denied"))
        await run(OverviewKpiState.load, page)
        assert page.shown() == FAILED
        assert page.conversations == page.resolved == EMPTY
        assert (page.latency["value"], page.latency_error) == ("—", "Latency data unavailable")
        for key in ("30d", "", "24h"):
            assert OverviewKpiState.choose.fn(page.state, key) is None
        assert (page.range, reader.asked) == ("24h", ["24h"])

    asyncio.run(scenario())


def test_a_host_without_the_reader_shows_unavailable(monkeypatch):
    app = SimpleNamespace(api_transformer=SimpleNamespace(state=SimpleNamespace()))
    context = SimpleNamespace(ensure_context=lambda: SimpleNamespace(app=app))
    monkeypatch.setattr(module, "RegistrationContext", context)
    page = Page()
    asyncio.run(run(OverviewKpiState.load, page))
    assert page.shown() == FAILED


def test_only_a_page_that_asks_for_it_stops_ticking_while_hidden():
    """The Studio, Channels and Settings notices keep their plain timer."""
    tick = {"seconds": 60, "on_tick": OverviewKpiState.refresh}
    assert "visibleOnly" not in str(Interval.create(**tick).render())
    assert "visibleOnly:true" in str(Interval.create(**tick, visible_only=True).render())
