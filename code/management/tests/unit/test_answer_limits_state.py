"""The form for the limits of the time to the answer: who may use it, and what a refusal keeps."""

import asyncio

import pytest
import reflex as rx

from management_app.models.answer_limits import SUGGESTED, AnswerLimits, parse_limits
from management_app.models.evaluation import EvaluationRefused
from management_app.page_registry import V2
from management_app.services.evaluation import LimitsChange
from management_app.state import evaluation_page
from management_app.state.answer_limits import AnswerLimitsState
from tests.integration.test_live_composition import reflex_environment  # noqa: F401  (fixture)
from tests.unit.test_overview_state import EDITOR, TESTER, composed
from tests.unit.test_quality_state import connect_to

ENTERED = {
    "handoverHalfMs": "4",
    "handoverMostMs": "7,5",
    "directHalfMs": " 2.5 ",
    "directMostMs": "4",
}
STORED = SUGGESTED.model_copy(update={"handover_most_ms": 7500, "version": 1})
RANGE = "Use 0.5 to 60 seconds with at most one decimal."


class Service:
    """Keeps the limits, and fails as a test asks."""

    def __init__(self):
        self.current, self.pending = SUGGESTED, False
        self.unread, self.refused, self.lost = False, None, False

    async def limits(self, _actor):
        if self.unread:
            raise EvaluationRefused("unavailable")
        return self.current

    async def save_limits(self, _actor, content, expected):
        values = parse_limits(content)
        if self.refused:
            raise EvaluationRefused(self.refused)
        if expected != self.current.version:
            raise EvaluationRefused("conflict")
        self.current = AnswerLimits(**values.model_dump(), version=expected + 1)
        if self.lost:
            raise EvaluationRefused("unavailable")
        return LimitsChange(self.current, self.pending)


@pytest.fixture
def opened(monkeypatch):
    async def enter(self):
        return self

    async def leave(self, *_):
        return None

    monkeypatch.setattr(AnswerLimitsState, "__aenter__", enter, raising=False)
    monkeypatch.setattr(AnswerLimitsState, "__aexit__", leave, raising=False)

    def open_page(user=EDITOR, *, ready=True):
        app = composed(monkeypatch, V2)
        app.evaluation = Service() if ready else None
        monkeypatch.setattr(evaluation_page, "app_state", lambda: app)
        root = rx.State(_reflex_internal_init=True, init_substates=True)
        connect_to(app, root, user)
        state = root.get_substate(AnswerLimitsState.get_full_name().split("."))
        state.load()
        asyncio.run(AnswerLimitsState.read.fn(state))
        return state, app.evaluation

    return open_page


def fill(state, values=ENTERED, *, blocks=False):
    state.edit()
    for name, value in values.items():
        state.fill_in(name, value, 1)
    state.choose_blocks(blocks)


def save(state):
    return AnswerLimitsState.save.fn(state)


def test_an_editor_saves_limits_with_a_point_or_a_comma(opened):
    state, service = opened()

    async def scenario():
        assert state.rule.startswith("with a handover, half within 4 s and 90 % within 6 s;")
        assert "suggested" in state.rule
        state.edit()
        assert state.form["directHalfMs"] == "2.5"
        fill(state, blocks=True)
        await save(state)
        assert service.current == STORED.model_copy(update={"blocks": True})
        assert not state.editing and state.saved == "Saved. The limits apply from the next run."
        assert "7.5 s" in state.rule and state.rule.endswith("A missed limit blocks a release.")

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("values", "problems"),
    [
        (
            {"handoverHalfMs": "", "handoverMostMs": "61", "directHalfMs": "2.55"},
            {
                "handoverHalfMs": "Enter a limit.",
                "handoverMostMs": RANGE,
                "directHalfMs": RANGE,
            },
        ),
        # One decimal at most, also if the others are zeros.
        (
            {"handoverHalfMs": "4.000", "handoverMostMs": "7,50", "directMostMs": "4.001"},
            {"handoverHalfMs": RANGE, "handoverMostMs": RANGE, "directMostMs": RANGE},
        ),
        ({"directMostMs": "4.0001"}, {"directMostMs": RANGE}),
        ({"directMostMs": "fast"}, {"directMostMs": "Enter a number, such as 4 or 2.5."}),
        (
            {"directMostMs": "2"},
            {"directMostMs": "This can't be lower than the limit for half of the answers."},
        ),
    ],
)
def test_each_wrong_value_is_named_at_its_field(opened, values, problems):
    state, service = opened()

    async def scenario():
        fill(state, ENTERED | values)
        assert await save(state) is not None
        assert (state.editing, state.problems) == (True, problems)
        assert state.form == ENTERED | values and service.current == SUGGESTED

    asyncio.run(scenario())


def test_a_conflict_keeps_the_entered_values_and_shows_the_current_ones(opened):
    state, service = opened()

    async def scenario():
        fill(state)
        service.current = SUGGESTED.model_copy(update={"direct_most_ms": 5000, "version": 1})
        await save(state)
        assert state.editing and state.form["handoverMostMs"] == "7,5"
        assert state.notice.startswith("Not saved. Somebody else has changed the limits")
        assert "90 % within 5 s" in state.notice
        # Whoever has read that can replace them.
        await save(state)
        assert (service.current.version, service.current.handover_most_ms) == (2, 7500)

    asyncio.run(scenario())


def test_a_form_opened_again_during_a_save_replaces_only_limits_that_it_has_shown(opened):
    state, service = opened()

    async def scenario():
        save_limits, go_on = service.save_limits, asyncio.Event()

        async def slow_save(*arguments):
            await go_on.wait()
            return await save_limits(*arguments)

        service.save_limits = slow_save
        fill(state)
        saving = asyncio.create_task(save(state))
        await asyncio.sleep(0)
        state.close()
        fill(state, ENTERED | {"directMostMs": "9"})
        theirs = SUGGESTED.model_copy(update={"direct_most_ms": 5000, "blocks": True, "version": 1})
        service.current = theirs
        go_on.set()
        await saving
        # The page knows the newer limits now, but this form doesn't say so.
        assert state.rule.endswith("blocks a release.") and state.editing and not state.notice
        await save(state)
        assert service.current == theirs
        assert "90 % within 5 s" in state.notice and "blocks a release." in state.notice
        assert state.form["directMostMs"] == "9"
        await save(state)
        assert (service.current.version, service.current.direct_most_ms) == (2, 9000)

    asyncio.run(scenario())


def test_a_lost_answer_counts_as_saved_only_if_the_limits_are_stored(opened):
    state, service = opened()

    async def scenario():
        service.lost = True
        fill(state)
        await save(state)
        assert not state.editing and service.current == STORED
        service.lost, service.refused = False, "unavailable"
        fill(state, ENTERED | {"directMostMs": "9"})
        await save(state)
        assert state.editing and state.notice == "Not saved. Try again."
        service.unread = True
        await save(state)
        assert "can't be confirmed" in state.notice

    asyncio.run(scenario())


def test_an_earlier_audit_record_must_be_there_first(opened):
    state, service = opened()

    async def scenario():
        service.refused = "audit_pending"
        fill(state)
        await save(state)
        assert "still being recorded" in state.notice
        service.refused, service.pending = None, True
        await save(state)
        assert state.saved.endswith("The record of this change is still pending.")

    asyncio.run(scenario())


@pytest.mark.parametrize("unread", [False, True])
def test_a_slow_read_of_a_new_visit_does_not_hide_limits_saved_meanwhile(opened, unread):
    state, service = opened()

    async def scenario():
        fill(state)
        reads, stored, go_on = service.limits, asyncio.Event(), asyncio.Event()
        save_limits = service.save_limits

        async def slow_save(*arguments):
            await stored.wait()
            return await save_limits(*arguments)

        async def slow_read(actor):
            earlier = await reads(actor)
            await go_on.wait()
            if unread:
                raise EvaluationRefused("unavailable")
            return earlier

        service.save_limits, service.limits = slow_save, slow_read
        saving = asyncio.create_task(save(state))
        await asyncio.sleep(0)
        state.load()
        reading = asyncio.create_task(AnswerLimitsState.read.fn(state))
        await asyncio.sleep(0)
        stored.set()
        await saving
        go_on.set()
        await reading
        assert service.current == STORED
        assert state.saved == "Saved. The limits apply from the next run."
        assert state.status == "ready" and "7.5 s" in state.rule

    asyncio.run(scenario())


@pytest.mark.parametrize("save_ends_last", [False, True])
def test_newer_limits_of_somebody_else_stay_after_an_own_save_that_ends_late(
    opened, save_ends_last
):
    state, service = opened()

    async def scenario():
        fill(state)
        save_limits = service.save_limits
        answered = {"save": asyncio.Event(), "read": asyncio.Event()}

        async def slow_save(*arguments):
            change = await save_limits(*arguments)
            await answered["save"].wait()
            return change

        async def slow_read(actor):
            await answered["read"].wait()
            return service.current

        service.save_limits, service.limits = slow_save, slow_read
        saving = asyncio.create_task(save(state))
        await asyncio.sleep(0)
        service.current = STORED.model_copy(update={"handover_most_ms": 9900, "version": 2})
        state.load()
        reading = asyncio.create_task(AnswerLimitsState.read.fn(state))
        await asyncio.sleep(0)
        first, last = ("read", "save") if save_ends_last else ("save", "read")
        for name in (first, last):
            answered[name].set()
            await (reading if name == "read" else saving)
        assert state.status == "ready" and "9.9 s" in state.rule
        assert not state.saved

    asyncio.run(scenario())


def test_a_tester_reads_the_limits_and_can_change_nothing(opened):
    state, service = opened(TESTER)

    async def scenario():
        assert state.rule and not state.can_edit
        state.edit()
        assert not state.editing
        state.editing = True
        await save(state)
        assert service.current == SUGGESTED

    asyncio.run(scenario())


def test_limits_that_cannot_be_read_offer_no_form(opened):
    state, service = opened()

    async def scenario():
        service.unread = True
        await AnswerLimitsState.read.fn(state)
        assert (state.status, state.rule) == ("failed", "")
        state.edit()
        assert not state.editing

    asyncio.run(scenario())


def test_nothing_is_there_without_the_quality_page(opened):
    state, _ = opened(ready=False)

    async def scenario():
        assert (state.status, state.rule, state.can_edit) == ("missing", "", False)

    asyncio.run(scenario())
