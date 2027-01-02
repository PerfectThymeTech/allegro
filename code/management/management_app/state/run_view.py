"""What the pages that show a run share: follow it, cancel it and read its conversations.

Messages and reasons stay in this state and go to nobody but the reader. No log repeats them.
"""

import asyncio
from collections import Counter
from collections.abc import Awaitable, Callable, Mapping
from copy import copy
from typing import TYPE_CHECKING, Any, ClassVar

import reflex as rx

from management_app.models.evaluation_runs import CallerItem, RunDetails
from management_app.services.evaluation import Actor
from management_app.services.evaluation_runs import is_call
from management_app.services.quality_comparison import Label
from management_app.services.run_reading import CallerConversation, Latest, Score
from management_app.services.run_summary import (
    ConversationSummary,
    RunSummary,
    RunVerdict,
    passes,
)
from management_app.state.answer_times import limit_name, waits_of
from management_app.state.caller_try import SIGN_IN, ending_of, shown_messages, storing, why
from management_app.state.judge_try import CAUSES as CASE_CAUSES
from management_app.state.judge_try import RESULTS as OUTCOMES

SECONDS = 10
SHOWN_FAILURES = 3
CAUSES = CASE_CAUSES | {
    "no_expected_agent": "Nobody says which agent a caller should end with.",
    "no_trace": "The tool calls and handovers of a call aren't stored.",
    "call_too_long": "The call took longer than 10 minutes, which is too long to listen to.",
    "agent_silent": "The agent said nothing in this call.",
    "sound_gone": "The sound of this call is gone, so nobody could listen to it in time.",
}
JUDGE_BELOW = "A judge that can block a release is below its threshold."
VERDICTS = {
    "passed": ("Passed", "Every judge that can block a release reached its threshold."),
    "failed": ("Failed", JUDGE_BELOW),
    "no_verdict": ("No verdict", "No conversation has a judge that can block a release."),
    "scoring": ("Scoring goes on", "The conversations have ended. The judges aren't done yet."),
    "cancelled": ("Cancelled", "An editor cancelled this run, so it has no verdict."),
    "stopped": ("Stopped early", "This run has no verdict."),
}
STOPS = {
    "revision_changed": "It stopped because another version went live, so it has no verdict.",
    "no_item_started": "It stopped because no conversation could start, so it has no verdict.",
    "copy_expired": "It stopped because its copy of the draft is a day old, so it has no verdict.",
}
REFUSED_CANCEL = {
    "forbidden": "Only editors can cancel a run.",
    "not_found": "This run doesn't exist any more.",
}
# How a failure compares with the live version, the most important one first.
LABELS: dict[Label, str] = {
    "new": "New in your draft",
    "not_compared": "Not compared",
    "also_live": "Also fails live",
}
FAILED_START = "The run couldn't be started. Try again."
FAILED_CANCEL = "The run couldn't be cancelled. Try again."
FAILED_READ = "The runs can't be read right now. Try again."
FAILED_CONVERSATION = "This conversation can't be read right now. Close it and try again."
DENIED = "Only editors and testers can see runs."


def many(number: int, one: str) -> str:
    return f"{number} {one}{'' if number == 1 else 's'}"


def progress(run: RunDetails, sentences: Mapping[str, str]) -> dict[str, Any]:
    counts = run.counts
    done, total = counts.finished + counts.failed + counts.cancelled, len(run.items)
    return {
        "state": run.state,
        "number": str(run.number),
        "sentence": f"Run {run.number}: {sentences.get(run.state, sentences['active'])}",
        "done": "Waiting" if run.state == "waiting" else f"{done} of {total} done",
        "percent": done * 100 // total,
    }


def verdict_of(summary: RunSummary, verdict: RunVerdict) -> tuple[str, str]:
    """The label and the sentence of a verdict. One that failed says whether by judge or limit."""
    label, sentence = VERDICTS[verdict]
    if verdict != "failed" or not summary.late:
        return label, sentence
    limits = "limits that block" if len(summary.late) > 1 else "a limit that blocks"
    named = ", ".join(limit_name(limit) for limit in summary.late)
    missed = f"The answers miss {limits} a release: {named}."
    return label, f"{sentence} {missed}" if summary.below else missed


def beside(summary: RunSummary) -> list[str]:
    """The conversations that didn't pass for another reason than a judge."""
    errors, cancelled = summary.count("error"), summary.count("cancelled")
    without = summary.count("no_verdict")
    parts = [
        many(errors, "error") if errors else "",
        f"{cancelled} cancelled" if cancelled else "",
        f"{without} without a verdict" if without else "",
    ]
    return [text for text in parts if text]


def started_twice(latest: Latest) -> list[str]:
    """One line with the calls that had a second start, because the caller's side broke first."""
    names = [
        name
        for name, item in zip(caller_names(latest), latest.run.items, strict=True)
        if isinstance(item, CallerItem) and item.started_twice and item.started_at
    ]
    return [f"Started twice: {', '.join(names)}"] if names else []


def judge_rows(summary: RunSummary) -> list[dict[str, Any]]:
    rows = []
    for judge in summary.judges:
        parts = [f"threshold {judge.threshold}%" if judge.gate else "advisory"]
        if judge.errors:
            parts.append(many(judge.errors, "error"))
        if judge.gate and judge.counted and judge.below:
            parts.append("below the threshold")
        rate = f"{judge.percentage}% passed"
        rows.append(
            {
                "id": judge.id,
                "name": judge.name,
                "text": " · ".join([rate, *parts]) if judge.counted else "",
                "percent": judge.percentage or 0,
                "threshold": judge.threshold,
                "gate": judge.gate,
            }
        )
    return rows


def failure_rows(
    latest: Latest,
    summary: RunSummary,
    limit: int | None = SHOWN_FAILURES,
    labels: Mapping[int, Label] | None = None,
) -> list[dict[str, str]]:
    """The failed conversations to show, first one of each caller, then their next ones.

    With labels by position the new ones come first, then those that weren't compared.
    Those that only an advisory judge failed come last. They are never compared.
    """

    def label(found: ConversationSummary) -> Label:
        return (labels or {}).get(found.position, "not_compared")

    names = {caller.id: caller.name for caller in latest.callers}
    calls = {item.position for item in latest.run.items if is_call(item)}
    seen: Counter[tuple[str | None, bool]] = Counter()
    ranked: list[tuple[int, ConversationSummary]] = []
    for found in summary.failures:
        group = found.caller, bool(found.advised_by)
        ranked.append((seen[group], found))
        seen[group] += 1
    ranked.sort(key=lambda entry: entry[0])
    if labels is not None:
        ranked.sort(key=lambda entry: [*LABELS].index(label(entry[1])))
    ranked.sort(key=lambda entry: bool(entry[1].advised_by))
    return [
        {
            "position": str(found.position),
            "caller": names.get(found.caller, "Simulated caller")
            if found.caller
            else latest.cases.get(found.position, "Dataset case"),
            "judge": found.advised_by or found.judge or "",
            "reason": (found.advice if found.advised_by else found.reason) or "",
            "voice": "Voice" if found.position in calls else "",
        }
        | (
            {"label": "advisory"}
            if found.advised_by
            else {"label": LABELS[label(found)]}
            if labels is not None
            else {}
        )
        for _, found in ranked[:limit]
    ]


def caller_names(latest: Latest) -> list[str]:
    """The caller of each conversation of the run, by its position."""
    names = {caller.id: caller.name for caller in latest.callers}
    return [
        names.get(item.simulated_caller.id, "Simulated caller")
        if isinstance(item, CallerItem)
        else latest.cases.get(item.position, "Dataset case")
        for item in latest.run.items
    ]


def recorded_rows(latest: Latest) -> list[dict[str, str]]:
    """Every recorded call of the run, in the form of a failed conversation."""
    names = {caller.id: caller.name for caller in latest.callers}
    rows = []
    for item in latest.run.items:
        if isinstance(item, CallerItem) and item.recording:
            ended, sentence = ending_of(item.ending, item.reason)
            rows.append(
                {
                    "position": str(item.position),
                    "caller": names.get(item.simulated_caller.id, "Simulated caller"),
                    "judge": ended,
                    "reason": sentence,
                    "voice": "Voice",
                }
            )
    return rows


def _score(score: Score) -> dict[str, str]:
    result = score.result
    shown = {"name": score.name, "gate": "Blocks a release" if score.gate else "Advisory"}
    if result is None:
        return shown | {"outcome": "No result", "tone": "", "reason": "", "slowest": ""}
    wait = score.longest_wait
    outcome = OUTCOMES.get(result.outcome, f"{result.score} of 5")
    tone = "ok" if passes(result) else "danger"
    if result.reason:
        reason = f"Turn {result.turn}: {result.reason}"
    else:
        reason = CAUSES[result.cause or "refused"]
    return shown | {
        "outcome": outcome,
        "tone": "" if result.outcome == "not_applicable" else tone,
        "reason": reason,
        "slowest": f"Longest wait for a sound: {wait / 1000:.1f} s" if wait is not None else "",
    }


def _heading(shown: CallerConversation) -> dict[str, str]:
    about = {
        "caller": shown.caller,
        "expected": shown.expected or "",
        "expected_agent": shown.expected_agent or "",
        "dataset_id": shown.dataset_id or "",
        "caller_id": shown.caller_id or "",
        "channel": "voice" if shown.spoken else "text",
        "recording": shown.recording or "",
        "started": shown.started_at.isoformat() if shown.started_at else "",
        "left": storing(shown.ended_at),
    } | (waits_of(shown.answers) if shown.spoken else {})
    if shown.dataset and not shown.reason:
        return about | {"sentence": f"A test case of {shown.dataset}."}
    return about | {"sentence": ending_of(shown.ending, shown.reason)[1]}


class RunView(rx.State, mixin=True):
    """The run that goes on and the latest result of a page, which says whom to ask for them."""

    # Where the focus goes when a dialog closes.
    RUN_BUTTON: ClassVar[str]
    RESULT_CARD: ClassVar[str]
    asks_to_cancel: bool = False
    # Whether the list has every failed conversation, not only the first ones.
    shows_all: bool = False
    # The conversation in the dialog: its caller and how it ended.
    dialog: dict[str, str] = {}
    transcript: list[dict[str, Any]] = []
    scores: list[dict[str, str]] = []
    # What the service of the page answered. It has `going_on`, `open_run` and `latest`.
    _seen: Any = None
    _runs_unread: str = ""
    _runs_refused: str = ""
    _runs_doing: str = ""
    # The run that the open question is about. Another one can go on when it is answered.
    _asked_about: int = 0
    # The run and the position of the conversation in the dialog. A late answer for another is lost.
    _reading: tuple[int, int] | None = None
    # A read that began later is newer, also when it answers first.
    _runs_asked: int = 0
    _runs_answered: int = 0
    # On from the start of a visit until one of its reads has answered or failed.
    _awaits_read: bool = False
    # Changes when the page is about something else. An answer or a refusal from before is lost.
    _visit: int = 0

    if TYPE_CHECKING:
        status: str

        @staticmethod
        def _service(session: Any, *, mutation: bool) -> tuple[Actor, Any]: ...

    @rx.var
    def run_action(self) -> str:
        """What the button does now. It stays the same button, so that it keeps the focus."""
        return "cancel" if self._seen and self._seen.going_on else "start"

    @rx.var
    def follows(self) -> bool:
        """Whether something can still change without the reader."""
        if self._seen is None:
            return False
        return self._scoring() or bool(self._seen.open_run)

    @rx.var
    def run_judges(self) -> list[dict[str, Any]]:
        latest = self._seen.latest if self._seen else None
        return judge_rows(latest.summary) if latest and latest.summary else []

    @rx.var
    def failures(self) -> list[dict[str, str]]:
        latest = self._seen.latest if self._seen else None
        if latest is None or latest.summary is None:
            return []
        limit = None if self.shows_all else SHOWN_FAILURES
        return failure_rows(latest, latest.summary, limit, self._labels())

    @rx.var
    def recorded_calls(self) -> list[dict[str, str]]:
        latest = self._seen.latest if self._seen else None
        return recorded_rows(latest) if latest else []

    def _listed(self, name: str) -> set[str]:
        """The positions of the conversations that this list offers to open."""
        rows = self.recorded_calls if name == "call" else self.failures
        return {row["position"] for row in rows}

    def _labels(self) -> Mapping[int, Label] | None:
        """How each failure compares with the live version, on a page that compares them."""
        return None

    def _forget(self) -> None:
        """Without access nothing of a run stays on the page."""
        self._seen, self._reading = None, None
        self.dialog, self.transcript, self.scores = {}, [], []

    def _known(self) -> Any:
        """What the service gets of its last answer. A copy, so that it holds no proxy."""
        return copy(self._seen.latest) if self._seen else None

    def _scoring(self) -> bool:
        """Whether scores of the shown result can still come in."""
        latest = self._seen.latest
        return bool(latest and latest.summary and not latest.summary.scored)

    def _keep(self) -> None:
        """A read failed, so the page goes on with what it still shows."""

    def _conversation_to_show(self) -> tuple[int, int] | None:
        """The run and the position of a conversation that is read without being opened."""
        return None

    @rx.event(background=True)
    async def read_runs(self) -> None:
        await _read(self)

    def _ask_to_cancel(self) -> None:
        self.asks_to_cancel, self._asked_about = True, self._seen.going_on.number

    @rx.event(background=True)
    async def cancel_run(self) -> None:
        async with self:
            going_on = self._seen.going_on if self._seen else None
            self.asks_to_cancel = False
            number = self._asked_about
            if self._runs_doing or going_on is None or going_on.number != number:
                return
            self._runs_doing, self._runs_refused = "cancel", ""
        await change(
            self,
            lambda actor, service: service.cancel(actor, number),
            REFUSED_CANCEL,
            FAILED_CANCEL,
        )

    @rx.event
    def keep_run(self, _open: bool = False) -> None:
        self.asks_to_cancel = False

    @rx.event
    def focus_run_button(self) -> Any:
        return rx.set_focus(self.RUN_BUTTON)

    @rx.event(background=True)
    async def open_conversation(self, position: str, listed: str = "failure") -> None:
        """Open a conversation of a list. `listed` names the one with the button."""
        async with self:
            latest = self._seen.latest if self._seen else None
            if latest is None or position not in self._listed(listed):
                return
            wanted = latest.run.number, int(position)
            self._reading, self.transcript, self.scores = wanted, [], []
            self.dialog = {"state": "loading", "opener": f"run-{listed}-{position}"}
        await _read_conversation(self, wanted)

    @rx.event
    def close_conversation(self, _open: bool = False) -> None:
        # The address of the button stays, because the focus moves after this.
        self._reading, self.transcript, self.scores = None, [], []
        self.dialog = {"opener": self.dialog.get("opener", "")}

    @rx.event
    def focus_opener(self) -> Any:
        """Go back to the button that opened it, or to the card if another run took its place."""
        found = f'document.getElementById("{self.dialog.get("opener", "")}")'
        card = f'document.getElementById("{self.RESULT_CARD}")'
        return rx.call_script(f"({found} ?? {card})?.focus()")


async def change(
    page: RunView,
    ask: Callable[[Actor, Any], Awaitable[object]],
    refusals: dict[str, str],
    failed: str,
) -> None:
    """Start or cancel a run, then show what is stored, with the refusal if there was one."""
    async with page:
        session, visit, service_for = page.router.session, page._visit, page._service
    refused = ""
    try:
        actor, service = service_for(session, mutation=True)
        async with asyncio.timeout(SECONDS):
            await ask(actor, service)
    except Exception as error:
        refused = why(error, refusals, failed)
    await _read(page)
    async with page:
        if visit != page._visit:
            return
        page._runs_doing = ""
        # Without an answer it may have started all the same.
        started = refused == FAILED_START and page.run_action == "cancel"
        page._runs_refused = "" if started else refused


async def _read(page: RunView) -> None:
    async with page:
        if page.status == "missing":
            return
        page._runs_asked += 1
        number, session = page._runs_asked, page.router.session
        visit, service_for = page._visit, page._service
        known = page._known()
    seen, unread, denied = None, "", False
    try:
        actor, service = service_for(session, mutation=False)
        async with asyncio.timeout(SECONDS):
            seen = await service.overview(actor, known)
    except Exception as error:
        unread = why(error, {"forbidden": DENIED}, FAILED_READ)
        denied = unread in {SIGN_IN, DENIED}
    async with page:
        if number < page._runs_answered or visit != page._visit:
            return
        page._runs_answered, page._runs_unread = number, unread
        page._awaits_read = False
        if seen:
            page._seen = seen
        elif denied:
            page._forget()
        else:
            page._keep()
        wanted = page._conversation_to_show()
    if wanted:
        await _read_conversation(page, wanted)


async def _read_conversation(page: RunView, wanted: tuple[int, int]) -> None:
    """Show this conversation in the dialog, unless it is about another one by then."""
    async with page:
        session, service_for = page.router.session, page._service
    shown, unread = None, ""
    try:
        actor, service = service_for(session, mutation=False)
        async with asyncio.timeout(SECONDS):
            shown = await service.conversation(actor, *wanted)
    except Exception as error:
        unread = why(error, {"forbidden": DENIED}, FAILED_CONVERSATION)
    async with page:
        if page._reading != wanted:
            return
        if shown is None:
            page.dialog |= {"state": "failed", "unread": unread}
            return
        page.dialog |= {"state": "shown", "unread": ""} | _heading(shown)
        page.transcript = shown_messages(shown.messages, spoken=shown.spoken)
        page.scores = [_score(score) for score in shown.scores]
