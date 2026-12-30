"""The dialog of a single run: who may open it, what it says, and that no late answer gets in."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime

import pytest
import reflex as rx
from reflex.istate.data import RouterData

from management_app.models.evaluation import EvaluationRefused
from management_app.models.evaluation_runs import AnswerTime, Counts, Run, RunDraft
from management_app.page_registry import V2
from management_app.services.evaluation_runs import details
from management_app.services.run_reading import CallerConversation, Latest
from management_app.services.run_summary import ConversationSummary, RunSummary
from management_app.services.run_target import Target
from management_app.services.single_runs import SingleOverview
from management_app.state import evaluation_page
from management_app.state.answer_times import waits_of
from management_app.state.case_form import CHANNELS
from management_app.state.datasets import DatasetsState
from management_app.state.run_view import FAILED_START, STOPS
from management_app.state.single_run import CONFLICTS, REFUSED_START, SingleRunState
from tests.integration.test_live_composition import reflex_environment  # noqa: F401  (fixture)
from tests.unit.test_overview_state import EDITOR, TESTER, composed, connect

NOW = datetime(2026, 12, 1, tzinfo=UTC)
DATASET_ID = f"dataset-{1:032x}"
DRAFT, LIVE = Target("draft", "made-up", 14), Target("live", "made-up", 13)


def run_of(number=1, state="finished", item="finished", *, draft=True, reason=None):
    ended = None if state in {"waiting", "active"} else NOW
    case = {"dataset_id": DATASET_ID, "dataset_version": 1, "case": 0}
    broke = {"reason": "conversation_broke"} if item == "failed" else {}
    return details(
        Run(
            id=f"run-{number}",
            number=number,
            state=state,
            reason=reason,
            purpose="single",
            revision_id=f"test-copy-{number:032x}" if draft else "made-up-revision",
            revision_number=14 if draft else 13,
            draft=RunDraft(fingerprint="0" * 64, expires_at=NOW, agents=[]) if draft else None,
            datasets=[{"id": DATASET_ID, "version": 1}],
            started_at=NOW,
            started_by="made-up-key",
            started_by_name="Made-up Editor",
            ended_at=ended,
            counts=Counts(**dict.fromkeys(Counts.model_fields, 0) | {item: 1}),
            items=[{"position": 0, "state": item} | case | broke],
        )
    )


def ended(standing="passed", *, scored=True, verdict="failed", **run):
    judge = "Made-up judge" if standing in {"failed", "error"} else None
    found = ConversationSummary(0, None, standing, judge)
    return Latest(run_of(**run), [], RunSummary(verdict, scored, [found], [], {}))


def seen(latest=None, *, going_on=None, draft=DRAFT, live=LIVE, outdated=False, limited=()):
    return SingleOverview(draft, live, going_on, latest, outdated, list(limited))


class Runs:
    """The service of one case, which answers what a test sets."""

    def __init__(self) -> None:
        self.shown, self.refused, self.started, self.read = seen(), None, [], []
        self.reads = 0

    async def overview(self, _actor, _known=None):
        self.reads += 1
        return self.shown

    async def start(self, _actor, target):
        self.started.append(target)
        if self.refused:
            raise self.refused

    async def conversation(self, _actor, number, position):
        self.read.append((number, position))
        return CallerConversation("Lost card", None, None, [], [], "Made-up cards")


class Dialog:
    def __init__(self, monkeypatch) -> None:
        self.app, self.runs = composed(monkeypatch, V2), {0: Runs(), 1: Runs()}
        self.app.single_runs = lambda _digest, case: self.runs[case.place]
        monkeypatch.setattr(evaluation_page, "app_state", lambda: self.app)
        root = rx.State(_reflex_internal_init=True, init_substates=True)
        self.page = root.get_substate(DatasetsState.get_full_name().split("."))
        self.state = root.get_substate(SingleRunState.get_full_name().split("."))
        self.root = root
        self.sign_in(EDITOR)
        cases = [{"name": name, "channel": CHANNELS["text"]} for name in ("Lost card", "Limit")]
        cases.append({"name": "Spoken", "channel": CHANNELS["voice"]})
        self.page.details = {"name": "Made-up cards", "version": 1, "cases": cases}
        self.page.selected, self.page.read_only = DATASET_ID, False
        self.state.load()

    def sign_in(self, *roles) -> None:
        sid, token = connect(self.app, *roles)
        headers = {"origin": "https://made-up.example"}
        address = {"pathname": "/datasets", "asPath": "/datasets"}
        self.root.router = RouterData.from_router_data(
            {"sid": sid, "token": token, "headers": headers} | address
        )

    async def open(self, place=0, *, read=True):
        follow = await self.state.open_case(place)
        if follow and read:
            await self.poll()
        return follow is not None

    async def poll(self):
        await SingleRunState.read_runs.fn(self.state)

    async def press(self, action="start"):
        await SingleRunState.act_on_run.fn(self.state, action)


@pytest.fixture
def dialog(monkeypatch):
    async def enter(self):
        return self

    async def leave(self, *_):
        return None

    monkeypatch.setattr(SingleRunState, "__aenter__", enter, raising=False)
    monkeypatch.setattr(SingleRunState, "__aexit__", leave, raising=False)
    return Dialog(monkeypatch)


@pytest.mark.parametrize("why", ["", "tester or older version", "audio", "no setting", "gone"])
def test_only_a_text_case_that_an_editor_can_change_opens(dialog, why):
    dialog.page.read_only = why == "tester or older version"
    if why == "no setting":
        dialog.app.single_runs = None
        dialog.state.load()
    place = {"audio": 2, "gone": 3}.get(why, 0)
    assert asyncio.run(dialog.open(place)) == (why == "")
    assert bool(dialog.state.dialog) == (why == "")


def test_a_tester_who_opens_it_all_the_same_sees_and_starts_nothing(dialog):
    async def refuse(*_):
        raise EvaluationRefused("forbidden")

    dialog.sign_in(TESTER)
    dialog.runs[0].overview = refuse
    asyncio.run(dialog.open())
    asyncio.run(dialog.press())
    assert dialog.state.unread and not dialog.state.is_read and dialog.runs[0].started == []


@pytest.mark.parametrize(
    ("latest", "state", "label", "button"),
    [
        (None, "none", "Not run", "Run on Draft R14"),
        (ended("passed"), "passed", "Passed", "Run again on Draft R14"),
        (ended("failed"), "failed", "Failed", "Run again on Draft R14"),
        (ended("no_verdict"), "no_verdict", "No verdict", "Run again on Draft R14"),
        (ended("error"), "error", "Error", "Retry on Draft R14"),
        (ended("error", item="failed"), "error", "Error", "Retry on Draft R14"),
        (ended("open", scored=False), "scoring", "Scoring goes on", "Run again on Draft R14"),
        (Latest(run_of(), [], None), "error", "Error", "Retry on Draft R14"),
        (
            ended("cancelled", state="cancelled", item="cancelled"),
            "cancelled",
            "Cancelled",
            "Run again on Draft R14",
        ),
        (
            ended("cancelled", state="stopped", item="cancelled", reason="revision_changed"),
            "stopped",
            "Stopped",
            "Retry on Draft R14",
        ),
    ],
)
def test_only_a_judge_makes_the_answer_passed_or_failed(dialog, latest, state, label, button):
    dialog.runs[0].shown = seen(latest)
    asyncio.run(dialog.open())
    shown = dialog.state
    assert (shown.answer["state"], shown.answer["label"], shown.run_label) == (state, label, button)
    if latest:
        assert shown.answer["target"] == "Draft R14"
    if state == "stopped":
        assert shown.answer["sentence"] == STOPS["revision_changed"]


def test_the_draft_is_chosen_each_time_and_the_choice_stays_after_an_error(dialog):
    async def scenario():
        state, runs = dialog.state, dialog.runs[0]
        await dialog.open()
        assert state.choices == {"draft": "Draft R14", "live": "Live R13"}
        state.choose("live")
        runs.shown = seen(ended("error", item="failed", draft=False))
        await dialog.press()
        assert runs.started == [LIVE] and state.run_label == "Retry on R13"
        assert state.answer["target"] == "R13"
        state.close_conversation()
        await dialog.open()
        assert state.target == "draft" and state.run_label == "Retry on Draft R14"
        runs.shown = seen(draft=None)
        await dialog.poll()
        assert state.choices["draft"] == "" and state.run_label == "Run on R13"

    asyncio.run(scenario())


def test_a_changed_draft_and_its_limits_are_named(dialog):
    dialog.runs[0].shown = seen(ended(), outdated=True, limited=["Card lookup"])
    asyncio.run(dialog.open())
    tools, changed = dialog.state.notes
    assert "Card lookup" in tools and changed == "The draft has changed since this run."
    dialog.state.choose("live")
    assert dialog.state.notes == [changed]


@pytest.mark.parametrize(
    ("error", "sentence", "problems"),
    [
        (EvaluationRefused("conflict", (("run", "open"),)), CONFLICTS["run"], []),
        (EvaluationRefused("conflict", (("dataset", "changed"),)), CONFLICTS["dataset"], []),
        (EvaluationRefused("conflict", (("target", "changed"),)), CONFLICTS["target"], []),
        (EvaluationRefused("limit_reached"), REFUSED_START["limit_reached"], []),
        (
            EvaluationRefused("invalid", (("draft", "No welcome agent."),)),
            REFUSED_START["invalid"],
            ["No welcome agent."],
        ),
        (TimeoutError(), FAILED_START, []),
    ],
)
def test_each_refusal_says_what_to_do_and_shows_the_target_of_now(
    dialog, error, sentence, problems
):
    async def scenario():
        await dialog.open()
        dialog.runs[0].refused = error
        dialog.runs[0].shown = seen(draft=Target("draft", "newer", 15))
        await dialog.press()

    asyncio.run(scenario())
    state = dialog.state
    assert (state.run_refused, state.problems) == (sentence, problems)
    assert state.run_label == "Run on Draft R15" and not state.run_busy


def test_an_answer_and_a_refusal_for_another_case_are_dropped(dialog):
    async def scenario():
        state, gate = dialog.state, asyncio.Event()
        await dialog.open(0)

        async def late(*_):
            await gate.wait()
            raise EvaluationRefused("invalid", (("draft", "Problem of before."),))

        dialog.runs[0].start = late
        dialog.runs[0].shown = seen(ended("failed"))
        start = asyncio.create_task(dialog.press())
        await asyncio.sleep(0)
        await dialog.open(1)
        gate.set()
        await start
        assert state.dialog["caller"] == "Limit" and state.answer["state"] == "none"
        assert (state.run_refused, state.problems, state.run_busy) == ("", [], False)

    asyncio.run(scenario())


def test_the_conversation_is_read_until_all_scores_are_there_and_not_after_the_dialog(dialog):
    async def scenario():
        state, runs = dialog.state, dialog.runs[0]
        await dialog.open()
        runs.shown = seen(going_on=run_of(state="active", item="running"))
        await dialog.press()
        assert state.answer["label"] == "The case runs" and state.run_label == "Cancel run"
        assert state.follows and runs.read == []
        runs.shown = seen(ended("open", scored=False))
        await dialog.poll()
        runs.shown = seen(ended("failed"))
        await dialog.poll()
        await dialog.poll()
        assert runs.read == [(1, 0), (1, 0)]
        assert state.dialog["state"] == "shown" and not state.follows
        runs.shown = seen(going_on=run_of(2, "waiting", "waiting"))
        await dialog.press()
        assert state.answer["label"] == "Waiting" and state.dialog["state"] == "case"
        state.close_conversation()
        assert not state.follows and state.dialog == {"opener": "run-case-0"}

    asyncio.run(scenario())


def test_a_conversation_that_could_not_be_read_is_read_again(dialog):
    async def scenario():
        state, runs = dialog.state, dialog.runs[0]
        read = runs.conversation

        async def fail(*_):
            raise EvaluationRefused("unavailable")

        runs.shown, runs.conversation = seen(ended()), fail
        await dialog.open()
        assert state.unread and state.answer["label"] == "Passed"
        runs.conversation = read
        await dialog.poll()
        assert not state.unread and state.dialog["state"] == "shown"

    asyncio.run(scenario())


def waited(turn, answer_ms, first_sound_ms, **about):
    about = {"handover": True, "estimated": False} | about
    return AnswerTime(turn=turn, answer_ms=answer_ms, first_sound_ms=first_sound_ms, **about)


@pytest.mark.parametrize(
    ("answers", "first_sound", "answer"),
    [
        # A quick remark and a late answer: each time is the slowest of its kind.
        ([waited(2, 8400, 900), waited(3, 3000, 3000)], "3.0 s", "8.4 s, in turn 2"),
        ([waited(1, 2000, 2000, estimated=True)], "2.0 s", "2.0 s, in turn 1, estimated"),
        ([waited(1, 2000, None)], "Not measured", "2.0 s, in turn 1"),
        ([], "No answer has a time", "No answer has a time"),
        (None, "Not measured", "Not measured"),
    ],
)
def test_a_call_shows_the_first_sound_and_the_answer(answers, first_sound, answer):
    shown = waits_of(answers)
    assert (shown["first_sound"], shown["answer"]) == (first_sound, answer)


@pytest.mark.parametrize("spoken", [True, False])
def test_only_a_spoken_conversation_shows_both_times(dialog, spoken):
    async def scenario():
        runs = dialog.runs[0]

        async def conversation(_actor, *_):
            call = CallerConversation("Lost card", None, None, [], [], spoken=spoken)
            return replace(call, answers=[waited(2, 8400, 900)]) if spoken else call

        runs.conversation = conversation
        runs.shown = seen(ended())
        await dialog.open()
        shown = dialog.state.dialog
        found = shown.get("first_sound", ""), shown.get("answer", "")
        assert found == (("0.9 s", "8.4 s, in turn 2") if spoken else ("", ""))

    asyncio.run(scenario())
