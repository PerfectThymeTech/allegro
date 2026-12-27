"""The two cards about runs on the Simulated callers page: start, follow, cancel and read one.

Messages and reasons stay in this state and go to nobody but the reader. No log repeats them.
"""

import asyncio
from collections import Counter
from copy import copy
from typing import Any, Literal

import reflex as rx

from management_app.models.evaluation_runs import RUN_ITEMS, RunDetails
from management_app.services.caller_runs import CallerConversation, Latest, Overview, Score
from management_app.services.evaluation_runs import CONVERSATIONS
from management_app.services.run_summary import ConversationSummary, RunSummary, passes
from management_app.state import callers
from management_app.state.caller_try import RESULTS as ENDINGS
from management_app.state.caller_try import SIGN_IN, shown_messages, why
from management_app.state.callers import SECONDS, CallersState
from management_app.state.judge_try import CAUSES as CASE_CAUSES
from management_app.state.judge_try import RESULTS as OUTCOMES

SHOWN_FAILURES = 3
CAUSES = CASE_CAUSES | {"no_expected_agent": "Nobody says which agent a caller should end with."}
# Where the focus goes when a dialog closes.
RUN_BUTTON, LATEST_CARD = "callers-run", "callers-latest-run"
NO_CALLERS = "There is no text caller to run. Add one, or give a caller the channel Text."
TOO_MANY = (
    f"A run has at most {RUN_ITEMS} conversations. Choose fewer for each caller, "
    "or archive callers that nobody needs."
)
# What the Run card says about the run that waits or goes on.
PROGRESS = {
    "waiting": "It waits for its turn.",
    "active": "The callers and Allegro are writing to each other.",
    "cancelled": "It is cancelled. Conversations that go on end after their current turn.",
    "stopped": "It stops early. Conversations that go on end after their current turn.",
}
VERDICTS = {
    "passed": ("Passed", "Every judge that can block a release reached its threshold."),
    "failed": ("Failed", "A judge that can block a release is below its threshold."),
    "no_verdict": ("No verdict", "No conversation has a judge that can block a release."),
    "scoring": ("Scoring goes on", "The conversations have ended. The judges aren't done yet."),
    "cancelled": ("Cancelled", "An editor cancelled this run, so it has no verdict."),
    "stopped": ("Stopped early", "This run has no verdict."),
}
STOPS = {
    "revision_changed": "It stopped because another version went live, so it has no verdict.",
    "no_item_started": "It stopped because no conversation could start, so it has no verdict.",
}
REFUSED_START = {
    "forbidden": "Only editors can start a run.",
    "invalid": NO_CALLERS,
    "conflict": "The callers changed or another run goes on. Check the card, then start again.",
    "limit_reached": "Too many runs are waiting. Start again when one of them has ended.",
    "unavailable": "No version is live, or the storage can't be reached. Check Releases, "
    "then start again.",
}
REFUSED_CANCEL = {
    "forbidden": "Only editors can cancel a run.",
    "not_found": "This run doesn't exist any more.",
}
FAILED_START = "The run couldn't be started. Try again."
FAILED_CANCEL = "The run couldn't be cancelled. Try again."
FAILED_READ = "The runs can't be read right now. Try again."
FAILED_CONVERSATION = "This conversation can't be read right now. Close it and try again."
DENIED = "Only editors and testers can see runs."


def _many(number: int, one: str) -> str:
    return f"{number} {one}{'' if number == 1 else 's'}"


def _progress(run: RunDetails) -> dict[str, Any]:
    counts = run.counts
    done, total = counts.finished + counts.failed + counts.cancelled, len(run.items)
    return {
        "state": run.state,
        "number": str(run.number),
        "sentence": f"Run {run.number}: {PROGRESS.get(run.state, PROGRESS['active'])}",
        "done": "Waiting" if run.state == "waiting" else f"{done} of {total} done",
        "percent": done * 100 // total,
    }


def _beside(summary: RunSummary) -> list[str]:
    """The conversations that didn't pass for another reason than a judge."""
    errors, cancelled = summary.count("error"), summary.count("cancelled")
    without = summary.count("no_verdict")
    parts = [
        _many(errors, "error") if errors else "",
        f"{cancelled} cancelled" if cancelled else "",
        f"{without} without a verdict" if without else "",
    ]
    return [text for text in parts if text]


def _judges(summary: RunSummary) -> list[dict[str, Any]]:
    rows = []
    for judge in summary.judges:
        parts = [f"threshold {judge.threshold}%" if judge.gate else "advisory"]
        if judge.errors:
            parts.append(_many(judge.errors, "error"))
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


def _failures(latest: Latest, summary: RunSummary) -> list[dict[str, str]]:
    """The failed conversations to show, first one of each caller, then their next ones."""
    names = {caller.id: caller.name for caller in latest.callers}
    seen: Counter[str | None] = Counter()
    ranked: list[tuple[int, ConversationSummary]] = []
    for found in summary.conversations:
        if found.standing == "failed":
            ranked.append((seen[found.caller], found))
            seen[found.caller] += 1
    ranked.sort(key=lambda entry: entry[0])
    return [
        {
            "position": str(found.position),
            "caller": names.get(found.caller or "", "Dataset case"),
            "judge": found.judge or "",
            "reason": found.reason or "",
        }
        for _, found in ranked[:SHOWN_FAILURES]
    ]


def _shown(latest: Latest | None) -> dict[str, str]:
    if latest is None:
        return {"state": "none"}
    run, summary = latest.run, latest.summary
    shown = {
        "state": "shown",
        "number": str(run.number),
        "revision": f"R{run.revision_number}",
        "ended": run.ended_at.isoformat() if run.ended_at else "",
    }
    if summary is None or summary.verdict is None:
        return shown | {"state": "damaged"}
    label, sentence = VERDICTS[summary.verdict]
    ended = len(summary.conversations) - summary.count("cancelled")
    failed = summary.count("failed")
    others = failed - SHOWN_FAILURES
    return shown | {
        "verdict": summary.verdict,
        "label": label,
        "sentence": STOPS.get(run.reason or "", sentence)
        if summary.verdict == "stopped"
        else sentence,
        "passed": f"{summary.count('passed')} of {ended} passed"
        + ("" if summary.scored else " so far"),
        "beside": " · ".join(_beside(summary)),
        "others": f"{_many(others, 'more conversation')} failed." if others > 0 else "",
    }


def _score(score: Score) -> dict[str, str]:
    result = score.result
    shown = {"name": score.name, "gate": "Blocks a release" if score.gate else "Advisory"}
    if result is None:
        return shown | {"outcome": "No result", "tone": "", "reason": ""}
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
    }


class CallerRunsState(CallersState):
    conversations: int = 3
    # Rises when the number field must take the server value.
    number_id: int = 0
    asks_to_cancel: bool = False
    # The conversation in the dialog: its caller and how it ended.
    dialog: dict[str, str] = {}
    transcript: list[dict[str, str]] = []
    scores: list[dict[str, str]] = []
    _seen: Overview | None = None
    _runs_unread: str = ""
    _runs_refused: str = ""
    _runs_doing: str = ""
    # The run and the position of the conversation in the dialog. A late answer for another is lost.
    _reading: tuple[int, int] | None = None
    # A read that began later is newer, also when it answers first.
    _runs_asked: int = 0
    _runs_answered: int = 0

    @rx.var
    def run_card(self) -> dict[str, Any]:
        seen = self._seen
        shown: dict[str, Any] = {"refused": self._runs_refused, "unread": self._runs_unread}
        if seen is None:
            return shown | {"state": "loading"}
        if seen.going_on:
            return shown | _progress(seen.going_on)
        estimate = seen.estimate(self.conversations)
        minutes = max(1, -(-estimate.seconds // 60))
        off = ""
        if not seen.callers:
            off = NO_CALLERS
        elif estimate.conversations > RUN_ITEMS:
            off = TOO_MANY
        left_out = _many(seen.left_out, "voice caller")
        return shown | {
            "state": "ready",
            "off": off,
            "total": f"{_many(len(seen.callers), 'text caller')}, "
            f"{_many(estimate.conversations, 'conversation')}, up to about {minutes} min",
            "left_out": f"{left_out} left out. Runs can't call yet." if seen.left_out else "",
        }

    @rx.var
    def run_action(self) -> str:
        """What the button does now. It stays the same button, so that it keeps the focus."""
        return "cancel" if self._seen and self._seen.going_on else "start"

    @rx.var
    def run_busy(self) -> bool:
        ending = self.run_card["state"] in {"cancelled", "stopped"}
        return self._runs_doing != "" or ending

    @rx.var
    def follows(self) -> bool:
        """Whether something can still change without the reader."""
        if self._seen is None:
            return False
        latest = self._seen.latest
        scoring = bool(latest and latest.summary and not latest.summary.scored)
        return scoring or self._seen.going_on is not None

    @rx.var
    def latest_run(self) -> dict[str, str]:
        return _shown(self._seen.latest) if self._seen else {"state": "loading"}

    @rx.var
    def run_judges(self) -> list[dict[str, Any]]:
        latest = self._seen.latest if self._seen else None
        return _judges(latest.summary) if latest and latest.summary else []

    @rx.var
    def failures(self) -> list[dict[str, str]]:
        latest = self._seen.latest if self._seen else None
        return _failures(latest, latest.summary) if latest and latest.summary else []

    @rx.var
    def caller_results(self) -> dict[str, str]:
        """What each caller of the list has in the latest run."""
        latest = self._seen.latest if self._seen else None
        if latest is None or latest.summary is None:
            return {}
        name, summary = f"Run {latest.run.number}", latest.summary
        shown = {}
        for row in self.rows:
            passed, ended = summary.callers.get(row["id"], (0, -1))
            if ended < 0:
                shown[row["id"]] = f"Not in run {latest.run.number}"
            elif not ended:
                shown[row["id"]] = f"{name}: cancelled"
            else:
                so_far = "" if summary.scored else " so far"
                shown[row["id"]] = f"{name}: {passed} of {ended} passed{so_far}"
        return shown

    @rx.event
    def choose_conversations(self, value: int, _edit: int, reset: int) -> None:
        if reset == self.number_id and 1 <= value <= CONVERSATIONS:
            self.conversations = value

    @rx.event(background=True)
    async def read_runs(self) -> None:
        await _read(self)

    @rx.event(background=True)
    async def act_on_run(self, action: Literal["start", "cancel"]) -> None:
        """Start, or ask before the cancel, whichever the button said when it was pressed."""
        async with self:
            if self._runs_doing or self._seen is None or action != self.run_action:
                return
            if action == "cancel":
                self.asks_to_cancel = True
                return
            if self.run_card["off"]:
                return
            self._runs_doing, self._runs_refused = action, ""
            conversations = self.conversations
            total = self._seen.estimate(conversations).conversations
            session = self.router.session
        refused = ""
        try:
            state = callers._app_state()
            actor = callers._actor(state, session, mutation=True)
            async with asyncio.timeout(SECONDS):
                await state.caller_runs.start(actor, conversations, total)
        except Exception as error:
            refused = why(error, REFUSED_START, FAILED_START)
        await _finish(self, refused)

    @rx.event(background=True)
    async def cancel_run(self) -> None:
        async with self:
            going_on = self._seen.going_on if self._seen else None
            self.asks_to_cancel = False
            if self._runs_doing or going_on is None:
                return
            self._runs_doing, self._runs_refused = "cancel", ""
            number, session = going_on.number, self.router.session
        refused = ""
        try:
            state = callers._app_state()
            actor = callers._actor(state, session, mutation=True)
            async with asyncio.timeout(SECONDS):
                await state.caller_runs.cancel(actor, number)
        except Exception as error:
            refused = why(error, REFUSED_CANCEL, FAILED_CANCEL)
        await _finish(self, refused)

    @rx.event
    def keep_run(self, _open: bool = False) -> None:
        self.asks_to_cancel = False

    @rx.event
    def focus_run_button(self) -> Any:
        return rx.set_focus(RUN_BUTTON)

    @rx.event(background=True)
    async def open_conversation(self, position: str) -> None:
        async with self:
            latest = self._seen.latest if self._seen else None
            if latest is None or position not in {row["position"] for row in self.failures}:
                return
            wanted = latest.run.number, int(position)
            self._reading, self.transcript, self.scores = wanted, [], []
            self.dialog = {"state": "loading", "opener": f"run-failure-{position}"}
            session = self.router.session
        shown, unread = None, ""
        try:
            state = callers._app_state()
            actor = callers._actor(state, session, mutation=False)
            async with asyncio.timeout(SECONDS):
                shown = await state.caller_runs.conversation(actor, *wanted)
        except Exception as error:
            unread = why(error, {"forbidden": DENIED}, FAILED_CONVERSATION)
        async with self:
            if self._reading != wanted:
                return
            if shown is None:
                self.dialog |= {"state": "failed", "unread": unread}
                return
            self.dialog |= {"state": "shown"} | _heading(shown)
            self.transcript = shown_messages(shown.messages)
            self.scores = [_score(score) for score in shown.scores]

    @rx.event
    def close_conversation(self, _open: bool = False) -> None:
        # The address of the button stays, because the focus moves after this.
        self._reading, self.transcript, self.scores = None, [], []
        self.dialog = {"opener": self.dialog.get("opener", "")}

    @rx.event
    def focus_opener(self) -> Any:
        """Go back to the failed conversation, or to its card if another run took its place."""
        found = f'document.getElementById("{self.dialog.get("opener", "")}")'
        return rx.call_script(f'({found} ?? document.getElementById("{LATEST_CARD}"))?.focus()')


def _heading(shown: CallerConversation) -> dict[str, str]:
    ending = ENDINGS[shown.ending or ("error" if shown.reason else "cancelled")]
    return {"caller": shown.caller, "sentence": ending[1]}


async def _finish(page: CallerRunsState, refused: str) -> None:
    """Show what is stored after a start or a cancel, with the refusal if there was one."""
    await _read(page)
    async with page:
        page._runs_doing = ""
        # Without an answer it may have started all the same.
        started = refused == FAILED_START and page.run_action == "cancel"
        page._runs_refused = "" if started else refused


async def _read(page: CallerRunsState) -> None:
    async with page:
        if page.status == "missing":
            return
        page._runs_asked += 1
        number, session = page._runs_asked, page.router.session
        # A copy, so that no proxy of this state gets into the next answer.
        known = copy(page._seen.latest) if page._seen else None
    seen, unread, denied = None, "", False
    try:
        state = callers._app_state()
        actor = callers._actor(state, session, mutation=False)
        async with asyncio.timeout(SECONDS):
            seen = await state.caller_runs.overview(actor, known)
    except Exception as error:
        unread = why(error, {"forbidden": DENIED}, FAILED_READ)
        denied = unread in {SIGN_IN, DENIED}
    async with page:
        if number < page._runs_answered:
            return
        page._runs_answered, page._runs_unread = number, unread
        if seen:
            page._seen = seen
        elif denied:
            page._seen, page._reading = None, None
            page.dialog, page.transcript, page.scores = {}, [], []
