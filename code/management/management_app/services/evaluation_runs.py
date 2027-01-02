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
from collections.abc import Awaitable, Callable, Coroutine, Iterator, Sequence
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from secrets import token_hex
from typing import Any, Final, Literal, Protocol

from opentelemetry import trace
from pydantic import ValidationError

from management_app.adapters.caller_voice_client import CallerVoiceClient
from management_app.adapters.configuration_repository import Publication
from management_app.adapters.evaluation_run_store import EvaluationRunStore
from management_app.adapters.evaluation_store import EvaluationStore, Item
from management_app.models.answer_limits import SUGGESTED, AnswerLimits
from management_app.models.evaluation import (
    Caller,
    Case,
    Dataset,
    EvaluationDamaged,
    EvaluationRefused,
    Problem,
    SpeechJudge,
    is_text_channel,
    judge_fits,
)
from management_app.models.evaluation_runs import (
    CALLS_AT_ONCE,
    ITEM_TIME,
    NO_START_TIME,
    RUN_CALLS,
    RUN_ITEMS,
    RUNNING_ITEMS,
    Answer,
    CallerEnding,
    CallerItem,
    CallerRef,
    CallerTry,
    CallerTurn,
    Counts,
    DatasetRef,
    JudgeRef,
    LiveRevision,
    Message,
    Run,
    RunCaller,
    RunDetails,
    RunDraft,
    RunInfo,
    RunItem,
    RunPurpose,
    Stretch,
    TryItem,
)
from management_app.models.judging import unjudged_call
from management_app.models.test_session import NamedRevision, RecordingRequest
from management_app.observability import sanitize_correlation_id
from management_app.services.agent_sound import AgentSound, Sounds
from management_app.services.caller_calls import START_SECONDS, checked, hold_call
from management_app.services.caller_conversation import (
    Agents,
    converse,
    read_agents,
    store_patiently,
)
from management_app.services.evaluation import Actor
from management_app.services.evaluation_talk import (
    ABANDONED_TIME,
    CALLERS,
    VOICE_CALLERS,
    Ended,
    Places,
    SendTurn,
    Talk,
    Talks,
    Waits,
    pause_seconds,
    texts_of,
)
from management_app.services.voice_conversation import Listeners

LOG = logging.getLogger("management.evaluation")
# A rough constant between the target for a greeting and the time limit for the work of a turn.
TURN_SECONDS: Final = 10
IDLE_SECONDS: Final = 5
# Recordings are deleted after this time, counted from their start.
RECORDINGS_KEPT: Final = timedelta(days=30)
# How often one run can hold a conversation with each caller.
CONVERSATIONS: Final = 10

AskCaller = Callable[[Talk, dict[str, Any], Callable[[], Awaitable[None]]], Awaitable[CallerTurn]]


class KeepSaid(Protocol):
    """Stores what one side said; only a call has `stretches`."""

    def __call__(
        self,
        turn: int,
        speaker: Literal["caller", "agent"],
        agent: str | None,
        text: str,
        stretches: list[Stretch] | None = None,
    ) -> Awaitable[None]: ...


Datasets = Sequence[tuple[str, int]]
# The cases of a dataset version that can run, each with its place in the full version.
TextCases = list[tuple[int, Case]]


@dataclass(frozen=True, slots=True)
class Estimate:
    conversations: int
    seconds: int
    audio_cases: int


@dataclass(frozen=True, slots=True)
class PlannedCaller:
    """A caller that a run can hold conversations with, and the seconds that one takes at most."""

    entry: RunCaller
    seconds: int
    # A call can't get a verdict, because no judge that can block a release can score it.
    unjudged: bool = False


def estimated(seconds: list[int], audio_cases: int = 0) -> Estimate:
    """What conversations of these lengths take with all places in use."""
    return Estimate(len(seconds), math.ceil(sum(seconds) / RUNNING_ITEMS), audio_cases)


def case_seconds(case: Case) -> int:
    """What a case takes with its greeting."""
    return (1 + len(case.turns)) * TURN_SECONDS


def is_call(item: RunItem | CallerItem) -> bool:
    return isinstance(item, CallerItem) and item.channel == "voice"


def _next(run: Run) -> RunItem | CallerItem | None:
    """The first waiting item. The calls are behind all text conversations."""
    return next((item for item in run.items if item.state == "waiting"), None)


def _texts_begun(run: Run) -> bool:
    """Whether every text conversation has begun, so that none of them is put back any more."""
    return not any(
        item.state == "waiting" or (item.state == "running" and item.conversation_id is None)
        for item in run.items
        if not is_call(item)
    )


def _outdated(run: Run, live: LiveRevision | None) -> bool:
    """Whether another version went live. A run on a draft keeps its copy."""
    return run.draft is None and live is not None and live.id != run.revision_id


def details(run: Run) -> RunDetails:
    return RunDetails(**{name: getattr(run, name) for name in RunDetails.model_fields})


def deletable(run: Run | CallerTry, actor: Actor) -> str | None:
    """The ID of its recordings, for the person who may delete them now."""
    if run.ended_at is None or run.started_by != actor.key:
        return None
    if _now() - run.started_at >= RECORDINGS_KEPT:
        return None
    stored = any(isinstance(item, CallerItem | TryItem) and item.recording for item in run.items)
    return run.recordings if stored else None


def _now() -> datetime:
    return datetime.now(UTC)


class EvaluationRuns:
    def __init__(
        self,
        datasets: EvaluationStore,
        store: EvaluationRunStore,
        read_active: Callable[[], Awaitable[Publication | None]],
        *,
        environment: str,
        clock: Callable[[], datetime] = _now,
        discard: Callable[[str], Awaitable[None]] | None = None,
        tell_starter: Callable[[EvaluationRuns, Run], Awaitable[None]] | None = None,
        has_speech_model: Callable[[], Awaitable[bool]] | None = None,
        can_record: Callable[[], Awaitable[bool]] | None = None,
    ) -> None:
        self.can_record = can_record
        self.tell_starter, self._has_speech_model = tell_starter, has_speech_model
        # What the agent said in calls that a judge still has to hear.
        self.sounds = Sounds()
        self.datasets, self.store, self._environment = datasets, store, environment
        self._read_active, self.clock, self._discard = read_active, clock, discard
        # Every change of a run takes it, so no turn starts after a cancel has returned.
        self.changes = asyncio.Lock()
        # The calls of runs that this instance makes now, so a cancel ends them at once. A cancel
        # holds the lock until it is stored or has failed, and no call begins during that time.
        # Whoever needs both locks takes this one first.
        self.calls: list[tuple[Run, asyncio.Task[CallerEnding]]] = []
        self.cancelling = asyncio.Lock()
        # A try with a simulated caller takes one of the same places.
        self.places = Places()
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

    async def estimate(
        self, actor: Actor, datasets: Datasets = (), *, conversations: int | None = None
    ) -> Estimate:
        """The number of conversations and roughly how long they take."""
        self.require_reader(actor)
        found, audio, callers, _ = await self._parts(datasets, conversations)
        seconds = [case_seconds(case) for _, cases in found for _, case in cases] + [
            caller.seconds for caller in callers
        ] * (conversations or 0)
        if len(seconds) > RUN_ITEMS:
            raise EvaluationRefused("limit_reached")
        return estimated(seconds, audio)

    async def _limits(self) -> AnswerLimits:
        """The limits for the time to the answer as they are now, the suggested ones at first."""
        found = await self.datasets.limits()
        return found[0].values if found else SUGGESTED

    async def recordable(self) -> bool:
        """Whether a call that starts now can be recorded."""
        return self.can_record is not None and await self.can_record()

    async def start(
        self,
        actor: Actor,
        datasets: Datasets = (),
        *,
        conversations: int | None = None,
        calls: bool = False,
        total: int | None = None,
        purpose: RunPurpose | None = None,
        case: int | None = None,
        revision: LiveRevision | None = None,
        draft: RunDraft | None = None,
        record: bool = False,
        at_once: int = 1,
    ) -> RunDetails:
        """Queue a run with one item per case and, if wanted, some per text caller and the calls.

        `total` is the number of conversations that the editor saw, and `revision` the live version.
        Another one is a conflict. With a `draft`, `revision` is its frozen copy. A `case` is the
        place of the only one that runs. `record` only counts for the calls of a Quality run, and
        without a way to record them the run goes on without it. `at_once` is how many of those
        calls it holds at the same time.
        """
        self.require_editor(actor)
        if not 1 <= at_once <= CALLS_AT_ONCE:
            raise EvaluationRefused("invalid", (("calls_at_once", "range"),))
        # A run with a purpose picks text cases, so a voice case without a clip is no problem.
        found, _, callers, voices = await self._parts(
            datasets, conversations, quality=purpose is not None, calls=calls
        )
        if case is not None:
            found = [(ref, [entry for entry in cases if entry[0] == case]) for ref, cases in found]
            if not all(cases for _, cases in found):
                raise EvaluationRefused("invalid", (("case", "not_found"),))
        chosen = [(dataset, case) for dataset, cases in found for case, _ in cases]
        items: list[RunItem | CallerItem] = [
            RunItem(
                position=position,
                dataset_id=dataset.id,
                dataset_version=dataset.version,
                case=case,
            )
            for position, (dataset, case) in enumerate(chosen)
        ]
        # One round after the other, so each caller has a result early.
        rounds = [(caller.entry, None) for _ in range(conversations or 0) for caller in callers]
        spoken: list[tuple[RunCaller, Literal["voice"] | None]] = [
            (caller.entry, "voice") for caller in voices
        ]
        items += [
            CallerItem(
                position=position,
                simulated_caller=CallerRef(id=caller.id, version=caller.version),
                channel=channel,
            )
            for position, (caller, channel) in enumerate([*rounds, *spoken], start=len(items))
        ]
        if total is not None and total != len(items):
            raise EvaluationRefused("conflict")
        if len(items) > RUN_ITEMS or len(voices) > RUN_CALLS:
            raise EvaluationRefused("limit_reached")
        judges = [
            JudgeRef(id=judge.id, version=judge.latest_version)
            for judge in (await self.datasets.items("judge") if chosen else [])
            if judge.summary["appliesTo"] != "callers"
        ]
        spoken_test = purpose == "quality" and bool(voices)
        recorded = record and spoken_test and await self.recordable()
        limits = await self._limits() if spoken_test else None
        async with self.changes:
            tested = revision if draft and revision else await self.live_revision()
            if revision is not None and revision != tested:
                raise EvaluationRefused("conflict")
            moment = self.clock()

            def build(number: int) -> Run:
                return Run(
                    id=f"run-{number}",
                    number=number,
                    state="waiting",
                    revision_id=tested.id,
                    revision_number=tested.number,
                    datasets=[dataset for dataset, _ in found],
                    callers=[caller.entry for caller in [*callers, *voices]] or None,
                    started_at=moment,
                    started_by=actor.key,
                    started_by_name=actor.name,
                    counts=Counts.of(items),
                    items=items,
                    judges=judges or None,
                    purpose=purpose,
                    draft=draft,
                    recordings=token_hex(16) if recorded else None,
                    limits=limits,
                    calls_at_once=at_once if spoken_test else None,
                )

            run = await self.store.start(
                build,
                long=purpose == "quality" or bool(callers or voices),
                single=actor.key if purpose == "single" else None,
            )
            self.wake()
            return details(await self.settled(run))

    async def cancel(self, actor: Actor, number: int, *, quality: bool = False) -> RunDetails:
        """Cancel the waiting items and end the calls at once; texts end after their current turn.

        With `quality` only a run of the Quality page is found.
        """
        self.require_editor(actor)
        for called, task in self.calls:
            if called.number == number and self.readable(actor, called) and not task.cancelling():
                task.cancel()

        def cancelled(run: Run) -> Run:
            self._require_readable(actor, run)
            if quality and not run.quality:
                raise EvaluationRefused("not_found")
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

        async with self.cancelling, self.changes:
            run = await self.store.change(number, cancelled)
            self.wake()
            return details(await self.settled(run))

    async def runs(self, actor: Actor) -> list[RunInfo]:
        """The newest runs with their counts, newest first."""
        self.require_reader(actor)
        return await self.store.runs(reader=actor.key if actor.editor else "")

    async def run(self, actor: Actor, number: int) -> RunDetails:
        return details(await self.found(actor, number))

    async def answers(self, actor: Actor, number: int, item: int) -> list[Answer]:
        """The answers of one item in the order of its turns."""
        run = await self.found(actor, number)
        if not 0 <= item < len(run.items):
            raise EvaluationRefused("not_found")
        return await self.store.answers(number, item)

    @staticmethod
    def require_reader(actor: Actor) -> None:
        if not (actor.editor or actor.tester):
            raise EvaluationRefused("forbidden")

    @staticmethod
    def require_editor(actor: Actor) -> None:
        if not actor.editor:
            raise EvaluationRefused("forbidden")

    async def found(self, actor: Actor, number: int) -> Run:
        """The one way to read a run for a person."""
        self.require_reader(actor)
        found = await self.store.run(number)
        if found is None:
            raise EvaluationRefused("not_found")
        self._require_readable(actor, found[0])
        return found[0]

    @staticmethod
    def readable(actor: Actor, run: Run) -> bool:
        """A run on a draft exists only for the editor who started it."""
        return run.draft is None or (actor.editor and actor.key == run.started_by)

    def _require_readable(self, actor: Actor, run: Run) -> None:
        if not self.readable(actor, run):
            raise EvaluationRefused("not_found")

    async def settled(self, run: Run) -> Run:
        """The change is stored already, so what its end still misses is only done later."""
        if run.draft is not None and run.ended_at is not None and not run.settled:
            deleted = False
            with self.logged("evaluation.copy"):
                if self._discard is not None:
                    await self._discard(run.revision_id)
                    deleted = True
            if not deleted:
                return run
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
                # A finished run with judges is told about once it has all its scores.
                if run.state == "stopped" or (run.judges is None and run.callers is None):
                    await self.tell(settled)
            return settled
        return run

    async def tell(self, run: Run) -> None:
        """Tell the starter how a Quality run ended. If that fails, the run stays as it is."""
        if self.tell_starter is None or not run.quality or run.state == "cancelled":
            return
        with self.logged("evaluation.notification"):
            await self.tell_starter(self, run)

    async def live_revision(self) -> LiveRevision:
        try:
            active = await self._read_active()
            if active is not None:
                document, _ = active
                return LiveRevision(id=document["id"], number=document["revisionNumber"])
        except Exception:
            raise EvaluationRefused("unavailable") from None
        raise EvaluationRefused("unavailable")

    async def text_callers(self) -> tuple[list[PlannedCaller], int]:
        """The enabled callers that write, and how many others there are."""
        texts, voices, both = await self.callers()
        return texts, len(voices) + both

    async def callers(self) -> tuple[list[PlannedCaller], list[PlannedCaller], int]:
        """The enabled callers that write, those that call, and how many old ones have both."""
        enabled = await self.datasets.items("caller")
        judges = {judge.id: judge for judge in await self.datasets.items("judge")}
        speech = {key for key, judge in judges.items() if judge.summary["type"] == "speech_tone"}
        if speech and not await self._can_listen():
            judges = {key: judge for key, judge in judges.items() if key not in speech}

        def planned(caller: Item, channel: str) -> PlannedCaller:
            limits = caller.summary["limits"]
            seconds = limits["minutes"] * 60
            if channel == "text":
                # Two answers per turn, the caller's and the agents'.
                seconds = min(seconds, limits["turns"] * 2 * TURN_SECONDS)
            fitting = [
                JudgeRef(id=judge, version=judges[judge].latest_version)
                for judge in caller.summary["judges"]
                if judge in judges and judge_fits(judges[judge].summary, channel)
            ]
            name = caller.summary["name"]
            entry = RunCaller(
                id=caller.id, version=caller.latest_version, name=name, judges=fitting
            )
            summaries = [judges[judge.id].summary for judge in fitting]
            return PlannedCaller(entry, seconds, channel == "voice" and unjudged_call(summaries))

        texts, voices = (
            [planned(caller, channel) for caller in enabled if caller.summary["channel"] == channel]
            for channel in ("text", "voice")
        )
        return texts, voices, len(enabled) - len(texts) - len(voices)

    async def _can_listen(self) -> bool:
        """Whether the runtime has a speech model. Without an answer it is taken as away."""
        try:
            return self._has_speech_model is None or await self._has_speech_model()
        except Exception as error:
            self.log("evaluation.speech_model", logging.WARNING, error=type(error).__name__)
            return True

    async def _parts(
        self,
        datasets: Datasets,
        conversations: int | None,
        *,
        quality: bool = False,
        calls: bool = False,
    ) -> tuple[list[tuple[DatasetRef, TextCases]], int, list[PlannedCaller], list[PlannedCaller]]:
        """The cases and callers of a run, how many cases have audio, and who calls."""
        if conversations is None and not calls:
            return *await self._cases(datasets, quality=quality), [], []
        if conversations is not None and not 1 <= conversations <= CONVERSATIONS:
            raise EvaluationRefused("invalid", (("conversations", "out_of_range"),))
        found, audio = await self._cases(datasets, quality=quality) if datasets else ([], 0)
        texts, voices, _ = await self.callers()
        texts, voices = texts if conversations else [], voices if calls else []
        if (conversations and not texts) or not (found or texts or voices):
            raise EvaluationRefused("invalid", (("callers", "empty"),))
        return found, audio, texts, voices

    async def _cases(
        self, datasets: Datasets, *, quality: bool
    ) -> tuple[list[tuple[DatasetRef, TextCases]], int]:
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
            cases = await self.read_cases(dataset, quality=quality)
            if isinstance(cases, str):
                if quality and cases == "not_found":
                    raise EvaluationRefused("unavailable")
                problems.append((path, cases))
                continue
            text = [
                (place, case) for place, case in enumerate(cases) if is_text_channel(case.channel)
            ]
            audio += len(cases) - len(text)
            if text:
                found.append((dataset, text))
            else:
                only_audio.append((path, "audio_only"))
        if not found:
            problems += only_audio
        if problems:
            raise EvaluationRefused("invalid", tuple(problems))
        return found, audio

    async def read_cases(self, dataset: DatasetRef, *, quality: bool = False) -> list[Case] | str:
        """The cases, or a refusal; Quality can select text cases even without voice clips."""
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
        if not quality and any(
            case.channel == "voice" and case.clip is None for case in version.content.cases
        ):
            return "voice_only"
        return version.content.cases


class OtherWork(Protocol):
    """Work of another kind in the same queue, in steps that are short enough for a run to wait."""

    async def recover(self) -> None: ...

    async def work(self) -> bool: ...


class EvaluationTask:
    """Works off the queue: one run after the other, with one worker per place."""

    def __init__(
        self,
        runs: EvaluationRuns,
        send: SendTurn,
        ask: AskCaller,
        read_revision: Callable[[str], Awaitable[dict[str, Any] | None]],
        voice: CallerVoiceClient,
        *,
        issuer: str,
        audience: str,
        tenant_id: str,
        speech: OtherWork | None = None,
    ) -> None:
        self._runs, self._ask, self._read_revision = runs, ask, read_revision
        # Works only while no run waits.
        self._speech = speech
        self._voice = voice
        # How many workers make the calls of the current run.
        self._calling = 0
        self.talks = Talks(send, runs.clock, issuer=issuer, audience=audience, tenant_id=tenant_id)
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
        if self._speech is not None:
            await self._speech.recover()

    async def _work(self) -> bool:
        """Work off the oldest run that hasn't ended; False when there is nothing to do now."""
        for number in await self._runs.store.unsettled():
            over = True
            with self._runs.logged("evaluation.task", EvaluationDamaged):
                over = await self._end(number)
            if over:
                continue
            self._turns.clear()
            self._calling = 0
            async with asyncio.TaskGroup() as workers:
                for _ in CALLERS:
                    workers.create_task(self._worker(number))
            return await self._end(number)
        return self._speech is not None and await self._speech.work()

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
            if _outdated(run, live):
                fields = {"state": "stopped", "reason": "revision_changed"}
            elif run.draft is not None and run.draft.expires_at - moment < ITEM_TIME:
                fields = {"state": "stopped", "reason": "copy_expired"}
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
    def _interrupted(item: RunItem | CallerItem, moment: datetime) -> RunItem | CallerItem:
        return item.model_copy(
            update={"state": "failed", "reason": "interrupted", "ended_at": moment}
        )

    async def _worker(self, number: int) -> None:
        """Take one item after the other until none waits or the run is over.

        Once only calls are left, as many workers as the run wants calls at the same time make them.
        The other ones stop, so nothing else of the run takes a place from a call that waits. The
        first call takes two places and each further one a single place, so a person keeps one of
        the runtime.
        """
        pauses, places, wanted = pause_seconds(), list[str](), 1
        # The identity of the simulated side, only for a worker that makes calls.
        speaker: str | None = None
        woken = self._runs.woken

        def give_back() -> None:
            while places:
                self._runs.places.give_back(places.pop(0))

        def hung_up(held: bool = True) -> None:
            nonlocal woken
            give_back()
            # Two calls that find a full runtime would otherwise end each other's pauses.
            if held:
                self._runs.wake()
            woken = self._runs.woken

        try:
            while True:
                woken, tried, ended = self._runs.woken, set[datetime](), False
                while len(places) < wanted and (free := self._runs.places.take()) is not None:
                    places.append(free)
                caller = places[0] if len(places) == wanted else None
                if caller is None and self._calling > 1:
                    # Another call of the run can use it.
                    give_back()
                run, item = await self._stored(
                    partial(self._take, number, caller, tried, spoken=speaker is not None)
                )
                following = _next(run)
                calls = item is None and following is not None and is_call(following)
                if item is not None:
                    self._held.add((number, item.position))
                    try:
                        ended = await self._converse(run, item, hung_up, speaker)
                    finally:
                        self._held.discard((number, item.position))
                elif run.state != "active" or following is None:
                    return
                elif calls and speaker is None and _texts_begun(run):
                    if self._calling == (run.calls_at_once or 1):
                        hung_up()
                        return
                    speaker, wanted = VOICE_CALLERS[self._calling], 1 if self._calling else 2
                    self._calling += 1
                    continue
                if speaker is None:
                    give_back()
                if ended:
                    pauses = pause_seconds()
                else:
                    # Without a place, a try holds it, and that says nothing about the runtime.
                    # Neither does a call that waits for a text conversation or for its places.
                    idle = caller is None or calls
                    await self._pause(IDLE_SECONDS if idle else next(pauses), woken)
        finally:
            give_back()

    async def _take(
        self, number: int, caller: str | None, tried: set[datetime], *, spoken: bool
    ) -> tuple[Run, RunItem | CallerItem | None]:
        """Store the next waiting item as running, if there is a place and one may start now.

        A call starts after all text conversations, beside fewer calls than the run wants.
        """
        live = await self._live()

        def take(run: Run) -> Run:
            running = [item for item in run.items if item.state == "running"]
            busy = caller is None or any(item.caller == caller for item in running)
            if spoken and sum(map(is_call, running)) >= (run.calls_at_once or 1):
                busy = True
            following = _next(run)
            if busy or following is None or run.state != "active":
                return run
            if is_call(following) != spoken or (spoken and not _texts_begun(run)):
                return run
            if live is None or _outdated(run, live):
                return run
            moment = self._runs.clock()
            tried.add(moment)
            items = list(run.items)
            items[following.position] = following.model_copy(
                update={"state": "running", "started_at": moment, "caller": caller}
            )
            return run.changed(items=items)

        run = await self._change(number, take, live)
        # A write can be stored although its result is lost, so the next try finds its own item.
        for item in run.items:
            if item.state == "running" and item.caller == caller and item.started_at in tried:
                return run, item
        return run, None

    async def _converse(
        self,
        run: Run,
        item: RunItem | CallerItem,
        hung_up: Callable[[bool], None],
        speaker: str | None = None,
    ) -> bool:
        """Hold the conversation of an item; False when it goes back to the waiting ones.

        A call gives its places back when it ends, so that slow storage can't hold them.
        """
        number, called = run.number, isinstance(item, CallerItem)
        # Another runtime can answer by now, so ask again before each call.
        recorded = run.recordings and is_call(item) and await self._runs.recordable()
        talk = Talk(
            self.talks.permit(
                item.caller or "",
                "simulated_caller" if called else "quality_run",
                NamedRevision(id=run.revision_id, fingerprint=run.draft.fingerprint)
                if run.draft
                else None,
                mode="speech" if is_call(item) else "text",
                recording=RecordingRequest(
                    v=1,
                    requested=True,
                    source="quality_run",
                    runId=run.recordings,
                    ownerId=run.started_by,
                )
                if recorded
                else None,
            )
        )
        talk.caller = speaker or talk.caller
        kept: list[Message] = []
        sounds, key = self._runs.sounds, (number, item.position)

        def over() -> None:
            """The sound's time to wait starts here, also while the last parts are stored."""
            hung_up(talk.opened_at is not None)
            if talk.sound is not None:
                sounds.keep(key, talk.sound)
                talk.sound = None

        fields: dict[str, Any] = {"state": "finished"}
        try:
            if isinstance(item, CallerItem):
                fields["ending"] = await self._hold_call(run, item, talk, kept, over)
            else:
                await self._hold_case(number, item, talk)
        except Waits:
            fields = {"state": "waiting", "started_at": None, "caller": None}
            talk.recording = None
        except Ended as end:
            fields = {"state": end.state, "reason": end.reason}
            if end.before_words and isinstance(item, CallerItem) and not item.started_twice:
                # The fault of the test costs no goal: the call waits for its second start.
                fields = {"state": "waiting", "started_at": None, "caller": None}
                fields |= {"conversation_id": None, "started_twice": True}
                talk.recording = None
        if is_call(item):
            over()
        ended = bool(fields["state"] != "waiting")
        if ended:
            fields["ended_at"] = self._runs.clock()
            if called:
                fields["messages"] = len(kept)
        if fields["state"] != "finished":
            sounds.drop(key)
        await self._stored(partial(self._change_item, number, item, talk, **fields))
        return ended

    async def _hold_case(self, number: int, item: RunItem, talk: Talk) -> None:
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
                raise Ended("failed", "not_stored") from None
        await self._go_on(number, item, talk, pause_seconds())

    async def _hold_call(
        self,
        run: Run,
        item: CallerItem,
        talk: Talk,
        kept: list[Message],
        hung_up: Callable[[], None],
    ) -> CallerEnding:
        """The conversation with a simulated caller, whose own limits apply to it."""
        caller, agents = await self._caller(run, item)
        listening = is_call(item) and await self._listens(run, item)
        talk.time, talk.agent = timedelta(minutes=caller.limits.minutes), agents.welcome
        go_on = partial(self._go_on, run.number, item, talk)
        keep = self._keeper(run.number, item, talk, agents, kept)
        ending: CallerEnding | None = None
        try:
            if is_call(item):
                ending = await self._reachable(
                    run,
                    partial(
                        self._call,
                        run.number,
                        item,
                        caller,
                        talk,
                        agents,
                        keep,
                        go_on,
                        hung_up,
                        listening,
                    ),
                )
            else:
                ending = await converse(
                    caller,
                    talk,
                    self.talks,
                    ask=partial(self._ask, talk),
                    keep=keep,
                    go_on=lambda: go_on(pause_seconds()),
                    closing=agents.closing,
                )
            await go_on(pause_seconds())
        except Ended as end:
            if end.reason != "time_limit":
                raise
        return ending or "minute_limit"

    async def _reachable(
        self, run: Run, call: Callable[[], Coroutine[Any, Any, CallerEnding]]
    ) -> CallerEnding:
        """Make a call that a cancel in this instance ends before the storage knows of it."""
        async with self._runs.cancelling:
            task = asyncio.create_task(call())
            self._runs.calls.append((run, task))
        try:
            return await task
        except asyncio.CancelledError:
            if (current := asyncio.current_task()) is not None and current.cancelling():
                raise
            # Only a stored cancel makes the call cancelled, so wait until that is known.
            async with self._runs.cancelling:
                raise Ended("failed", "interrupted") from None
        finally:
            self._runs.calls.remove((run, task))

    async def _call(
        self,
        number: int,
        item: CallerItem,
        caller: Caller,
        talk: Talk,
        agents: Agents,
        store: KeepSaid,
        go_on: Callable[[Iterator[int]], Awaitable[None]],
        hung_up: Callable[[], None],
        listening: bool,
    ) -> CallerEnding:
        """The call itself, which ends when its item isn't running any more.

        Its parts are stored beside it, also after its end.
        """
        said: asyncio.Queue[tuple[Any, ...]] = asyncio.Queue()

        async def keep(
            turn: int,
            speaker: Literal["caller", "agent"],
            agent: str | None,
            text: str,
            stretches: list[Stretch],
        ) -> None:
            said.put_nowait((turn, speaker, agent, text, stretches))

        async def check() -> None:
            with suppress(EvaluationRefused):
                await self._require_running(number, item)

        async def nothing() -> None:
            """`check` does this already, also while the connections open."""

        def forget() -> None:
            """No judge can hear a call that broke or was cancelled."""
            if talk.sound is not None:
                talk.sound.taken()
                talk.sound = None

        talk.sound = AgentSound() if listening else None
        try:
            async with asyncio.timeout(START_SECONDS) as start:

                async def store_said() -> None:
                    with suppress(asyncio.QueueShutDown):
                        try:
                            while True:
                                await store(*await said.get())
                                start.reschedule(None)
                        finally:
                            # If a part can't be stored, the call ends with the next one.
                            said.shutdown()

                call = hold_call(
                    caller,
                    talk,
                    self.talks,
                    self._voice,
                    clock=self._runs.clock,
                    keep=keep,
                    go_on=lambda: go_on(pause_seconds()),
                    watch=nothing,
                    closing=agents.closing,
                    listeners=talk.sound or Listeners(),
                )
                storing = asyncio.create_task(store_said())
                try:
                    (ended,) = await asyncio.gather(checked(call, check), return_exceptions=True)
                    if isinstance(ended, BaseException) and not (
                        isinstance(ended, Ended) and ended.reason == "time_limit"
                    ):
                        forget()
                    hung_up()
                    said.shutdown()
                    await storing
                finally:
                    forget()
                    storing.cancel()
                    await asyncio.gather(storing, return_exceptions=True)
                if isinstance(ended, BaseException):
                    raise ended
                return ended
        except Waits, Ended:
            raise
        except Exception as error:
            # The text of an error can hold content, so only its type is logged.
            with self._runs.logged("evaluation.task"):
                raise error
            raise Ended("failed", "interrupted") from None

    async def _require_running(self, number: int, item: CallerItem) -> None:
        """End a call that was cancelled or failed elsewhere, or whose version isn't live now."""
        found = await self._runs.store.run(number)
        if found is None:
            return
        run, stored = found[0], found[0].items[item.position]
        if (
            run.state != "active"
            or stored.state != "running"
            or stored.started_at != item.started_at
            or _outdated(run, await self._live())
        ):
            raise Ended("cancelled")

    async def _caller(self, run: Run, item: CallerItem) -> tuple[Caller, Agents]:
        """The version of the caller and the agents that the run remembers."""
        wanted = item.simulated_caller
        try:
            version = await self._runs.datasets.version(wanted.id, wanted.version)
            if run.draft is not None:
                agents = Agents.of((agent.id, agent.name, agent.role) for agent in run.draft.agents)
            else:
                agents = await read_agents(self._read_revision, run.revision_id)
        except EvaluationRefused:
            raise Waits from None
        if version is None or not isinstance(version.content, Caller):
            raise Waits
        return version.content, agents

    async def _listens(self, run: Run, item: CallerItem) -> bool:
        """Whether a judge of this call listens to the agent. Only then its sound is kept."""
        for ref in run.judges_of(item):
            try:
                version = await self._runs.datasets.version(ref.id, ref.version)
            except EvaluationDamaged:
                continue
            except EvaluationRefused:
                raise Waits from None
            if version is not None and isinstance(version.content, SpeechJudge):
                return True
        return False

    def _keeper(
        self, number: int, item: CallerItem, talk: Talk, agents: Agents, kept: list[Message]
    ) -> KeepSaid:
        """Stores each message once and in order, and none of a call that has ended elsewhere."""

        async def keep(
            turn: int,
            speaker: Literal["caller", "agent"],
            agent: str | None,
            text: str,
            stretches: list[Stretch] | None = None,
        ) -> None:
            started_at = stretches[0].started_at if stretches else None
            stopped_at = stretches[-1].stopped_at if stretches else None
            message = Message(
                run=number,
                item=item.position,
                position=len(kept),
                turn=turn,
                speaker=speaker,
                agent_name=None if agent is None else agents.names.get(agent, agent),
                text=text,
                at=started_at or self._runs.clock(),
                started_at=started_at,
                stopped_at=stopped_at,
                stretches=stretches,
            )

            async def store() -> bool:
                if stretches is not None:
                    await self._require_running(number, item)
                if not kept:
                    await self._change_item(number, item, talk)
                return await self._runs.store.add_message(message)

            try:
                # A call goes on beside its storage, and its end doesn't depend on it.
                await (store_patiently(talk, store) if stretches is None else self._stored(store))
            except EvaluationRefused:
                raise Ended("failed", "not_stored") from None
            kept.append(message)

        return keep

    async def _change_item(
        self, number: int, item: RunItem | CallerItem, talk: Talk, **fields: Any
    ) -> Run:
        """Change a running item, unless another instance has ended it already."""
        # Another revision can go live after the last check, so the end of an item checks again.
        live = await self._live() if "ended_at" in fields else None

        def update(run: Run) -> Run:
            stored = run.items[item.position]
            if stored.state != "running" or stored.started_at != item.started_at:
                return run
            changes = {"conversation_id": talk.conversation} | fields
            if isinstance(item, CallerItem):
                changes["recording"] = talk.recording
                if "ended_at" in fields:
                    changes |= talk.timed
            # A cancel ends a call at once, so the call itself only knows that it was interrupted.
            cut = is_call(item) and changes.get("reason") == "interrupted"
            if _outdated(run, live) or (
                run.state != "active" and (changes.get("state") == "finished" or cut)
            ):
                changes |= {"state": "cancelled", "reason": None}
                changes |= {"ending": None} if isinstance(item, CallerItem) else {}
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
                raise Waits from None
            if version is None or not isinstance(version.content, Dataset):
                raise Waits
            self._turns[key] = [case.turns for case in version.content.cases]
        return self._turns[key][item.case]

    async def _answered(
        self, number: int, item: RunItem, talk: Talk, text: str | None
    ) -> list[str]:
        """Send a turn, again after a pause while the runtime is full, and return its answer."""
        pauses = pause_seconds()
        while True:
            woken = self._runs.woken
            await self._go_on(number, item, talk, pauses)
            answer = await self.talks.attempt(talk, text)
            if answer is not None:
                return texts_of(answer)
            await self._wait(talk, next(pauses), woken)

    async def _go_on(
        self, number: int, item: RunItem | CallerItem, talk: Talk, pauses: Iterator[int]
    ) -> None:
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
                    raise Ended("cancelled")
                if live is not None:
                    return
            await self._wait(talk, next(pauses), woken)

    async def _wait(self, talk: Talk, seconds: float, woken: asyncio.Event) -> None:
        """An item that hasn't started waits in the queue, any other one within its time."""
        if talk.opened_at is None:
            raise Waits
        await self._pause(min(seconds, max(talk.left, 0)), woken)
        if talk.left <= 0:
            raise Ended("failed", "time_limit")
