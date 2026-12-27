"""What the judges say about single turns of the test on the Test Lab page.

The page sends the conversation with a click. It is passed on and never kept here, stored or logged.
"""

import asyncio
from typing import Any, Final, TypedDict

import reflex as rx

from management_app.models.evaluation import EvaluationRefused
from management_app.models.judging import Finding
from management_app.services.evaluation import Actor
from management_app.services.turn_judging import AgentTools, JudgeNoLongerFits, TurnJudging
from management_app.state.evaluation_page import actor_of, app_state
from management_app.state.judge_try import CAUSES, REFUSED, RESULTS
from management_app.state.test_session import TestSessionState

MAX_JUDGED: Final = 20
SECONDS: Final = 10
# How often running judges look whether anyone may still see their results.
CHECK_SECONDS: Final = 1

TURN_CAUSES = CAUSES | {
    "trace_gone": "This judge reads the steps of the turn, and its timing isn't available.",
    "trace_shortened": "This judge reads the steps of the turn, and its timing is cut off.",
}
TURN_REFUSED = REFUSED | {
    "not_found": "This isn't one of your latest tests. Start a new session.",
    "invalid": "This turn can't be judged.",
}
NO_ANSWER = "This turn has no answer to judge."
JUDGED = "This turn is judged."
NO_LONGER = "This judge isn't asked any more."
ENOUGH = f"You can judge {MAX_JUDGED} turns in a session. Start a new session to judge more."


class Row(TypedDict):
    id: str
    name: str
    # "running", "error" or the outcome of the judge.
    state: str
    result: str
    reason: str
    passed: bool


def _running(judge_id: str, name: str) -> Row:
    return Row(id=judge_id, name=name, state="running", result="Judging…", reason="", passed=False)


def _refused(error: BaseException) -> str:
    if isinstance(error, JudgeNoLongerFits):
        return NO_LONGER
    code = error.code if isinstance(error, EvaluationRefused) else "unavailable"
    return TURN_REFUSED.get(code, REFUSED["unavailable"])


def _ended(row: Row, found: Finding | BaseException) -> Row:
    ended = row.copy()
    if isinstance(found, Finding) and found.reason is not None:
        ended["state"] = found.outcome
        ended["result"] = RESULTS.get(found.outcome, f"{found.score} of 5")
        ended["reason"] = found.reason
        ended["passed"] = found.outcome == "pass" or (found.score or 0) >= 4
        return ended
    ended["state"], ended["result"] = "error", RESULTS["error"]
    if isinstance(found, Finding):
        ended["reason"] = TURN_CAUSES[found.cause or "refused"]
    else:
        ended["reason"] = _refused(found)
    return ended


def summary_of(rows: list[Row]) -> str:
    """An error counts neither as passed nor as failed."""
    errors = sum(row["state"] == "error" for row in rows)
    judged = [row for row in rows if row["state"] not in {"error", "running"}]
    parts = [f"{sum(row['passed'] for row in judged)} of {len(judged)} passed"] if judged else []
    if errors:
        parts.append(f"{errors} error" + ("" if errors == 1 else "s"))
    return " · ".join(parts)


class TurnJudgingState(TestSessionState):
    # Only editors have the section, and only where judges can be asked.
    offered: bool = False
    turn: int = 0
    answered: bool = False
    # No judge fits the running or ended test.
    unfit: bool = False
    # The start and the end of judging, for a screen reader.
    announced: str = ""
    # Everything below is about this session.
    _judged_session: str = ""
    _results: dict[int, list[Row]] = {}
    # Turns whose click isn't accepted yet, and why the last click on a turn wasn't.
    _starting: list[int] = []
    _notices: dict[int, str] = {}
    _checked: bool = False
    # Late results for an earlier visit or session change nothing.
    _visit: int = 0

    def _session(self) -> str:
        return self.metadata.get("sessionId") or ""

    def _forget(self) -> None:
        self._visit += 1
        self._judged_session = self._session()
        self._results, self._starting, self._notices = {}, [], {}
        self._checked = self.unfit = False
        self.announced = ""

    def _follow_session(self) -> str:
        if self._session() != self._judged_session:
            self._forget()
        return self._judged_session

    def _current(self) -> bool:
        return self._session() == self._judged_session != ""

    def _at_limit(self) -> bool:
        return len(self._results.keys() | self._starting) >= MAX_JUDGED

    def _allowed(self, session: Any) -> tuple[TurnJudging, Actor]:
        """The service and the editor, who has to be allowed to test; checked at every step."""
        state = app_state()
        service = getattr(state, "turn_judging", None)
        if not self._lab().editor(session.session_id, session.client_token) or service is None:
            raise EvaluationRefused("forbidden")
        return service, actor_of(state, session, mutation=True)

    def _tested_agents(self) -> tuple[AgentTools, ...]:
        """The agents of the tested version, if they were read for this session."""
        own = self._run if self._run_session == self._session() else None
        return own.assigned if own is not None else ()

    @rx.var
    def rows(self) -> list[Row]:
        return list(self._results.get(self.turn, [])) if self._current() else []

    @rx.var
    def summary(self) -> str:
        return summary_of(self.rows)

    @rx.var
    def judging(self) -> bool:
        starting = self._current() and self.turn in self._starting
        return starting or any(row["state"] == "running" for row in self.rows)

    @rx.var
    def notice(self) -> str:
        return self._notices.get(self.turn, "") if self._current() else ""

    @rx.var
    def off(self) -> str:
        """Why the button is off, or nothing."""
        if self.judging:
            return "Judging…"
        if self.rows:
            return JUDGED
        if not self.answered:
            return NO_ANSWER
        if self._current() and self._at_limit():
            return ENOUGH
        return ""

    @rx.event
    def enter_judging(self) -> None:
        self._forget()
        self.turn, self.answered = 0, False
        try:
            self._allowed(self.router.session)
            self.offered = True
        except Exception:
            self.offered = False

    # In the background, so that reading the judges can't hold up the test.
    @rx.event(background=True)
    async def select_turn(self, turn: int, answered: bool) -> None:
        async with self:
            self.turn, self.answered = turn, answered
            session_id = self._follow_session()
            if not turn:
                # The conversation is gone from the page, or the page was left.
                self._forget()
                return
            # Without a fitting judge look again, because one can be added in the meantime.
            if not self.offered or (self._checked and not self.unfit):
                return
            self._checked = True
            visit, session = self._visit, self.router.session
        try:
            async with asyncio.timeout(SECONDS):
                service, actor = self._allowed(session)
                found = await service.fitting(actor, session_id)
        except Exception:
            # A click says why.
            found = None
        async with self:
            if visit == self._visit:
                self._checked, self.unfit = found is not None, found == []

    # The exact types let the event guard refuse a malformed event before Reflex logs its text.
    @rx.event(background=True)
    async def judge_turn(
        self, turn: int, judge: str, transcript: list[list[str]], timing: str
    ) -> None:
        """Ask all fitting judges about the last turn of `transcript`, or one of them again."""
        async with self:
            session_id = self._follow_session()
            rows = self._results.get(turn, [])
            again = any(row["id"] == judge and row["state"] == "error" for row in rows)
            if turn in self._starting or (not again if judge else rows or self._at_limit()):
                return
            self._starting.append(turn)
            self._notices.pop(turn, None)
            visit, session = self._visit, self.router.session
            agents = self._tested_agents()
        try:
            service, actor = self._allowed(session)
        except Exception:
            return await self._lost(visit)
        judges: list[tuple[str, str]] = []
        notice = ""
        try:
            if len(transcript) < 2 or not all(transcript[1:]) or len(transcript[-1]) < 2:
                raise EvaluationRefused("invalid")
            async with asyncio.timeout(SECONDS):
                judges = await service.fitting(actor, session_id)
            if judge:
                judges = [found for found in judges if found[0] == judge]
                notice = "" if judges else NO_LONGER
            if judges:
                service.count(actor, session_id)
        except Exception as error:
            judges, notice = [], _refused(error)
        async with self:
            if not self._kept(visit):
                return
            self._starting.remove(turn)
            if notice:
                self._notices[turn] = notice
            if not judges:
                self.unfit = self.unfit or not (judge or notice)
                return
            started = {name: _running(name, label) for name, label in judges}
            self._results[turn] = [
                started.get(row["id"], row) for row in self._results.get(turn, [])
            ] or list(started.values())
            self.announced = f"Judging turn {turn}."
        asked = {
            asyncio.create_task(
                service.ask(actor, session_id, judge_id, transcript, timing, agents)
            ): judge_id
            for judge_id, _ in judges
        }
        try:
            while asked:
                done, _ = await asyncio.wait(
                    asked, timeout=CHECK_SECONDS, return_when=asyncio.FIRST_COMPLETED
                )
                found = {asked.pop(task): task.exception() or task.result() for task in done}
                try:
                    self._allowed(session)
                except Exception:
                    return await self._lost(visit)
                async with self:
                    if not self._kept(visit):
                        return
                    if not found:
                        continue
                    ended = [
                        _ended(row, found[row["id"]]) if row["id"] in found else row
                        for row in self._results[turn]
                    ]
                    self._results[turn] = ended
                    if not any(row["state"] == "running" for row in ended):
                        self.announced = f"Turn {turn} is judged: {summary_of(ended)}."
        finally:
            for task in asked:
                task.cancel()
            await asyncio.gather(*asked, return_exceptions=True)

    def _kept(self, visit: int) -> bool:
        """Whether the page still shows the session that was judged."""
        return visit == self._visit and self._current()

    async def _lost(self, visit: int) -> None:
        """Who lost access sees nothing any more."""
        async with self:
            if visit == self._visit:
                self._forget()
                self.offered = False
