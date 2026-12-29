"""Check and store made-up audio clips, and delete the ones that no version uses.

A clip can be saved with a case only while it is younger than `SAVE_AGE`, and is deleted only
when it is older than `DELETE_AGE`. So a save never meets the deletion of its clip.
"""

import asyncio
import hashlib
import struct
import tempfile
from collections.abc import AsyncGenerator, AsyncIterable, Callable, Iterable, Sequence
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from io import BufferedIOBase
from typing import IO, Literal, cast
from uuid import uuid4

from management_app.adapters.clip_store import ClipStore, StoredClip
from management_app.adapters.evaluation_store import EvaluationStore
from management_app.models.evaluation import CLIP_MS, Clip, EvaluationRefused
from management_app.observability import Telemetry

MAX_BYTES = 30_000_000
RATES = {8_000, 16_000, 24_000}
MAX_CHUNKS = 64
UPLOADS = 2
PLAYBACKS = 4
PART_BYTES = 256 * 1024
UPLOAD_SECONDS = 240.0
SAVE_AGE = timedelta(hours=20)
DELETE_AGE = timedelta(hours=22)
PASS_SECONDS = 3600

ClipCode = Literal[
    "busy", "damaged", "format", "time_limit", "too_large", "too_long", "unavailable"
]


class ClipRefused(Exception):
    def __init__(self, code: ClipCode) -> None:
        super().__init__(code)
        self.code: ClipCode = code


def _chunks(file: IO[bytes], size: int) -> dict[bytes, tuple[int, int]]:
    """The start and length of each part of a WAV file whose sizes match its real size."""
    file.seek(0)
    start = file.read(12)
    if len(start) == 12 and (start[:4], start[8:]) != (b"RIFF", b"WAVE"):
        raise ClipRefused("format")
    if len(start) < 12 or struct.unpack("<I", start[4:8])[0] != size - 8:
        raise ClipRefused("damaged")
    found: dict[bytes, tuple[int, int]] = {}
    position, count = 12, 0
    while position < size:
        file.seek(position)
        header = file.read(8)
        if len(header) < 8 or count == MAX_CHUNKS:
            raise ClipRefused("damaged")
        name, length = struct.unpack("<4sI", header)
        # Other parts, such as notes, may come more than once.
        if name in found and name in {b"fmt ", b"data"}:
            raise ClipRefused("damaged")
        count += 1
        found[name] = position + 8, length
        # A part with an odd length is followed by a filling byte.
        position += 8 + length + length % 2
        if position > size:
            raise ClipRefused("damaged")
    return found


def _duration_ms(file: IO[bytes], size: int) -> int:
    chunks = _chunks(file, size)
    form, form_length = chunks.get(b"fmt ", (0, 0))
    data, length = chunks.get(b"data", (0, 0))
    if form_length < 16 or data < form:
        raise ClipRefused("damaged")
    file.seek(form)
    tag, channels, rate, byte_rate, frame, bits = struct.unpack("<HHIIHH", file.read(16))
    if (tag, channels, bits) != (1, 1, 16) or rate not in RATES:
        raise ClipRefused("format")
    if (byte_rate, frame) != (2 * rate, 2) or not length or length % 2:
        raise ClipRefused("damaged")
    # Rounded up, so that the shortest clip has a duration and one sample too much is seen.
    duration: int = -(-length // 2 * 1000 // rate)
    if duration > CLIP_MS:
        raise ClipRefused("too_long")
    return duration


def _checked(file: IO[bytes], size: int) -> Clip:
    duration = _duration_ms(file, size)
    file.seek(0)
    digest = hashlib.file_digest(cast(BufferedIOBase, file), "sha256").hexdigest()
    return Clip(id=f"clip-{uuid4().hex}", durationMs=duration, digest=digest)


def _content(file: IO[bytes]) -> bytes:
    file.seek(0)
    return file.read()


def _now() -> datetime:
    return datetime.now(UTC)


class Clips:
    def __init__(
        self,
        store: ClipStore,
        versions: EvaluationStore,
        telemetry: Telemetry,
        *,
        clock: Callable[[], datetime] = _now,
    ) -> None:
        self._store, self._versions = store, versions
        self._telemetry, self._clock = telemetry, clock
        self._uploads = 0
        self.playing = 0
        # A clip is in memory while it goes to the storage, so only one does at a time.
        self._storing = asyncio.Lock()

    async def add(self, parts: AsyncIterable[bytes]) -> Clip:
        """Store the clip that arrives in these parts, if it is valid."""
        if self._uploads >= UPLOADS:
            raise ClipRefused("busy")
        self._uploads += 1
        try:
            async with asyncio.timeout(UPLOAD_SECONDS):
                with tempfile.TemporaryFile() as file:
                    size = 0
                    async for part in parts:
                        size += len(part)
                        if size > MAX_BYTES:
                            raise ClipRefused("too_large")
                        file.write(part)
                    clip = await asyncio.to_thread(_checked, file, size)
                    async with self._storing:
                        await self._store.put(clip, await asyncio.to_thread(_content, file))
                    return clip
        except TimeoutError:
            raise ClipRefused("time_limit") from None
        except EvaluationRefused, OSError:
            raise ClipRefused("unavailable") from None
        finally:
            self._uploads -= 1

    async def find(self, clip_id: str) -> StoredClip | None:
        return await self._store.find(clip_id)

    async def parts(self, clip_id: str, first: int, stop: int) -> AsyncGenerator[bytes]:
        while first < stop:
            part = await self._store.read(clip_id, first, min(PART_BYTES, stop - first))
            if not part:
                raise EvaluationRefused("unavailable")
            yield part
            first += len(part)

    async def can_be_saved(self, clip: Clip) -> bool:
        found = await self.find(clip.id)
        return (
            found is not None and found.clip == clip and self._clock() - found.stored_at < SAVE_AGE
        )

    async def used(self, clips: Iterable[Clip]) -> bool:
        """Whether a version uses any of these clips."""
        return not {clip.id for clip in clips}.isdisjoint(await self._versions.clips())

    async def discard(self, clips: Sequence[Clip]) -> None:
        """Delete these clips now, unless a version uses one of them."""
        if clips and not await self.used(clips):
            for clip in clips:
                # An earlier try may have deleted some of them.
                if await self.find(clip.id) is not None:
                    await self._store.delete(clip.id)

    async def clean(self) -> None:
        """Delete the old clips that no version uses; if that isn't certain, delete nothing."""
        complete = True
        try:
            old = await self._store.older_than(self._clock() - DELETE_AGE)
            used = await self._versions.clips() if old else set()
            for clip_id in old:
                if clip_id not in used:
                    try:
                        await self._store.delete(clip_id)
                    except EvaluationRefused:
                        complete = False
        except Exception:
            complete = False
        with suppress(Exception):
            self._telemetry.event("evaluation.clip_cleanup", "success" if complete else "failure")

    async def run(self) -> None:
        clock = asyncio.get_running_loop().time
        while True:
            next_pass = clock() + PASS_SECONDS
            await self.clean()
            await asyncio.sleep(max(0, next_pass - clock()))
