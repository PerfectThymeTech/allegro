"""The page state of Voice and text and Where calls go, on Reflex's own background state."""

import asyncio

import pytest
from fastapi import HTTPException
from reflex.istate.manager.memory import StateManagerMemory
from reflex.istate.manager.token import BaseStateToken
from reflex.istate.proxy import StateProxy
from reflex.state import State
from reflex_base.event.context import EventContext

from management_app.observability import Telemetry
from management_app.services.overview_kpis import KpisUnavailable
from management_app.services.overview_traffic import OverviewTraffic
from management_app.state import overview_kpis, overview_traffic
from management_app.state.overview_kpis import OverviewKpiState
from management_app.state.overview_traffic import OverviewTrafficState
from tests.unit.test_overview_kpis_state import result
from tests.unit.test_overview_traffic import answer

PUBLISHED = {"communities": [{"communityId": "c-1", "name": "Billing"}]}, "v1"
FAILED = ("", [], "Traffic data unavailable", "Routing data unavailable")


async def settle():
    for _ in range(50):
        await asyncio.sleep(0)


class Host:
    """One browser tab whose reads and lookups end when the test says so."""

    def __init__(self):
        self.reads, self.lookups, self.tasks = [], [], []
        # The chart's text at the moment when each script is sent.
        self.charts = []
        self.allowed = True

    def authorize(self, *_):
        if not self.allowed:
            raise HTTPException(403, "permission_denied")

    async def _wait(self, waiting):
        waiting.append(asyncio.get_running_loop().create_future())
        return await waiting[-1]

    async def read(self, sid, token, key):
        self.authorize()
        return await self._wait(self.reads)

    async def read_active(self):
        return await self._wait(self.lookups)

    async def state(self, cls):
        token = BaseStateToken(ident="tab", cls=State)
        root = await EventContext.get().state_manager.get_state(token)
        return root.get_substate(cls.get_full_name().split("."))

    async def tab(self):
        """The background state that Reflex gives each event, behind the lock of the tab."""
        return StateProxy(await self.state(OverviewKpiState))

    async def start(self, event=OverviewKpiState.load, key=None):
        page = await self.tab()
        if key:
            async with page:
                page.range = key

        async def run():
            scripts = []
            async for sent in event.fn(page):
                scripts.append(sent)
                self.charts.append((await self.cards()).summary["text"].partition(":")[0])
            return scripts

        self.tasks.append(asyncio.create_task(run()))
        await settle()

    async def found(self, index, key, total):
        """Read `total` conversations, all handed to one community."""
        found, _, seconds = result(key, total)
        counted = answer(key, (total, 0), communities={"c-1": total})
        self.reads[index].set_result((found, counted, seconds))
        await settle()

    async def named(self, index, publication=PUBLISHED):
        self.lookups[index].set_result(publication)
        await settle()

    async def cards(self):
        return await self.state(OverviewTrafficState)

    async def shown(self):
        cards = await self.cards()
        rows = [(row["label"], row["percent"]) for row in cards.routes]
        return (
            cards.summary["text"].partition(":")[0],
            rows,
            cards.traffic_error,
            cards.routing_error,
        )

    async def figures(self):
        """What Conversations and Resolved by agents show."""
        page = await self.state(OverviewKpiState)
        return page.conversations["value"], page.resolved["value"], page.error, page.loading


@pytest.fixture
def scenario(monkeypatch):
    def play(steps):
        async def run():
            host = Host()
            service = OverviewTraffic(
                authorize=host.authorize,
                read_active=host.read_active,
                telemetry=Telemetry("management", "local"),
            )
            monkeypatch.setattr(overview_kpis, "_reader", lambda: host)
            monkeypatch.setattr(overview_traffic, "_service", lambda: service)

            async def ignore(*_, **__):
                return None

            context = EventContext(
                token="tab",
                state_manager=StateManagerMemory(),
                enqueue_impl=ignore,
                emit_delta_impl=ignore,
            )
            with context:
                await steps(host)
                for task in host.tasks:
                    assert task.done()
                    task.result()

        asyncio.run(run())

    return play


def ready(total):
    return f"{total} conversations", [("Billing", 100), ("Ended at routing", 0)], "", ""


@pytest.mark.parametrize("late", ["result", "failure", "lookup"])
@pytest.mark.parametrize("keys", [("24h", "1h"), ("24h", "24h"), ("24h", "1h", "24h")])
def test_only_the_newest_load_writes(scenario, keys, late):
    """The earlier load ends last: another range, the same one again, or there and back."""

    async def steps(host):
        await host.start(key=keys[0])
        if late == "lookup":
            await host.found(0, keys[0], 11)
        for key in keys[1:]:
            await host.start(key=key)
        assert (await host.cards()).shown_for == ""
        newest = len(keys) - 1
        await host.found(newest, keys[-1], 22)
        await host.named(-1)
        assert (await host.shown(), await host.figures()) == (ready(22), ("22", "75%", "", False))
        for index in range(newest):
            if late == "failure":
                host.reads[index].set_exception(KpisUnavailable())
            elif late == "lookup" and not index:
                await host.named(0)
            else:
                await host.found(index, keys[index], 11)
                for lookup in host.lookups:
                    if not lookup.done():
                        lookup.set_result(PUBLISHED)
            await settle()
        cards = await host.cards()
        assert (await host.shown(), await host.figures()) == (ready(22), ("22", "75%", "", False))
        assert cards.shown_for == keys[-1]
        assert f"T{'11:30' if keys[-1] == '1h' else '00:00'}:00" in cards.announcement["instant"]
        assert cards.announcement["text"] == (
            "Voice and text: peak 22 at {time}. Where calls go: most to Billing, 100%."
        )
        assert "c-1" not in str(cards.dict())

    scenario(steps)


def test_an_earlier_result_leaves_the_newest_failure_and_the_focus_on_retry(scenario):
    async def steps(host):
        await host.start()
        await host.start()
        host.reads[1].set_exception(KpisUnavailable())
        await settle()
        await host.found(0, "24h", 11)
        assert await host.shown() == FAILED
        assert await host.figures() == ("", "", "Metrics unavailable", False)
        assert (host.tasks[0].result(), host.lookups) == ([], [])

    scenario(steps)


def test_a_refused_user_sees_nothing(scenario):
    async def steps(host):
        host.allowed = False
        await host.start()
        assert (await host.shown(), host.lookups) == (FAILED, [])
        assert (await host.cards()).announcement["text"] == ""

    scenario(steps)


@pytest.mark.parametrize("publication", [PUBLISHED, None], ids=["names", "no names"])
def test_a_role_lost_while_the_page_is_locked_shows_nothing(scenario, publication):
    async def steps(host):
        await host.start()
        await host.found(0, "24h", 11)
        async with await host.tab():
            await host.named(0, publication)
            host.allowed = False
        await settle()
        assert await host.shown() == FAILED

    scenario(steps)


def test_a_refresh_is_silent_and_a_failed_lookup_leaves_the_chart(scenario):
    async def steps(host):
        await host.start()
        await host.found(0, "24h", 11)
        await host.named(0)
        assert (await host.cards()).announcement
        await host.start(OverviewKpiState.refresh)
        await host.found(1, "24h", 12)
        assert await host.shown() == ready(11)
        await host.named(1, None)
        assert await host.shown() == ("12 conversations", [], "", "Routing data unavailable")
        assert (await host.cards()).announcement["text"] == ""
        assert host.tasks[1].result() == []
        # Only the card whose Retry disappears takes the focus.
        await host.start(OverviewKpiState.refresh)
        await host.found(2, "24h", 13)
        await host.named(2)
        assert await host.shown() == ready(13)
        (moved,) = host.tasks[2].result()
        assert "#overview-routing" in str(moved)
        assert "#overview-traffic" not in str(moved)

    scenario(steps)


@pytest.mark.parametrize("during", ["read", "lookup"])
def test_a_refresh_that_overtakes_a_load_announces_in_its_place(scenario, during):
    async def steps(host):
        await host.start()
        if during == "lookup":
            await host.found(0, "24h", 11)
        await host.start(OverviewKpiState.refresh)
        await host.found(1, "24h", 12)
        await host.named(-1)
        if during == "read":
            await host.found(0, "24h", 11)
        else:
            await host.named(0)
        assert (await host.shown(), await host.figures()) == (ready(12), ("12", "75%", "", False))
        page = await host.state(OverviewKpiState)
        assert "Conversations today: 12," in page.announcement
        said = (await host.cards()).announcement
        assert "peak 12 at {time}" in said["text"] and "T00:00:00" in said["instant"]

    scenario(steps)


@pytest.mark.parametrize("ends", ["empty", "failure"])
def test_a_refresh_without_a_chart_moves_the_focus_from_show_data_to_the_card(scenario, ends):
    async def steps(host):
        await host.start()
        await host.found(0, "24h", 11)
        await host.named(0)
        await host.start(OverviewKpiState.refresh)
        if ends == "empty":
            await host.found(1, "24h", 0)
            assert (await host.cards()).text["text"] == "No conversations in this period"
        else:
            host.reads[1].set_exception(KpisUnavailable())
            await settle()
            assert await host.shown() == FAILED
        (moved,) = host.tasks[1].result()
        assert "#overview-traffic" in str(moved)
        assert "#overview-routing" not in str(moved)
        assert host.charts == ["11 conversations"], "the focus moves while the chart is there"

    scenario(steps)
