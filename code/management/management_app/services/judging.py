"""Score the finished conversations of evaluation runs with judges.

The app decides whether a judge fits and what it may see. The runtime answers, because only it has
the model and the handovers and tool calls of a conversation. A result names a cause, and neither
conversation text nor a reason is ever logged.
"""

import asyncio
import hashlib
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator, Sequence
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from typing import Any, Final, Protocol

from management_app.adapters.judge_client import WAITING, JudgeClient, JudgeFailed
from management_app.models.configuration import RevisionDamaged
from management_app.models.evaluation import (
    Caller,
    Content,
    Dataset,
    EvaluationDamaged,
    EvaluationRefused,
    HandoverJudge,
    Kind,
    ReadingJudge,
    SpeechJudge,
    ToolUseJudge,
    TurnTakingJudge,
)
from management_app.models.evaluation_runs import (
    CallerItem,
    JudgeRef,
    Message,
    Run,
    RunFigures,
    RunItem,
    as_spoken,
)
from management_app.models.judging import CaseRef, Finding, Result, misfit
from management_app.services.agent_sound import Key
from management_app.services.answer_times import answers_of
from management_app.services.evaluation import Actor
from management_app.services.evaluation_runs import IDLE_SECONDS, EvaluationRuns, is_call
from management_app.services.evaluation_talk import pause_seconds
from management_app.services.run_figures import figures
from management_app.services.run_reading import latest_of
from management_app.services.turn_taking import taken

# People keep the runtime's capacity.
PLACES: Final = 2
# After this long without any answer, open results become errors.
OUTAGE_SECONDS: Final = 60 * 60
CHOICES: Final = 50
TRIES_PER_MINUTE: Final = 10
# Two answers of 30 seconds and the way there.
TRY_SECONDS: Final = 65
# Who a judge's request names when no simulated caller held the conversation.
PERSON: Final = "evaluation-1"

Ask = Callable[[dict[str, Any]], Awaitable[Finding]]


class Subject(Protocol):
    """What a judge is asked about."""

    def request(self, judge: ReadingJudge) -> dict[str, Any] | Finding: ...


@dataclass(frozen=True, slots=True, repr=False)
class Talk:
    """A finished conversation with what was expected of it and the revision that was tested."""

    scenario: str
    expected_outcome: str
    expected_agent: str | None
    # What the caller said, with the agents' messages by turn. Turn 0 is the greeting.
    turns: list[str]
    texts: dict[int, list[str]]
    agents: list[dict[str, Any]]
    # Whether a simulated caller held it.
    caller: bool = False
    spoken: bool = False
    # The parts of a call with their times.
    parts: Sequence[Message] = ()

    def request(self, judge: ReadingJudge) -> dict[str, Any] | Finding:
        """What the runtime gets to see for this judge, or why the judge doesn't fit."""
        if cause := misfit(judge, caller=self.caller, spoken=self.spoken):
            return Finding(outcome="not_applicable", cause=cause)
        if isinstance(judge, TurnTakingJudge):
            return taken(judge, self.parts)
        request: dict[str, Any] = {"kind": judge.type, "turns": len(self.turns)}
        if isinstance(judge, HandoverJudge):
            expected = self.expected_agent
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
                ({"caller": self.turns[turn - 1]} if turn else {})
                | {"assistant": self.texts.get(turn, [])}
                for turn in range(len(self.turns) + 1)
            ]
        if "trace" in judge.reads:
            request["agents"] = self.agents
        if "case" in judge.reads:
            request["case"] = {
                "scenario": self.scenario,
                "expectedOutcome": self.expected_outcome,
            } | ({"expectedAgent": self.expected_agent} if self.expected_agent else {})
        return request


@dataclass(frozen=True, slots=True)
class Choice:
    """A finished conversation that a judge can be tried on."""

    run: int
    item: int
    name: str


class ModelPlaces:
    """The requests that may run at once. Background work waits while a try waits."""

    def __init__(self) -> None:
        self._free, self._tries, self._changed = PLACES, 0, asyncio.Event()

    def _wake(self) -> None:
        changed, self._changed = self._changed, asyncio.Event()
        changed.set()

    @asynccontextmanager
    async def taken(self, *, trying: bool) -> AsyncIterator[None]:
        self._tries += trying
        try:
            while not self._free or (self._tries and not trying):
                await self._changed.wait()
            self._free -= 1
        finally:
            self._tries -= trying
            self._wake()
        try:
            yield
        finally:
            self._free += 1
            self._wake()


def agents_of(revision: dict[str, Any]) -> list[dict[str, Any]]:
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


async def until_stored[Found](operation: Callable[[], Awaitable[Found]]) -> Found:
    """Try again until the storage answers. A damaged document is an answer."""
    pauses = pause_seconds()
    while True:
        try:
            return await operation()
        except EvaluationDamaged:
            raise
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
        checked: Callable[[Kind, object], Content],
    ) -> None:
        self.runs, self._client, self._read_revision = runs, client, read_revision
        self._checked, self.places = checked, ModelPlaces()
        # The speech model hears one call at a time, beside the requests of the other judges.
        self._listening = asyncio.Lock()
        # When each editor started the tries of the last minute.
        self._tries: dict[str, list[float]] = {}
        # When the runtime stopped answering the background work.
        self._outage: float | None = None

    async def results(self, actor: Actor, number: int, item: int) -> list[Result]:
        """The results of one conversation."""
        run = await self.runs.run(actor, number)
        if not 0 <= item < len(run.items):
            raise EvaluationRefused("not_found")
        return await self.runs.store.results(number, item)

    async def conversations(self, actor: Actor) -> list[Choice]:
        """The newest finished conversations, the one that ended last first."""
        self.require_editor(actor)
        names: dict[tuple[str, int], list[str]] = {}
        found: list[tuple[datetime, Choice]] = []
        skipping = partial(self.runs.logged, "evaluation.judging")
        # Runs are worked off one after the other, so a run that isn't read has only older ones.
        parsing = partial(skipping, ValueError)
        for info in await self.runs.store.runs(parsing, reader=actor.key, with_datasets=True):
            stored = None
            with skipping(EvaluationDamaged):
                stored = await self.runs.store.run(info.number) if info.counts.finished else None
            for item in stored[0].items if stored else []:
                if (
                    isinstance(item, CallerItem)
                    or item.state != "finished"
                    or item.ended_at is None
                ):
                    continue
                key = item.dataset_id, item.dataset_version
                if key not in names:
                    content = await self._version(*key)
                    cases = content.cases if isinstance(content, Dataset) else []
                    names[key] = [case.name for case in cases]
                if item.case < len(names[key]):
                    choice = Choice(info.number, item.position, names[key][item.case])
                    found.append((item.ended_at, choice))
            if len(found) >= CHOICES:
                break
        found.sort(key=lambda pair: (pair[0], pair[1].run, pair[1].item), reverse=True)
        return [choice for _, choice in found[:CHOICES]]

    async def attempt(
        self, actor: Actor, number: int, position: int, content: object
    ) -> tuple[Finding, float]:
        """What this judge says about a conversation, and the seconds it took. Stores nothing."""
        self.require_editor(actor)
        judge = self._checked("judge", content)
        began = asyncio.get_running_loop().time()
        self.count_try(actor)
        with self._explained():
            async with asyncio.timeout(TRY_SECONDS):
                run = await self.runs.found(actor, number)
                items = run.items
                if (
                    not 0 <= position < len(items)
                    or isinstance(items[position], CallerItem)
                    or items[position].state != "finished"
                ):
                    raise EvaluationRefused("not_found")
                item = items[position]
                talk = await self.conversation(run, item)
                finding = await self._find(judge, talk, partial(self._ask, item, trying=True))
        return finding, asyncio.get_running_loop().time() - began

    async def try_on(self, judge: Content, subject: Subject, conversation_id: str) -> Finding:
        """What this judge says about something that no run has. The caller counts the try."""
        ask = partial(self._send, actor_id=PERSON, conversation_id=conversation_id, trying=True)
        return await self._find(judge, subject, ask)

    @asynccontextmanager
    async def one_try(self) -> AsyncIterator[None]:
        """The time that a try has, and why it ended without an answer."""
        with self._explained():
            async with asyncio.timeout(TRY_SECONDS):
                yield

    @staticmethod
    @contextmanager
    def _explained() -> Iterator[None]:
        """Turns a failed or late answer into the refusal that the page explains."""
        try:
            yield
        except TimeoutError:
            raise EvaluationRefused("time_limit") from None
        except JudgeFailed as failure:
            full = failure.code == "capacity_unavailable"
            raise EvaluationRefused("busy" if full else "unavailable") from None

    def count_try(self, actor: Actor) -> None:
        now, editor = asyncio.get_running_loop().time(), actor.key
        recent = {key: [at for at in times if now - at < 60] for key, times in self._tries.items()}
        self._tries = {key: times for key, times in recent.items() if times}
        times = self._tries.setdefault(editor, [])
        if len(times) >= TRIES_PER_MINUTE:
            raise EvaluationRefused("limit_reached")
        times.append(now)

    @staticmethod
    def require_editor(actor: Actor) -> None:
        if not actor.editor:
            raise EvaluationRefused("forbidden")

    async def _version(self, item_id: str, number: int) -> Content | None:
        """The content of a judge or dataset version; None when it is gone or damaged."""
        try:
            version = await self.runs.datasets.version(item_id, number)
        except EvaluationDamaged:
            return None
        return version.content if version else None

    async def conversation(self, run: Run, item: RunItem | CallerItem) -> Talk | None:
        """What a judge can read of a finished conversation; None if a part is lost or damaged."""
        if isinstance(item, CallerItem):
            tested = await self._version(item.simulated_caller.id, item.simulated_caller.version)
        else:
            tested = await self._version(item.dataset_id, item.dataset_version)
        agents = await self._agents(run)
        if agents is None:
            return None
        try:
            if isinstance(item, CallerItem) and isinstance(tested, Caller):
                return await self._simulated(run.number, item, tested, agents)
            if isinstance(item, RunItem) and isinstance(tested, Dataset):
                answers = await self.runs.store.answers(run.number, item.position)
                case = tested.cases[item.case]
                return Talk(
                    case.scenario,
                    case.expected_outcome,
                    case.expected_agent,
                    case.turns,
                    {answer.turn: answer.texts for answer in answers},
                    agents,
                )
        except EvaluationDamaged:
            pass
        return None

    async def _agents(self, run: Run) -> list[dict[str, Any]] | None:
        """The agents and tools that the run tested; None when its version is gone or damaged."""
        if run.draft is not None:
            return [agent.model_dump(exclude={"role"}) for agent in run.draft.agents]
        try:
            revision = await self._read_revision(run.revision_id)
        except RevisionDamaged:
            return None
        except RuntimeError:
            raise EvaluationRefused("unavailable") from None
        return None if revision is None else agents_of(revision)

    async def _simulated(
        self, number: int, item: CallerItem, caller: Caller, agents: list[dict[str, Any]]
    ) -> Talk:
        """A caller's conversation, whose success criteria say what was expected of it.

        The last message of the caller can lack an answer. The runtime knows no such turn, so the
        judges don't get the message. In a call, an earlier turn can lack its answer or its words.
        It stays, because a caller who gets no answer is something to judge.
        """
        said: dict[int, list[str]] = {}
        texts: dict[int, list[str]] = {}
        spoken = item.channel == "voice"
        messages = await self.runs.store.messages(number, item.position)
        for message in as_spoken(messages) if spoken else messages:
            by_turn = said if message.speaker == "caller" else texts
            by_turn.setdefault(message.turn, []).append(message.text)
        if spoken:
            last = max([0, *said, *texts])
            turns = list(range(1, last + (last in texts)))
        else:
            turns = [turn for turn in sorted(said) if turn in texts]
        return Talk(
            caller.summary,
            "\n".join(caller.success_criteria),
            None,
            [" ".join(said.get(turn, [])) for turn in turns],
            texts,
            agents,
            caller=True,
            spoken=spoken,
            parts=messages if spoken else (),
        )

    async def score(
        self, run: Run, item: RunItem | CallerItem, talk: Talk | None, ref: JudgeRef
    ) -> Result:
        """The result of one remembered judge. It waits while the runtime is full or away."""
        judge = await until_stored(partial(self._version, ref.id, ref.version))
        if isinstance(judge, SpeechJudge):
            finding = await self._heard((run.number, item.position), item, talk, judge)
        else:
            finding = await self._find(judge, talk, partial(self._patiently, item))
        tested: dict[str, Any] = (
            {"simulated_caller": item.simulated_caller}
            if isinstance(item, CallerItem)
            else {
                "case": CaseRef(
                    dataset_id=item.dataset_id,
                    dataset_version=item.dataset_version,
                    position=item.case,
                )
            }
        )
        return Result(
            **finding.model_dump(),
            **tested,
            run=run.number,
            item=item.position,
            judge=ref,
            revision_id=run.revision_id,
            revision_number=run.revision_number,
            at=self.runs.clock(),
        )

    @staticmethod
    async def _find(judge: Content | None, talk: Subject | None, ask: Ask) -> Finding:
        """Ask once more after an unusable answer, then give up."""
        if talk is None or not isinstance(judge, ReadingJudge):
            return Finding(outcome="error", cause="refused")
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

    async def _heard(
        self, key: Key, item: RunItem | CallerItem, talk: Talk | None, judge: SpeechJudge
    ) -> Finding:
        """How the agent sounds in a call, asked for as long as its sound waits."""
        if talk is None or item.caller is None or item.conversation_id is None:
            return Finding(outcome="error", cause="refused")
        if cause := misfit(judge, caller=talk.caller, spoken=talk.spoken):
            return Finding(outcome="not_applicable", cause=cause)
        listen = partial(
            self._client.listen,
            judge.rubric,
            len(talk.turns),
            actor_id=item.caller,
            conversation_id=item.conversation_id,
        )
        pauses, unusable = pause_seconds(), 0
        while unusable < 2:
            async with self._listening:
                found = await self._listened(key, listen)
            if isinstance(found, Finding):
                return found
            if found in WAITING:
                await asyncio.sleep(next(pauses))
            elif found == "unusable_answer":
                unusable += 1
            else:
                return Finding.model_validate({"outcome": "error", "cause": found})
        return Finding(outcome="error", cause="no_usable_answer")

    async def _listened(
        self, key: Key, listen: Callable[[bytearray], Awaitable[Finding]]
    ) -> Finding | str:
        """One try, or why it failed. Only this holds the sound, so no pause keeps it."""
        with self.runs.sounds.used(key) as sound:
            if sound is None:
                return Finding(outcome="error", cause="sound_gone")
            if isinstance(sound, str):
                return Finding(outcome="not_applicable", cause=sound)
            try:
                return await listen(sound)
            except JudgeFailed as failure:
                return failure.code

    async def _ask(
        self, item: RunItem | CallerItem, request: dict[str, Any], *, trying: bool = False
    ) -> Finding:
        if item.caller is None or item.conversation_id is None:
            raise JudgeFailed("refused")
        return await self._send(
            request, actor_id=item.caller, conversation_id=item.conversation_id, trying=trying
        )

    async def _send(
        self, request: dict[str, Any], *, actor_id: str, conversation_id: str, trying: bool
    ) -> Finding:
        async with self.places.taken(trying=trying):
            return await self._client.judge(
                request, actor_id=actor_id, conversation_id=conversation_id
            )

    async def _patiently(self, item: RunItem | CallerItem, request: dict[str, Any]) -> Finding:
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
            with self._runs.logged("evaluation.judging"):
                for number in await until_stored(self._runs.store.unjudged):
                    # A run that fails is tried again in the next pass; the others go on.
                    with self._runs.logged("evaluation.judging"):
                        worked |= await self._judge(number)
            if not worked:
                await asyncio.sleep(IDLE_SECONDS)

    async def _judge(self, number: int) -> bool:
        """Score what has finished by now; False when there was nothing to do."""
        found = await until_stored(partial(self._runs.store.run, number))
        if found is None:
            return False
        run = found[0]
        if run.judged_at is not None:
            return False
        finished = [item for item in run.items if item.state == "finished"]
        missing = [item for item in finished if (number, item.position) not in self._done]
        waiting = iter(missing)
        async with asyncio.TaskGroup() as workers:
            for _ in range(PLACES):
                workers.create_task(self._worker(run, waiting))
        if run.ended_at is None:
            return bool(missing)

        kept = await self._figures(run)

        def judged(current: Run) -> Run:
            # Two instances overlap during a deployment. The first one decides.
            if current.judged_at is not None:
                return current
            return current.changed(judged_at=self._runs.clock(), figures=kept)

        async def store() -> Run:
            async with self._runs.changes:
                return await self._runs.store.change(number, judged)

        scored = await until_stored(store)
        # A stopped run was told about when it stopped.
        if scored.state == "finished":
            await self._runs.tell(scored)
        self._done = {key for key in self._done if key[0] != number}
        self._runs.log(
            "evaluation.judged",
            run=number,
            conversations=len(finished),
            judges=len({judge.id for item in run.items for judge in run.judges_of(item)}),
        )
        return True

    async def _figures(self, run: Run) -> RunFigures | None:
        """The numbers of a finished Quality run that has all its results. Damage leaves none."""
        if not run.quality or run.state != "finished":
            return None
        store, scored = self._runs.store, run.changed(judged_at=self._runs.clock())
        talked = [
            item
            for item in run.items
            if isinstance(item, CallerItem) and is_call(item) and item.state == "finished"
        ]
        try:
            latest = await until_stored(partial(latest_of, self._runs, scored, None))
            calls = [
                await until_stored(partial(store.messages, run.number, item.position))
                for item in talked
            ]
        except EvaluationDamaged:
            return None
        if latest.summary is None:
            return None
        return figures(latest.summary.share, calls, answers_of(talked))

    async def _worker(self, run: Run, waiting: Iterator[RunItem | CallerItem]) -> None:
        for item in waiting:
            store = self._runs.store
            results = await until_stored(partial(store.results, run.number, item.position))
            known = {result.judge.id for result in results}
            missing = [ref for ref in run.judges_of(item) if ref.id not in known]
            if missing:
                talk = await until_stored(partial(self._judging.conversation, run, item))
                for ref in missing:
                    result = await self._judging.score(run, item, talk, ref)
                    await until_stored(partial(store.add_result, result))
            self._runs.sounds.drop((run.number, item.position))
            self._done.add((run.number, item.position))
