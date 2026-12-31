"""Tries of simulated callers: a run with one item, which starts at once or not at all."""

import asyncio
from collections.abc import Awaitable, Callable, Coroutine, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import partial
from secrets import token_hex
from typing import Any, Final, Literal

from management_app.adapters.caller_voice_client import CallerVoiceClient
from management_app.adapters.judge_client import JudgeClient
from management_app.models.evaluation import Caller, EvaluationRefused
from management_app.models.evaluation_runs import (
    AnswerTime,
    CallerEnding,
    CallerRef,
    CallerTry,
    Counts,
    Message,
    Stretch,
    TryItem,
)
from management_app.models.test_session import RecordingRequest
from management_app.services.caller_calls import START_SECONDS, hold_call
from management_app.services.caller_conversation import (
    Agents,
    ask_caller,
    available,
    converse,
    patiently,
    read_agents,
    store_patiently,
)
from management_app.services.evaluation import Actor
from management_app.services.evaluation_runs import EvaluationRuns, deletable
from management_app.services.evaluation_talk import Ended, Talk, Talks, Waits
from management_app.services.judging import ModelPlaces, until_stored
from management_app.services.voice_conversation import Listeners, Sound

SWEEP_SECONDS: Final = 60
# Ending takes at most this long for stopping the work and again for storing the end.
END_SECONDS: Final = 0.9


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
    spoken: bool = False
    # The agent that answers next, as far as this instance knows.
    answering: str | None = None
    # The recording of this call. Without one, the call wasn't recorded.
    recording: str | None = None
    # Whoever started this call chose to record it.
    recorded: bool = False
    # What the reader may delete now: the ID that the recordings of this call share.
    deletable: str | None = None
    # The times to the answers of a call that has ended.
    answers: list[AnswerTime] | None = None


@dataclass(frozen=True, slots=True)
class _Held:
    """A conversation that this instance holds; `greeted` is done once its greeting is stored."""

    task: asyncio.Task[Literal["busy"] | None]
    greeted: asyncio.Future[None]
    talk: Talk
    agents: Agents
    listeners: Listeners


def _result(run: CallerTry) -> str:
    if run.state == "active":
        return "running"
    if run.state == "finished":
        silent = run.item.reason == "caller_silent"
        return run.item.ending or ("caller_silent" if silent else "error")
    return run.reason or "cancelled"


class CallerTries:
    def __init__(
        self,
        runs: EvaluationRuns,
        talks: Talks,
        client: JudgeClient,
        model: ModelPlaces,
        read_revision: Callable[[str], Awaitable[dict[str, Any] | None]],
        voice: CallerVoiceClient,
        can_record: Callable[[], Awaitable[bool]],
    ) -> None:
        self._runs, self._store, self._talks = runs, runs.store, talks
        self._client, self._model, self._read_revision = client, model, read_revision
        self._voice, self._can_record = voice, can_record
        self._starting = asyncio.Lock()
        # The conversations that this instance holds, and all work that outlives a page.
        self._held: dict[int, _Held] = {}
        # What still stores the parts of a call, also after its end.
        self._storing: dict[int, asyncio.Task[None]] = {}
        self._tasks: set[asyncio.Task[Any]] = set()
        self._began = runs.clock()

    async def recordable(self, actor: Actor) -> bool:
        """Whether a page can offer to record the next call."""
        self._require_editor(actor)
        return await self._can_record()

    async def start(
        self, actor: Actor, caller_id: str, version: int, *, record: bool = False
    ) -> int:
        """Start a conversation, or join the running one of this caller, and return its number.

        It has begun once its greeting is stored. If it ends before that, the start is refused.
        `record` only counts for a new voice call. If recording isn't possible, it goes on without.
        """
        self._require_editor(actor)
        # A page that closes meanwhile doesn't leave a half-started conversation.
        return await asyncio.shield(self._spawn(self._start(actor, caller_id, version, record)))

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
            # An ending that came first stays, and may only wait for the storage.
            over = held.listeners.over
            if not over:
                held.task.cancel()
            await asyncio.wait({held.task}, timeout=END_SECONDS)
            if over and not held.task.done():
                raise EvaluationRefused("unavailable")
        storing = self._spawn(self._finish(number, cancelled, held.talk if held else None))
        done, _ = await asyncio.wait({storing}, timeout=END_SECONDS)
        if not done:
            # The conversation has stopped. Its end is stored as soon as the storage answers.
            raise EvaluationRefused("unavailable")
        storing.result()

    async def last(self, actor: Actor, caller_id: str) -> Conversation | None:
        """The running conversation of a caller, or else the newest one that began."""
        self._require_reader(actor)
        run = await self._store.last_try(caller_id)
        return None if run is None else await self._shown(run, actor)

    async def conversation(self, actor: Actor, number: int) -> Conversation:
        self._require_reader(actor)
        found = await self._store.caller_try(number)
        if found is None:
            raise EvaluationRefused("not_found")
        return await self._shown(found[0], actor)

    @contextmanager
    def listen(self, actor: Actor, number: str) -> Iterator[Sound]:
        """The sound of a call that this instance holds; the queue is shut down when it ends."""
        self._require_reader(actor)
        held = next((held for key, held in self._held.items() if str(key) == number), None)
        if held is None or held.talk.permit.mode != "speech" or held.listeners.over:
            raise EvaluationRefused("not_found")
        with held.listeners.listen() as sound:
            if sound is None:
                raise EvaluationRefused("busy")
            yield sound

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

    async def _shown(self, run: CallerTry, actor: Actor) -> Conversation:
        held = self._held.get(run.number) if run.ended_at is None else None
        return Conversation(
            number=run.number,
            version=run.item.simulated_caller.version,
            revision_number=run.revision_number,
            started_at=run.started_at,
            started_by_name=run.started_by_name,
            ended_at=run.ended_at,
            result=_result(run),
            # The parts of a call are kept when they end, and shown by when they began.
            messages=sorted(
                await self._store.messages(run.number),
                key=lambda said: (said.started_at or run.started_at, said.position),
            ),
            spoken=run.item.channel == "voice",
            answering=held.agents.names.get(held.talk.agent or "") if held else None,
            recording=run.item.recording,
            recorded=run.recordings is not None,
            deletable=deletable(run, actor),
            answers=run.item.answers,
        )

    async def _start(self, actor: Actor, caller_id: str, version: int, record: bool) -> int:
        async with self._starting:
            caller = await self._caller(caller_id, version)
            number = await self._running(caller_id)
            if number is None:
                record = record and caller.channel == "voice" and await self._can_record()
                number = await self._begin(actor, caller, caller_id, version, record)
            held = self._held.get(number)
        # Only the instance that holds a conversation knows whether its greeting will come.
        if held is not None:
            either: set[asyncio.Future[Any]] = {held.greeted, held.task}
            await asyncio.wait(either, return_when=asyncio.FIRST_COMPLETED)
            if not held.greeted.done():
                full = not held.task.cancelled() and held.task.result() == "busy"
                raise EvaluationRefused("busy" if full else "unavailable")
        return number

    async def _begin(
        self, actor: Actor, caller: Caller, caller_id: str, version: int, record: bool
    ) -> int:
        spoken = caller.channel == "voice"
        places = self._take(2 if spoken else 1)
        place = places[0]
        try:
            run, agents = await self._stored_try(
                actor, place, caller_id, version, spoken, token_hex(16) if record else None
            )
        except BaseException as error:
            self._give_back(places)
            if isinstance(error, EvaluationRefused) and error.code == "conflict":
                # Another instance was faster, so both people see its conversation.
                if (number := await self._running(caller_id)) is not None:
                    return number
            raise
        time = timedelta(minutes=caller.limits.minutes)
        permit = self._talks.permit(
            place,
            "simulated_caller",
            mode="speech" if spoken else "text",
            recording=RecordingRequest(
                v=1,
                requested=True,
                source="simulated_caller",
                runId=run.recordings,
                ownerId=run.started_by,
            )
            if run.recordings
            else None,
        )
        talk = Talk(permit, time=time, agent=agents.welcome)
        greeted = asyncio.get_running_loop().create_future()
        listeners = Listeners()
        task = self._spawn(self._hold(run, caller, talk, agents, greeted, places, listeners))
        self._held[run.number] = _Held(task, greeted, talk, agents, listeners)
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
        if content.channel == "both":
            raise EvaluationRefused("invalid", (("channel", "both"),))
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
        self,
        actor: Actor,
        place: str,
        caller_id: str,
        version: int,
        spoken: bool,
        recordings: str | None,
    ) -> tuple[CallerTry, Agents]:
        revision = await self._runs.live_revision()
        agents = await read_agents(self._read_revision, revision.id)
        moment = self._runs.clock()
        item = TryItem(
            simulated_caller=CallerRef(id=caller_id, version=version),
            started_at=moment,
            caller=place,
            channel="voice" if spoken else None,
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
                recordings=recordings,
            )

        return await self._store.start_try(build, caller_id), agents

    def _take(self, count: int) -> list[str]:
        """A call holds two conversations with the runtime, so it takes two places or none."""
        places: list[str] = []
        while len(places) < count:
            place = self._runs.places.take()
            if place is None:
                self._give_back(places)
                raise EvaluationRefused("busy")
            places.append(place)
        return places

    def _give_back(self, places: list[str]) -> None:
        for place in places:
            self._runs.places.give_back(place)
        # An item of a dataset run may wait for it.
        self._runs.wake()

    async def _hold(
        self,
        run: CallerTry,
        caller: Caller,
        talk: Talk,
        agents: Agents,
        greeted: asyncio.Future[None],
        places: list[str],
        listeners: Listeners,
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
                go_on = partial(self._go_on, run, talk)
                keeper = partial(self._keeper, run.number, talk, agents, stored)
                if caller.channel == "voice":
                    call = partial(
                        hold_call,
                        caller,
                        talk,
                        self._talks,
                        self._voice,
                        clock=self._runs.clock,
                        go_on=go_on,
                        watch=partial(self._not_ended, run.number),
                        closing=agents.closing,
                        listeners=listeners,
                    )
                    ending = await self._speak(run.number, call, keeper(until_stored), greeted)
                else:
                    ending = await converse(
                        caller,
                        talk,
                        self._talks,
                        ask=partial(
                            ask_caller, self._client, partial(self._model.taken, trying=True), talk
                        ),
                        keep=keeper(partial(store_patiently, talk)),
                        go_on=go_on,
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
        except asyncio.CancelledError:
            stopped = True
            raise
        finally:
            listeners.end(cut=stopped)
            self._give_back(places)
        moment = self._runs.clock()

        def ended(moved: bool, current: CallerTry) -> CallerTry:
            if moved:
                state = {"state": "stopped", "reason": "revision_changed"}
                item = {"state": "cancelled", "reason": None, "ending": None}
            else:
                state, item = {"state": "finished"}, outcome
            return current.changed(**state, ended_at=moment, item=item | {"ended_at": moment})

        moved = stopped or await until_stored(partial(self._moved, run))
        await self._finish(run.number, partial(ended, moved), talk)
        return "busy" if full else None

    async def _speak(
        self,
        number: int,
        call: Callable[..., Awaitable[CallerEnding]],
        keep: Any,
        greeted: asyncio.Future[None],
    ) -> CallerEnding:
        """Hold a spoken conversation, and store its parts beside it, also after its end."""
        said: asyncio.Queue[tuple[Any, ...]] = asyncio.Queue()

        async def later(*part: Any) -> None:
            said.put_nowait(part)

        storing = self._spawn(self._store_said(said, keep))
        self._storing[number] = storing
        storing.add_done_callback(lambda _: self._storing.pop(number, None))
        try:
            ending = await call(keep=later)
            said.shutdown()
            either: set[asyncio.Future[Any]] = {greeted, storing}
            await asyncio.wait(either, return_when=asyncio.FIRST_COMPLETED)
            return ending
        finally:
            said.shutdown()
            if not greeted.done():
                # The start is refused, so nothing of the call is kept.
                storing.cancel()

    async def _store_said(self, said: asyncio.Queue[tuple[Any, ...]], keep: Any) -> None:
        """Until the call is over. If a part can't be stored, the call ends with the next one."""
        with self._runs.logged("evaluation.caller_try"), suppress(asyncio.QueueShutDown, Ended):
            try:
                while True:
                    await keep(*await said.get())
            finally:
                said.shutdown()

    async def _not_ended(self, number: int) -> None:
        """**End call** can come from another instance."""
        found = await available(partial(self._store.caller_try, number))
        if found is not None and found[0].ended_at is not None:
            raise Ended("cancelled")

    async def _moved(self, run: CallerTry) -> bool:
        return (await self._runs.live_revision()).id != run.revision_id

    async def _go_on(self, run: CallerTry, talk: Talk) -> None:
        """Agents of another version never answer in this conversation."""
        moved = await patiently(talk, partial(available, partial(self._moved, run)))
        if moved:
            raise Ended("cancelled")

    def _keeper(
        self, number: int, talk: Talk, agents: Agents, stored: Callable[[], None], store: Any
    ) -> Any:
        """Stores each message once and in order, and none after the end; `store` waits for it."""
        position = 0

        async def keep(
            turn: int,
            speaker: Literal["caller", "agent"],
            agent: str | None,
            text: str,
            stretches: list[Stretch] | None = None,
        ) -> None:
            nonlocal position
            started_at = stretches[0].started_at if stretches else None
            stopped_at = stretches[-1].stopped_at if stretches else None
            message = Message(
                run=number,
                position=position,
                turn=turn,
                speaker=speaker,
                agent_name=None if agent is None else agents.names.get(agent, agent),
                text=text,
                at=started_at or self._runs.clock(),
                started_at=started_at,
                stopped_at=stopped_at,
                stretches=stretches,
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
                        "recording": talk.recording,
                    }
                )

            await store(partial(self._store.change_try, number, added, message))
            position += 1
            stored()

        return keep

    async def _finish(
        self, number: int, update: Callable[[CallerTry], CallerTry], talk: Talk | None = None
    ) -> CallerTry:
        """Store the end, unless the try has ended already, with its audit record.

        The parts of a call come first, since none is stored after the end. The recording and the
        times are stored even if nothing was said or another instance ended the call.
        """

        def over(current: CallerTry) -> CallerTry:
            ended = current if current.ended_at else update(current)
            if talk is None:
                return ended
            item = dict(talk.timed)
            if talk.recording is not None:
                item["recording"] = talk.recording
            return ended.changed(item=item) if item else ended

        if storing := self._storing.get(number):
            await asyncio.wait({storing})
        run = await until_stored(lambda: self._store.change_try(number, over))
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
