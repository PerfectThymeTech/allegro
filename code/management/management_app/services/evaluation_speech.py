"""Make spoken cases for a dataset in the background: all of them in one new version, or none.

The queue of the runs calls `work` when no run waits, and each call speaks one case. So a run waits
for one case at most. A job that ends before all its clips are made deletes them at once. With all
of them, another instance can still save the version during a deployment, or the answer of a save
got lost. Then the clips wait for `Clips.clean`, which asks the versions, and a saved version
always wins.
"""

import asyncio
import math
import struct
from collections import Counter, defaultdict
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator, Sequence
from contextlib import suppress
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import cycle
from typing import Any, Final

from management_app.adapters.caller_voice_client import STEP_BYTES
from management_app.adapters.speech_client import SpeechClient, SpeechFailed
from management_app.models.evaluation import (
    CLIP_MS,
    Case,
    Clip,
    Dataset,
    EvaluationDamaged,
    EvaluationRefused,
    dump,
    is_text_channel,
)
from management_app.models.evaluation_runs import DatasetRef
from management_app.models.evaluation_speech import (
    JOB_CASES,
    Difference,
    Noise,
    SpeechChoice,
    SpeechJob,
    SpeechReason,
    SpeechState,
    Speed,
    Voice,
)
from management_app.services.caller_background import noise_steps
from management_app.services.evaluation import Actor, EvaluationService
from management_app.services.evaluation_clips import ClipRefused, Clips
from management_app.services.evaluation_runs import EvaluationRuns
from management_app.services.evaluation_talk import pause_seconds
from management_app.services.secret_detection import SecretDetector
from management_app.services.voice_conversation import mixed

# A clip can be saved for 20 hours.
JOB_TIME: Final = timedelta(hours=18)
UNREACHABLE_TIME: Final = timedelta(minutes=10)
SAVES: Final = 5
REQUEST_CHARACTERS: Final = 3000
NAME_CHARACTERS: Final = 128
ACCENT_CHARACTERS: Final = 40
CHARACTERS_PER_SECOND: Final[dict[Speed, int]] = {"slow": 12, "normal": 15, "fast": 18}
RATE: Final = 24_000
# The longest clip, with two bytes for each sample.
CLIP_BYTES: Final = CLIP_MS * RATE * 2 // 1000


@dataclass(frozen=True)
class NewCase:
    source: Case
    voice: Voice
    # How its name differs from the one of its source.
    label: str
    speed: Speed = "normal"
    noise: Noise = "No noise"

    @property
    def seconds(self) -> float:
        return sum(map(len, self.source.turns)) / CHARACTERS_PER_SECOND[self.speed]


@dataclass(frozen=True)
class Offer:
    """What the dialog shows before the start. A `problem` keeps the start off."""

    cases: int
    minutes: int
    problem: str = ""
    # How many variants of each case can still be made with these choices.
    possible: int = 0


def _accent(choice: SpeechChoice) -> str:
    """The accent in a label. Its own "·" would look like the start of another label."""
    accent = (choice.accent or "").replace("·", "-")
    return " ".join(accent.split())[:ACCENT_CHARACTERS].strip()


def _combinations(choice: SpeechChoice) -> list[tuple[Voice, Speed, Noise, str]]:
    """Each combination once, with its label; every part of the list is spread evenly."""

    def spread[First, Second](
        first: Sequence[First], second: Sequence[Second]
    ) -> list[tuple[First, Second]]:
        sizes = len(first), len(second)
        # Both go round, and one more step at the end of each common round avoids repeats.
        return [
            (first[at % sizes[0]], second[(at + at // math.lcm(*sizes)) % sizes[1]])
            for at in range(math.prod(sizes))
        ]

    accent = _accent(choice)
    heard = {noise: noise for noise in choice.noises} | {"No noise": "no noise"}
    return [
        (voice, speed, noise, ", ".join(filter(None, (voice, speed, heard[noise], accent))))
        for (voice, speed), noise in spread(spread(choice.voices, choice.speeds), choice.noises)
    ]


def _open_variants(dataset: Dataset, choice: SpeechChoice) -> tuple[list[NewCase], int]:
    """The variants to make, and how many of each case are possible.

    A variant that the dataset has is known by its mark, its content and the end of its name.
    Originals with the same content share their combinations, because they would sound the same.
    """

    def content(case: Case) -> tuple[Any, ...]:
        return case.scenario, tuple(case.turns), case.expected_outcome, case.expected_agent

    originals = [case for case in dataset.cases if case.clip is not None and not case.variant]
    made: defaultdict[tuple[Any, ...], list[str]] = defaultdict(list)
    for case in dataset.cases:
        if case.variant:
            made[content(case)].append(case.name)
    combinations, left = _combinations(choice), {}
    for index, case in enumerate(originals):
        if content(case) not in left:
            start = index * choice.per_case % len(combinations)
            left[content(case)] = [
                found
                for found in combinations[start:] + combinations[:start]
                if not any(name.endswith(f" · {found[3]}") for name in made[content(case)])
            ]
    same = Counter(map(content, originals))
    possible = min((len(left[key]) // number for key, number in same.items()), default=0)
    count = min(choice.per_case, possible)
    return [
        NewCase(case, voice, label, speed, noise)
        for case in originals
        for voice, speed, noise, label in [left[content(case)].pop(0) for _ in range(count)]
    ], possible


def new_cases(dataset: Dataset, choice: SpeechChoice) -> list[NewCase]:
    """The cases that a job makes, in their order. The voices take turns."""
    if choice.kind == "variants":
        return _open_variants(dataset, choice)[0]
    accent, voices = _accent(choice), choice.voices
    sources = (case for case in dataset.cases if is_text_channel(case.channel))
    return [
        NewCase(case, voice, ", ".join(filter(None, (voice, accent))))
        for index, case in enumerate(sources)
        for voice in [voices[index % len(voices)]]
    ]


def offered(dataset: Dataset, choice: SpeechChoice) -> Offer:
    if choice.kind == "variants":
        found, possible = _open_variants(dataset, choice)
        sources = any(case.clip is not None and not case.variant for case in dataset.cases)
    else:
        found, possible = new_cases(dataset, choice), 1
        sources = bool(found)
    problem = ""
    if not sources:
        problem = "no_cases"
    elif choice.per_case > possible:
        problem = "too_many_variants"
    elif len(dataset.cases) + len(found) > JOB_CASES:
        problem = "too_many"
    elif any(case.seconds * 1000 > CLIP_MS for case in found):
        problem = "too_long"
    minutes = math.ceil(sum(case.seconds for case in found) / 60)
    return Offer(len(found), minutes, problem, possible)


def _name(case: NewCase, taken: set[str]) -> str:
    """The name of the source and the label; a number between them if there is such a case."""
    count = 1
    while True:
        end = (f" ({count})" if count > 1 else "") + f" · {case.label}"
        name = case.source.name[: NAME_CHARACTERS - len(end)].rstrip() + end
        if name not in taken:
            return name
        count += 1


def _requests(turns: Sequence[str]) -> Iterator[str]:
    """Whole turns, joined up to the length that the model reads at once."""
    text = ""
    for turn in turns:
        if text and len(text) + 1 + len(turn) > REQUEST_CHARACTERS:
            yield text
            text = ""
        text = f"{text}\n{turn}" if text else turn
    yield text


def with_noise(speech: bytes, steps: Sequence[bytes]) -> bytes:
    """The speech with a repeated background, as long as before."""
    return b"".join(
        mixed(speech[at : at + STEP_BYTES], noise[: len(speech) - at])
        for at, noise in zip(range(0, len(speech), STEP_BYTES), cycle(steps), strict=False)
    )


async def _wav(parts: Sequence[bytes]) -> AsyncIterator[bytes]:
    size = sum(map(len, parts))
    form = struct.pack("<4sIHHIIHH", b"fmt ", 16, 1, 1, RATE, 2 * RATE, 2, 16)
    yield struct.pack("<4sI", b"RIFF", 36 + size) + b"WAVE" + form
    yield struct.pack("<4sI", b"data", size)
    for part in parts:
        yield part


class _Later(Exception):
    """The case has to wait; `unreachable` counts towards the end of the job."""

    def __init__(self, *, unreachable: bool) -> None:
        super().__init__()
        self.unreachable = unreachable


class _Failed(Exception):
    def __init__(self, reason: SpeechReason, difference: Difference | None = None) -> None:
        super().__init__(reason)
        self.reason, self.difference = reason, difference


class _Ended(Exception):
    """The job is no longer waiting to be claimed or active for this case."""


class EvaluationSpeech:
    def __init__(
        self,
        runs: EvaluationRuns,
        evaluation: EvaluationService,
        clips: Clips,
        client: SpeechClient,
        fetch_status: Callable[[], Awaitable[dict[str, Any]]],
        detector: SecretDetector,
    ) -> None:
        self._runs, self._evaluation, self._clips = runs, evaluation, clips
        self._client, self._fetch_status, self._detector = client, fetch_status, detector
        # The case, by job and position, whose first try had other words.
        self._tried: tuple[int, int] | None = None
        # The job that this instance moved to active, and when. No other instance works on it.
        self._own: tuple[int, datetime] | None = None
        # Whether the storage can have a job to work on. Only then is it asked for one.
        self._due = True
        self._waits()

    def _waits(self) -> None:
        self._next: datetime | None = None
        self._unreachable: datetime | None = None
        self._pauses = pause_seconds()

    async def available(self) -> bool:
        """Whether this environment has the model for speech."""
        with suppress(Exception):
            return "audio" in await self._fetch_status()
        return False

    async def last(self, actor: Actor, dataset_id: str) -> SpeechJob | None:
        """The newest job of the dataset, for its progress and its result."""
        self._runs.require_reader(actor)
        job = await self._runs.store.last_job(dataset_id)
        self._due = self._due or (job is not None and not job.settled)
        return job

    async def start(
        self, actor: Actor, dataset: tuple[str, int], choice: SpeechChoice, *, total: int
    ) -> SpeechJob:
        """Queue a job. `total` is the number of new cases that the editor saw."""
        self._runs.require_editor(actor)
        if choice.accent and self._detector.text(choice.accent, "accent"):
            raise EvaluationRefused("invalid", (("accent", "secret"),))
        if not await self.available():
            raise EvaluationRefused("unavailable", (("speech", "no_model"),))
        item_id, version = dataset
        found = await self._evaluation.read(actor, "dataset", item_id)
        if found.item.archived:
            raise EvaluationRefused("archived")
        content = await self._content(DatasetRef(id=item_id, version=version))
        offer = offered(content, choice)
        if offer.problem:
            raise EvaluationRefused("invalid", (("cases", offer.problem),))
        if found.info.version != version or offer.cases != total:
            raise EvaluationRefused("conflict")

        def build(number: int) -> SpeechJob:
            return SpeechJob(
                **{name: getattr(choice, name) for name in SpeechChoice.model_fields},
                id=f"speech-{number}",
                number=number,
                dataset=DatasetRef(id=item_id, version=version),
                total=total,
                started_at=self._runs.clock(),
                started_by=actor.key,
                started_by_name=actor.name,
            )

        try:
            async with self._runs.changes:
                job = await self._runs.store.start_job(build, item_id)
        finally:
            # Also after an error, because the job can be stored all the same.
            self._due = True
        self._runs.wake()
        # The end of the job writes a missing record.
        with suppress(EvaluationRefused):
            await self._runs.store.settle_job(job)
        return job

    async def cancel(self, actor: Actor, number: int) -> SpeechJob:
        """End the job without a version, unless it has saved one already."""
        self._runs.require_editor(actor)
        try:
            async with self._runs.changes:
                job = await self._ended(
                    number,
                    "cancelled",
                    cancelled_at=self._runs.clock(),
                    cancelled_by=actor.key,
                    cancelled_by_name=actor.name,
                )
        finally:
            self._due = True
        # The background task tries again.
        with suppress(EvaluationRefused):
            job = await self._settled(job)
        self._runs.wake()
        return job

    async def recover(self) -> None:
        """End the jobs that were active when the app stopped."""
        for number in await self._unsettled():
            with self._runs.logged("evaluation.speech", EvaluationDamaged):
                async with self._runs.changes:
                    if (await self._job(number)).state == "active":
                        await self._ended(number, "failed", reason="interrupted")

    async def work(self) -> bool:
        """Speak the next case or save them all; False when there is nothing to do now."""
        if not self._due:
            return False
        for number in await self._unsettled():
            with self._runs.logged("evaluation.speech", EvaluationDamaged):
                job = await self._job(number)
                if job.ended_at is not None:
                    await self._settled(job)
                    continue
                if self._next is not None and self._runs.clock() < self._next:
                    return False
                return await self._step(job)
        return False

    async def _unsettled(self) -> list[int]:
        # Cleared first, so that a start or cancel during the query isn't lost.
        self._due, found = False, None
        try:
            found = await self._runs.store.unsettled_jobs()
        finally:
            self._due = self._due or found != []
        return found

    async def _step(self, job: SpeechJob) -> bool:
        moment = self._runs.clock()
        if job.state == "waiting":

            def claim(current: SpeechJob) -> SpeechJob:
                if current.state != "waiting":
                    raise _Ended
                return current.changed(state="active", active_at=moment)

            # Kept after an error, because the change can be stored all the same.
            self._own = job.number, moment
            try:
                async with self._runs.changes:
                    job = await self._runs.store.change_job(job.number, claim)
            except _Ended:
                self._own = None
                return False
            self._waits()
        elif (
            job.active_at is not None
            and (job.number, job.active_at) != self._own
            and moment - job.active_at < JOB_TIME
        ):
            # Another instance works on it. After the time limit, that one is gone.
            return False
        try:
            if job.active_at is not None and moment - job.active_at >= JOB_TIME:
                raise _Failed("time_limit")
            if len(job.clips) < job.total:
                await self._make(job)
            else:
                await self._save(job)
        except _Later as later:
            now = self._runs.clock()
            self._next = now + timedelta(seconds=next(self._pauses))
            self._unreachable = (self._unreachable or now) if later.unreachable else None
            if self._unreachable is None or now - self._unreachable < UNREACHABLE_TIME:
                return False
            failed = _Failed("unavailable")
        except _Failed as error:
            failed = error
        except _Ended:
            self._waits()
            return True
        else:
            self._waits()
            return True
        self._waits()
        async with self._runs.changes:
            job = await self._ended(
                job.number, "failed", reason=failed.reason, difference=failed.difference
            )
        await self._settled(job)
        return True

    async def _make(self, job: SpeechJob) -> None:
        """Speak the next case and keep its clip, unless the job was cancelled meanwhile."""
        position = len(job.clips)
        case = new_cases(await self._content(job.dataset), job)[position]
        parts: list[bytes] = []
        for text in _requests(case.source.turns):
            parts.append(await self._spoken(job, case, text))
            if sum(map(len, parts)) > CLIP_BYTES:
                raise _Failed("too_long")
        if steps := noise_steps(case.noise):
            parts = [await asyncio.to_thread(with_noise, b"".join(parts), steps)]
        try:
            clip = await self._clips.add(_wav(parts))
        except ClipRefused as refusal:
            if refusal.code in {"too_large", "too_long"}:
                raise _Failed("too_long") from None
            raise _Later(unreachable=refusal.code != "busy") from None

        def made(current: SpeechJob) -> SpeechJob:
            if current.state != "active" or len(current.clips) != position:
                return current
            return current.changed(clips=[*current.clips, clip])

        kept = False
        try:
            async with self._runs.changes:
                kept = clip in (await self._runs.store.change_job(job.number, made)).clips
        finally:
            if not kept:
                await self._drop(job.number, clip)

    async def _drop(self, number: int, clip: Clip) -> None:
        """Delete a clip that its job doesn't know. If that fails, the clean-up does it later."""
        with suppress(EvaluationRefused):
            if clip not in (await self._job(number)).clips:
                await self._clips.discard([clip])

    async def _spoken(self, job: SpeechJob, case: NewCase, text: str) -> bytes:
        place = job.number, len(job.clips)
        request = {"text": text, "voice": case.voice.lower(), "speed": case.speed}
        if job.accent:
            request["accent"] = job.accent
        while True:
            if (await self._job(job.number)).state != "active":
                raise _Ended
            try:
                return await self._client.speak(request, conversation_id=job.id)
            except SpeechFailed as failed:
                if failed.code in {"capacity_unavailable", "upstream_unavailable"}:
                    raise _Later(unreachable=failed.code == "upstream_unavailable") from None
                if failed.code != "unusable_answer":
                    raise _Failed("refused") from None
                self._runs.log(
                    "evaluation.speech_words",
                    job=job.number,
                    position=place[1],
                    difference=failed.difference,
                )
                if self._tried == place:
                    raise _Failed("unusable_answer", failed.difference) from None
                self._tried = place

    async def _save(self, job: SpeechJob) -> None:
        # The lock keeps a cancel out until the version and the end of the job are stored.
        async with self._runs.changes:
            job = await self._job(job.number)
            if job.state != "active":
                return
            await self._add(job)
            job = await self._ended(job.number, "finished")
        await self._settled(job)

    async def _add(self, job: SpeechJob) -> None:
        """Add the new cases to the latest version, unless a version has them already."""
        # Saved as the person who started the job.
        starter = Actor(job.started_by, job.started_by_name, editor=True, tester=False)
        made = new_cases(await self._content(job.dataset), job)
        for _ in range(SAVES):
            found = await self._evaluation.read(starter, "dataset", job.dataset.id)
            # Checked after the read: a save in between, also by another instance, is a conflict.
            if await self._clips.used(job.clips):
                return
            cases = list(found.content["cases"])
            if len(cases) + len(made) > JOB_CASES:
                raise _Failed("too_large")
            taken = {case["name"] for case in cases}
            for case, clip in zip(made, job.clips, strict=True):
                name = _name(case, taken)
                taken.add(name)
                fields = {"name": name, "channel": "voice", "clip": dump(clip)}
                mark = {"variant": True} if job.kind == "variants" else {}
                cases.append(dump(case.source) | fields | mark)
            try:
                await self._evaluation.save(
                    starter,
                    "dataset",
                    job.dataset.id,
                    found.content | {"cases": cases},
                    found.info.version,
                )
                return
            except EvaluationRefused as refusal:
                if refusal.code == "archived":
                    raise _Failed("archived") from None
                if refusal.code == "invalid":
                    large = ("cases", "too_long") in refusal.problems
                    raise _Failed("too_large" if large else "refused") from None
                if refusal.code != "conflict":
                    # Stored or not: the next pass looks for the clips before it saves again.
                    raise _Later(unreachable=False) from None
        raise _Failed("conflict")

    async def _ended(self, number: int, state: SpeechState, **fields: Any) -> SpeechJob:
        """End an open job, as finished if a version has its cases. The caller holds the lock.

        `finished` means that the version is saved, so it also replaces an end by another instance.
        """

        def final(job: SpeechJob) -> bool:
            return job.state == "finished" or (job.ended_at is not None and state != "finished")

        job = await self._job(number)
        if final(job):
            return job
        if (
            state != "finished"
            and len(job.clips) == job.total
            and await self._clips.used(job.clips)
        ):
            state, fields = "finished", {}
        end = {"reason": None, "difference": None, "settled": False} | fields
        end |= {"state": state, "ended_at": self._runs.clock()}
        job = await self._runs.store.change_job(
            number, lambda job: job if final(job) else job.changed(**end)
        )
        self._runs.log(
            "evaluation.speech",
            job=number,
            state=job.state,
            reason=job.reason,
            difference=job.difference,
            cases=len(job.clips),
        )
        return job

    async def _settled(self, job: SpeechJob) -> SpeechJob:
        """Write the audit records of an ended job, and delete its clips if some are missing.

        With all clips, there can be a version that this instance doesn't know yet.
        """
        if job.settled:
            return job
        if len(job.clips) < job.total:
            await self._clips.discard(job.clips)
        return await self._runs.store.settle_job(job)

    async def _job(self, number: int) -> SpeechJob:
        found = await self._runs.store.job(number)
        if found is None:
            raise EvaluationRefused("not_found")
        return found[0]

    async def _content(self, dataset: DatasetRef) -> Dataset:
        found = await self._runs.datasets.version(dataset.id, dataset.version)
        if found is None or not isinstance(found.content, Dataset):
            raise EvaluationRefused("not_found")
        return found.content
