"""Start, cancel and read evaluation runs, and work them off in one background task.

Every operation checks the role before it reads. A refusal carries a fixed code and at most the ID
and number of a dataset version. Results name who started a run, but never show the user's ID.

The stored runs are the queue. An item is stored as running before its first request, so no
conversation is ever repeated: after a restart, it fails instead.
"""

import asyncio
import json
import logging
import math
import secrets
from collections.abc import AsyncGenerator, Awaitable, Callable, Iterator, Sequence
from contextlib import aclosing, contextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any, Final, Protocol

import httpx
from azure.core.exceptions import AzureError
from opentelemetry import trace
from pydantic import ValidationError

from management_app.adapters.backend_connection import correlation_for
from management_app.adapters.configuration_repository import Publication
from management_app.adapters.evaluation_run_store import EvaluationRunStore
from management_app.adapters.evaluation_store import EvaluationStore
from management_app.adapters.text_relay import TURN_SECONDS as TURN_LIMIT
from management_app.adapters.text_relay import TurnFailure
from management_app.models.evaluation import (
    Case,
    Dataset,
    EvaluationDamaged,
    EvaluationRefused,
    Problem,
)
from management_app.models.evaluation_runs import (
    ITEM_TIME,
    NO_START_TIME,
    RUN_ITEMS,
    RUNNING_ITEMS,
    Answer,
    Counts,
    DatasetRef,
    ItemReason,
    ItemState,
    JudgeRef,
    LiveRevision,
    Run,
    RunDetails,
    RunInfo,
    RunItem,
)
from management_app.models.test_session import StartPermit
from management_app.observability import sanitize_correlation_id
from management_app.services.evaluation import Actor

LOG = logging.getLogger("management.evaluation")
# A rough constant between the target for a greeting and the time limit for the work of a turn.
TURN_SECONDS: Final = 10
# One technical caller per worker: the runtime allows each caller one conversation at a time.
CALLERS: Final = tuple(f"evaluation-{number}" for number in range(1, RUNNING_ITEMS + 1))
IDLE_SECONDS: Final = 5
LONGEST_PAUSE: Final = 60
# Longer than any item takes, so a running item this old was left behind by another instance.
ABANDONED_TIME: Final = timedelta(minutes=12)

Datasets = Sequence[tuple[str, int]]
# The cases of a dataset version that can run, each with its place in the full version.
TextCases = list[tuple[int, Case]]


@dataclass(frozen=True, slots=True)
class Estimate:
    conversations: int
    seconds: int
    audio_cases: int


def _details(run: Run) -> RunDetails:
    return RunDetails(**{name: getattr(run, name) for name in RunDetails.model_fields})


def _now() -> datetime:
    return datetime.now(UTC)


def pause_seconds() -> Iterator[int]:
    """5, 10, 20, 40 and then always 60 seconds."""
    seconds = 5
    while True:
        yield seconds
        seconds = min(seconds * 2, LONGEST_PAUSE)


class EvaluationRuns:
    def __init__(
        self,
        datasets: EvaluationStore,
        store: EvaluationRunStore,
        read_active: Callable[[], Awaitable[Publication | None]],
        *,
        environment: str,
        clock: Callable[[], datetime] = _now,
    ) -> None:
        self.datasets, self.store, self._environment = datasets, store, environment
        self._read_active, self.clock = read_active, clock
        # Every change of a run takes it, so no turn starts after a cancel has returned.
        self.changes = asyncio.Lock()
        # Set once and then replaced, so everyone who waits for it wakes up.
        self.woken = asyncio.Event()

    def wake(self) -> None:
        """End the pauses of the background task, because the queue has changed."""
        woken, self.woken = self.woken, asyncio.Event()
        woken.set()

    def log(self, event: str, level: int = logging.INFO, **fields: object) -> None:
        """Write a line with the fields that every event of the app has."""
        context = trace.get_current_span().get_span_context()
        line = {
            "timestamp": _now().isoformat(),
            "severity": logging.getLevelName(level),
            "service": "management",
            "environment": self._environment,
            "event": event,
            "outcome": "failure" if level >= logging.ERROR else "success",
            "correlation_id": sanitize_correlation_id(None),
            "trace_id": format(context.trace_id, "032x") if context.is_valid else "",
            "span_id": format(context.span_id, "016x") if context.is_valid else "",
        }
        LOG.log(level, json.dumps(line | fields))

    @contextmanager
    def logged(self, event: str, kind: type[Exception] = Exception) -> Iterator[None]:
        """Log an error of this kind and go on after the block."""
        try:
            yield
        except kind as error:
            # The text of an error can hold content, so only its type is logged.
            self.log(event, logging.ERROR, error=type(error).__name__)

    async def estimate(self, actor: Actor, datasets: Datasets) -> Estimate:
        """The number of conversations and roughly how long they take."""
        self._require_reader(actor)
        found, audio = await self._cases(datasets)
        turns = [1 + len(case.turns) for _, cases in found for _, case in cases]
        return Estimate(len(turns), math.ceil(sum(turns) * TURN_SECONDS / RUNNING_ITEMS), audio)

    async def start(self, actor: Actor, datasets: Datasets) -> RunDetails:
        """Queue a run with one item per case of these dataset versions."""
        self._require_editor(actor)
        found, _ = await self._cases(datasets)
        chosen = [(dataset, case) for dataset, cases in found for case, _ in cases]
        items = [
            RunItem(
                position=position,
                dataset_id=dataset.id,
                dataset_version=dataset.version,
                case=case,
            )
            for position, (dataset, case) in enumerate(chosen)
        ]
        judges = [
            JudgeRef(id=judge.id, version=judge.latest_version)
            for judge in await self.datasets.items("judge")
            if judge.summary["appliesTo"] != "callers"
        ]
        async with self.changes:
            revision = await self.live_revision()
            moment = self.clock()

            def build(number: int) -> Run:
                return Run(
                    id=f"run-{number}",
                    number=number,
                    state="waiting",
                    revision_id=revision.id,
                    revision_number=revision.number,
                    datasets=[dataset for dataset, _ in found],
                    started_at=moment,
                    started_by=actor.key,
                    started_by_name=actor.name,
                    counts=Counts.of(items),
                    items=items,
                    judges=judges or None,
                )

            run = await self.store.start(build)
            self.wake()
            return _details(await self.settled(run))

    async def cancel(self, actor: Actor, number: int) -> RunDetails:
        """Cancel the waiting items at once; running ones end after their current turn."""
        self._require_editor(actor)

        def cancelled(run: Run) -> Run:
            if run.state not in {"waiting", "active"}:
                return run
            moment = self.clock()
            items = [
                item.model_copy(update={"state": "cancelled", "ended_at": moment})
                if item.state == "waiting"
                else item
                for item in run.items
            ]
            running = any(item.state == "running" for item in items)
            return run.changed(
                state="cancelled",
                cancelled_at=moment,
                cancelled_by=actor.key,
                ended_at=None if running else moment,
                items=items,
            )

        async with self.changes:
            run = await self.store.change(number, cancelled)
            self.wake()
            return _details(await self.settled(run))

    async def runs(self, actor: Actor) -> list[RunInfo]:
        """The newest runs with their counts, newest first."""
        self._require_reader(actor)
        return await self.store.runs()

    async def run(self, actor: Actor, number: int) -> RunDetails:
        self._require_reader(actor)
        return _details(await self._found(number))

    async def answers(self, actor: Actor, number: int, item: int) -> list[Answer]:
        """The answers of one item in the order of its turns."""
        self._require_reader(actor)
        run = await self._found(number)
        if not 0 <= item < len(run.items):
            raise EvaluationRefused("not_found")
        return await self.store.answers(number, item)

    @staticmethod
    def _require_reader(actor: Actor) -> None:
        if not (actor.editor or actor.tester):
            raise EvaluationRefused("forbidden")

    @staticmethod
    def _require_editor(actor: Actor) -> None:
        if not actor.editor:
            raise EvaluationRefused("forbidden")

    async def _found(self, number: int) -> Run:
        found = await self.store.run(number)
        if found is None:
            raise EvaluationRefused("not_found")
        return found[0]

    async def settled(self, run: Run) -> Run:
        """The change is stored already, so a missing audit record is only written later."""
        with suppress(EvaluationRefused):
            settled = await self.store.settle(run)
            if settled.settled and not run.settled:
                counts = run.counts.model_dump()
                self.log(
                    "evaluation.run",
                    run=run.number,
                    state=run.state,
                    reason=run.reason,
                    counts=counts,
                )
            return settled
        return run

    async def live_revision(self) -> LiveRevision:
        try:
            active = await self._read_active()
            if active is not None:
                document, _ = active
                return LiveRevision(id=document["id"], number=document["revisionNumber"])
        except Exception:
            raise EvaluationRefused("unavailable") from None
        raise EvaluationRefused("unavailable")

    async def _cases(self, datasets: Datasets) -> tuple[list[tuple[DatasetRef, TextCases]], int]:
        """The cases that can run and how many have audio, or a refusal that names each fault.

        A dataset version with only audio cases is left out, unless no case is left at all.
        """
        if not datasets:
            raise EvaluationRefused("invalid", (("datasets", "empty"),))
        # No run needs more versions than items, and each one is read here.
        if len(datasets) > RUN_ITEMS:
            raise EvaluationRefused("limit_reached")
        problems: list[Problem] = []
        found: list[tuple[DatasetRef, TextCases]] = []
        only_audio: list[Problem] = []
        audio = 0
        seen: set[tuple[str, int]] = set()
        for index, (dataset_id, version) in enumerate(datasets):
            try:
                dataset = DatasetRef(id=dataset_id, version=version)
            except ValidationError:
                # A malformed ID could hold any text, so only its position is named.
                problems.append((f"datasets.{index}", "not_found"))
                continue
            path = f"{dataset.id}-v{dataset.version}"
            if (dataset.id, dataset.version) in seen:
                problems.append((path, "duplicate"))
                continue
            seen.add((dataset.id, dataset.version))
            cases = await self._read_cases(dataset)
            if isinstance(cases, str):
                problems.append((path, cases))
                continue
            text = [(place, case) for place, case in enumerate(cases) if case.clip is None]
            audio += len(cases) - len(text)
            if text:
                found.append((dataset, text))
            else:
                only_audio.append((path, "audio_only"))
        if not found:
            problems += only_audio
        if problems:
            raise EvaluationRefused("invalid", tuple(problems))
        if sum(len(cases) for _, cases in found) > RUN_ITEMS:
            raise EvaluationRefused("limit_reached")
        return found, audio

    async def _read_cases(self, dataset: DatasetRef) -> list[Case] | str:
        """The cases, or the code of what is wrong with this version."""
        item = await self.datasets.item(dataset.id)
        if item is None:
            return "not_found"
        if item[0].archived:
            return "archived"
        version = await self.datasets.version(dataset.id, dataset.version)
        if version is None or not isinstance(version.content, Dataset):
            return "not_found"
        if not version.content.cases:
            return "empty"
        if any(case.channel == "voice" and case.clip is None for case in version.content.cases):
            return "voice_only"
        return version.content.cases


class SendTurn(Protocol):
    """`send_turn` of the text client, bound to the runtime."""

    def __call__(
        self,
        text: str | None,
        *,
        conversation_id: str | None,
        permit: StartPermit,
        correlation_id: str,
    ) -> AsyncGenerator[tuple[str, dict[str, Any]]]: ...


class _Waits(Exception):
    """The item can't start now, so it goes back to the waiting ones."""


class _Ended(Exception):
    """The item can't go on."""

    def __init__(self, state: ItemState, reason: ItemReason | None = None) -> None:
        super().__init__(state)
        self.state, self.reason = state, reason


@dataclass(slots=True)
class _Talk:
    """What the task knows about the conversation of a running item."""

    permit: StartPermit
    conversation: str | None = None
    # When the runtime accepted the greeting, and the time of the loop when the item must end.
    opened_at: datetime | None = None
    deadline: float = math.inf

    @property
    def left(self) -> float:
        return self.deadline - asyncio.get_running_loop().time()


def _can_wait(error: Exception, talk: _Talk) -> bool:
    """Whether the runtime was full or out of reach, so it hasn't begun to work on the turn."""
    if isinstance(
        error, httpx.ConnectError | httpx.ConnectTimeout | httpx.PoolTimeout | AzureError
    ):
        return True
    if not isinstance(error, TurnFailure):
        return False
    if talk.opened_at is not None:
        return error.reason in {"capacity_unavailable", "manager_busy"}
    # The runtime's own `internal_error` is a 500, so with a 503 the answer came from the gateway.
    return error.code in {"capacity_unavailable", "upstream_unavailable"} or (
        error.status == 503 and error.code == "internal_error"
    )


class EvaluationTask:
    """Works off the queue: one run after the other, with one worker per technical caller."""

    def __init__(
        self, runs: EvaluationRuns, send: SendTurn, *, issuer: str, audience: str, tenant_id: str
    ) -> None:
        self._runs, self._send = runs, send
        self._issuer, self._audience, self._tenant_id = issuer, audience, tenant_id
        # The items that a worker of this instance holds, by run and position.
        self._held: set[tuple[int, int]] = set()
        self._turns: dict[tuple[str, int], list[list[str]]] = {}
        self._began = runs.clock()

    async def run(self) -> None:
        """Work until cancelled. Items that are running at that moment fail at the next start."""
        self._began = self._runs.clock()
        recovered = False
        while True:
            woken, worked = self._runs.woken, False
            try:
                if not recovered:
                    await self._recover()
                    recovered = True
                worked = await self._work()
            except EvaluationRefused:
                pass
            except Exception as error:
                # The text of an error can hold content, so only its type is logged. The items it
                # left running fail like after a restart.
                self._runs.log("evaluation.task", logging.ERROR, error=type(error).__name__)
                recovered = False
            if not worked:
                await self._pause(IDLE_SECONDS, woken)

    @staticmethod
    async def _pause(seconds: float, woken: asyncio.Event) -> None:
        """Wait, but no longer than until a run is started or cancelled."""
        with suppress(TimeoutError):
            async with asyncio.timeout(seconds):
                await woken.wait()

    async def _stored[Result](self, change: Callable[[], Awaitable[Result]]) -> Result:
        """Try the change until it's stored; the caller sends nothing before that."""
        pauses = pause_seconds()
        while True:
            woken = self._runs.woken
            try:
                return await change()
            except EvaluationRefused as refusal:
                if refusal.code != "unavailable":
                    raise
            await self._pause(next(pauses), woken)

    async def _recover(self) -> None:
        """Fail the items that were running when the app stopped."""

        def interrupted(run: Run) -> Run:
            moment = self._runs.clock()
            return run.changed(
                items=[
                    self._interrupted(item, moment) if item.state == "running" else item
                    for item in run.items
                ]
            )

        for number in await self._runs.store.unsettled():
            # A damaged run is skipped here and in `_work`, so the others go on.
            with self._runs.logged("evaluation.task", EvaluationDamaged):
                async with self._runs.changes:
                    await self._runs.store.change(number, interrupted)

    async def _work(self) -> bool:
        """Work off the oldest run that hasn't ended; False when there is nothing to do now."""
        for number in await self._runs.store.unsettled():
            over = True
            with self._runs.logged("evaluation.task", EvaluationDamaged):
                over = await self._end(number)
            if over:
                continue
            self._turns.clear()
            async with asyncio.TaskGroup() as workers:
                for caller in CALLERS:
                    workers.create_task(self._worker(number, caller))
            return await self._end(number)
        return False

    async def _end(self, number: int) -> bool:
        """Bring the run up to date and, once it has ended, write what its end still misses."""
        run = await self._change(number, lambda run: run, await self._live())
        if run.ended_at is None:
            return False
        async with self._runs.changes:
            await self._runs.settled(run)
        return True

    async def _live(self) -> LiveRevision | None:
        with suppress(EvaluationRefused):
            return await self._runs.live_revision()
        return None

    async def _change(
        self, number: int, update: Callable[[Run], Run], live: LiveRevision | None = None
    ) -> Run:
        """Change the run, and with it everything that follows from the change."""
        async with self._runs.changes:
            return await self._runs.store.change(
                number, lambda run: self._up_to_date(update(run), live)
            )

    def _up_to_date(self, run: Run, live: LiveRevision | None) -> Run:
        """The run as it should be now: active, stopped or ended, without abandoned items."""
        if run.ended_at is not None:
            return run
        moment = self._runs.clock()
        items = [
            self._interrupted(item, moment)
            if item.state == "running"
            and (run.number, item.position) not in self._held
            and (item.started_at is None or moment - item.started_at >= ABANDONED_TIME)
            else item
            for item in run.items
        ]
        fields: dict[str, Any] = {"state": run.state}
        if run.state in {"waiting", "active"}:
            # The time in which the app didn't run says nothing about the runtime.
            since = max(run.last_item_started_at or run.active_at or moment, self._began)
            running = any(item.state == "running" for item in items)
            if live is not None and live.id != run.revision_id:
                fields = {"state": "stopped", "reason": "revision_changed"}
            elif run.state == "waiting":
                fields = {"state": "active", "active_at": moment}
            elif not running and moment - since >= NO_START_TIME:
                fields = {"state": "stopped", "reason": "no_item_started"}
        if fields["state"] != "active":
            items = [
                item.model_copy(update={"state": "cancelled", "ended_at": moment})
                if item.state == "waiting"
                else item
                for item in items
            ]
        if not any(item.state in {"waiting", "running"} for item in items):
            fields["ended_at"] = moment
            if fields["state"] == "active":
                fields["state"] = "finished"
        return run.changed(items=items, **fields)

    @staticmethod
    def _interrupted(item: RunItem, moment: datetime) -> RunItem:
        return item.model_copy(
            update={"state": "failed", "reason": "interrupted", "ended_at": moment}
        )

    async def _worker(self, number: int, caller: str) -> None:
        """Take one item after the other until none waits or the run is over."""
        pauses = pause_seconds()
        while True:
            woken, tried = self._runs.woken, set[datetime]()
            run, item = await self._stored(partial(self._take, number, caller, tried))
            if item is None:
                if run.state != "active" or not run.counts.waiting:
                    return
            else:
                self._held.add((number, item.position))
                try:
                    ended = await self._converse(number, item)
                finally:
                    self._held.discard((number, item.position))
                if ended:
                    pauses = pause_seconds()
                    continue
            await self._pause(next(pauses), woken)

    async def _take(
        self, number: int, caller: str, tried: set[datetime]
    ) -> tuple[Run, RunItem | None]:
        """Store the next waiting item as running, if one may start now."""
        live = await self._live()

        def take(run: Run) -> Run:
            busy = any(item.state == "running" and item.caller == caller for item in run.items)
            position = next((item.position for item in run.items if item.state == "waiting"), None)
            if busy or position is None or run.state != "active":
                return run
            if live is None or live.id != run.revision_id:
                return run
            moment = self._runs.clock()
            tried.add(moment)
            items = list(run.items)
            items[position] = items[position].model_copy(
                update={"state": "running", "started_at": moment, "caller": caller}
            )
            return run.changed(items=items)

        run = await self._change(number, take, live)
        # A write can be stored although its result is lost, so the next try finds its own item.
        for item in run.items:
            if item.state == "running" and item.caller == caller and item.started_at in tried:
                return run, item
        return run, None

    async def _converse(self, number: int, item: RunItem) -> bool:
        """Hold the conversation of an item; False when it goes back to the waiting ones."""
        talk = _Talk(self._permit(item.caller or ""))
        fields: dict[str, Any] = {"state": "finished"}
        try:
            for turn, text in enumerate((None, *await self._case_turns(item))):
                texts = await self._answered(number, item, talk, text)
                if turn == 0:
                    await self._stored(partial(self._change_item, number, item, talk))
                answer = Answer(
                    run=number, item=item.position, turn=turn, at=self._runs.clock(), texts=texts
                )
                try:
                    await self._runs.store.add_answer(answer)
                except EvaluationRefused:
                    raise _Ended("failed", "not_stored") from None
            await self._go_on(number, item, talk, pause_seconds())
        except _Waits:
            fields = {"state": "waiting", "started_at": None, "caller": None}
        except _Ended as end:
            fields = {"state": end.state, "reason": end.reason}
        ended = bool(fields["state"] != "waiting")
        if ended:
            fields["ended_at"] = self._runs.clock()
        await self._stored(partial(self._change_item, number, item, talk, **fields))
        return ended

    async def _change_item(self, number: int, item: RunItem, talk: _Talk, **fields: Any) -> Run:
        """Change a running item, unless another instance has ended it already."""
        # Another revision can go live after the last check, so the end of an item checks again.
        live = await self._live() if "ended_at" in fields else None

        def update(run: Run) -> Run:
            stored = run.items[item.position]
            if stored.state != "running" or stored.started_at != item.started_at:
                return run
            changes = {"conversation_id": talk.conversation} | fields
            moved = live is not None and live.id != run.revision_id
            if moved or (run.state != "active" and changes.get("state") == "finished"):
                changes |= {"state": "cancelled", "reason": None}
            items = list(run.items)
            items[item.position] = stored.model_copy(update=changes)
            started = [moment for moment in (run.last_item_started_at, talk.opened_at) if moment]
            return run.changed(items=items, last_item_started_at=max(started, default=None))

        return await self._change(number, update, live)

    async def _case_turns(self, item: RunItem) -> list[str]:
        """The turns of the case. A dataset version never changes, so it's read once per run."""
        key = item.dataset_id, item.dataset_version
        if key not in self._turns:
            try:
                version = await self._runs.datasets.version(*key)
            except EvaluationRefused:
                raise _Waits from None
            if version is None or not isinstance(version.content, Dataset):
                raise _Waits
            self._turns[key] = [case.turns for case in version.content.cases]
        return self._turns[key][item.case]

    def _permit(self, caller: str) -> StartPermit:
        """The permit of one item; `TurnPermits` makes a fresh one from it for every turn."""
        now = self._runs.clock()
        return StartPermit(
            iss=self._issuer,
            aud=self._audience,
            iat=int(now.timestamp()),
            exp=int(now.timestamp()) + 30,
            issuedAt=now,
            admissionStartedAt=now,
            admissionDeadlineUtc=now + timedelta(seconds=10),
            tenantId=self._tenant_id,
            actorId=caller,
            mode="text",
            managementSessionDigest=secrets.token_hex(32),
            requestId="evaluation-" + secrets.token_hex(8),
            nonce=secrets.token_hex(32),
            authExpiresAt=now + ABANDONED_TIME,
            origin="quality_run",
        )

    async def _answered(
        self, number: int, item: RunItem, talk: _Talk, text: str | None
    ) -> list[str]:
        """Send a turn, again after a pause while the runtime is full, and return its answer."""
        pauses = pause_seconds()
        while True:
            woken = self._runs.woken
            await self._go_on(number, item, talk, pauses)
            texts = await self._attempt(talk, text)
            if texts is not None:
                return texts
            await self._wait(talk, next(pauses), woken)

    async def _go_on(self, number: int, item: RunItem, talk: _Talk, pauses: Iterator[int]) -> None:
        """Return once the item may go on; this must be known before every turn and at the end."""
        while True:
            woken = self._runs.woken
            live = await self._live()
            with suppress(EvaluationRefused):
                run = await self._change(number, lambda run: run, live)
                stored = run.items[item.position]
                if (
                    run.state != "active"
                    or stored.state != "running"
                    or stored.started_at != item.started_at
                ):
                    raise _Ended("cancelled")
                if live is not None:
                    return
            await self._wait(talk, next(pauses), woken)

    async def _wait(self, talk: _Talk, seconds: float, woken: asyncio.Event) -> None:
        """An item that hasn't started waits in the queue, any other one within its time."""
        if talk.opened_at is None:
            raise _Waits
        await self._pause(min(seconds, max(talk.left, 0)), woken)
        if talk.left <= 0:
            raise _Ended("failed", "time_limit")

    async def _attempt(self, talk: _Talk, text: str | None) -> list[str] | None:
        """Send a turn once; None when the runtime was full or out of reach."""
        texts: dict[str, list[str]] = {}
        begun = complete = False
        try:
            async with asyncio.timeout(max(min(TURN_LIMIT + 5, talk.left), 0)):
                turn = self._send(
                    text,
                    conversation_id=talk.conversation,
                    permit=talk.permit,
                    correlation_id=correlation_for(talk.permit.request_id),
                )
                async with aclosing(turn):
                    async for kind, data in turn:
                        begun = True
                        if talk.opened_at is None:
                            talk.opened_at = self._runs.clock()
                            now = asyncio.get_running_loop().time()
                            talk.deadline = now + ITEM_TIME.total_seconds()
                        if kind == "conversation":
                            if talk.conversation not in {None, data["conversationId"]}:
                                raise ValueError("another_conversation")
                            talk.conversation = data["conversationId"]
                        elif kind in {"text.delta", "text.completed"}:
                            texts.setdefault(data["messageId"], []).append(data["text"])
                            complete = kind == "text.completed"
            if talk.conversation is None or not complete:
                raise ValueError("incomplete_turn")
        except Exception as error:
            if not begun and _can_wait(error, talk):
                return None
            if talk.left <= 0:
                raise _Ended("failed", "time_limit") from None
            if talk.opened_at is None and isinstance(error, TurnFailure):
                raise _Ended("failed", "refused") from None
            raise _Ended("failed", "conversation_broke") from None
        return ["".join(parts) for parts in texts.values()]
