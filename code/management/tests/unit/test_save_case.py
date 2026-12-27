"""The dialog that saves a test case: one case per save, whoever else changes the dataset."""

import asyncio
import logging
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from reflex_base.registry import RegistrationContext

from management_app.reflex_security import SecureEventNamespace
from management_app.services import evaluation
from management_app.state import save_case as module
from management_app.state.save_case import NEW_DATASET, TEST_LAB_SAVES, SaveCaseState
from tests.evaluation_double import PRIVATE
from tests.integration.test_live_composition import (  # noqa: F401  (fixture)
    reflex_environment,
)
from tests.unit.test_datasets_state import COLLEAGUE, Page
from tests.unit.test_overview_state import EDITOR, TESTER

MARK = "made-up words of the caller"
FIELDS = {"name": "Stolen card", "scenario": "cards", "outcome": "A new card is ordered"}
SAVED = {
    "name": "Stolen card",
    "scenario": "cards",
    "channel": "text",
    "turns": ["I lost my card.", "Yes, please."],
    "expectedOutcome": "A new card is ordered",
    "expectedAgent": None,
}


class Dialog(Page):
    def __init__(self, monkeypatch, detector) -> None:
        super().__init__(monkeypatch, detector)
        monkeypatch.setattr(SaveCaseState, "_app", lambda state: self.app)
        self.state = self.root.get_substate(SaveCaseState.get_full_name().split("."))

    async def opened(self, *turns: str, role: str = EDITOR, dataset: str = "") -> SaveCaseState:
        """The dialog of a test session, filled in and confirmed."""
        self.visit(role)
        self.state.offer()
        await self.run(self.state.open_session(list(turns or SAVED["turns"]), "Cards"))
        if self.state.source:
            self.fill(**FIELDS, **({"dataset": dataset} if dataset else {}))
            self.state.confirm(True)
        return self.state

    async def save(self) -> None:
        await self.run([SaveCaseState.save])

    async def run(self, event) -> None:
        if isinstance(event, list):
            for handler in event:
                await handler.fn(self.state)
        else:
            await super().run(event)

    async def cases(self, item_id: str = TEST_LAB_SAVES) -> list[dict]:
        found = await self.replica.read(COLLEAGUE, "dataset", item_id)
        return found.content["cases"]

    async def names(self, item_id: str = TEST_LAB_SAVES) -> list[str]:
        return [case["name"] for case in await self.cases(item_id)]

    def colleague_adds(self, name: str, item_id: str = TEST_LAB_SAVES):
        async def add() -> None:
            content, version = NEW_DATASET, 0
            if item_id in self.control.documents:
                found = await self.replica.read(COLLEAGUE, "dataset", item_id)
                content, version = found.content, found.item.version
            content = content | {"cases": [*content["cases"], SAVED | {"name": name}]}
            await self.replica.save(COLLEAGUE, "dataset", item_id, content, version)

        return add

    def kept(self) -> bool:
        """Whether the dialog is still open with everything that was entered."""
        turns = "\n".join(SAVED["turns"])
        entered = {name: self.state.form[name] for name in (*FIELDS, "turns")}
        return bool(self.state.source and self.state.confirmed) and entered == FIELDS | {
            "turns": turns
        }


def before(owner, name: str, *actions) -> None:
    """Run one action before each of the next calls."""
    original, (action, *later) = getattr(owner, name), actions

    async def first(*arguments, **options):
        setattr(owner, name, original)
        await action()
        if later:
            before(owner, name, *later)
        return await original(*arguments, **options)

    setattr(owner, name, first)


@pytest.fixture
def page(monkeypatch, validator):
    return Dialog(monkeypatch, validator.detector)


def test_the_first_save_creates_the_dataset_with_the_turns_and_entries_only(page):
    async def scenario():
        state = await page.opened("I lost\nmy card.", "Yes, please.")
        assert state.last_agent == "Cards" and state.form["agent"] == ""
        page.fill(channel="voice")
        await page.save()
        found = await page.service.read(COLLEAGUE, "dataset", TEST_LAB_SAVES)
        assert found.content == NEW_DATASET | {"cases": [SAVED]}
        assert (found.content["source"], found.content["intendedUse"]) == ("chats", "exploratory")
        assert (state.source, state.form, state.saved_in) == ("", {}, TEST_LAB_SAVES)

    asyncio.run(scenario())


def test_two_first_saves_at_once_give_one_dataset_with_both_cases(page):
    async def scenario():
        await page.opened()
        before(page.control, "execute_item_batch", page.colleague_adds("Colleague's case"))
        await page.save()
        assert await page.names() == ["Colleague's case", "Stolen card"]

    asyncio.run(scenario())


def test_two_first_saves_can_share_the_last_free_place(page, monkeypatch):
    async def scenario():
        monkeypatch.setitem(evaluation.ITEM_LIMITS, "dataset", 1)
        await page.opened()
        before(page.service._store, "counts", page.colleague_adds("Colleague's case"))
        await page.save()
        assert await page.names() == ["Colleague's case", "Stolen card"]

    asyncio.run(scenario())


def test_a_change_by_someone_else_during_the_save_is_kept(page):
    async def scenario():
        dataset = await page.store("Cards", "chats")
        await page.opened(dataset=dataset)
        before(page.control, "execute_item_batch", page.colleague_adds("Another", dataset))
        await page.save()
        assert (await page.names(dataset))[1:] == ["Another", "Stolen card"]
        assert page.state.saved_in == dataset

    asyncio.run(scenario())


def test_a_name_that_exists_by_now_asks_for_another_one(page):
    async def scenario():
        state = await page.opened()
        before(page.control, "execute_item_batch", page.colleague_adds("STOLEN card"))
        await page.save()
        assert list(state.problems) == ["name"] and page.kept() and not state.unclear
        page.fill(name="Another card")
        await page.save()
        assert await page.names() == ["STOLEN card", "Another card"]

    asyncio.run(scenario())


def test_three_conflicts_save_nothing_until_the_next_try(page):
    async def scenario():
        state = await page.opened()
        names = ["One", "Two", "Three"]
        before(page.control, "execute_item_batch", *map(page.colleague_adds, names))
        await page.save()
        assert state.notice.startswith("Nothing was saved") and page.kept()
        assert not state.unclear and await page.names() == names
        await page.save()
        assert await page.names() == [*names, "Stolen card"]

    asyncio.run(scenario())


@pytest.mark.parametrize("removed", [False, True])
def test_an_unclear_save_that_arrived_isnt_saved_again(page, removed):
    async def remove():
        await page.replica.save(COLLEAGUE, "dataset", TEST_LAB_SAVES, NEW_DATASET, 1)

    async def scenario():
        state = await page.opened()
        page.lose_answers(arrives=True, then=remove if removed else None)
        await page.save()
        assert state.notice == module.UNCLEAR and page.kept()
        page.fill(name="Changed meanwhile")
        page.control.failing = False
        await page.save()
        assert state.saved_in == TEST_LAB_SAVES
        assert await page.names() == ([] if removed else ["Stolen card"])

    asyncio.run(scenario())


def test_an_unclear_save_that_didnt_arrive_is_saved_once(page):
    async def scenario():
        state = await page.opened()
        page.lose_answers(arrives=False)
        await page.save()
        assert state.unclear
        page.control.failing = False
        await page.save()
        assert await page.names() == ["Stolen card"] and state.saved_in

    asyncio.run(scenario())


def test_a_refusal_stays_unclear_while_an_earlier_save_can_still_arrive(page):
    async def scenario():
        state = await page.opened()
        page.lose_answers(arrives=False)
        await page.save()
        page.control.failing = False
        page.visit(TESTER)
        await page.save()
        assert state.unclear and state.notice == module.UNCLEAR and page.kept()
        page.state.close()
        assert (state.source, state.unclear, state.form) == ("", False, {})

    asyncio.run(scenario())


@pytest.mark.parametrize("sent", [False, True])
def test_the_time_limit_counts_as_unclear_only_after_the_save_was_sent(page, monkeypatch, sent):
    limits, timeout = [], asyncio.timeout

    def limited(seconds):
        limits.append(timeout(seconds))
        return limits[-1]

    async def expire():
        limits[-1].reschedule(0)
        await asyncio.Event().wait()

    async def scenario():
        state = await page.opened()
        monkeypatch.setattr(module, "timeout", limited)
        before(page.control, "execute_item_batch" if sent else "read_item", expire)
        await page.save()
        assert state.unclear is sent and page.kept() and not state.saving
        assert (state.notice == module.UNCLEAR) is sent
        await page.save()
        assert await page.names() == ["Stolen card"]

    asyncio.run(scenario())


def test_a_pending_audit_record_stops_the_next_save_but_not_this_one(page):
    async def scenario():
        await page.opened()
        page.audit.failing = True
        await page.save()
        assert page.state.saved_in == TEST_LAB_SAVES
        state = await page.opened()
        page.fill(name="Next")
        await page.save()
        assert "still being recorded" in state.notice and state.source and not state.unclear
        page.audit.failing = False
        await page.save()
        assert await page.names() == ["Stolen card", "Next"]

    asyncio.run(scenario())


def test_a_failed_read_can_be_tried_again_and_keeps_the_entries(page):
    async def scenario():
        dataset = await page.store("Cards")
        page.live("Cards", "Loans")
        page.control.failing = True
        state = await page.opened()
        assert state.read_failed and not state.loading and state.datasets == []
        page.control.failing = False
        await page.run([SaveCaseState.read])
        assert not state.read_failed and page.kept()
        assert [row["id"] for row in state.datasets] == [dataset]
        assert state.agents == ["Cards", "Loans"] and state.scenario_suggestions == ["cards"]

    asyncio.run(scenario())


def test_too_many_turns_are_refused_and_none_is_cut_off(page):
    async def scenario():
        turns = [f"Turn {number}" for number in range(51)]
        state = await page.opened(*turns)
        page.control.calls.clear()
        await page.save()
        assert state.form["turns"].split("\n") == turns
        assert "50 turns" in state.problems["turns"] and not page.control.calls

    asyncio.run(scenario())


def test_without_the_confirmation_nothing_is_sent(page):
    async def scenario():
        state = await page.opened()
        state.confirm(False)
        page.fill(outcome="")
        page.control.calls.clear()
        await page.save()
        assert set(state.problems) == {"outcome", "confirmed"} and not page.control.calls
        state.confirm(True)
        page.fill(**FIELDS)
        await page.save()
        await page.run(state.open_session(["Hello."], ""))
        assert not state.confirmed

    asyncio.run(scenario())


def test_a_full_or_archived_dataset_lets_the_editor_choose_another_one(page):
    async def scenario():
        full = await page.store("Full", scenarios=["cards"] * 200)
        archived = await page.store("Archived")
        state = await page.opened(dataset=full)
        await page.save()
        assert "200 cases" in state.problems["dataset"] and page.kept()
        page.fill(dataset=archived)
        page.lose_answers(arrives=False)
        await page.save()
        page.control.failing = False
        assert state.unclear
        await page.replica.archive(COLLEAGUE, "dataset", archived, 1)
        await page.save()
        assert "archived" in state.problems["dataset"] and page.kept() and not state.unclear
        page.fill(dataset=TEST_LAB_SAVES)
        await page.save()
        assert await page.names() == ["Stolen card"]

    asyncio.run(scenario())


def test_a_text_that_looks_like_a_credential_is_refused_at_its_field(page):
    async def scenario():
        state = await page.opened()
        page.fill(outcome="AccountKey=" + "a1B2" * 21 + "ab==")
        await page.save()
        assert "password or key" in state.problems["outcome"] and state.source
        assert TEST_LAB_SAVES not in page.control.documents

    asyncio.run(scenario())


def test_only_an_editor_can_open_the_dialog_and_save(page):
    async def scenario():
        state = await page.opened(role=TESTER)
        assert not state.offered and not state.source and state.form == {}
        await page.opened()
        page.visit(TESTER)
        await page.save()
        assert "editor role" in state.notice and page.kept() and not state.unclear
        assert TEST_LAB_SAVES not in page.control.documents
        del page.app.evaluation
        page.visit(EDITOR)
        state.offer()
        assert not state.offered

    asyncio.run(scenario())


def test_no_text_of_a_case_is_logged_or_audited(page, caplog):
    async def scenario():
        caplog.set_level(logging.DEBUG)
        await page.opened(MARK)
        await page.save()
        await page.opened(MARK)
        page.control.failing = True
        await page.save()
        event = f"{SaveCaseState.get_full_name()}.open_session"
        app = SimpleNamespace(_registration_context=RegistrationContext.ensure_context())
        guard = SecureEventNamespace(
            delegate=SimpleNamespace(namespace="/_event", app=app), guard=Mock(), telemetry=Mock()
        )
        good = {"turns": [MARK], "agent": "Cards"}
        assert guard.known_event({"name": event, "payload": good})
        for wrong in ({"turns": MARK}, {"turns": [{"text": MARK}]}, {"agent": [MARK]}):
            assert not guard.known_event({"name": event, "payload": good | wrong})
        audited = str(page.audit.documents)
        assert page.audit.documents and MARK not in audited and "Stolen card" not in audited
        assert MARK not in caplog.text and PRIVATE not in caplog.text

    asyncio.run(scenario())
