"""The Quality page: run everything on the own draft or the live version and see if it passes.

Messages and reasons stay in this state and go to nobody but the reader. No log repeats them.
"""

from copy import copy
from functools import partial
from typing import Any, Literal, cast

import reflex as rx

from management_app.models.evaluation import EvaluationRefused
from management_app.models.evaluation_runs import COPY_ID, RUN_CALLS, RUN_ITEMS, RunDetails
from management_app.services.evaluation import Actor
from management_app.services.quality_comparison import Label
from management_app.services.quality_result import QualityResult
from management_app.services.quality_runs import Parts, QualityOverview, QualityRuns
from management_app.services.run_summary import RunSummary
from management_app.services.run_target import Target
from management_app.state import evaluation_page
from management_app.state.run_view import (
    FAILED_START,
    SHOWN_FAILURES,
    STOPS,
    VERDICTS,
    RunView,
    beside,
    change,
    many,
    progress,
)
from management_app.state.test_revision import limited_sentence

# Where the focus goes when a dialog closes.
RUN_BUTTON, FAILED_LIST = "quality-run", "quality-failed"
EMPTY = "There is nothing to run. Add a dataset for the quality gate or a simulated caller."
TOO_MANY = (
    f"A run has at most {RUN_ITEMS} conversations. Archive datasets or callers that nobody needs."
)
PROGRESS = {
    "waiting": "It waits for its turn.",
    "active": "The conversations go on.",
    "cancelled": "It is cancelled. A call ends at once, written conversations after their "
    "current turn.",
    "stopped": "It stops early. Conversations that go on end after their current turn.",
}
BUSY = {
    "callers": "A run of simulated callers is going on. Run all when it has ended.",
    "quality": "Another Quality run is going on. Run all when it has ended.",
}
REFUSED_START = {
    "forbidden": "Only editors can start a run.",
    "invalid": "The draft has problems. Solve them in Agent Studio, then start again.",
    "conflict": "What would run has changed, or another run is going on. "
    "Check the numbers, then start again.",
    "limit_reached": "Too many runs are waiting. Start again when one of them has ended.",
    "unavailable": "The draft, the live version or the storage can't be reached. Try again.",
}
# Why the failures of a draft have no labels.
NOTES = {
    "missing": "To see what is new, choose {} and run all once.",
    "scoring": "The comparison with {} follows when its run is scored.",
}
# How the last result of a draft that has changed reads now.
BEFORE = {"passed": "passed the gate", "failed": "failed the gate"}


def _name(draft: bool, number: int) -> str:
    return f"{'Draft ' if draft else ''}R{number}"


def tested_name(run: RunDetails) -> str:
    return _name(COPY_ID.fullmatch(run.revision_id) is not None, run.revision_number)


def unread_sentence(names: list[str]) -> str:
    """Why no run can start while the current version of a dataset can't be read."""
    if not names:
        return ""
    return f"Can't be read: {', '.join(names)}. Save it again or archive it, then run all."


def _unjudged_sentence(names: list[str]) -> str:
    """Which calls count for nothing, because no judge can both block a release and score them."""
    if not names:
        return ""
    return (
        f"No verdict for {', '.join(names)}: the run can pass even if the call fails, because no "
        "judge that can block a release scores it. Judges that are only for text or need the tool "
        "calls can't score a call."
    )


def _limit(parts: Parts) -> str:
    """Why this much can't run."""
    total, calls = parts.estimate.conversations, len(parts.voices)
    if not total:
        return EMPTY
    if calls > RUN_CALLS:
        surplus = many(calls - RUN_CALLS, "voice caller")
        return f"A run makes at most {RUN_CALLS} calls. Switch off {surplus}."
    return TOO_MANY if total > RUN_ITEMS else ""


def target_name(target: Target) -> str:
    return _name(target.kind == "draft", target.number)


def choices_of(draft: Target | None, live: Target) -> dict[str, str]:
    """The names of what a run can test. Without a draft there is no choice."""
    return {"draft": target_name(draft) if draft else "", "live": f"Live {target_name(live)}"}


def _result(seen: QualityOverview) -> QualityResult:
    return QualityResult(seen.latest, seen.outdated)


def banner_of(seen: QualityOverview) -> dict[str, str]:
    """The answer for the target: a state, a sentence and what else to know about it."""
    name, latest = target_name(seen.target), seen.latest
    none = {"state": "none", "label": "Not run", "title": f"{name} is not run"}
    if latest is None:
        return none | {"detail": "Run all to see if it passes the gate."}
    run, summary, state = latest.run, latest.summary, _result(seen).state
    if state in {"damaged", "going_on"} or summary is None or summary.verdict is None:
        return {
            "state": "damaged",
            "label": "Unknown",
            "title": f"The result of {name} can't be read",
            "detail": f"Something of run {run.number} is missing or damaged. Run all again.",
        }
    label, sentence = VERDICTS[summary.verdict]
    if state == "none":
        return none | {"detail": STOPS.get(run.reason or "", sentence)}
    if state == "scoring":
        return {"state": "scoring", "label": label, "title": f"{name}: {label}", "detail": sentence}
    if state == "outdated":
        before = BEFORE.get(summary.verdict, "had no verdict")
        detail = f"The draft has changed since run {run.number}, which {before}. Run all again."
        return {
            "state": "outdated",
            "label": "Out of date",
            "title": f"The result of {name} is out of date",
            "detail": detail,
        }
    ends = {"passed": "passes the gate", "failed": "fails the gate"}
    title = f"{name} {ends.get(summary.verdict, 'has no verdict')}"
    return {"state": state, "label": label, "title": title, "detail": sentence}


def _numbers(seen: QualityOverview) -> dict[str, str]:
    """The pass rate, the judges below their threshold and the time of a run with a result."""
    latest = seen.latest
    if latest is None or latest.summary is None or latest.run.ended_at is None:
        return {}
    summary = latest.summary
    if summary.verdict not in {"passed", "failed", "no_verdict"}:
        return {}
    gates = [judge for judge in summary.judges if judge.gate and judge.counted]
    return {
        "rate": _rate(summary),
        "below": f"{sum(judge.below for judge in gates)} of {len(gates)}",
        "ended": latest.run.ended_at.isoformat(),
        "beside": " · ".join(beside(summary)),
    } | _live_numbers(seen)


def _rate(summary: RunSummary) -> str:
    passed, ended = summary.share
    return f"{passed * 100 // ended}%" if ended else "–"


def _live_numbers(seen: QualityOverview) -> dict[str, str]:
    """The pass rate of the live version and when it was tested, if it can be compared."""
    live = seen.comparison.live if seen.comparison else None
    if live is None or live.latest.summary is None or live.latest.run.ended_at is None:
        return {}
    return {
        "live": choices_of(None, seen.live)["live"],
        "live_rate": _rate(live.latest.summary),
        "live_ended": live.latest.run.ended_at.isoformat(),
    }


def _source(result: tuple[int, int] | None, ready: str, scored: bool) -> dict[str, Any]:
    """A card: how many passed in the run, or else what the next run has of it."""
    if result is None:
        return {"text": "", "percent": 0, "ready": ready}
    passed, ended = result
    text = f"{passed} of {ended} passed" + ("" if scored else " so far")
    return {"text": text, "percent": passed * 100 // ended, "ready": ready}


class QualityState(RunView, rx.State):
    RUN_BUTTON, RESULT_CARD = RUN_BUTTON, FAILED_LIST
    status: Literal["ready", "missing"] = "ready"
    can_edit: bool = False
    # Whose result the page shows, if there is a draft.
    target: Literal["draft", "live"] = "draft"
    asks_to_start: bool = False
    # What is wrong with the draft, for its owner.
    problems: list[str] = []
    _seen: QualityOverview | None = None
    _confirmation: QualityOverview | None = None

    @property
    def _service(self) -> Any:
        """For the choice of now, also if there is another one when it is called."""
        return partial(_service_for, self.target)

    def _choosing(self) -> bool:
        """Whether the result of the other choice is still to come."""
        seen = self._seen
        return bool(seen and seen.draft and seen.target.kind != self.target)

    def _keep(self) -> None:
        if self._choosing() and self._seen:
            self.target = self._seen.target.kind
            self._visit += 1

    def _known(self) -> QualityOverview | None:
        return copy(self._seen)

    def _scoring(self) -> bool:
        comparison = self._seen.comparison if self._seen else None
        return super()._scoring() or bool(comparison and comparison.state == "scoring")

    def _labels(self) -> dict[int, Label] | None:
        comparison = self._seen.comparison if self._seen else None
        return comparison.labels if comparison and comparison.state == "ready" else None

    def _result(self) -> RunSummary | None:
        """The summary to show in numbers. A run without an answer has none."""
        if self._seen is None or self.banner["state"] in {"loading", "running", "none", "damaged"}:
            return None
        return self._seen.latest.summary if self._seen.latest else None

    @rx.var
    def loading(self) -> bool:
        return self.status == "ready" and self._seen is None and not self._runs_unread

    @rx.var
    def unread(self) -> str:
        return self._runs_unread

    @rx.var
    def error(self) -> str:
        """Nothing could be read, so there is nothing to show but this."""
        return self._runs_unread if self._seen is None else ""

    @rx.var
    def has_overview(self) -> bool:
        return self._seen is not None

    @rx.var
    def banner(self) -> dict[str, Any]:
        seen = self._seen
        if seen is None:
            return {"state": "loading"}
        if self._choosing():
            title = self.choices[self.target]
            return {"state": "loading", "title": title, "detail": "Its result is being read."}
        if seen.going_on:
            shown = progress(seen.going_on, PROGRESS)
            run = seen.going_on
            title = f"Run {run.number} on {tested_name(run)} is going on"
            detail = PROGRESS.get(shown["state"], PROGRESS["active"])
            return shown | {"state": "running", "title": title, "detail": detail}
        return banner_of(seen) | _numbers(seen)

    @rx.var
    def run_label(self) -> str:
        if self.run_action == "cancel" or self._seen is None:
            return "Cancel run"
        draft = self._seen.draft if self.target == "draft" else None
        return f"Run all on {target_name(draft or self._seen.live)}"

    @rx.var
    def choices(self) -> dict[str, str]:
        seen = self._seen
        return choices_of(seen.draft, seen.live) if seen else {"draft": "", "live": ""}

    @rx.var
    def off(self) -> str:
        """Why the button is off."""
        seen = self._seen
        if seen is None or seen.going_on:
            return ""
        return BUSY[seen.busy] if seen.busy else unread_sentence(seen.parts.unread)

    @rx.var
    def run_busy(self) -> bool:
        going_on = self._seen.going_on if self._seen else None
        ending = going_on is not None and going_on.state in {"cancelled", "stopped"}
        return self._runs_doing != "" or ending or self._choosing()

    @rx.var
    def run_refused(self) -> str:
        return self._runs_refused

    @rx.var
    def sources(self) -> dict[str, dict[str, Any]]:
        if self._seen is None:
            return {"datasets": {}, "callers": {}}
        parts, summary = self._seen.parts, self._result()
        cases = f"{many(parts.cases, 'text case')} in {many(len(parts.datasets), 'dataset')}"
        callers = " and ".join(
            many(len(found), kind)
            for found, kind in ((parts.callers, "text caller"), (parts.voices, "voice caller"))
            if found
        )
        shown = {}
        for name, ready, some, result in (
            ("datasets", cases, parts.cases, summary and summary.cases),
            ("callers", callers, callers, summary and summary.called),
        ):
            shown[name] = _source(
                result if result and result[1] else None,
                f"The next run has {ready}." if some else "",
                bool(summary and summary.scored),
            )
        return shown

    @rx.var
    def failed_others(self) -> str:
        summary = self._result()
        others = len(summary.failures) - SHOWN_FAILURES if summary else 0
        return f"Show all {others + SHOWN_FAILURES}" if others > 0 and not self.shows_all else ""

    @rx.var
    def comparison_note(self) -> str:
        """How to see what is new, if a conversation failed and nothing says it yet."""
        comparison, summary = self._seen.comparison if self._seen else None, self._result()
        if comparison is None or summary is None or not summary.count("failed"):
            return ""
        return NOTES.get(comparison.state, "").format(self.choices["live"])

    @rx.var
    def has_result(self) -> bool:
        return self._result() is not None

    @rx.var
    def start(self) -> dict[str, str]:
        """What the dialog says before the start."""
        seen = self._confirmation or self._seen
        if seen is None:
            return {}
        parts, estimate = seen.parts, seen.parts.estimate
        left_out = []
        if parts.datasets_left_out:
            names = ", ".join(parts.datasets_left_out)
            left_out.append(f"Datasets without a text case: {names}.")
        if parts.callers_left_out:
            left_out.append(f"{many(parts.callers_left_out, 'caller')} with both channels.")
        total = estimate.conversations
        minutes = max(1, -(-estimate.seconds // 60))
        calls = f"{many(len(parts.voices), 'call')}, at most {parts.call_minutes} min."
        return {
            "title": f"Run all on {target_name(seen.target)}?",
            "total": f"{many(total, 'conversation')}, up to about {minutes} min",
            "calls": calls if parts.voices else "",
            "left_out": f"Left out: {' '.join(left_out)}" if left_out else "",
            "unjudged": _unjudged_sentence(parts.unjudged),
            "limited": limited_sentence(seen.limited),
            "off": self.off or _limit(parts),
        }

    @rx.event
    def load(self) -> Any:
        state = evaluation_page.app_state()
        self.status = "ready" if getattr(state, "quality_runs", None) else "missing"
        self._runs_unread = self._runs_refused = self._runs_doing = ""
        self._visit += 1
        self.can_edit, self.target = False, "draft"
        # The link in the dialog leaves the page, so coming back shows the list.
        self._reading, self.dialog, self.transcript, self.scores = None, {}, [], []
        if self.status == "missing":
            return None
        try:
            session = self.router.session
            self.can_edit = evaluation_page.actor_of(state, session, mutation=False).editor
        except Exception:
            self.can_edit = False  # The read below says why.
        return type(self).read_runs

    @rx.event
    def choose(self, target: Literal["draft", "live"]) -> Any:
        """Read the result of the other one. Until it is there, the page shows neither."""
        seen = self._seen
        if target not in {"draft", "live"} or target == self.target or self._runs_doing:
            return None
        if seen is None or seen.draft is None or seen.going_on:
            return None
        self.target, self.shows_all = target, False
        self._runs_unread = self._runs_refused = ""
        self._visit += 1
        return type(self).read_runs

    @rx.event
    def act_on_run(self, action: Literal["start", "cancel"]) -> None:
        """Ask before the start or the cancel, whichever the button said when it was pressed."""
        if self.run_busy or self._seen is None or action != self.run_action:
            return
        self._runs_refused, self.problems = "", []
        if action == "cancel":
            self._ask_to_cancel()
        elif not self.off and not self.asks_to_start:
            self._confirmation = self._seen
            self.asks_to_start = True

    @rx.event
    def keep_waiting(self, _open: bool = False) -> None:
        self.asks_to_start = False
        self._confirmation = None

    @rx.event(background=True)
    async def start_run(self) -> None:
        async with self:
            seen = self._confirmation
            if (
                not self.asks_to_start
                or self._runs_doing
                or seen is None
                or self._seen is None
                or self.start["off"]
            ):
                return
            self._runs_doing, self._runs_refused, self.problems = "start", "", []
            target, total = seen.target, seen.parts.estimate.conversations
        problems: list[str] = []

        async def ask(actor: Actor, service: QualityRuns) -> None:
            try:
                await service.start(actor, target, total)
            except EvaluationRefused as refused:
                problems.extend(text for field, text in refused.problems if field == "draft")
                raise

        await change(cast(Any, self), ask, REFUSED_START, FAILED_START)
        async with self:
            # With a refusal it stays open and shows the numbers of now.
            waits = (
                self._runs_refused != "" and self.run_action == "start" and self._seen is not None
            )
            self.asks_to_start = self.asks_to_start and waits
            self._confirmation = self._seen if self.asks_to_start else None
            self.shows_all = self.shows_all and waits
            self.problems = problems

    @rx.event
    def show_all(self) -> Any:
        self.shows_all = True
        return rx.set_focus(FAILED_LIST)


def _service_for(
    wish: Literal["draft", "live"], session: Any, *, mutation: bool
) -> tuple[Actor, QualityRuns]:
    state = evaluation_page.app_state()
    actor, digest = evaluation_page.drafting(state, session, mutation=mutation)
    return actor, state.quality_runs(digest, wish)
