"""Make a simulated caller from the test on the Test Lab page.

The page sends the conversation with a click. It is passed on and never kept here, stored or logged.
"""

from typing import Any, Final

import reflex as rx

from management_app.adapters.judge_client import JudgeFailed
from management_app.models.evaluation import EvaluationRefused
from management_app.services.evaluation import Actor
from management_app.services.session_caller import SessionCaller
from management_app.state.callers import CallersState
from management_app.state.evaluation_page import actor_of, app_state
from management_app.state.judge_try import REFUSED
from management_app.state.test_session import TestSessionState

NO_ANSWER: Final = "This session has no answer yet."
WRITE_REFUSED: Final = {
    "invalid": NO_ANSWER,
    "not_found": "This isn't one of your latest tests. Start a new session.",
    "capacity_unavailable": REFUSED["busy"],
    "time_limit": "It took longer than 30 seconds. Try again.",
    "limit_reached": REFUSED["limit_reached"],
    "too_long": "This conversation is too long to make a caller from it.",
    "unusable_answer": "The model gave no usable answer, also when it was asked again.",
    "unavailable": REFUSED["unavailable"],
}


def _refused(error: Exception) -> str:
    code = error.code if isinstance(error, (EvaluationRefused, JudgeFailed)) else ""
    return WRITE_REFUSED.get(code, WRITE_REFUSED["unavailable"])


class SessionCallerState(TestSessionState):
    # Only editors have the button, and only where the runtime can be asked.
    offered: bool = False
    # The page shows a turn with an answer.
    answered: bool = False
    writing: bool = False
    error: str = ""
    # A late answer for an earlier click, session or visit changes nothing.
    _visit: int = 0

    def _forget(self) -> None:
        self._visit += 1
        self.writing, self.error = False, ""

    def _allowed(self, session: Any) -> tuple[SessionCaller, Actor]:
        """The service and the editor, who has to be allowed to test; checked at every step."""
        state = app_state()
        service = getattr(state, "session_callers", None)
        if not self._lab().editor(session.session_id, session.client_token) or service is None:
            raise EvaluationRefused("forbidden")
        return service, actor_of(state, session, mutation=True)

    @rx.event
    def enter_writing(self) -> None:
        self._forget()
        self.answered = False
        try:
            self._allowed(self.router.session)
            self.offered = True
        except Exception:
            self.offered = False

    @rx.event
    def follow_conversation(self, answered: bool) -> None:
        """Without an answer the conversation is gone from the page, or the page was left."""
        self.answered = answered
        if not answered:
            self._forget()

    # The exact type lets the event guard refuse a malformed event before Reflex logs its text.
    @rx.event(background=True)
    async def write_caller(self, transcript: list[list[str]]) -> Any:
        """Open the form for a new caller with what the model wrote, or say why there is none."""
        async with self:
            if self.writing:
                return None
            self._forget()
            self.writing = True
            visit, session = self._visit, self.router.session
            session_id = self.metadata.get("sessionId") or ""
        content, error = {}, ""
        try:
            service, actor = self._allowed(session)
            content = await service.write(actor, session_id, transcript)
        except Exception as failure:
            error = _refused(failure)
        async with self:
            if visit != self._visit:
                return None
            self.writing = False
            try:
                _, actor = self._allowed(session)
            except Exception:
                # Who lost access sees nothing any more.
                self.offered = False
                return None
            if session_id != (self.metadata.get("sessionId") or ""):
                return None
            self.error = error
            if error:
                return None
            callers = await self.get_state(CallersState)
            return callers.take_written(content, actor.key)
