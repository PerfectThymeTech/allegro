"""One case of the Datasets page on the own draft or the live version, in a dialog.

Such a run counts for nothing else, so only this dialog shows it, and only to who started it.
Messages and reasons stay in this state. No log repeats them.
"""

from functools import partial
from typing import Any, Literal, cast

import reflex as rx

from management_app.models.evaluation import EvaluationRefused
from management_app.models.evaluation_runs import DatasetRef
from management_app.services.evaluation import Actor
from management_app.services.run_reading import Latest
from management_app.services.run_target import Target
from management_app.services.single_runs import DatasetCase, SingleOverview, SingleRuns
from management_app.state import evaluation_page
from management_app.state.case_form import CHANNELS
from management_app.state.datasets import DatasetsState
from management_app.state.quality import target_name, tested_name
from management_app.state.run_view import FAILED_START, STOPS, RunView, change
from management_app.state.test_revision import limited_sentence

# Where the focus goes when a dialog closes.
RUN_BUTTON, CASES = "run-this-case", "dataset-cases"
GOING_ON = {
    "waiting": ("Waiting", "Other runs go on. This one starts when a place is free."),
    "active": ("The case runs", "You can close this. The run goes on, and its result stays."),
    "cancelled": ("Cancelling", "The conversation ends after its current turn."),
    "stopped": ("Stopping", "The conversation ends after its current turn."),
}
REFUSED_START = {
    "forbidden": "Only editors can run a case.",
    "invalid": "The draft has problems. Solve them in Agent Studio, then start again.",
    "limit_reached": "Too many runs are waiting. Try again later.",
    "unavailable": "The draft, the live version or the storage can't be reached. Try again.",
}
CONFLICTS = {
    "run": "Your other single run is still going on. Wait for it or cancel it.",
    "dataset": "The case has changed. Reload the page.",
    "target": "The version has changed. Check it and start again.",
}


def _answer(latest: Latest) -> tuple[str, str, str, str]:
    """What came of the case: a state, its word, a sentence and what the button does next.

    The share that passed can't tell an error from a failed case, so only the conversation counts.
    """
    run, summary = latest.run, latest.summary
    if summary is None:
        return "error", "Error", "The result can't be read.", "Retry"
    if run.state == "cancelled":
        return "cancelled", "Cancelled", "This run was cancelled, so it has no answer.", "Run again"
    if run.state == "stopped":
        return "stopped", "Stopped", STOPS[run.reason or "revision_changed"], "Retry"
    found = summary.conversations[0]
    if run.items[0].state == "failed":
        return "error", "Error", "The conversation broke off, so the case has no answer.", "Retry"
    if not summary.scored:
        return "scoring", "Scoring goes on", "The conversation has ended.", "Run again"
    if found.standing == "passed":
        return "passed", "Passed", "Every judge that can block a release passed it.", "Run again"
    if found.standing == "failed":
        return "failed", "Failed", f"{found.judge} failed it.", "Run again"
    if found.standing == "no_verdict":
        sentence = "No judge that can block a release applies to this case."
        return "no_verdict", "No verdict", sentence, "Run again"
    return "error", "Error", f"{found.judge} gave no result, so the case has no answer.", "Retry"


class SingleRunState(RunView, rx.State):
    RUN_BUTTON, RESULT_CARD = RUN_BUTTON, CASES
    status: Literal["ready", "missing"] = "missing"
    target: Literal["draft", "live"] = "draft"
    # What is wrong with the draft, for its owner.
    problems: list[str] = []
    _seen: SingleOverview | None = None
    _case: DatasetCase | None = None
    # The run whose conversation is read with all its results.
    _complete: int = 0

    @property
    def _service(self) -> Any:
        """For the case of now, also if the dialog shows another one when it is called."""
        return partial(_service_for, self._case)

    def _forget(self) -> None:
        """The dialog stays open and says why there is nothing to see."""
        self._seen = None
        self._show_no_conversation()

    def _show_no_conversation(self) -> None:
        self._reading, self._complete, self.transcript, self.scores = None, 0, [], []
        if self.dialog.get("state"):
            self.dialog |= {"state": "case", "unread": ""}

    def _conversation_to_show(self) -> tuple[int, int] | None:
        latest = self._seen.latest if self._seen else None
        if latest is None or latest.summary is None:
            self._show_no_conversation()
            return None
        number = latest.run.number
        if self._complete == number and self.dialog.get("state") != "failed":
            return None
        if self._reading != (number, 0):
            self._show_no_conversation()
            self._reading = number, 0
            self.dialog |= {"state": "loading"}
        # The results come one after the other, so read again until all of them are there.
        self._complete = number if latest.summary.scored else 0
        return self._reading

    def _chosen(self) -> Target | None:
        if self._seen is None:
            return None
        return (self._seen.draft if self.target == "draft" else None) or self._seen.live

    @rx.var
    def choices(self) -> dict[str, str]:
        """The names of what the case can run on. Without a draft there is no choice."""
        if self._seen is None:
            return {"draft": "", "live": ""}
        draft = self._seen.draft
        return {
            "draft": target_name(draft) if draft else "",
            "live": f"Live version {target_name(self._seen.live)}",
        }

    @rx.var
    def notes(self) -> list[str]:
        seen = self._seen
        if seen is None:
            return []
        chosen = self._chosen()
        limited = limited_sentence(seen.limited) if chosen and chosen.kind == "draft" else ""
        changed = "The draft has changed since this run." if seen.outdated else ""
        return [text for text in (limited, changed) if text]

    @rx.var
    def answer(self) -> dict[str, str]:
        seen = self._seen
        if seen is None:
            return {"state": "", "label": "", "sentence": "", "target": "", "at": ""}
        if seen.going_on:
            run = seen.going_on
            state, at = "running", run.started_at
            label, sentence = GOING_ON.get(run.state, GOING_ON["active"])
        elif seen.latest:
            run = seen.latest.run
            state, label, sentence, _ = _answer(seen.latest)
            at = run.ended_at or run.started_at
        else:
            sentence = "Run the case to see if it passes. It changes no result of the Quality page."
            return {
                "state": "none",
                "label": "Not run",
                "sentence": sentence,
                "target": "",
                "at": "",
            }
        return {
            "state": state,
            "label": label,
            "sentence": sentence,
            "target": tested_name(run),
            "at": at.isoformat(),
        }

    @rx.var
    def run_label(self) -> str:
        chosen = self._chosen()
        if self._seen is None or chosen is None:
            return "Run"
        if self._seen.going_on:
            return "Cancel run"
        verb = _answer(self._seen.latest)[3] if self._seen.latest else "Run"
        return f"{verb} on {target_name(chosen)}"

    @rx.var
    def run_busy(self) -> bool:
        going_on = self._seen.going_on if self._seen else None
        ending = going_on is not None and going_on.state in {"cancelled", "stopped"}
        return self._runs_doing != "" or ending

    @rx.var
    def is_read(self) -> bool:
        return self._seen is not None

    @rx.var
    def unread(self) -> str:
        return self._runs_unread or self.dialog.get("unread", "")

    @rx.var
    def run_refused(self) -> str:
        return self._runs_refused

    @rx.event
    def load(self) -> None:
        state = evaluation_page.app_state()
        self.status = "ready" if getattr(state, "single_runs", None) else "missing"
        self._leave()
        self.dialog = {}

    def _leave(self) -> None:
        """Whatever is still asked for belongs to the case of before."""
        self._visit += 1
        self._seen, self._case, self.problems = None, None, []
        self._runs_unread = self._runs_refused = self._runs_doing = ""
        self.asks_to_cancel, self.target = False, "draft"
        self._show_no_conversation()

    @rx.event
    async def open_case(self, place: int) -> Any:
        page = await self.get_state(DatasetsState)
        cases = page.details.get("cases", [])
        if self.status == "missing" or page.read_only or not 0 <= place < len(cases):
            return None
        shown = cases[place]
        if shown["channel"] == CHANNELS["voice"]:
            return None
        self._leave()
        dataset = DatasetRef(id=page.selected, version=page.details["version"])
        self._case = DatasetCase(dataset, place)
        self.dialog = {
            "state": "case",
            "caller": shown["name"],
            "about": f"A test case of {page.details['name']}.",
            "opener": f"run-case-{place}",
        }
        return type(self).read_runs

    @rx.event
    def close_conversation(self, _open: bool = False) -> None:
        # The run goes on. The address of the button stays, because the focus moves after this.
        opener = self.dialog.get("opener", "")
        self._leave()
        self.dialog = {"opener": opener}

    @rx.event
    def choose(self, target: Literal["draft", "live"]) -> None:
        if target in {"draft", "live"} and not self._runs_doing:
            self.target = target

    @rx.event(background=True)
    async def act_on_run(self, action: Literal["start", "cancel"]) -> None:
        """Start, or ask before the cancel, whichever the button said when it was pressed."""
        async with self:
            target = self._chosen()
            if self._runs_doing or target is None or action != self.run_action:
                return
            self._runs_refused, self.problems = "", []
            if action == "cancel":
                self._ask_to_cancel()
                return
            self._runs_doing, visit = "start", self._visit
        problems: list[str] = []
        refusals = dict(REFUSED_START)

        async def ask(actor: Actor, service: SingleRuns) -> None:
            try:
                await service.start(actor, target)
            except EvaluationRefused as refused:
                if refused.code == "conflict":
                    refusals["conflict"] = CONFLICTS[refused.problems[0][0]]
                problems.extend(text for field, text in refused.problems if field == "draft")
                raise

        await change(cast(Any, self), ask, refusals, FAILED_START)
        async with self:
            if visit == self._visit:
                self.problems = problems


def _service_for(
    case: DatasetCase | None, session: Any, *, mutation: bool
) -> tuple[Actor, SingleRuns]:
    state = evaluation_page.app_state()
    actor, digest = evaluation_page.drafting(state, session, mutation=mutation)
    return actor, state.single_runs(digest, case)
