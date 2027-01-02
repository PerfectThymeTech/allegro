"""The two cards about runs on the Simulated callers page: start, follow, cancel and read one.

Messages and reasons stay in this state and go to nobody but the reader. No log repeats them.
"""

from typing import Any, Literal

import reflex as rx

from management_app.models.evaluation_runs import RUN_ITEMS
from management_app.services.caller_runs import CallerRuns, Latest, Overview
from management_app.services.evaluation import Actor
from management_app.services.evaluation_runs import CONVERSATIONS
from management_app.state import callers
from management_app.state.callers import CallersState
from management_app.state.run_view import (
    DENIED,
    FAILED_READ,
    FAILED_START,
    SHOWN_FAILURES,
    STOPS,
    RunView,
    beside,
    change,
    many,
    progress,
    started_twice,
    verdict_of,
)
from management_app.state.run_view import failure_rows as _failures

__all__ = ["DENIED", "FAILED_READ", "CallerRunsState", "_failures"]

# Where the focus goes when a dialog closes.
RUN_BUTTON, LATEST_CARD = "callers-run", "callers-latest-run"
NO_CALLERS = "There is no text caller to run. Add one, or give a caller the channel Text."
TOO_MANY = (
    f"A run has at most {RUN_ITEMS} conversations. Choose fewer for each caller, "
    "or archive callers that nobody needs."
)
QUALITY_GOES_ON = "A Quality run is going on. Run the callers when it has ended."
# What the Run card says about the run that waits or goes on.
PROGRESS = {
    "waiting": "It waits for its turn.",
    "active": "The callers and Allegro are writing to each other.",
    "cancelled": "It is cancelled. Conversations that go on end after their current turn.",
    "stopped": "It stops early. Conversations that go on end after their current turn.",
}
REFUSED_START = {
    "forbidden": "Only editors can start a run.",
    "invalid": NO_CALLERS,
    "conflict": "The callers changed or another run goes on. Check the card, then start again.",
    "limit_reached": "Too many runs are waiting. Start again when one of them has ended.",
    "unavailable": "No version is live, or the storage can't be reached. Check Releases, "
    "then start again.",
}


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
    label, sentence = verdict_of(summary, summary.verdict)
    passed, counted = summary.share
    others = len(summary.failures) - SHOWN_FAILURES
    return shown | {
        "verdict": summary.verdict,
        "label": label,
        "sentence": STOPS.get(run.reason or "", sentence)
        if summary.verdict == "stopped"
        else sentence,
        "passed": f"{passed} of {counted} passed{'' if summary.scored else ' so far'}"
        if counted
        else "",
        "beside": " · ".join(beside(summary) + started_twice(latest)),
        "others": f"{many(others, 'more conversation')} failed." if others > 0 else "",
    }


class CallerRunsState(RunView, CallersState):
    RUN_BUTTON, RESULT_CARD = RUN_BUTTON, LATEST_CARD
    conversations: int = 3
    # Rises when the number field must take the server value.
    number_id: int = 0
    _seen: Overview | None = None

    @staticmethod
    def _service(session: Any, *, mutation: bool) -> tuple[Actor, CallerRuns]:
        state = callers._app_state()
        return callers._actor(state, session, mutation=mutation), state.caller_runs

    @rx.var
    def run_card(self) -> dict[str, Any]:
        seen = self._seen
        shown: dict[str, Any] = {"refused": self._runs_refused, "unread": self._runs_unread}
        if seen is None:
            return shown | {"state": "loading"}
        if seen.going_on:
            return shown | progress(seen.going_on, PROGRESS)
        estimate = seen.estimate(self.conversations)
        minutes = max(1, -(-estimate.seconds // 60))
        off = ""
        if seen.quality_goes_on:
            off = QUALITY_GOES_ON
        elif not seen.callers:
            off = NO_CALLERS
        elif estimate.conversations > RUN_ITEMS:
            off = TOO_MANY
        left_out = many(seen.left_out, "voice caller")
        return shown | {
            "state": "ready",
            "off": off,
            "total": f"{many(len(seen.callers), 'text caller')}, "
            f"{many(estimate.conversations, 'conversation')}, up to about {minutes} min",
            "left_out": f"{left_out} left out. Runs on Quality make the calls."
            if seen.left_out
            else "",
        }

    @rx.var
    def run_busy(self) -> bool:
        ending = self.run_card["state"] in {"cancelled", "stopped"}
        return self._runs_doing != "" or ending

    @rx.var
    def latest_run(self) -> dict[str, str]:
        return _shown(self._seen.latest) if self._seen else {"state": "loading"}

    @rx.var
    def caller_results(self) -> dict[str, str]:
        """What each caller of the list has in the latest run."""
        latest = self._seen.latest if self._seen else None
        if latest is None or latest.summary is None:
            return {}
        name, summary = f"Run {latest.run.number}", latest.summary
        ended = {row.caller for row in summary.conversations if row.standing != "cancelled"}
        shown = {}
        for row in self.rows:
            passed, counted = summary.callers.get(row["id"], (0, -1))
            if counted < 0:
                shown[row["id"]] = f"Not in run {latest.run.number}"
            elif not counted:
                without = "no verdict" if row["id"] in ended else "cancelled"
                shown[row["id"]] = f"{name}: {without}"
            else:
                so_far = "" if summary.scored else " so far"
                shown[row["id"]] = f"{name}: {passed} of {counted} passed{so_far}"
        return shown

    @rx.event
    def choose_conversations(self, value: int, _edit: int, reset: int) -> None:
        if reset == self.number_id and 1 <= value <= CONVERSATIONS:
            self.conversations = value

    @rx.event(background=True)
    async def act_on_run(self, action: Literal["start", "cancel"]) -> None:
        """Start, or ask before the cancel, whichever the button said when it was pressed."""
        async with self:
            if self._runs_doing or self._seen is None or action != self.run_action:
                return
            if action == "cancel":
                self._ask_to_cancel()
                return
            if self.run_card["off"]:
                return
            self._runs_doing, self._runs_refused = action, ""
            conversations = self.conversations
            total = self._seen.estimate(conversations).conversations
        await change(
            self,
            lambda actor, service: service.start(actor, conversations, total),
            REFUSED_START,
            FAILED_START,
        )
