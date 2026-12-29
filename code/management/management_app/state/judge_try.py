"""The Try it card on the Judges page: what the judge in the editor says about one conversation.

The server takes the judge from the editor's state. Nothing here is stored or logged.
"""

import asyncio
from copy import deepcopy

import reflex as rx

from management_app.models.evaluation import EvaluationRefused
from management_app.models.judging import Finding
from management_app.state import judges
from management_app.state.judges import SECONDS, JudgesState

RESULTS = {
    "pass": "Pass",
    "fail": "Fail",
    "unsure": "Unsure",
    "not_applicable": "Not applicable",
    "error": "Error",
}
CAUSES = {
    "channel": "This judge doesn't apply to the channel of this conversation.",
    "no_expected_agent": "The case expects no agent.",
    "no_times": "This call is older than this check, so its times weren't kept.",
    "no_usable_answer": "The model gave no usable answer, also when it was asked again.",
    "unavailable": "The runtime didn't answer.",
    "trace_gone": "The handovers and tool calls of this conversation aren't stored any more.",
    "trace_shortened": "The stored conversation isn't complete, so its turns can't be counted.",
    "too_long": "This conversation is too long to be judged.",
    "refused": "The runtime can't judge this conversation.",
}
REFUSED = {
    "forbidden": "Only editors can try a judge.",
    "busy": "The runtime is busy with conversations. Try again in a moment.",
    "time_limit": "It took too long. Try again.",
    "limit_reached": "You can try 10 times a minute. Wait a moment.",
    "not_found": "This conversation doesn't exist any more.",
    "unavailable": "The runtime can't be reached right now. Try again.",
}


def _said(finding: Finding, seconds: float) -> dict[str, str]:
    score = f"{finding.score} of 5"
    return {
        "state": "done",
        "result": RESULTS.get(finding.outcome, score),
        "reason": f"Turn {finding.turn}: {finding.reason}"
        if finding.reason
        else CAUSES[finding.cause or "refused"],
        "time": f"Took {max(1, round(seconds))} s. Not stored.",
    }


def _refused(error: Exception) -> str:
    if isinstance(error, EvaluationRefused) and error.code in REFUSED:
        return f"Not judged. {REFUSED[error.code]}"
    return judges._refusal(error, "judged")


class JudgeTryState(JudgesState):
    # The newest finished test conversations.
    conversations: list[dict[str, str]] = []
    conversations_read: bool = False
    conversations_failed: bool = False
    conversation: str = ""
    outcome: dict[str, str] = {}
    # The judge and the conversation that `outcome` is about.
    _tried: str = ""
    _try: int = 0

    @rx.var
    def shown(self) -> dict[str, str]:
        """The outcome, while the judge and the conversation are still the ones it is about."""
        now = f"{self.selected} {self.conversation} {self.draft}"
        return dict(self.outcome) if now == self._tried else {}

    @rx.event
    def choose_conversation(self, value: str) -> None:
        self.conversation = value

    @rx.event(background=True)
    async def read_conversations(self) -> None:
        async with self:
            session = self.router.session
        try:
            state = judges._app_state()
            actor = judges._actor(state, session, mutation=False)
            async with asyncio.timeout(SECONDS):
                found = [
                    {
                        "value": f"{choice.run}-{choice.item}",
                        "label": f"Run {choice.run} · {choice.name} · "
                        f"conversation {choice.item + 1}",
                    }
                    for choice in await state.judging.conversations(actor)
                ]
        except Exception:
            found = None
        async with self:
            self.conversations_read = True
            self.conversations_failed = found is None
            self.conversations = found or []
            values = [choice["value"] for choice in self.conversations]
            if self.conversation not in values:
                self.conversation = values[0] if values else ""

    # In the background, so that the editor can go on while the judge works.
    @rx.event(background=True)
    async def try_judge(self) -> None:
        async with self:
            if self.shown.get("state") == "judging" or not self.conversation:
                return
            self._tried = f"{self.selected} {self.conversation} {self.draft}"
            self._try += 1
            self.outcome = {"state": "judging"}
            number, session = self._try, self.router.session
            judge, (run, item) = deepcopy(dict(self.draft)), self.conversation.split("-")
        try:
            state = judges._app_state()
            actor = judges._actor(state, session, mutation=True)
            outcome = _said(*await state.judging.attempt(actor, int(run), int(item), judge))
        except Exception as error:
            outcome = {"state": "refused", "reason": _refused(error)}
        async with self:
            if number == self._try:
                self.outcome = outcome
