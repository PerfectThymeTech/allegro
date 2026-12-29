"""The Quality page: whose result it shows, and that no answer for the other choice gets in."""

import asyncio
from dataclasses import replace

import pytest
import reflex as rx
from reflex.istate.data import RouterData

from management_app.models.evaluation_runs import RunCaller
from management_app.page_registry import V2
from management_app.services.caller_runs import Estimate
from management_app.services.evaluation_runs import PlannedCaller
from management_app.services.quality_comparison import Comparison, LiveRun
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
