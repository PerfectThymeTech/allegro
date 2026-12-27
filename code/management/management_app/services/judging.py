"""Score the finished conversations of evaluation runs with judges.

The app decides whether a judge fits and what it may see. The runtime answers, because only it has
the model and the handovers and tool calls of a conversation. A result names a cause, and neither
conversation text nor a reason is ever logged.
"""

import asyncio
import hashlib
import logging
from collections.abc import Awaitable, Callable, Iterator
from dataclasses import dataclass
from functools import partial
from typing import Any, Final

from management_app.adapters.judge_client import WAITING, JudgeClient, JudgeFailed
from management_app.models.evaluation import (
    Case,
    Dataset,
    EvaluationRefused,
    HandoverJudge,
    Judge,
    ModelJudge,
    ToolUseJudge,
)
from management_app.models.evaluation_runs import JudgeRef, Run, RunItem
from management_app.models.judging import CaseRef, Finding, Result
from management_app.services.evaluation import Actor
from management_app.services.evaluation_runs import IDLE_SECONDS, EvaluationRuns, pause_seconds

# People keep the runtime's capacity.
PLACES: Final = 2
# After this long without any answer, open results become errors.
OUTAGE_SECONDS: Final = 60 * 60

Ask = Callable[[dict[str, Any]], Awaitable[Finding]]


@dataclass(frozen=True, slots=True, repr=False)
class Talk:
    """A finished conversation with its case and the revision that was tested."""

    case: Case
    texts: dict[int, list[str]]
    agents: list[dict[str, Any]]

    def request(self, judge: Judge) -> dict[str, Any] | Finding:
        """What the runtime gets to see for this judge, or why the judge doesn't fit."""
        # Conversations of runs are text conversations.
        if judge.channels == "voice":
            return Finding(outcome="not_applicable", cause="channel")
        request: dict[str, Any] = {"kind": judge.type, "turns": len(self.case.turns)}
        if isinstance(judge, HandoverJudge):
            expected = self.case.expected_agent
            if expected is None:
                return Finding(outcome="not_applicable", cause="no_expected_agent")
            found = [agent["id"] for agent in self.agents if agent["name"] == expected]
            return request | {
                "expectedAgentId": found[0] if found else None,
                "maxHandovers": judge.max_handovers,
            }
        if isinstance(judge, ToolUseJudge):
            return request | {"agents": self.agents, "failedCallsFail": judge.failed_calls_fail}
        request |= {"scale": judge.scale, "rubric": judge.rubric, "reads": judge.reads}
        if "transcript" in judge.reads:
            request["transcript"] = [
                ({"caller": self.case.turns[turn - 1]} if turn else {})
                | {"assistant": self.texts.get(turn, [])}
                for turn in range(len(self.case.turns) + 1)
            ]
        if "trace" in judge.reads:
            request["agents"] = self.agents
        if "case" in judge.reads:
            request["case"] = {
                "scenario": self.case.scenario,
                "expectedOutcome": self.case.expected_outcome,
            } | ({"expectedAgent": self.case.expected_agent} if self.case.expected_agent else {})
        return request


def _agents(revision: dict[str, Any]) -> list[dict[str, Any]]:
    """The agents of a revision with the read-only tools that are assigned to them."""
    names = {
        tool["toolId"]: tool["name"] for tool in revision["tools"] if tool["effect"] == "read_only"
    }
    return [
        {
            "id": agent["agentId"],
            "name": agent["name"],
            "tools": [
                {
                    # The name under which the runtime offers the action to its model.
                    "name": "public_"
                    + hashlib.sha256(f"{grant['toolId']}:{action}".encode()).hexdigest()[:32],
                    "label": f"{names[grant['toolId']]}: {action}",
                }
                for grant in agent["capabilityAssignments"]
                if grant["toolId"] in names
                for action in grant["permittedActionNames"]
            ],
        }
        for agent in revision["agents"]
    ]


async def _stored[Found](operation: Callable[[], Awaitable[Found]]) -> Found:
    """Try again until the storage answers."""
    pauses = pause_seconds()
    while True:
        try:
            return await operation()
        except EvaluationRefused as refusal:
            if refusal.code != "unavailable":
                raise
        await asyncio.sleep(next(pauses))


class Judging:
    def __init__(
        self,
        runs: EvaluationRuns,
        client: JudgeClient,
        read_revision: Callable[[str], Awaitable[dict[str, Any] | None]],
    ) -> None:
        self.runs, self._client, self._read_revision = runs, client, read_revision
        self._places = asyncio.Semaphore(PLACES)
        # When the runtime stopped answering the background work.
        self._outage: float | None = None

    async def results(self, actor: Actor, number: int, item: int) -> list[Result]:
        """The results of one conversation."""
        run = await self.runs.run(actor, number)
        if not 0 <= item < len(run.items):
            raise EvaluationRefused("not_found")
        return await self.runs.store.results(number, item)

    async def conversation(self, run: Run, item: RunItem) -> Talk | None:
        """What a judge can read about a finished conversation; None when a part is gone."""
        version = await self.runs.datasets.version(item.dataset_id, item.dataset_version)
        try:
            revision = await self._read_revision(run.revision_id)
        except RuntimeError:
            raise EvaluationRefused("unavailable") from None
        if version is None or not isinstance(version.content, Dataset) or revision is None:
            return None
        answers = await self.runs.store.answers(run.number, item.position)
        return Talk(
            version.content.cases[item.case],
            {answer.turn: answer.texts for answer in answers},
            _agents(revision),
        )

    async def score(self, run: Run, item: RunItem, talk: Talk | None, ref: JudgeRef) -> Result:
        """The result of one remembered judge. It waits while the runtime is full or away."""
        version = await _stored(partial(self.runs.datasets.version, ref.id, ref.version))
        judge = version.content if version else None
        if talk is None or not isinstance(judge, ModelJudge | HandoverJudge | ToolUseJudge):
            finding = Finding(outcome="error", cause="refused")
        else:
            finding = await self._find(judge, talk, partial(self._patiently, item))
        return Result(
            **finding.model_dump(),
            run=run.number,
            item=item.position,
            judge=ref,
            case=CaseRef(
                dataset_id=item.dataset_id,
                dataset_version=item.dataset_version,
                position=item.case,
            ),
            revision_id=run.revision_id,
            revision_number=run.revision_number,
            at=self.runs.clock(),
        )

    @staticmethod
    async def _find(judge: Judge, talk: Talk, ask: Ask) -> Finding:
        """Ask once more after an unusable answer, then give up."""
        request = talk.request(judge)
        if isinstance(request, Finding):
            return request
        for _ in range(2):
            try:
                return await ask(request)
            except JudgeFailed as failure:
                if failure.code in WAITING:
                    raise
                if failure.code != "unusable_answer":
                    return Finding.model_validate({"outcome": "error", "cause": failure.code})
        return Finding(outcome="error", cause="no_usable_answer")

    async def _ask(self, item: RunItem, request: dict[str, Any]) -> Finding:
        if item.caller is None or item.conversation_id is None:
            raise JudgeFailed("refused")
        async with self._places:
            return await self._client.judge(
                request, actor_id=item.caller, conversation_id=item.conversation_id
            )

    async def _patiently(self, item: RunItem, request: dict[str, Any]) -> Finding:
        """Being full or away is no answer. After an hour of it, each result gets one attempt."""
        loop, pauses = asyncio.get_running_loop(), pause_seconds()
        while True:
            try:
                finding = await self._ask(item, request)
            except JudgeFailed as failure:
                if failure.code not in WAITING:
                    self._outage = None
                    raise
            else:
                self._outage = None
                return finding
            if self._outage is None:
                self._outage = loop.time()
            if loop.time() - self._outage >= OUTAGE_SECONDS:
                raise JudgeFailed("unavailable")
            await asyncio.sleep(next(pauses))


class JudgingTask:
    """Makes the missing results of all runs, the oldest first. The stored runs are the queue."""

    def __init__(self, judging: Judging) -> None:
        self._judging, self._runs = judging, judging.runs
        # Conversations that have all their results, by run and position.
        self._done: set[tuple[int, int]] = set()

    async def run(self) -> None:
        """Work until cancelled. A call that is cut off is made again after the next start."""
        while True:
            worked = False
            try:
                for number in await _stored(self._runs.store.unjudged):
                    worked |= await self._judge(number)
            except Exception as error:
                # The text of an error can hold content, so only its type is logged.
                self._runs.log("evaluation.judging", logging.ERROR, error=type(error).__name__)
            if not worked:
                await asyncio.sleep(IDLE_SECONDS)

    async def _judge(self, number: int) -> bool:
        """Score what has finished by now; False when there was nothing to do."""
        found = await _stored(partial(self._runs.store.run, number))
        if found is None:
            return False
        run = found[0]
        finished = [item for item in run.items if item.state == "finished"]
        missing = [item for item in finished if (number, item.position) not in self._done]
        waiting = iter(missing)
        async with asyncio.TaskGroup() as workers:
            for _ in range(PLACES):
                workers.create_task(self._worker(run, waiting))
        if run.ended_at is None:
            return bool(missing)

        def judged(current: Run) -> Run:
            return current.changed(judged_at=self._runs.clock())

        async def store() -> None:
            async with self._runs.changes:
                await self._runs.store.change(number, judged)

        await _stored(store)
        self._done = {key for key in self._done if key[0] != number}
        self._runs.log(
            "evaluation.judged",
            run=number,
            conversations=len(finished),
            judges=len(run.judges or []),
        )
        return True

    async def _worker(self, run: Run, waiting: Iterator[RunItem]) -> None:
        for item in waiting:
            store = self._runs.store
            results = await _stored(partial(store.results, run.number, item.position))
            known = {result.judge.id for result in results}
            missing = [ref for ref in run.judges or [] if ref.id not in known]
            if missing:
                talk = await _stored(partial(self._judging.conversation, run, item))
                for ref in missing:
                    result = await self._judging.score(run, item, talk, ref)
                    await _stored(partial(store.add_result, result))
            self._done.add((run.number, item.position))
