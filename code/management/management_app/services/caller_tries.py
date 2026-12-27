"""Tries of simulated callers: a run with one item, which starts at once or not at all."""

import asyncio
from collections.abc import Awaitable, Callable, Coroutine
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import partial
from typing import Any, Final, Literal

from management_app.adapters.judge_client import JudgeClient
from management_app.models.evaluation import Caller, EvaluationRefused
from management_app.models.evaluation_runs import (
    CallerRef,
    CallerTry,
    CallerTurn,
    Counts,
    Message,
    TryItem,
)
from management_app.services.caller_conversation import converse, patiently
from management_app.services.evaluation import Actor
from management_app.services.evaluation_runs import EvaluationRuns
from management_app.services.evaluation_talk import Ended, Talk, Talks, Waits
from management_app.services.judging import ModelPlaces, until_stored

SWEEP_SECONDS: Final = 60
# Ending takes at most this long for stopping the work and again for storing the end.
END_SECONDS: Final = 0.9
# Longer than a greeting takes until it is stored, even a slow one.
START_SECONDS: Final = 60


@dataclass(frozen=True, slots=True)
class Conversation:
    """What a page shows of a try; it names who started it, but not the ID."""

    number: int
    version: int
    revision_number: int
    started_at: datetime
    started_by_name: str
    ended_at: datetime | None
    # `running`, how it ended, `cancelled`, `revision_changed` or `error`.
    result: str
    messages: list[Message] = field(repr=False)
    # The agent that answers next, as far as this instance knows.
    answering: str | None = None


@dataclass(frozen=True, slots=True)
class _Agents:
    names: dict[str, str]
    welcome: str
    closing: frozenset[str]


@dataclass(frozen=True, slots=True)
class _Held:
    """A conversation that this instance holds; `greeted` is done once its greeting is stored."""

    task: asyncio.Task[Literal["busy"] | None]
    greeted: asyncio.Future[None]
    talk: Talk
    agents: _Agents


def _result(run: CallerTry) -> str:
    if run.state == "active":
        return "running"
    if run.state == "finished":
        return run.item.ending or "error"
    return run.reason or "cancelled"


class CallerTries:
    def __init__(
        self,
        runs: EvaluationRuns,
        talks: Talks,
        client: JudgeClient,
        model: ModelPlaces,
        read_revision: Callable[[str], Awaitable[dict[str, Any] | None]],
    ) -> None:
        self._runs, self._store, self._talks = runs, runs.store, talks
        self._client, self._model, self._read_revision = client, model, read_revision
        self._starting = asyncio.Lock()
        # The conversations that this instance holds, and all work that outlives a page.
        self._held: dict[int, _Held] = {}
        self._tasks: set[asyncio.Task[Any]] = set()
        self._began = runs.clock()

    async def start(self, actor: Actor, caller_id: str, version: int) -> int:
        """Start a conversation, or join the running one of this caller, and return its number.

        It has begun once its greeting is stored. If it ends before that, the start is refused.
        """
        self._require_editor(actor)
        # A page that closes meanwhile doesn't leave a half-started conversation.
        return await asyncio.shield(self._spawn(self._start(actor, caller_id, version)))

    async def end(self, actor: Actor, number: int) -> None:
        """Stop the conversation without waiting for an answer that is on its way."""
        self._require_editor(actor)
        moment = self._runs.clock()

        def cancelled(run: CallerTry) -> CallerTry:
            return run.changed(
                state="cancelled",
                cancelled_at=moment,
                cancelled_by=actor.key,
                ended_at=moment,
                item={"state": "cancelled", "ended_at": moment},
            )

        if held := self._held.get(number):
            held.task.cancel()
            await asyncio.wait({held.task}, timeout=END_SECONDS)
        storing = self._spawn(self._finish(number, cancelled))
        done, _ = await asyncio.wait({storing}, timeout=END_SECONDS)
        if not done:
            # The conversation has stopped. Its end is stored as soon as the storage answers.
            raise EvaluationRefused("unavailable")
        storing.result()

    async def last(self, actor: Actor, caller_id: str) -> Conversation | None:
        """The running conversation of a caller, or else the newest one that began."""
        self._require_reader(actor)
        run = await self._store.last_try(caller_id)
        return None if run is None else await self._shown(run)

    async def conversation(self, actor: Actor, number: int) -> Conversation:
        self._require_reader(actor)
        found = await self._store.caller_try(number)
        if found is None:
            raise EvaluationRefused("not_found")
        return await self._shown(found[0])

    async def run(self) -> None:
        """End what another instance left behind, until cancelled. That ends all conversations."""
        try:
            while True:
                with self._runs.logged("evaluation.caller_try"):
                    for number in await self._store.unsettled_tries():
                        with self._runs.logged("evaluation.caller_try"):
                            found = await self._store.caller_try(number)
                            if found and number not in self._held:
                                await self._settled(await self._tidied(found[0]))
                await asyncio.sleep(SWEEP_SECONDS)
        finally:
            tasks = list(self._tasks)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    @staticmethod
    def _require_reader(actor: Actor) -> None:
        if not (actor.editor or actor.tester):
            raise EvaluationRefused("forbidden")

    @staticmethod
    def _require_editor(actor: Actor) -> None:
        if not actor.editor:
            raise EvaluationRefused("forbidden")

    def _spawn[Found](self, work: Coroutine[Any, Any, Found]) -> asyncio.Task[Found]:
        task = asyncio.create_task(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    async def _shown(self, run: CallerTry) -> Conversation:
        held = self._held.get(run.number) if run.ended_at is None else None
        return Conversation(
            number=run.number,
            version=run.item.simulated_caller.version,
            revision_number=run.revision_number,
            started_at=run.started_at,
            started_by_name=run.started_by_name,
            ended_at=run.ended_at,
            result=_result(run),
            messages=await self._store.messages(run.number),
            answering=held.agents.names.get(held.talk.agent or "") if held else None,
        )

    async def _start(self, actor: Actor, caller_id: str, version: int) -> int:
        async with self._starting:
            caller = await self._caller(caller_id, version)
            number = await self._running(caller_id)
            if number is None:
                number = await self._begin(actor, caller, caller_id, version)
            held = self._held.get(number)
        # Only the instance that holds a conversation knows whether its greeting will come.
        if held is not None:
            either: set[asyncio.Future[Any]] = {held.greeted, held.task}
            await asyncio.wait(either, return_when=asyncio.FIRST_COMPLETED)
            if not held.greeted.done():
                full = not held.task.cancelled() and held.task.result() == "busy"
                raise EvaluationRefused("busy" if full else "unavailable")
        return number

    async def _begin(self, actor: Actor, caller: Caller, caller_id: str, version: int) -> int:
        place = self._runs.places.take()
        if place is None:
            raise EvaluationRefused("busy")
        try:
            run, agents = await self._stored_try(actor, place, caller_id, version)
        except BaseException as error:
            self._give_back(place)
            if isinstance(error, EvaluationRefused) and error.code == "conflict":
                # Another instance was faster, so both people see its conversation.
                if (number := await self._running(caller_id)) is not None:
                    return number
            raise
        time = timedelta(minutes=caller.limits.minutes)
        permit = self._talks.permit(place, "simulated_caller")
        talk = Talk(permit, time=time, agent=agents.welcome)
        greeted = asyncio.get_running_loop().create_future()
        task = self._spawn(self._hold(run, caller, talk, agents, greeted))
        self._held[run.number] = _Held(task, greeted, talk, agents)
        task.add_done_callback(lambda _: self._held.pop(run.number, None))
        return run.number

    async def _caller(self, caller_id: str, version: int) -> Caller:
        """The content of the version that the page shows, if a try may start with it."""
        found = await self._runs.datasets.item(caller_id)
        if found is None or found[0].kind != "caller":
            raise EvaluationRefused("not_found")
        if found[0].archived:
            raise EvaluationRefused("archived")
        if found[0].latest_version != version:
            raise EvaluationRefused("conflict")
        content = await self._version(caller_id, version)
        # Old callers can have both channels.
        if content.channel != "text":
            raise EvaluationRefused("invalid", (("channel", "voice"),))
        return content

    async def _version(self, caller_id: str, version: int) -> Caller:
        found = await self._runs.datasets.version(caller_id, version)
        if found is None or not isinstance(found.content, Caller):
            raise EvaluationRefused("not_found")
        return found.content

    async def _running(self, caller_id: str) -> int | None:
        run = await self._store.last_try(caller_id)
        if run is not None:
            run = await self._tidied(run)
        return run.number if run is not None and run.ended_at is None else None

    async def _stored_try(
        self, actor: Actor, place: str, caller_id: str, version: int
    ) -> tuple[CallerTry, _Agents]:
        revision = await self._runs.live_revision()
        agents = await self._agents(revision.id)
        moment = self._runs.clock()
        item = TryItem(
            simulated_caller=CallerRef(id=caller_id, version=version),
            started_at=moment,
            caller=place,
        )

        def build(number: int) -> CallerTry:
            return CallerTry(
                id=f"try-{number}",
                number=number,
                revision_id=revision.id,
                revision_number=revision.number,
                started_at=moment,
                started_by=actor.key,
                started_by_name=actor.name,
                active_at=moment,
                counts=Counts.of([item]),
                items=[item],
            )

        return await self._store.start_try(build, caller_id), agents

    async def _agents(self, revision_id: str) -> _Agents:
        try:
            revision = await self._read_revision(revision_id)
        except Exception:
            raise EvaluationRefused("unavailable") from None
        if revision is None:
            raise EvaluationRefused("unavailable")
        roles = [(agent["role"], agent["agentId"]) for agent in revision["agents"]]
        return _Agents(
            names={agent["agentId"]: agent["name"] for agent in revision["agents"]},
            welcome=next(identifier for role, identifier in roles if role == "welcome"),
            closing=frozenset(identifier for role, identifier in roles if role == "goodbye"),
        )

    def _give_back(self, place: str) -> None:
        self._runs.places.give_back(place)
        # An item of a dataset run may wait for it.
        self._runs.wake()

    async def _hold(
        self,
        run: CallerTry,
        caller: Caller,
        talk: Talk,
        agents: _Agents,
        greeted: asyncio.Future[None],
    ) -> Literal["busy"] | None:
        """Hold the conversation and store how it ended; `busy` when the runtime was full."""
        full, stopped = False, False
        outcome: dict[str, Any]
        try:
            async with asyncio.timeout(START_SECONDS) as start:

                def stored() -> None:
                    if not greeted.done():
                        start.reschedule(None)
                        greeted.set_result(None)

                await self._settled(run)
                ending = await converse(
                    caller,
                    talk,
                    self._talks,
                    ask=partial(self._ask, talk),
                    keep=self._keeper(run.number, talk, agents, stored),
                    go_on=partial(self._go_on, run, talk),
                    closing=agents.closing,
                )
            outcome = {"state": "finished", "ending": ending}
        except Waits:
            full, outcome = True, {"state": "failed", "reason": "refused"}
        except Ended as end:
            if end.reason == "time_limit":
                outcome = {"state": "finished", "ending": "minute_limit"}
            else:
                stopped = end.state == "cancelled"
                outcome = {"state": end.state, "reason": end.reason}
        except Exception as error:
            # The text of an error can hold content, so only its type is logged.
            with self._runs.logged("evaluation.caller_try"):
                raise error
            outcome = {"state": "failed", "reason": "interrupted"}
        finally:
            self._give_back(talk.permit.actor_id)

        def ended(moved: bool, current: CallerTry) -> CallerTry:
            moment = self._runs.clock()
            if moved:
                state = {"state": "stopped", "reason": "revision_changed"}
                item = {"state": "cancelled", "reason": None, "ending": None}
            else:
                state, item = {"state": "finished"}, outcome
            return current.changed(**state, ended_at=moment, item=item | {"ended_at": moment})

        moved = stopped or await until_stored(partial(self._moved, run))
        await self._finish(run.number, partial(ended, moved))
        return "busy" if full else None

    async def _moved(self, run: CallerTry) -> bool:
        return (await self._runs.live_revision()).id != run.revision_id

    async def _ask(self, talk: Talk, request: dict[str, Any]) -> CallerTurn:
        async with self._model.taken(trying=True):
            return await self._client.caller_turn(
                request,
                actor_id=talk.permit.actor_id,
                conversation_id=talk.conversation or "",
            )

    async def _go_on(self, run: CallerTry, talk: Talk) -> None:
        """Agents of another version never answer in this conversation."""
        moved = await patiently(talk, partial(_available, partial(self._moved, run)))
        if moved:
            raise Ended("cancelled")

    def _keeper(self, number: int, talk: Talk, agents: _Agents, stored: Callable[[], None]) -> Any:
        """Stores each message once and in order, and none after the end."""
        position = 0

        async def keep(
            turn: int, speaker: Literal["caller", "agent"], agent: str | None, text: str
        ) -> None:
            nonlocal position
            message = Message(
                run=number,
                position=position,
                turn=turn,
                speaker=speaker,
                agent_name=None if agent is None else agents.names.get(agent, agent),
                text=text,
                at=self._runs.clock(),
            )

            def added(run: CallerTry) -> CallerTry:
                if run.state != "active":
                    raise Ended("cancelled")
                if run.item.messages > message.position:
                    # Stored already, but the reply was lost.
                    return run
                return run.changed(
                    item={
                        "messages": message.position + 1,
                        "conversation_id": talk.conversation,
                    }
                )

            await patiently(
                talk, partial(_available, partial(self._store.change_try, number, added, message))
            )
            position += 1
            stored()

        return keep

    async def _finish(self, number: int, update: Callable[[CallerTry], CallerTry]) -> CallerTry:
        """Store the end, unless the try has ended already, with its audit record."""
        run = await until_stored(
            lambda: self._store.change_try(
                number, lambda current: current if current.ended_at else update(current)
            )
        )
        return await self._settled(run)

    async def _settled(self, run: CallerTry) -> CallerTry:
        """The change is stored already, so a missing audit record is only written later."""
        with suppress(EvaluationRefused):
            settled = await self._store.settle_try(run)
            if settled.settled and not run.settled:
                self._runs.log(
                    "evaluation.caller_try",
                    number=run.number,
                    result=_result(run),
                    reason=run.item.reason,
                    messages=run.item.messages,
                )
            return settled
        return run

    async def _tidied(self, run: CallerTry) -> CallerTry:
        """End a try that nobody holds: its instance is gone, or its time is long over."""
        if run.ended_at is not None or run.number in self._held:
            return run
        if run.started_at >= self._began:
            caller = await self._version(
                run.item.simulated_caller.id, run.item.simulated_caller.version
            )
            over = timedelta(minutes=caller.limits.minutes, seconds=2 * SWEEP_SECONDS)
            if self._runs.clock() < run.started_at + over:
                return run
        moment = self._runs.clock()
        item = {"state": "failed", "reason": "interrupted", "ended_at": moment}
        return await self._finish(
            run.number,
            lambda current: current.changed(state="finished", ended_at=moment, item=item),
        )


async def _available[Found](operation: Callable[[], Awaitable[Found]]) -> Found | None:
    """The answer of the storage, or None while it doesn't answer."""
    try:
        return await operation()
    except EvaluationRefused as refusal:
        if refusal.code != "unavailable":
            raise
        return None
