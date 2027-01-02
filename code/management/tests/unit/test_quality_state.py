"""The Quality page: whose result it shows, and that no answer for the other choice gets in."""

import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
import reflex as rx
from reflex.istate.data import RouterData

from management_app.models.answer_limits import SUGGESTED
from management_app.models.evaluation_runs import (
    AnswerGroup,
    CallerItem,
    RunAnswers,
    RunCaller,
    RunFigures,
)
from management_app.page_registry import V2
from management_app.services.answer_times import judged_by
from management_app.services.caller_runs import Estimate
from management_app.services.evaluation_runs import PlannedCaller
from management_app.services.quality_comparison import (
    Comparison,
    EarlierTimes,
    LiveRun,
    live_times,
)
from management_app.services.quality_runs import Parts, QualityOverview, Trend
from management_app.services.run_reading import CallerConversation, Latest
from management_app.services.run_summary import ConversationSummary, JudgeSummary, RunSummary
from management_app.services.run_target import Target
from management_app.state import evaluation_page
from management_app.state.quality import QualityState
from tests.integration.test_live_composition import reflex_environment  # noqa: F401  (fixture)
from tests.unit.test_overview_state import EDITOR, composed, connect
from tests.unit.test_single_run_state import run_of

DRAFT, LIVE = Target("draft", "made-up", 14), Target("live", "made-up", 13)


def result(*standings, draft=True, scored=True, advised=()):
    """A finished run whose conversations ended like this, some failed by an advisory judge."""
    found = [
        ConversationSummary(
            place,
            None,
            standing,
            "Made-up judge",
            **({"advised_by": "Adviser", "advice": "Too long."} if place in advised else {}),
        )
        for place, standing in enumerate(standings)
    ]
    counted = len(standings) - standings.count("no_verdict")
    verdict = "failed" if "failed" in standings else "passed" if counted else "no_verdict"
    share = standings.count("passed"), counted
    summary = RunSummary(verdict if scored else "scoring", scored, found, [], {}, cases=share)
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
        self.recordable, self.started, self.at_once = True, [], []
        self.call = CallerConversation("Caller 1", "gave_up", None, [], [])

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

            async def recordable(self, _actor):
                if page.recordable is None:
                    raise RuntimeError("made up")
                return page.recordable

            async def start(self, *_, record=False, at_once=1):
                page.started.append(record)
                page.at_once.append(at_once)

            async def conversation(self, *_):
                return page.call

        return Service()

    async def open(self):
        self.state.load()
        await self.read()

    async def read(self):
        await QualityState.read_runs.fn(self.state)


def connect_to(app, root, user=EDITOR) -> None:
    sid, token = connect(app, user)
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


# The second one has no label of its own, so it counts as not compared.
KINDS = ["also_live", None, "new", "also_live", "new"]
SAYS = {
    "new": "New in your draft",
    "not_compared": "Not compared",
    "also_live": "Also fails live",
}


def with_live(kinds=(), standings=("passed", "failed", "passed")):
    return Comparison(
        "ready",
        LiveRun(result(*standings, draft=False), []),
        {place: kind for place, kind in enumerate(kinds) if kind},
    )


def test_new_failures_come_first_in_the_short_and_in_the_full_list(opened):
    async def scenario():
        state, failed = opened.state, result(*["failed"] * 5)
        opened.answers["draft"] = seen(latest=failed, comparison=with_live(KINDS))
        await opened.open()

        def rows():
            return [(row["position"], row.get("label")) for row in state.failures]

        ranked = [(str(place), SAYS[KINDS[place] or "not_compared"]) for place in (2, 4, 1, 0, 3)]
        assert (rows(), state.failed_others) == (ranked[:3], "Show all 5")
        state.show_all()
        assert rows() == ranked
        # Without a comparison the rows are the ones of today.
        opened.answers["draft"] = seen(latest=failed, comparison=Comparison("missing"))
        await opened.read()
        assert rows() == [(str(place), None) for place in range(5)]

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("shown", "sentence"),
    [
        (
            seen(latest=result("failed"), comparison=Comparison("missing")),
            "To see what is new, choose Live R13 and run all once.",
        ),
        (
            seen(latest=result("failed"), comparison=Comparison("scoring")),
            "The comparison with Live R13 follows when its run is scored.",
        ),
        (seen(latest=result("failed"), comparison=with_live(["new"])), ""),
        (seen(latest=result("passed"), comparison=Comparison("missing")), ""),
        (seen(LIVE, result("failed", draft=False)), ""),
        # An advisory failure isn't compared.
        (seen(latest=result("no_verdict", advised=[0]), comparison=Comparison("missing")), ""),
    ],
)
def test_one_sentence_says_how_to_get_the_comparison(opened, shown, sentence):
    opened.answers["draft"] = shown
    asyncio.run(opened.open())
    assert opened.state.comparison_note == sentence


def test_a_run_without_a_verdict_has_no_rate_and_lists_what_an_adviser_failed(opened):
    latest = result("no_verdict", "no_verdict", "no_verdict", advised=[1])
    opened.answers["draft"] = seen(latest=latest)
    asyncio.run(opened.open())
    state = opened.state
    assert (state.banner["state"], state.banner["rate"]) == ("no_verdict", "–")
    assert "0 of" not in str(state.sources)
    assert state.failures == [
        {
            "position": "1",
            "caller": "Dataset case",
            "judge": "Adviser",
            "reason": "Too long.",
            "voice": "",
            "label": "advisory",
        }
    ]


def test_advisory_failures_come_last_and_count_in_show_all(opened):
    latest = result("passed", "failed", "passed", "failed", advised=[0, 2])
    opened.answers["draft"] = seen(latest=latest, comparison=with_live([None, "also_live"]))
    asyncio.run(opened.open())
    assert opened.state.failed_others == "Show all 4"
    opened.state.show_all()
    rows = [(row["position"], row["judge"], row["label"]) for row in opened.state.failures]
    assert rows == [
        ("3", "Made-up judge", "Not compared"),
        ("1", "Made-up judge", "Also fails live"),
        ("0", "Adviser", "advisory"),
        ("2", "Adviser", "advisory"),
    ]


@pytest.mark.parametrize("scored", [True, False])
def test_the_numbers_of_the_live_version_wait_for_those_of_the_draft(opened, scored):
    latest = result("failed", "passed", scored=scored)
    opened.answers["draft"] = seen(latest=latest, comparison=with_live(["new"]))
    asyncio.run(opened.open())
    banner, [row] = opened.state.banner, opened.state.failures
    assert row["label"] == "New in your draft"
    found = [banner.get(name) for name in ("rate", "live", "live_rate", "live_ended")]
    ended = opened.answers["draft"].comparison.live.latest.run.ended_at.isoformat()
    assert found == (["50%", "Live R13", "66%", ended] if scored else [None] * 4)


def called(rate, time, turns=20, *, calls=True, stored=True, draft=True, at_once=None):
    """A run with this pass rate, and with calls that have this response time in ms."""
    latest = result(*["passed"] * rate, *["failed"] * (100 - rate), draft=draft)
    figures = RunFigures(pass_rate=rate, response_ms=time, voice_turns=turns) if stored else None
    call = {"simulated_caller": {"id": f"caller-{1:032x}", "version": 1}, "channel": "voice"}
    items = [CallerItem(position=0, state="finished", **call)] if calls else latest.run.items
    run = latest.run.model_copy(update={"items": items, "calls_at_once": at_once})
    return replace(latest, run=run, figures=figures)


@pytest.mark.parametrize(
    ("own", "live", "values", "changes"),
    [
        (
            called(90, 1840),
            called(80, 1200),
            ("1.8 s", "1.2 s"),
            ("10 points higher, better than Live R13", "0.6 s higher, worse than Live R13"),
        ),
        (
            called(79, 1149),
            called(80, 1351),
            ("1.1 s", "1.4 s"),
            ("1 point lower, worse than Live R13", "0.3 s lower, better than Live R13"),
        ),
        (called(80, 1249), called(80, 1151), ("1.2 s", "1.2 s"), ("No change", "No change")),
        (
            called(80, None, 19),
            called(80, 1200),
            ("Too few voice turns", "1.2 s"),
            ("No change", None),
        ),
        (
            called(80, 1200),
            called(80, None, 0, calls=False),
            ("1.2 s", "No calls"),
            ("No change", None),
        ),
        (
            called(80, 1200),
            called(80, None, stored=False),
            ("1.2 s", "Not measured"),
            ("No change", None),
        ),
        (called(80, 1200), None, ("1.2 s", None), (None, None)),
    ],
)
def test_the_numbers_are_compared_with_the_live_version_in_words(
    opened, own, live, values, changes
):
    comparison = Comparison("ready", LiveRun(live, [])) if live else Comparison("missing")
    opened.answers["draft"] = seen(latest=own, comparison=comparison)
    asyncio.run(opened.open())
    banner = opened.state.banner
    assert (banner["response"], banner.get("live_response")) == values
    found = [banner.get(name, {}) for name in ("rate_change", "response_change")]
    assert tuple(change.get("text") for change in found) == changes


def test_a_run_without_calls_has_no_response_time_and_no_number_of_calls(opened):
    opened.answers["draft"] = seen(latest=called(80, None, 0, calls=False))
    asyncio.run(opened.open())
    assert (opened.state.banner["response"], opened.state.banner["beside"]) == ("", "")


def timed(handover, direct, untimed=0, estimated=0, **run):
    """A run with calls that kept the times of both groups."""
    latest = called(80, 1200, **run)
    answers = RunAnswers(handover=handover, direct=direct, untimed=untimed, estimated=estimated)
    figures = latest.figures.model_copy(update={"answers": answers})
    return replace(latest, figures=figures, callers=[callers(1)[0].entry])


def test_the_page_shows_the_times_to_the_answer_of_both_groups(opened):
    async def scenario():
        slow = AnswerGroup(count=12, half_ms=4149, most_ms=8400, slowest=0, slowest_ms=9000)
        few = AnswerGroup(count=9, slowest=0, slowest_ms=2500)
        opened.answers["draft"] = seen(latest=timed(slow, few, untimed=1, estimated=2))
        await opened.open()
        state = opened.state
        handover, direct = state.answer_rows
        assert [handover[name] for name in ("name", "half", "most", "count")] == [
            "With a handover",
            "4.1 s",
            "8.4 s",
            "12",
        ]
        few_answers = "Too few answers"
        assert [direct[name] for name in ("half", "most", "count")] == [few_answers] * 2 + ["9"]
        assert handover["slowest"] == "Slowest with a handover: Caller 1, 9.0 s"
        assert direct["slowest"] == "Slowest without a handover: Caller 1, 2.5 s"
        missing, estimated = state.answer_notes
        assert missing.startswith("1 turn has no time") and "2 of the times" in estimated
        await QualityState.open_conversation.fn(state, "0", "slowest-handover")
        assert state.dialog["opener"] == "run-slowest-handover-0"
        state.dialog = {}
        await QualityState.open_conversation.fn(state, "1", "slowest-direct")
        assert not state.dialog

    asyncio.run(scenario())


def test_the_page_names_the_run_that_the_times_are_compared_with(opened):
    slow = AnswerGroup(count=12, half_ms=4149, most_ms=8400, slowest=0, slowest_ms=9000)
    fast = slow.model_copy(update={"half_ms": 3600})
    shown = seen(latest=timed(slow, AnswerGroup(count=0)))
    answers = RunAnswers(handover=fast, direct=AnswerGroup(count=0), untimed=0, estimated=0)
    compared = replace(shown, earlier=EarlierTimes(5, answers))
    waiting = replace(shown, comparison=Comparison("scoring"))

    async def scenario():
        await opened.open()
        words = []
        for overview in (compared, shown, waiting, seen(latest=called(80, 1200))):
            opened.state._seen = overview
            words.append(opened.state.answers_compared)
            if overview is compared:
                handover, _ = opened.state.answer_rows
                assert (handover["half_change"], handover["most_change"]) == (
                    "0.5 s slower",
                    "No change",
                )
        # A run without times has nothing to compare, so the page says nothing about it.
        assert words == [
            "Compared with run 5 on R13.",
            "Not compared: no finished run on R13 can be shown.",
            "The comparison with Live R13 follows when its run is scored.",
            "",
        ]

    asyncio.run(scenario())


ONE, TWO = "1 call at a time", "2 calls at the same time"


@pytest.mark.parametrize(
    ("own", "other", "says", "said"),
    [
        (1, 1, ONE, None),
        (2, 2, TWO, None),
        (2, 1, TWO, ONE),
        (1, 2, ONE, TWO),
        # A run from before the choice held one call at a time.
        (None, None, ONE, None),
        (1, None, ONE, None),
        (2, None, TWO, ONE),
        (None, 2, ONE, TWO),
    ],
)
def test_times_of_runs_with_different_numbers_of_calls_are_shown_and_not_compared(
    opened, own, other, says, said
):
    slow = AnswerGroup(count=12, half_ms=4149, most_ms=8400, slowest=0, slowest_ms=9000)
    fast, none = slow.model_copy(update={"half_ms": 3600}), AnswerGroup(count=0)
    latest = timed(slow, none, at_once=own)
    limits = judged_by(SUGGESTED, latest.figures.answers)
    latest = replace(latest, summary=replace(latest.summary, limits=limits, applied=SUGGESTED))
    live = timed(fast, none, draft=False, at_once=other)
    live = replace(live, figures=live.figures.model_copy(update={"response_ms": 1100}))
    comparison = Comparison("ready", LiveRun(live, []))
    opened.answers["draft"] = replace(
        seen(latest=latest, comparison=comparison),
        earlier=live_times(comparison),
        trend=Trend([70, 80], [1100, 1200]),
    )
    asyncio.run(opened.open())
    state, banner = opened.state, opened.state.banner
    assert banner["beside"] == says
    [handover, _] = state.answer_rows
    changes = [handover["half_change"], handover["most_change"], banner["response_change"]["text"]]
    if said is None:
        assert changes == ["0.5 s slower", "No change", "0.1 s higher, worse than Live R13"]
        assert banner["live_response"] == "1.1 s"
        assert state.answers_compared == "Compared with run 2 on R13."
    else:
        assert changes[:2] == [f"3.6 s with {said}", f"8.4 s with {said}"]
        assert changes[2] == f"With {says}, so not compared with Live R13"
        assert banner["live_response"] == f"1.1 s with {said}"
        assert state.answers_compared == (
            f"Run 2 on R13 held {said} and this run {says}. That alone can change the times, so "
            "the page doesn't compare them."
        )
    # What doesn't depend on the number reads the same in every case.
    assert (banner["title"], banner["rate"]) == ("Draft R14 fails the gate", "80%")
    assert banner["rate_change"]["text"] == "No change"
    assert [value["line_text"] for value in (banner["rate_line"], banner["response_line"])] == [
        "Pass rate of the last runs: first 70%, last 80%, lowest 70%, highest 80%",
        "Response time of the last runs: first 1.1 s, last 1.2 s, lowest 1.1 s, highest 1.2 s",
    ]
    assert state.answers_verdict["text"].startswith("Too slow: half of the answers with a handover")


def test_a_group_without_an_answer_has_no_slowest_conversation(opened):
    none = AnswerGroup(count=0)
    opened.answers["draft"] = seen(latest=timed(none, none))
    asyncio.run(opened.open())
    assert [(row["count"], row["half"], row["slowest"]) for row in opened.state.answer_rows] == [
        ("0", "Too few answers", "")
    ] * 2
    assert opened.state.answer_notes == []


@pytest.mark.parametrize(
    ("latest", "state"),
    [
        (called(80, 1200), "unmeasured"),
        (called(80, None, stored=False), "unmeasured"),
        (called(80, None, 0, calls=False), ""),
        (result("passed", scored=False), ""),
        (None, ""),
    ],
)
def test_a_run_without_the_times_says_so_and_a_text_run_has_no_block(opened, latest, state):
    opened.answers["draft"] = seen(latest=latest)
    asyncio.run(opened.open())
    assert (opened.state.answers_state, opened.state.answer_rows) == (state, [])


def test_a_line_needs_two_runs(opened):
    shown = seen(latest=called(80, 1240))
    opened.answers["draft"] = replace(shown, trend=Trend([70, 90, 80], [1240]))
    asyncio.run(opened.open())
    banner = opened.state.banner
    assert banner["rate_line"] == {
        "line": "0,100 50,0 100,50",
        "line_text": "Pass rate of the last runs: first 70%, last 80%, lowest 70%, highest 90%",
    }
    assert "response_line" not in banner


def callers(count, *, unjudged=False):
    entries = [
        RunCaller(id=f"caller-{digit:032x}", version=1, name=f"Caller {digit}", judges=[])
        for digit in range(1, count + 1)
    ]
    return [PlannedCaller(entry, 360, unjudged) for entry in entries]


NO_VERDICT = (
    "the run can pass even if the call fails, because no judge that can block a release scores it. "
    "Judges that are only for text or need the tool calls can't score a call."
)


@pytest.mark.parametrize(
    ("parts", "shown", "ready"),
    [
        (
            Parts([], callers(1), 1, [], 1, Estimate(4, 780, 0), voices=callers(2, unjudged=True)),
            {
                "total": "4 conversations, up to about 13 min",
                "calls": "2 calls, at most 12 min.",
                "left_out": "Left out: 1 caller with both channels.",
                "unjudged": f"No verdict for Caller 1, Caller 2: {NO_VERDICT}",
                "off": "",
            },
            "The next run has 1 text caller and 2 voice callers.",
        ),
        (
            Parts([], [], 0, [], 0, Estimate(1, 360, 0), voices=callers(1)),
            {"calls": "1 call, at most 6 min.", "left_out": "", "unjudged": "", "off": ""},
            "The next run has 1 voice caller.",
        ),
        (
            Parts([], [], 0, [], 0, Estimate(23, 8280, 0), voices=callers(23)),
            {"off": "A run makes at most 20 calls. Switch off 3 voice callers."},
            "The next run has 23 voice callers.",
        ),
        (
            Parts([], [], 0, [], 0, Estimate(0, 0, 0)),
            {
                "calls": "",
                "off": "There is nothing to run. Add a dataset for the quality gate or a "
                "simulated caller.",
            },
            "",
        ),
    ],
)
def test_the_question_before_the_start_names_the_calls(opened, parts, shown, ready):
    async def scenario():
        opened.answers["draft"] = replace(seen(), parts=parts)
        await opened.open()
        assert {name: opened.state.start[name] for name in shown} == shown
        assert opened.state.sources["callers"]["ready"] == ready

    asyncio.run(scenario())


def test_the_choice_to_record_is_off_each_time_the_question_opens(opened):
    async def ask(state):
        event = state.act_on_run("start")
        assert (state.asks_to_start, state.record, state.offers_recording) == (True, False, False)
        if event is not None:
            await QualityState.read_recordable.fn(state)

    async def scenario():
        state = opened.state
        await opened.open()
        # Only texts: there is nothing to choose.
        await ask(state)
        assert not state.offers_recording
        state.keep_waiting()
        parts = Parts([], [], 0, [], 0, Estimate(1, 360, 0), voices=callers(1))
        opened.answers["draft"] = replace(seen(), parts=parts)
        for possible, chosen in ((True, True), (True, False), (False, True), (None, True)):
            opened.recordable = possible
            await opened.open()
            await ask(state)
            assert state.offers_recording == bool(possible)
            state.choose_recording(chosen)
            await QualityState.start_run.fn(state)
            assert opened.started.pop() == (bool(possible) and chosen)
        # Closed without a start, and asked again.
        opened.recordable = True
        await ask(state)
        state.choose_recording(True)
        state.keep_waiting()
        await ask(state)
        # Left open with a problem, and one more voice caller on the next visit.
        state.choose_recording(True)
        state.problems = ["Made-up problem"]
        more = replace(parts, estimate=Estimate(2, 720, 0), voices=callers(2))
        opened.answers["draft"] = replace(seen(), parts=more)
        opened.slow = asyncio.Event()
        visit = asyncio.create_task(opened.open())
        await asyncio.sleep(0)
        assert (state.asks_to_start, state.problems) == (False, [])
        # Until this visit has its own numbers, nobody can ask.
        state.act_on_run("start")
        assert state.run_busy and not state.asks_to_start
        opened.slow.set()
        await visit
        await ask(state)
        assert state.start["total"].startswith("2 conversations")
        assert state.start["calls"].startswith("2 calls")

    asyncio.run(scenario())


def test_the_number_of_calls_at_the_same_time_is_1_until_the_editor_chooses(opened):
    async def scenario():
        state = opened.state
        parts = Parts([], [], 0, [], 0, Estimate(4, 1140, 0), voices=callers(3))
        opened.answers["draft"] = replace(seen(), parts=parts)
        await opened.open()
        says = {}
        for number in ("1", "2"):
            state.act_on_run("start")
            assert state.at_once == 1
            state.choose_at_once(number)
            says[state.at_once] = (state.start["total"], state.start["calls"])
            # What the page doesn't offer changes nothing.
            for other in ("0", "3", "", "two"):
                state.choose_at_once(other)
            assert state.at_once == int(number)
            await QualityState.start_run.fn(state)
        # The text conversation takes one minute of both totals.
        assert says == {
            1: ("4 conversations, up to about 19 min", "3 calls, at most 18 min."),
            2: ("4 conversations, up to about 13 min", "3 calls, at most 12 min."),
        }
        assert opened.at_once == [1, 2]
        # Closed without a start, and asked again.
        state.act_on_run("start")
        state.choose_at_once("2")
        state.keep_waiting()
        state.act_on_run("start")
        assert state.at_once == 1

    asyncio.run(scenario())


def test_a_new_visit_closes_the_question_before_a_cancel(opened):
    async def scenario():
        opened.answers["draft"] = seen(going_on=run_of(state="active", item="waiting"))
        await opened.open()
        opened.state.act_on_run("cancel")
        assert opened.state.asks_to_cancel
        await opened.open()
        assert not opened.state.asks_to_cancel

    asyncio.run(scenario())


def test_the_list_names_every_recorded_call_and_nothing_else_opens(opened):
    caller = {"id": f"caller-{1:032x}", "version": 1}
    recording = {"channel": "voice", "recording": f"r_{'a' * 32}_{'b' * 32}"}

    def item(position, **fields):
        return CallerItem(position=position, simulated_caller=caller, **fields)

    async def scenario():
        latest = result("failed", "passed", "passed", "error")
        items = [
            item(0, state="finished", ending="gave_up", **recording),
            item(1, state="finished", ending="goal_reached", **recording),
            item(2, state="finished", ending="goal_reached", channel="voice"),
            item(3, state="failed", reason="interrupted", **recording),
        ]
        run = latest.run.model_copy(update={"items": items})
        latest = replace(latest, run=run, callers=[callers(1)[0].entry])
        opened.answers["draft"] = seen(DRAFT, latest)
        state = opened.state
        await opened.open()
        assert state.has_calls and state.deletable == ""
        opened.answers["draft"] = replace(seen(DRAFT, latest), deletable="a" * 32)
        await opened.open()
        assert state.deletable == "a" * 32
        rows = [(row["position"], row["caller"], row["judge"]) for row in state.recorded_calls]
        assert rows == [
            ("0", "Caller 1", "Gave up"),
            ("1", "Caller 1", "Goal reached"),
            ("3", "Caller 1", "Error"),
        ]
        for position, listed, found in (
            ("0", "failure", True),
            ("0", "call", True),
            ("1", "call", True),
            ("1", "failure", False),
            ("2", "call", False),
            ("9", "call", False),
        ):
            state.dialog = {}
            await QualityState.open_conversation.fn(state, position, listed)
            opener = state.dialog.get("opener")
            assert opener == (f"run-{listed}-{position}" if found else None)
        opened.answers["draft"] = seen(DRAFT, latest, going_on=latest.run)
        await opened.open()
        assert not state.has_calls and state.deletable == ""

    asyncio.run(scenario())


def test_a_recorded_call_in_which_nobody_spoke_has_its_times(opened):
    async def scenario():
        opened.answers["draft"] = seen(DRAFT, result("failed"))
        await opened.open()
        ended = datetime.now(UTC) - timedelta(seconds=20)
        started = ended - timedelta(seconds=5)
        opened.call = replace(
            opened.call,
            spoken=True,
            recording=f"r_{'a' * 32}_{'b' * 32}",
            started_at=started,
            ended_at=ended,
        )
        await QualityState.open_conversation.fn(opened.state, "0", "failure")
        dialog = opened.state.dialog
        assert dialog["started"] == started.isoformat()
        # A recording may take a minute until it is stored, from the end of the call.
        assert 35 <= int(dialog["left"]) <= 40

    asyncio.run(scenario())


def judged(handover, *, blocks=False, below=False, direct=None, version=1):
    """The suggested limits applied to a run whose judges passed it, or one of them didn't."""
    latest = timed(handover, direct or AnswerGroup(count=0))
    limits = SUGGESTED.model_copy(update={"blocks": blocks, "version": version})
    gate = JudgeSummary("judge", 1, "Judge", True, 90, 0 if below else 1, 0, 1)
    found = judged_by(limits, latest.figures.answers)
    late = blocks and any(one.state == "missed" for one in found)
    summary = replace(
        latest.summary,
        verdict="failed" if late or below else "passed",
        judges=[gate],
        limits=found,
        applied=limits,
    )
    return replace(latest, summary=summary)


SLOW = AnswerGroup(count=12, half_ms=4100, most_ms=8400, slowest=0, slowest_ms=9000)
LATE = AnswerGroup(count=12, half_ms=3900, most_ms=8400, slowest=0, slowest_ms=9000)
FAST = AnswerGroup(count=12, half_ms=3000, most_ms=6000, slowest=0, slowest_ms=9000)
JUDGE_BELOW = "A judge that can block a release is below its threshold."


@pytest.mark.parametrize(
    ("latest", "sentence"),
    [
        (judged(FAST, blocks=True, below=True), JUDGE_BELOW),
        (judged(LATE, below=True), JUDGE_BELOW),
        (
            judged(LATE, blocks=True),
            "The answers miss a limit that blocks a release: 90 % with a handover.",
        ),
        (
            judged(SLOW, blocks=True, below=True),
            f"{JUDGE_BELOW} The answers miss limits that block a release: half with a handover, "
            "90 % with a handover.",
        ),
    ],
)
def test_a_failed_run_says_whether_a_judge_or_a_limit_failed_it(opened, latest, sentence):
    opened.answers["draft"] = seen(latest=latest)
    asyncio.run(opened.open())
    banner = opened.state.banner
    assert (banner["title"], banner["detail"]) == ("Draft R14 fails the gate", sentence)


NONE = AnswerGroup(count=0)
FEW = "because there were fewer than 10 such answers."


def exactly(half, most):
    return AnswerGroup(count=12, half_ms=half, most_ms=most, slowest=0, slowest_ms=9000)


KEPT = exactly(1000, 2000)


@pytest.mark.parametrize(
    ("latest", "sentence"),
    [
        (judged(FAST, direct=KEPT), "Fast enough: the run keeps its limits."),
        (
            judged(LATE, direct=KEPT),
            "Too slow: 90 % of the answers with a handover came within 8.4 s, the limit is 6 s.",
        ),
        (
            judged(SLOW, direct=exactly(2600, 4000), blocks=True),
            "Too slow: half of the answers with a handover came within 4.1 s, the limit is 4 s; "
            "90 % of the answers with a handover came within 8.4 s, the limit is 6 s; "
            "half of the answers without a handover came within 2.6 s, the limit is 2.5 s. "
            "This blocks a release.",
        ),
        # A value that rounds to its limit has two decimals, rounded up, so that it is above it.
        (
            judged(exactly(4001, 6049), direct=KEPT),
            "Too slow: half of the answers with a handover came within 4.01 s, the limit is 4 s; "
            "90 % of the answers with a handover came within 6.05 s, the limit is 6 s.",
        ),
        (
            judged(FAST, blocks=True),
            "Fast enough: the run keeps the limits that could be checked. "
            f"The limits without a handover weren't checked, {FEW}",
        ),
        (
            judged(NONE, direct=exactly(1000, 5000)),
            "Too slow: 90 % of the answers without a handover came within 5.0 s, the limit is 4 s. "
            f"The limits with a handover weren't checked, {FEW}",
        ),
        (
            judged(NONE),
            "The limits weren't checked, because there were fewer than 10 answers with a handover "
            "and fewer than 10 without.",
        ),
        (timed(FAST, NONE), "No limits applied to this run."),
        (called(80, 1200), "Time to the answer: not measured."),
        (result("passed", scored=False), ""),
        (None, ""),
    ],
)
def test_one_sentence_says_whether_a_run_keeps_its_limits(opened, latest, sentence):
    opened.answers["draft"] = seen(latest=latest)
    asyncio.run(opened.open())
    assert opened.state.answers_verdict["text"] == sentence


def test_missing_times_leave_the_limits_unchecked(opened):
    latest = judged(FAST)
    unchecked = replace(latest.summary, limits=judged_by(latest.summary.applied, None))
    figures = latest.figures.model_copy(update={"answers": None})
    opened.answers["draft"] = seen(latest=replace(latest, summary=unchecked, figures=figures))
    asyncio.run(opened.open())
    assert opened.state.answers_verdict["text"] == (
        "Time to the answer: not measured. The limits weren't checked, because times of this run "
        "are missing or damaged."
    )


@pytest.mark.parametrize(
    ("version", "blocks", "ending"),
    [
        (0, False, "These are the suggested limits. A missed limit is only advice."),
        (3, True, "A missed limit blocks a release."),
    ],
)
def test_the_page_says_which_limits_applied_and_which_group_missed_them(
    opened, version, blocks, ending
):
    latest = judged(LATE, direct=KEPT, version=version, blocks=blocks)
    opened.answers["draft"] = seen(latest=latest)
    asyncio.run(opened.open())
    assert opened.state.answers_verdict["rule"] == (
        "with a handover, half within 4 s and 90 % within 6 s; without a handover, half within "
        f"2.5 s and 90 % within 4 s. {ending}"
    )
    assert [row["missed"] for row in opened.state.answer_rows] == ["true", ""]
