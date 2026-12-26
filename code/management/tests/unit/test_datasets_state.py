"""The Datasets page state: who may read, what is shown, and that nothing private is logged."""

import asyncio
import copy
import inspect
import logging
from datetime import UTC, datetime, timedelta

import pytest
import reflex as rx
from reflex.istate.data import RouterData

from management_app.adapters.evaluation_store import EvaluationStore
from management_app.models.evaluation import new_item_id
from management_app.page_registry import V2
from management_app.services.evaluation import Actor, EvaluationService
from management_app.state import datasets as module
from management_app.state.datasets import DatasetsState
from tests.evaluation_double import DATASET, PRIVATE, AuditDouble, ControlDouble
from tests.integration.test_live_composition import (  # noqa: F401  (fixture)
    reflex_environment,
)
from tests.unit.test_overview_state import EDITOR, TESTER, composed, connect

COLLEAGUE = Actor(key="made-up-editor-id", name="Made-up Colleague", editor=True, tester=False)
AGENT = "Cards"


class Page:
    """The page state, connected to a composed app with an in-memory dataset store."""

    def __init__(self, monkeypatch, detector) -> None:
        self.app = composed(monkeypatch, V2)
        self.control, self.audit = ControlDouble(), AuditDouble()
        self.now = datetime(2026, 12, 1, tzinfo=UTC)
        self.service = EvaluationService(
            EvaluationStore(self.control, self.audit), detector, clock=self.clock
        )
        self.app.evaluation = self.service
        monkeypatch.setattr(DatasetsState, "_app", lambda state: self.app)
        monkeypatch.setattr(module, "_last_count", None)
        root = rx.State(_reflex_internal_init=True, init_substates=True)
        self.state = root.get_substate(DatasetsState.get_full_name().split("."))
        self.root = root

    def clock(self) -> datetime:
        self.now += timedelta(minutes=1)
        return self.now

    async def store(self, name: str, source: str = "synthetic", **case: str) -> str:
        content = copy.deepcopy(DATASET) | {"name": name, "source": source}
        content["cases"][0] |= case
        item_id = new_item_id("dataset")
        await self.service.save(COLLEAGUE, "dataset", item_id, content, 0)
        self.control.calls.clear()
        return item_id

    def visit(self, *roles: str, linked: str = "") -> None:
        sid, token = connect(self.app, *roles)
        address = f"/datasets?dataset={linked}" if linked else "/datasets"
        self.root.router = RouterData.from_router_data(
            {
                "sid": sid,
                "token": token,
                "headers": {"origin": "https://made-up.example"},
                "pathname": "/datasets",
                "asPath": address,
            }
        )

    def live(self, *names: str) -> None:
        async def read_active():
            return {"agents": [{"name": name} for name in names]}, '"etag"'

        self.replace_live(read_active)

    def replace_live(self, read_active) -> None:
        services = self.app.overview_services
        self.app.overview_services = type(services)(services.guard, services.test_role, read_active)

    async def run(self, event) -> None:
        """Run a handler and then everything that it queued, in order."""
        queued = []
        if hasattr(event, "__aiter__"):
            async for update in event:
                queued.extend(update if isinstance(update, list) else [update])
        else:
            result = await event if inspect.iscoroutine(event) else event
            queued.extend(result if isinstance(result, list) else [result])
        for handler in queued:
            if handler is not None:
                await self.run(getattr(self.state, handler.fn.__name__)())

    async def open(self, *roles: str, linked: str = "") -> DatasetsState:
        self.visit(*roles, linked=linked)
        await self.run(self.state.load())
        return self.state

    def names(self) -> list[str]:
        return [row["name"] for row in self.state.rows]


@pytest.fixture
def page(monkeypatch, validator):
    return Page(monkeypatch, validator.detector)


@pytest.mark.parametrize("role", [EDITOR, TESTER])
def test_an_editor_and_a_tester_read_the_newest_dataset(page, role):
    async def scenario():
        await page.store("Older")
        newest = await page.store("Newer")
        state = await page.open(role)
        assert page.names() == ["Newer", "Older"] and state.total == "2 datasets · 2 cases"
        assert state.selected == newest and state.details["name"] == "Newer"
        assert state.details["cases"][0]["turns"] == DATASET["cases"][0]["turns"]
        assert state.read_only is (role == TESTER)
        assert module.dataset_count() == 2

    asyncio.run(scenario())


def test_a_user_with_neither_role_gets_no_data(page):
    async def scenario():
        await page.store("Private")
        state = await page.open()
        assert (state.rows, state.details, state.agents) == ([], {}, [])
        assert state.error and not page.control.calls and module.dataset_count() is None

    asyncio.run(scenario())


def test_a_session_that_ends_stops_reading_and_clears_the_page(page):
    async def scenario():
        first = await page.store("First")
        await page.store("Second")
        state = await page.open(EDITOR)
        page.control.calls.clear()
        page.app.overview_services.guard.disconnect(state.router.session.session_id)
        await page.run(state.select(first))
        assert (state.rows, state.details, state.selected) == ([], {}, "")
        assert state.error and state.read_only and not page.control.calls

    asyncio.run(scenario())


def test_without_the_setting_nothing_is_read(page):
    async def scenario():
        del page.app.evaluation
        state = await page.open(EDITOR)
        assert not state.available and not state.error and not state.rows
        assert not page.control.calls and module.dataset_count() is None

    asyncio.run(scenario())


def test_the_filter_keeps_the_selection_or_moves_it_to_the_first_row(page):
    async def scenario():
        chats = await page.store("Chats", "chats")
        older = await page.store("Older synthetic")
        newer = await page.store("Newer synthetic")
        state = await page.open(TESTER, linked=older)
        assert state.selected == older
        await page.run(state.choose_source("synthetic"))
        assert state.selected == older and state.total == "2 datasets · 2 cases"
        await page.run(state.choose_source("chats"))
        assert state.selected == chats and state.details["name"] == "Chats"
        assert page.names() == ["Chats"] and state.total == "1 dataset · 1 case"
        await page.run(state.choose_source("simulated_callers"))
        assert (state.rows, state.selected, state.details) == ([], "", {})
        await page.run(state.choose_source("all"))
        assert state.selected == newer and module.dataset_count() == 3

    asyncio.run(scenario())


def test_an_unknown_link_shows_the_list_and_says_so(page):
    async def scenario():
        await page.store("Known")
        state = await page.open(TESTER, linked=new_item_id("dataset"))
        assert page.names() == ["Known"] and state.unknown_link and state.selected == ""
        await page.run(state.select(state.rows[0]["id"]))
        assert not state.unknown_link and state.details["name"] == "Known"

    asyncio.run(scenario())


def test_the_last_selection_wins_over_an_earlier_one(page):
    async def scenario():
        first, last = await page.store("First"), await page.store("Last")
        await page.store("Newest")
        state = await page.open(TESTER)
        page.control.calls.clear()
        earlier, later = state.select(first), state.select(last)
        await page.run(earlier)
        await page.run(later)
        assert state.selected == last and state.details["name"] == "Last"
        assert f"read {first}" not in page.control.calls

    asyncio.run(scenario())


def test_a_failed_list_and_failed_details_can_be_retried(page):
    async def scenario():
        await page.store("Saved")
        page.control.failing = True
        state = await page.open(TESTER)
        assert state.error and not state.loading and not state.rows
        page.control.failing = False
        await page.run(state.load())
        assert not state.error and page.names() == ["Saved"]
        page.control.failing = True
        await page.run(state.load_details())
        assert state.detail_error and not state.detail_loading and page.names() == ["Saved"]
        page.control.failing = False
        await page.run(state.load_details())
        assert not state.detail_error and state.details["name"] == "Saved"

    asyncio.run(scenario())


def test_a_missing_agent_is_noted_only_when_the_live_revision_was_read(page):
    async def unreadable():
        raise RuntimeError(PRIVATE)

    async def scenario():
        await page.store("Saved", expectedAgent=AGENT)
        for prepare, missing in (
            (lambda: page.live("Other"), True),
            (lambda: page.live("Other", AGENT), False),
            (lambda: page.replace_live(unreadable), False),
        ):
            prepare()
            state = await page.open(TESTER)
            case = state.details["cases"][0]
            assert (case["expectedAgent"], case["agentMissing"]) == (AGENT, missing)

    asyncio.run(scenario())


def test_only_an_editor_receives_agent_names(page):
    async def scenario():
        await page.store("Saved")
        page.live("Hidden agent", AGENT)
        assert (await page.open(EDITOR)).agents == ["Hidden agent", AGENT]
        state = await page.open(TESTER)
        assert state.agents == [] and "Hidden agent" not in str(page.root.dict())

    asyncio.run(scenario())


def test_no_name_or_case_text_is_logged(page, caplog):
    async def scenario():
        caplog.set_level(logging.DEBUG)
        await page.store("Private name")
        state = await page.open(TESTER)
        page.control.failing = True
        await page.run(state.load_details())
        await page.run(state.load())
        for text in ("Private name", DATASET["cases"][0]["turns"][0], PRIVATE):
            assert text not in caplog.text

    asyncio.run(scenario())
