"""The Datasets page state: who may read, what is shown, and that nothing private is logged."""

import asyncio
import copy
import inspect
import logging
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import pytest
import reflex as rx
from azure.cosmos.exceptions import CosmosHttpResponseError
from reflex.event import EventHandler
from reflex.istate.data import RouterData

from management_app.adapters.clip_store import ClipStore
from management_app.adapters.evaluation_store import EvaluationStore
from management_app.models.evaluation import EvaluationRefused, new_item_id
from management_app.models.evaluation_speech import SpeechJob
from management_app.page_registry import V2
from management_app.services.evaluation import Actor, EvaluationService
from management_app.services.evaluation_clips import Clips
from management_app.services.quality_result import DatasetResult
from management_app.state import datasets as module
from management_app.state import datasets_speech
from management_app.state.datasets import DatasetsState
from tests.evaluation_double import DATASET, PRIVATE, AuditDouble, BlobsDouble, ControlDouble
from tests.integration.test_evaluation_speech import CHOICE, DATASET_ID, Speaking
from tests.integration.test_live_composition import (  # noqa: F401  (fixture)
    reflex_environment,
)
from tests.unit.test_overview_state import EDITOR, TESTER, composed, connect
from tests.wav import wav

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
        # Colleagues work on another replica, which shares only the stored data.
        self.replica = EvaluationService(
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

    async def store(
        self,
        name: str,
        source: str = "synthetic",
        *,
        use: str = "quality_gate",
        scenarios: Sequence[str] = ("cards",),
        **case: str | None,
    ) -> str:
        content = copy.deepcopy(DATASET) | {"name": name, "source": source, "intendedUse": use}
        example = content["cases"][0] | case
        content["cases"] = [example | {"scenario": scenario} for scenario in scenarios]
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
        """Run a handler and then everything that it queued, background work alongside."""
        queued = []
        if hasattr(event, "__aiter__"):
            async for update in event:
                queued.extend(update if isinstance(update, list) else [update])
        else:
            result = await event if inspect.iscoroutine(event) else event
            queued.extend(result if isinstance(result, list) else [result])
        async with asyncio.TaskGroup() as background:
            for handler in queued:
                if isinstance(handler, EventHandler) and handler.is_background:
                    background.create_task(handler.fn(self.state))
                elif isinstance(handler, EventHandler):
                    await self.run(getattr(self.state, handler.fn.__name__)())

    async def open(self, *roles: str, linked: str = "") -> DatasetsState:
        self.visit(*roles, linked=linked)
        await self.run(self.state.load())
        return self.state

    def fill(self, **values: str) -> None:
        for name, value in values.items():
            self.state.fill_in(name, value, 1, 0)

    async def fill_case(self, name: str = "Typed case") -> None:
        await self.run(self.state.open_case_form())
        self.fill(name=name, scenario="cards", turns="Hello.\n\nGoodbye.", outcome="A greeting")

    async def saved(self, item_id: str, version: int | None = None) -> list[str]:
        """The case names of a stored version."""
        found = await self.service.read(COLLEAGUE, "dataset", item_id, version)
        return [case["name"] for case in found.content["cases"]]

    async def scenarios(self, item_id: str) -> list[str]:
        found = await self.service.read(COLLEAGUE, "dataset", item_id)
        return [case["scenario"] for case in found.content["cases"]]

    async def versions(self, item_id: str) -> int:
        return len(await self.service.versions(COLLEAGUE, "dataset", item_id))

    async def colleague_saves(self, item_id: str) -> None:
        found = await self.replica.read(COLLEAGUE, "dataset", item_id)
        case = found.content["cases"][0] | {"name": "Colleague's case"}
        content = found.content | {"cases": [case, *found.content["cases"]]}
        await self.replica.save(COLLEAGUE, "dataset", item_id, content, found.item.version)

    def lose_answers(self, *, arrives: bool, then=None) -> None:
        """Let the next write end without an answer, stored or not; reads fail as well."""
        batch = self.control.execute_item_batch

        async def lost(**arguments):
            self.control.execute_item_batch = batch
            if arrives:
                await batch(**arguments)
            if then is not None:
                await then()
            self.control.failing = then is None
            raise CosmosHttpResponseError(status_code=503, message=PRIVATE)

        self.control.execute_item_batch = lost

    def names(self) -> list[str]:
        return [row["name"] for row in self.state.rows]

    def covered(self) -> dict[str, list[int]]:
        """The rows of the Coverage card: synthetic, simulated callers, chats."""
        shown = self.state.coverage
        return dict(zip(shown["scenarios"], shown["counts"], strict=True)) if shown else {}

    def hold_coverage(self) -> tuple[asyncio.Event, asyncio.Event]:
        """Tell when the next coverage read started, and keep its answer until it's released."""
        read, started, released = self.service.scenarios, asyncio.Event(), asyncio.Event()

        async def held(*arguments):
            self.service.scenarios = read
            found = await read(*arguments)
            started.set()
            await released.wait()
            return found

        self.service.scenarios = held
        return started, released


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


def test_the_first_dataset_replaces_the_warning_about_an_unknown_link(page):
    async def scenario():
        state = await page.open(EDITOR, linked=new_item_id("dataset"))
        assert state.unknown_link and state.count == 0
        await page.run(state.open_dataset_form())
        page.fill(name="New set")
        await page.run(state.save())
        assert state.details["name"] == "New set" and not state.unknown_link

    asyncio.run(scenario())


def test_a_dataset_shown_after_an_unclear_save_replaces_the_warning_about_an_unknown_link(page):
    async def scenario():
        known = await page.store("Known")
        state = await page.open(EDITOR, linked=new_item_id("dataset"))
        await page.run(state.open_dataset_form())
        page.fill(name="New set")
        page.lose_answers(arrives=False)
        await page.run(state.save())
        page.control.failing = False
        await page.run(state.close_dialog())
        assert state.selected == known and state.details["name"] == "Known"
        assert not state.unknown_link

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


@pytest.mark.parametrize("action", ["select", "show_latest"])
def test_an_earlier_details_error_is_gone_while_the_next_read_runs(page, action):
    async def scenario():
        other = await page.store("Other")
        dataset = await page.store("Saved")
        await page.colleague_saves(dataset)
        state = await page.open(TESTER)
        await page.run(state.open_versions())
        page.control.failing = True
        await page.run(state.open_version("1"))
        assert state.detail_error and state.older == 1
        page.control.failing = False
        if action == "select":
            reading = state.select(other)
        else:
            reading = state.show_latest()
            await anext(reading)
        assert state.detail_loading and not state.detail_error
        await page.run(reading)
        assert state.details["name"] == ("Other" if action == "select" else "Saved")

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


def test_a_tester_without_a_stored_agent_does_not_read_configuration(page):
    reads = 0

    async def read_active():
        nonlocal reads
        reads += 1
        return {"agents": [{"name": AGENT}]}, '"etag"'

    async def scenario():
        item = await page.store("With agent", expectedAgent="Retired agent")
        await page.store("No agent", expectedAgent=None)
        page.replace_live(read_active)
        state = await page.open(TESTER)
        assert state.details["name"] == "No agent" and reads == 0
        await page.run(state.select(item))
        assert state.details["cases"][0]["agentMissing"] and reads == 1

    asyncio.run(scenario())


def test_each_change_saves_exactly_one_version_and_names_it(page):
    async def scenario():
        state = await page.open(EDITOR)
        await page.run(state.open_dataset_form())
        page.fill(name="New set", source="chats", use="judges")
        await page.run(state.save())
        created = state.selected
        assert state.details["name"] == "New set" and state.details["version"] == 1
        assert "Version 1" in state.result and state.dialog == "" and module.dataset_count() == 1

        await page.fill_case()
        await page.run(state.save())
        assert "Version 2" in state.result and state.details["version"] == 2
        assert state.details["cases"][0]["turns"] == ["Hello.", "Goodbye."]

        await page.run(state.open_removal(0))
        assert state.form["name"] == "Typed case"
        await page.run(state.close_dialog())
        assert await page.versions(created) == 2
        await page.run(state.open_removal(0))
        await page.run(state.save())
        assert "Version 3" in state.result and state.details["cases"] == []
        assert await page.versions(created) == 3
        assert await page.saved(created, 2) == ["Typed case"]
        # Nothing is open any more, so a second click saves nothing.
        await page.run(state.save())
        assert await page.versions(created) == 3

    asyncio.run(scenario())


def test_a_created_dataset_is_shown_although_the_filter_would_hide_it(page):
    async def scenario():
        await page.store("Chats", "chats")
        state = await page.open(EDITOR)
        await page.run(state.choose_source("chats"))
        await page.run(state.open_dataset_form())
        page.fill(name="New set")
        await page.run(state.save())
        assert state.source == "all" and state.details["name"] == "New set"

    asyncio.run(scenario())


def test_a_tester_cannot_change_anything(page):
    async def scenario():
        dataset = await page.store("Saved")
        state = await page.open(TESTER)
        for event in (state.open_dataset_form(), state.open_case_form(), state.open_removal(0)):
            await page.run(event)
            assert state.dialog == ""

        # An editor whose role ends while the dialog is open keeps the text, but can't save it.
        await page.open(EDITOR)
        await page.fill_case()
        page.visit(TESTER)
        await page.run(state.save())
        assert state.notice and state.form["name"] == "Typed case" and state.read_only
        assert await page.versions(dataset) == 1

    asyncio.run(scenario())


@pytest.mark.parametrize("list_fails", [False, True])
def test_a_conflict_keeps_the_text_and_the_next_save_works(page, monkeypatch, list_fails):
    async def unreadable(*arguments):
        raise EvaluationRefused("unavailable")

    async def scenario():
        dataset = await page.store("Shared")
        state = await page.open(EDITOR)
        await page.fill_case()
        await page.colleague_saves(dataset)
        with monkeypatch.context() as patch:
            if list_fails:
                patch.setattr(page.service, "items", unreadable)
            await page.run(state.save())
        assert bool(state.error) is list_fails
        assert state.dialog == "case" and state.form["name"] == "Typed case"
        assert "Version 2 now has 2 cases. Your text is kept." in state.notice
        assert state.details["version"] == 2 and await page.versions(dataset) == 2
        await page.run(state.save())
        assert state.dialog == "" and "Version 3" in state.result
        assert not state.error and state.rows[0]["version"] == state.details["version"] == 3
        assert await page.saved(dataset) == ["Colleague's case", "Lost card", "Typed case"]

    asyncio.run(scenario())


def test_a_conflict_names_no_version_while_the_latest_one_cannot_be_read(page, monkeypatch):
    async def unreadable(*arguments):
        raise EvaluationRefused("unavailable")

    async def scenario():
        dataset = await page.store("Shared")
        state = await page.open(EDITOR)
        await page.fill_case()
        await page.colleague_saves(dataset)
        with monkeypatch.context() as patch:
            patch.setattr(page.service, "read", unreadable)
            await page.run(state.save())
        assert state.dialog == "case" and state.form["name"] == "Typed case"
        assert state.notice == (
            "Nothing was saved, because someone else changed this dataset in the meantime. "
            "Your text is kept. Save again to add it to the latest version."
        )
        await page.run(state.save())
        assert "Version 2 now has 2 cases." in state.notice and await page.versions(dataset) == 2

    asyncio.run(scenario())


def test_a_conflicting_removal_removes_nothing(page):
    async def scenario():
        dataset = await page.store("Shared")
        state = await page.open(EDITOR)
        await page.run(state.open_removal(0))
        await page.colleague_saves(dataset)
        await page.run(state.save())
        assert state.dialog == "" and state.notice and state.details["version"] == 2
        assert await page.saved(dataset) == ["Colleague's case", "Lost card"]

    asyncio.run(scenario())


@pytest.mark.parametrize("kind", ["case", "dataset"])
@pytest.mark.parametrize("arrives", [True, False])
def test_an_unclear_save_can_be_repeated_without_saving_twice(page, kind, arrives):
    async def scenario():
        dataset = await page.store("Saved")
        state = await page.open(EDITOR)
        if kind == "case":
            await page.fill_case()
        else:
            await page.run(state.open_dataset_form())
            page.fill(name="New set")
        page.lose_answers(arrives=arrives)
        await page.run(state.save())
        assert state.dialog == kind and state.unclear and state.notice and not state.result
        # The next try has to send the same text, or it couldn't be recognized.
        text = dict(state.form)
        page.fill(name="Changed")
        assert state.form == text

        page.control.failing = False
        await page.run(state.save())
        assert state.dialog == "" and not state.unclear and state.result
        if kind == "case":
            assert await page.versions(dataset) == 2
            assert await page.saved(dataset) == ["Lost card", "Typed case"]
        else:
            assert page.names() == ["New set", "Saved"] and state.details["version"] == 1

    asyncio.run(scenario())


@pytest.mark.parametrize("arrives", [True, False])
def test_an_unclear_save_is_told_apart_from_someone_elses(page, arrives):
    async def scenario():
        dataset = await page.store("Shared")
        state = await page.open(EDITOR)
        await page.fill_case()
        page.lose_answers(arrives=arrives, then=lambda: page.colleague_saves(dataset))
        await page.run(state.save())
        if arrives:
            assert state.dialog == "" and "Version 2" in state.result
            assert await page.saved(dataset) == ["Colleague's case", "Lost card", "Typed case"]
        else:
            assert state.dialog == "case" and not state.unclear and not state.result
            assert await page.saved(dataset) == ["Colleague's case", "Lost card"]

    asyncio.run(scenario())


def test_a_change_counts_as_saved_while_its_audit_record_is_pending(page):
    async def scenario():
        state = await page.open(EDITOR)
        page.audit.failing = True
        await page.run(state.open_dataset_form())
        page.fill(name="New set")
        await page.run(state.save())
        assert state.dialog == "" and "Version 1" in state.result and "audit" in state.result
        # The next change waits for that record and keeps the text.
        await page.fill_case("Next case")
        await page.run(state.save())
        assert state.notice and state.form["name"] == "Next case"
        assert await page.versions(state.selected) == 1

    asyncio.run(scenario())


def test_a_refused_value_names_its_field_and_keeps_the_text(page):
    async def scenario():
        dataset = await page.store("Saved")
        state = await page.open(EDITOR)
        await page.fill_case()
        page.fill(scenario=" ", turns="Hello.\n" + "x" * 4097)
        await page.run(state.save())
        assert set(state.problems) == {"scenario", "turns"} and "2" in state.problems["turns"]
        assert state.dialog == "case" and state.form["name"] == "Typed case"
        assert await page.versions(dataset) == 1

    asyncio.run(scenario())


@pytest.mark.parametrize("role", [EDITOR, TESTER])
def test_an_older_version_is_read_only_for_everyone(page, role):
    async def scenario():
        dataset = await page.store("Saved")
        await page.colleague_saves(dataset)
        await page.colleague_saves(dataset)
        state = await page.open(role)
        await page.run(state.open_versions())
        listed = [(row["version"], row["author"], row["cases"]) for row in state.versions]
        assert listed == [(3, COLLEAGUE.name, 3), (2, COLLEAGUE.name, 2), (1, COLLEAGUE.name, 1)]
        assert COLLEAGUE.key not in str(page.root.dict())

        await page.run(state.open_version("1"))
        assert state.dialog == "" and state.older == 1 and state.read_only
        assert [case["name"] for case in state.details["cases"]] == ["Lost card"]
        for event in (state.open_case_form(), state.open_removal(0), state.save()):
            await page.run(event)
            assert state.dialog == ""
        assert await page.versions(dataset) == 3

        await page.run(state.show_latest())
        assert state.older == 0 and state.details["version"] == 3
        assert state.read_only is (role == TESTER)

    asyncio.run(scenario())


def test_the_version_list_belongs_to_the_last_selection(page):
    async def scenario():
        first, last = await page.store("First"), await page.store("Last")
        await page.colleague_saves(first)
        state = await page.open(TESTER, linked=first)
        slow, later = state.open_versions(), state.select(last)
        await page.run(slow)
        await page.run(later)
        assert state.dialog == "" and state.versions == []
        await page.run(state.open_version("1"))
        assert state.details["name"] == "Last" and state.older == 0

        # Another dataset opens in its latest version, also from an older one.
        await page.run(state.select(first))
        await page.run(state.open_versions())
        await page.run(state.open_version("1"))
        await page.run(state.select(last))
        await page.run(state.select(first))
        assert state.older == 0 and state.details["version"] == 2

    asyncio.run(scenario())


def test_a_version_that_someone_replaced_opens_read_only(page):
    async def scenario():
        dataset = await page.store("Saved")
        state = await page.open(EDITOR)
        await page.run(state.open_versions())
        await page.colleague_saves(dataset)
        await page.run(state.open_version("1"))
        assert state.older == 1 and state.read_only
        await page.run(state.show_latest())
        assert state.details["version"] == 2 and not state.read_only

    asyncio.run(scenario())


def test_failed_versions_can_be_retried(page):
    async def scenario():
        dataset = await page.store("Saved")
        await page.colleague_saves(dataset)
        state = await page.open(EDITOR)
        page.control.failing = True
        await page.run(state.open_versions())
        assert state.versions_error and not state.versions_loading and not state.versions
        page.control.failing = False
        await page.run(state.load_versions())
        assert not state.versions_error and len(state.versions) == 2

        page.control.failing = True
        await page.run(state.open_version("1"))
        assert state.detail_error and state.older == 1 and not state.detail_loading
        page.control.failing = False
        await page.run(state.load_details())
        assert not state.detail_error and state.details["version"] == 1 and state.read_only

    asyncio.run(scenario())


def test_no_name_or_case_text_is_logged(page, caplog):
    async def scenario():
        caplog.set_level(logging.DEBUG)
        await page.store("Private name", scenarios=["Private scenario"])
        state = await page.open(EDITOR)
        await page.fill_case("Private case")
        await page.run(state.save())
        await page.run(state.open_versions())
        await page.run(state.open_version("1"))
        page.control.failing = True
        await page.run(state.load_details())
        await page.run(state.load())
        for text in (
            COLLEAGUE.name,
            "Private name",
            "Private case",
            "Private scenario",
            DATASET["cases"][0]["turns"][0],
            PRIVATE,
        ):
            assert text not in caplog.text

    asyncio.run(scenario())


def test_coverage_counts_the_latest_cases_of_each_scenario_and_source(page):
    async def scenario():
        changed = await page.store("Made up", scenarios=["Moving", "Billing dispute"])
        await page.store("Called", "simulated_callers", scenarios=["Moving", "Moving"])
        await page.store("Chatted", "chats", use="exploratory", scenarios=["Card lost"])
        await page.store("For judges", "chats", use="judges", scenarios=["Moving", "Only judged"])
        archived = await page.store("Archived", "chats", scenarios=["Moving", "Only archived"])
        await page.service.archive(COLLEAGUE, "dataset", archived, 1)
        # The older version keeps its two cases, and only the new one counts.
        found = await page.service.read(COLLEAGUE, "dataset", changed)
        await page.service.save(
            COLLEAGUE, "dataset", changed, found.content | {"cases": found.content["cases"][:1]}, 1
        )
        await page.store("Paid", scenarios=["Billing dispute"])
        state = await page.open(TESTER)
        shown = {"Billing dispute": [1, 0, 0], "Card lost": [0, 0, 1], "Moving": [1, 2, 0]}
        assert page.covered() == shown and list(page.covered()) == sorted(shown)
        assert state.coverage["gaps"] == "5 gaps" and state.coverage["more"] == 0
        assert not state.coverage_loading and not state.coverage_error
        page.control.calls.clear()
        await page.run(state.choose_source("chats"))
        assert page.covered() == shown and "query" not in page.control.calls

    asyncio.run(scenario())


def test_adding_and_removing_a_case_changes_the_coverage(page):
    async def scenario():
        await page.store("Saved", scenarios=["Moving"])
        state = await page.open(EDITOR)
        await page.fill_case()
        page.fill(scenario="Card lost")
        await page.run(state.save())
        assert page.covered() == {"Card lost": [1, 0, 0], "Moving": [1, 0, 0]}
        for position in (1, 0):
            await page.run(state.open_removal(position))
            page.control.calls.clear()
            await page.run(state.save())
        # Without cases there is nothing to ask for besides the list.
        assert page.covered() == {} and page.control.calls.count("query") == 1
        assert not state.coverage_loading and not state.coverage_error

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("stored", "shown"),
    [
        (["billing Dispute", "Billing dispute", "billing Dispute"], "billing Dispute"),
        (["billing dispute", "Billing dispute"], "Billing dispute"),
    ],
    ids=["most common", "tie"],
)
def test_two_spellings_are_one_scenario(page, stored, shown):
    async def scenario():
        await page.store("Saved", scenarios=stored)
        await page.open(TESTER)
        assert page.covered() == {shown: [len(stored), 0, 0]}

    asyncio.run(scenario())


def test_known_scenarios_are_suggested_once(page):
    async def scenario():
        await page.store("Saved", scenarios=["Card lost", "card lost", "Card lost", "Moving"])
        await page.store("Judged", use="judges", scenarios=["Postcard"])
        await page.store("Many", scenarios=[f"Number {number:02}" for number in range(60)])
        state = await page.open(EDITOR)
        assert state.scenario_suggestions == []
        await page.run(state.open_case_form())
        assert len(state.scenario_suggestions) == 50
        assert state.scenario_suggestions[:2] == ["Card lost", "Moving"]
        page.fill(scenario=" CARD ")
        assert state.scenario_suggestions == ["Card lost", "Postcard"]
        page.fill(scenario="Unknown")
        assert state.scenario_suggestions == []

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("typed", "stored"),
    [(" CARDS ", "cards"), ("Cards lost", "Cards lost"), ("POSTCARD", "Postcard")],
    ids=["known", "new", "known from judges"],
)
def test_a_known_scenario_keeps_its_spelling(page, typed, stored):
    async def scenario():
        await page.store("Judged", use="judges", scenarios=["Postcard"])
        dataset = await page.store("Saved")
        state = await page.open(EDITOR)
        await page.fill_case()
        page.fill(scenario=typed)
        await page.run(state.save())
        assert await page.scenarios(dataset) == ["cards", stored]

    asyncio.run(scenario())


def test_an_unclear_save_sends_the_same_spelling_again(page):
    async def scenario():
        dataset = await page.store("Saved", scenarios=["cards", "cards"])
        state = await page.open(EDITOR)
        await page.fill_case()
        page.fill(scenario="CARDS")
        page.lose_answers(arrives=True)
        await page.run(state.save())
        assert state.unclear
        page.control.failing = False
        # What is known by now doesn't matter, or the stored change couldn't be recognized.
        state._known_scenarios = {"cards": "Cards"}
        await page.run(state.save())
        assert state.dialog == "" and await page.versions(dataset) == 2
        assert await page.scenarios(dataset) == ["cards"] * 3

    asyncio.run(scenario())


def test_known_scenarios_last_until_the_next_answer(page, monkeypatch):
    async def scenario():
        dataset = await page.store("Saved")
        state = await page.open(EDITOR)
        await page.fill_case()
        started, released = page.hold_coverage()
        saving = asyncio.create_task(page.run(state.save()))
        await started.wait()
        assert state.coverage_loading
        await page.run(state.open_case_form())
        assert state.scenario_suggestions == ["cards"]
        released.set()
        await saving

        # Without an answer nothing is known, and the scenario is saved as typed.
        async def unreadable(*arguments):
            raise RuntimeError(PRIVATE)

        monkeypatch.setattr(page.service, "scenarios", unreadable)
        await page.fill_case()
        await page.run(state.save())
        assert state.coverage_error
        await page.fill_case("Typed later")
        assert state.scenario_suggestions == []
        page.fill(scenario="CARDS")
        await page.run(state.save())
        assert await page.scenarios(dataset) == ["cards"] * 3 + ["CARDS"]

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("made_up", "called", "chats", "gaps", "sentence"),
    [
        ("a", "a", "a", "", "Every scenario has cases from every source."),
        ("ab", "ab", "a", "1 gap", "No chats for b."),
        ("abc", "", "c", "5 gaps", "No simulated callers for a, b and c; no chats for a and b."),
        (
            "a",
            "abcdef",
            "abcde",
            "6 gaps",
            "No synthetic cases for b, c, d and 2 more; no chats for f.",
        ),
    ],
)
def test_one_sentence_names_the_gaps(page, made_up, called, chats, gaps, sentence):
    async def scenario():
        for source, scenarios in (
            ("synthetic", made_up),
            ("simulated_callers", called),
            ("chats", chats),
        ):
            await page.store(source, source, scenarios=list(scenarios))
        state = await page.open(TESTER)
        assert (state.coverage["gaps"], state.coverage["sentence"]) == (gaps, sentence)

    asyncio.run(scenario())


def test_of_many_scenarios_the_50_with_the_most_gaps_are_shown(page):
    async def scenario():
        names = [f"Scenario {number:02}" for number in range(53)]
        await page.store("Made up", scenarios=names)
        await page.store("Chatted", "chats", scenarios=names[:2])
        state = await page.open(TESTER)
        # Two have one gap less, and of the others the last one doesn't fit.
        assert list(page.covered()) == names[2:52] and state.coverage["more"] == 3
        assert state.coverage["gaps"] == "104 gaps"
        assert (
            "no chats for Scenario 02, Scenario 03, Scenario 04 and 48 more."
            in (state.coverage["sentence"])
        )

    asyncio.run(scenario())


def test_the_largest_number_of_datasets_costs_one_more_query_without_case_text(page):
    async def scenario():
        for number in range(100):
            await page.store(f"Set {number}")
        asked = []
        query_items = page.control.query_items

        def query(**arguments):
            asked.append(arguments["query"])
            return query_items(**arguments)

        page.control.query_items = query
        state = await page.open(TESTER)
        assert page.covered() == {"cards": [100, 0, 0]}
        assert len(asked) == page.control.calls.count("query") == 2
        selected = asked[1].partition(" FROM c WHERE ")[0]
        assert selected == (
            "SELECT c.itemId, c.version, "
            "ARRAY(SELECT VALUE s.scenario FROM s IN c.content.cases) AS scenarios"
        )
        assert "Yes, please replace it." not in str(state.coverage)

    asyncio.run(scenario())


def test_a_failed_list_shows_no_coverage(page):
    async def scenario():
        await page.store("Saved")
        page.control.failing = True
        state = await page.open(TESTER)
        assert state.error and page.control.calls == ["query"]
        assert not state.coverage and not state.coverage_loading and not state.coverage_error

    asyncio.run(scenario())


@pytest.mark.parametrize("missing", [False, True], ids=["failed", "version missing"])
def test_failed_coverage_can_be_retried_and_leaves_the_rest_alone(page, monkeypatch, missing):
    async def scenario():
        other = await page.store("Other", "chats")
        await page.store("Saved")
        found = page.control.query_items

        async def query(**arguments):
            rows = [row async for row in found(**arguments)]
            if "scenarios" in arguments["query"]:
                if not missing:
                    raise CosmosHttpResponseError(status_code=503, message=PRIVATE)
                del rows[0]
            for row in rows:
                yield row

        with monkeypatch.context() as patch:
            patch.setattr(page.control, "query_items", query)
            state = await page.open(TESTER)
            assert state.coverage_error and not state.coverage_loading and not state.coverage
            await page.run(state.choose_source("chats"))
            assert page.names() == ["Other"] and state.selected == other
            assert state.details["name"] == "Other" and not state.error
            assert PRIVATE not in state.coverage_error
        await DatasetsState.load_coverage.fn(state)
        assert not state.coverage_error and page.covered() == {"cards": [1, 0, 1]}

    asyncio.run(scenario())


def test_the_page_works_while_the_coverage_is_read(page):
    async def scenario():
        await page.store("Other", "chats")
        await page.store("Saved")
        state, (started, released) = page.state, page.hold_coverage()
        opening = asyncio.create_task(page.open(TESTER))
        await started.wait()
        assert state.coverage_loading and not state.coverage
        await page.run(state.choose_source("chats"))
        assert page.names() == ["Other"] and state.details["name"] == "Other"
        released.set()
        await opening
        assert not state.coverage_loading and page.covered() == {"cards": [1, 0, 1]}

    asyncio.run(scenario())


@pytest.mark.parametrize("ends", ["change", "role"])
def test_a_late_answer_is_never_shown(page, ends):
    async def scenario():
        await page.store("Saved", scenarios=["Moving"])
        state = await page.open(EDITOR)
        await page.fill_case()
        started, released = page.hold_coverage()
        late = asyncio.create_task(page.run(state.save()))
        await started.wait()
        # The numbers from before the change are gone already.
        assert page.covered() == {}
        if ends == "change":
            await page.run(state.open_removal(1))
            await page.run(state.save())
            assert page.covered() == {"Moving": [1, 0, 0]}
        else:
            page.app.overview_services.guard.disconnect(state.router.session.session_id)
        released.set()
        await late
        assert page.covered() == ({"Moving": [1, 0, 0]} if ends == "change" else {})
        assert not state.coverage_loading and bool(state.error) is (ends == "role")

    asyncio.run(scenario())


async def one_part(data: bytes):
    yield data


def with_audio(page) -> Clips:
    """Let the page store clips; they have the page's time."""
    page.blobs = BlobsDouble(now=page.now)
    store = EvaluationStore(page.control, page.audit)
    clips = Clips(ClipStore(page.blobs), store, page.app.telemetry, clock=page.clock)
    page.app.evaluation = page.service = EvaluationService(
        store, page.service._detector, clips=clips, clock=page.clock
    )
    return clips


async def attach(page, clips: Clips) -> str:
    """What the browser does: name the file's arrival, send it and name the clip."""
    clip = await clips.add(one_part(wav(24_000)))
    page.state.expect_clip()
    await page.run(page.state.save())
    assert page.state.problems["clip"] == "Wait until the clip is sent."
    await page.run(page.state.use_clip(clip.id))
    assert (page.state.clip_length, page.state.problems) == ("0:03", {})
    return clip.id


def test_a_clip_and_its_text_are_kept_until_the_case_is_saved(page):
    async def run():
        clips = with_audio(page)
        item_id = await page.store("Made-up calls")
        state = await page.open(EDITOR)
        await page.fill_case("Spoken case")
        clip_id = await attach(page, clips)

        page.fill(turns=" ")
        await page.run(state.save())
        assert (list(state.problems), state.clip_length) == (["turns"], "0:03")

        page.fill(turns="Hello.\nGoodbye.")
        await page.colleague_saves(item_id)
        await page.run(state.save())
        assert "Your text is kept" in state.notice and state.clip_length == "0:03"

        stored = page.now
        page.now += timedelta(hours=20)
        await page.run(state.save())
        assert state.problems == {"clip": "This clip is gone or too old. Choose the file again."}
        assert (state.form["turns"], state.clip_length) == ("Hello.\nGoodbye.", "0:03")

        # The answer gets lost, but the case arrived: trying again adds nothing.
        page.now = stored
        page.lose_answers(arrives=True)
        await page.run(state.save())
        page.state.remove_clip()
        assert state.unclear and state.clip_length == "0:03"
        page.control.failing = False
        await page.run(state.save())
        assert (state.dialog, await page.versions(item_id)) == ("", 3)
        case = state.details["cases"][-1]
        assert (case["name"], case["channel"]) == ("Spoken case", "Voice")
        assert (case["clipId"], case["clipLength"]) == (clip_id, "0:03")
        assert "clip" not in case
        total = len(state.details["cases"])
        assert state.details["audioNote"] == (
            f"Audio cases: 1 of {total}. Test runs leave them out."
        )

    asyncio.run(run())


def test_a_case_without_its_clip_is_a_text_case(page):
    async def run():
        clips = with_audio(page)
        item_id = await page.store("Made-up calls")
        state = await page.open(EDITOR)
        await page.fill_case()
        await attach(page, clips)
        await page.run(state.use_clip(f"clip-{0:032x}"))
        assert state.clip_length == "0:03", "only a chosen file can replace a clip"
        state.remove_clip()
        await page.run(state.save())
        found = await page.service.read(COLLEAGUE, "dataset", item_id)
        assert found.content["cases"][-1]["channel"] == "text"
        assert state.details["audioNote"] == ""
        assert "clip" not in found.content["cases"][-1]

        # Without a place for clips, text cases can still be saved.
        page.app.evaluation = page.replica
        await page.open(EDITOR)
        assert not state.audio_available
        await page.fill_case("Another typed case")
        await page.run(state.save())
        assert (await page.saved(item_id))[-1] == "Another typed case"

    asyncio.run(run())


@pytest.mark.parametrize(
    ("found", "shown"),
    [
        (DatasetResult("scored", 1, (5, 5), False, 14), "5 of 5 passed on R14"),
        (DatasetResult("scored", 1, (4, 5), True, 14), "4 of 5 passed on Draft R14"),
        (DatasetResult("scored", 1, (0, 0), False, 14), "No verdict on R14"),
        (DatasetResult("scoring", 1, None, False, 14), "Scores missing on R14"),
        (DatasetResult("damaged", 1, None, False, 14), "Can't be read on R14"),
        (None, "Not run"),
        (RuntimeError(PRIVATE), "Can't be read right now"),
    ],
)
def test_a_dataset_shows_its_last_result_and_opens_without_it(page, monkeypatch, found, shown):
    async def dataset_result(_runs, _actor, dataset_id):
        assert dataset_id == page.state.selected
        if isinstance(found, Exception):
            raise found
        return found

    async def scenario():
        item_id = await page.store("Cards")
        assert (await page.open(EDITOR)).details["lastResult"] == ""
        page.app.evaluation_runs = object()
        monkeypatch.setattr(module, "dataset_result", dataset_result)
        state = await page.open(EDITOR)
        assert state.details["lastResult"] == shown and state.detail_error == ""
        await page.colleague_saves(item_id)
        if isinstance(found, DatasetResult):
            state = await page.open(EDITOR)
            assert state.details["lastResult"] == f"{shown}, version 1"

    asyncio.run(scenario())


@pytest.mark.parametrize("role", [EDITOR, TESTER])
def test_only_an_editor_starts_or_cancels_speech_by_calling_the_events(page, role):
    async def scenario():
        speaking = Speaking()
        await speaking.add(channels=("text",))
        page.app.evaluation, page.app.evaluation_speech = speaking.evaluation, speaking.speech
        state = await page.open(role, linked=DATASET_ID)
        state.open_speech("speech")
        assert state.dialog == ("speech" if role == EDITOR else "")
        state.dialog, state._base, state.form = "speech", state._content, {"accent": ""}
        state._dataset_id, state._starts_from = DATASET_ID, 1
        state.speech_chosen = {"voices": ["Coral"], "speeds": ["normal"], "noises": ["No noise"]}
        await page.run(state.start_speech())
        assert (("runs", "speech-1") in speaking.records.documents) == (role == EDITOR)

        if role == TESTER:
            await speaking.speech.start(COLLEAGUE, (DATASET_ID, 1), CHOICE, total=1)
            await page.run(state.load_speech())
            assert state.speech_job["open"]
        await page.run(state.cancel_speech())
        assert (speaking.job["state"] == "cancelled") == (role == EDITOR)

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("clips", "expected"), [(2, datasets_speech.KEPT), (3, datasets_speech.UNSURE)]
)
@pytest.mark.parametrize("ended", [("failed", "interrupted"), ("cancelled", None)])
def test_with_all_clips_the_page_does_not_claim_that_no_case_was_added(ended, clips, expected):
    job = SpeechJob.model_construct(
        state=ended[0], reason=ended[1], settled=True, clips=[None] * clips, total=3
    )
    assert datasets_speech._sentence(job).endswith(f" {expected}")


def test_without_storage_for_audio_speech_is_off_for_that_reason(page):
    async def scenario():
        await page.store("Made-up cards")
        state = await page.open(EDITOR)
        assert "can't store audio" in state.speech_model
        state.open_speech("speech")
        assert state.dialog == ""

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("cases", "possible"),
    [
        ([], set()),
        ([{"channel": "text"}], {"speech"}),
        ([{"channel": "voice"}], set()),
        ([{"channel": "voice"}, {"channel": "both"}], {"speech"}),
        ([{"channel": "voice", "clip": {}}], {"variants"}),
        ([{"channel": "voice", "clip": {}, "variant": True}], set()),
    ],
)
def test_speech_without_a_fitting_case_is_off_for_that_reason(page, cases, possible):
    async def scenario():
        await page.store("Made-up cards")
        state = await page.open(EDITOR)
        state.speech_model, state._content = "ready", {"cases": cases}
        assert {kind for kind, reason in state.speech_missing.items() if not reason} == possible
        for kind in ("speech", "variants"):
            state.dialog = ""
            state.open_speech(kind)
            assert state.dialog == (kind if kind in possible else "")

    asyncio.run(scenario())
