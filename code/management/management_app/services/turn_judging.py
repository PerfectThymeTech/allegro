"""Judge the last answer of a conversation that an editor holds in Test Lab.

Scoring, its limits and its places are those of `services/judging.py`. The conversation comes from
the open page. Nothing of it is stored or logged.
"""

import asyncio
import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Final

from management_app.models.evaluation import (
    Content,
    EvaluationRefused,
    HandoverJudge,
    JudgeSummary,
    ModelJudgeSummary,
    ReadingJudge,
    ToolUseJudge,
    TurnTakingJudge,
    judge_order,
    judge_summary,
    parse,
)
from management_app.models.judging import Cause, Finding
from management_app.models.test_session import Mode, TurnTiming, valid_turn_timing
from management_app.services.evaluation import Actor, EvaluationService
from management_app.services.judging import PLACES, Judging

MAX_JUDGES: Final = 10
# What the runtime accepts.
MAX_TURNS: Final = 50
MAX_STEPS: Final = 64
SESSIONS_EACH: Final = 20
SESSIONS: Final = 1000

# The id and name of an agent, and the id and name of each read-only tool that is assigned to it.
AgentTools = tuple[str, str, tuple[tuple[str, str], ...]]


class JudgeNoLongerFits(Exception):
    """The judge stopped being eligible before it could be asked."""


def _fits(judge: Content | JudgeSummary, mode: Mode) -> bool:
    channel = "voice" if mode == "speech" else "text"
    return (
        isinstance(judge, (ModelJudgeSummary, HandoverJudge, ToolUseJudge))
        and judge.gate
        and judge.channels in (channel, "both")
        and not judge.needs_case
    )


class OwnSessions:
    """Who started which test, as this process knows it. The page only names a session."""

    def __init__(self) -> None:
        self._sessions: dict[str, tuple[str, Mode]] = {}

    def note(self, session_id: str, person: str, mode: Mode) -> None:
        self._sessions[session_id] = person, mode
        own = [name for name, (owner, _) in self._sessions.items() if owner == person]
        for name in own[:-SESSIONS_EACH]:
            del self._sessions[name]
        if len(self._sessions) > SESSIONS:
            del self._sessions[next(iter(self._sessions))]

    def mode(self, session_id: str, person: str) -> Mode:
        """The refusal is the same for the session of someone else and an unknown one."""
        owner, mode = self._sessions.get(session_id, ("", "text"))
        if owner != person or not owner:
            raise EvaluationRefused("not_found")
        return mode


def _tool(tool_id: str) -> str:
    """A name for the runtime, which takes no free text here."""
    return "tool_" + hashlib.sha256(tool_id.encode()).hexdigest()[:32]


def steps(timing: str, mode: Mode) -> list[dict[str, Any]] | Cause:
    """The tool calls and handovers of a turn, or why they aren't known completely."""
    try:
        value = json.loads(timing)
    except ValueError:
        return "trace_gone"
    if not valid_turn_timing(value, mode):
        return "trace_gone"
    turn = TurnTiming.model_validate(value)
    handovers = [
        {
            "kind": "handover",
            "from": handover.source,
            "to": handover.destination,
            "applied": handover.result == "applied",
        }
        for handover in turn.handovers
    ]
    found: list[dict[str, Any]] = []
    agent = None
    for phase in turn.phases:
        if phase.kind == "agent":
            agent = phase.id
            # The handovers up to the one that brought this agent come first.
            arrived = [step["applied"] and step["to"] == agent for step in handovers]
            if True in arrived:
                count = arrived.index(True) + 1
                found += handovers[:count]
                del handovers[:count]
        elif phase.kind == "tool" and phase.id is not None:
            # Every tool follows its agent, so without one a part is missing.
            if agent is None:
                return "trace_shortened"
            found.append(
                {
                    "kind": "tool",
                    "agentId": agent,
                    "tool": _tool(phase.id),
                    "failed": phase.ok is False,
                }
            )
    found += handovers
    return "trace_shortened" if turn.truncated or len(found) > MAX_STEPS else found


@dataclass(frozen=True, slots=True, repr=False)
class LastTurn:
    """A conversation up to the turn that is judged.

    `texts` has the greeting first, then for each turn the caller's words and the answers.
    """

    texts: list[list[str]]
    steps: list[dict[str, Any]] | Cause
    agents: Sequence[AgentTools]

    def request(self, judge: ReadingJudge) -> dict[str, Any] | Finding:
        """What the runtime gets to see for this judge, or why it can't be asked."""
        if isinstance(judge, HandoverJudge | TurnTakingJudge) or judge.needs_case:
            return Finding(outcome="error", cause="refused")
        last = len(self.texts) - 1
        if last > MAX_TURNS:
            return Finding(outcome="error", cause="too_long")
        request: dict[str, Any] = {"kind": judge.type, "turns": last, "lastTurn": {}}
        if isinstance(judge, ToolUseJudge) or "trace" in judge.reads:
            if not self.agents:
                return Finding(outcome="error", cause="trace_gone")
            if isinstance(self.steps, str):
                return Finding(outcome="error", cause=self.steps)
            request["lastTurn"] = {"steps": self.steps}
            request["agents"] = [
                {
                    "id": agent,
                    "name": name,
                    "tools": [{"name": _tool(tool), "label": label} for tool, label in tools],
                }
                for agent, name, tools in self.agents
            ]
        if isinstance(judge, ToolUseJudge):
            return request | {"failedCallsFail": judge.failed_calls_fail}
        request |= {"scale": judge.scale, "rubric": judge.rubric, "reads": judge.reads}
        if "transcript" in judge.reads:
            greeting, *turns = self.texts
            request["transcript"] = [
                {"assistant": greeting},
                *({"caller": caller, "assistant": answers} for caller, *answers in turns),
            ]
        return request


class TurnJudging:
    def __init__(self, judging: Judging, judges: EvaluationService, sessions: OwnSessions) -> None:
        self._judging, self._judges, self._sessions = judging, judges, sessions
        # A judge's time starts when its turn comes, however many are asked at once.
        self._waiting = asyncio.Semaphore(PLACES)

    async def fitting(self, actor: Actor, session_id: str) -> list[tuple[str, str]]:
        """The ID and name of the judges for a turn of this session, in the order of their page."""
        self._judging.require_editor(actor)
        mode = self._sessions.mode(session_id, actor.key)
        found = []
        for item in await self._judges.items(actor, "judge"):
            judge = judge_summary(item.summary)
            if _fits(judge, mode):
                found.append((item.id, judge.name))
        found.sort(key=lambda item: judge_order(item[1], item[0]))
        return found[:MAX_JUDGES]

    def count(self, actor: Actor, session_id: str) -> None:
        """One click, however many judges it asks."""
        self._judging.require_editor(actor)
        self._sessions.mode(session_id, actor.key)
        self._judging.count_try(actor)

    async def ask(
        self,
        actor: Actor,
        session_id: str,
        judge_id: str,
        texts: list[list[str]],
        timing: str,
        agents: Sequence[AgentTools],
    ) -> Finding:
        """What the current version of a judge says about the last answer."""
        self._judging.require_editor(actor)
        mode = self._sessions.mode(session_id, actor.key)
        async with self._waiting, self._judging.one_try():
            version = await self._judges.read(actor, "judge", judge_id)
            judge = parse("judge", version.content)
            if version.item.archived or not _fits(judge, mode):
                raise JudgeNoLongerFits
            turn = LastTurn(texts, steps(timing, mode), agents)
            finding = await self._judging.try_on(judge, turn, session_id)
        return finding
