"""Seek in session time by decoding only intersecting v1 windows on a bounded pool."""

import asyncio
import json
import struct
import sys
import zlib
from array import array
from collections.abc import AsyncGenerator, Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from typing import NamedTuple, Protocol

from management_app.adapters.recording_store import (
    PART_LIMIT,
    WINDOW,
    CorruptRecording,
    Media,
    unique_fields,
)

RATE = 24_000
BIN_SAMPLES = 480
HEADER = 44
STREAMS = 5


class WindowReader(Protocol):
    async def read_window(self, media: Media, number: int) -> bytes: ...


def length(media: Media, start_ms: int) -> int:
    remaining = media.samples - start_ms * (RATE // 1000)
    return HEADER + 2 * remaining if remaining > 0 else 0


def _header(size: int) -> bytes:
    return struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        size - 8,
        b"WAVE",
        b"fmt ",
        16,
        1,
        1,
        RATE,
        RATE * 2,
        2,
        16,
        b"data",
        size - HEADER,
    )


class _Track(NamedTuple):
    size: int
    peaks: list[int]


def _descriptor(value: object, number: int, samples: int) -> _Track:
    if not isinstance(value, dict) or value.keys() != {"bytes", "peaks", "frames"}:
        raise CorruptRecording
    size, peaks, frames = value["bytes"], value["peaks"], value["frames"]
    if (
        type(size) is not int
        or not 0 < size <= PART_LIMIT
        or not isinstance(peaks, list)
        or len(peaks) != (samples + BIN_SAMPLES - 1) // BIN_SAMPLES
        or any(type(p) is not int or not 0 <= p <= 32768 for p in peaks)
        or not isinstance(frames, list)
        or len(frames) > 4096
    ):
        raise CorruptRecording
    previous = end = 0
    for frame in frames:
        if not isinstance(frame, list) or len(frame) != 3 or any(type(n) is not int for n in frame):
            raise CorruptRecording
        observed, offset, count = frame
        # A frame continuing from the previous window keeps its original observation.
        if (
            observed < previous
            or offset != max(end, observed - number * WINDOW)
            or not 0 < count <= samples - offset
        ):
            raise CorruptRecording
        previous, end = observed, offset + count
    return _Track(size, peaks)


def _inflate(data: bytes, samples: int) -> bytes:
    decoder = zlib.decompressobj()
    pcm = decoder.decompress(data, 2 * samples + 1)
    if len(pcm) != 2 * samples or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise CorruptRecording
    return pcm


def _mix(left: bytes, right: bytes) -> bytes:
    caller, assistant = array("h", left), array("h", right)
    if sys.byteorder == "big":
        caller.byteswap()
        assistant.byteswap()
    for i, sample in enumerate(assistant):
        caller[i] = max(-32768, min(32767, caller[i] + sample))
    if sys.byteorder == "big":
        caller.byteswap()
    return caller.tobytes()


def _tracks(data: bytes, media: Media, number: int) -> dict[str, _Track]:
    samples = min(WINDOW, media.samples - number * WINDOW)
    try:
        header = json.loads(data.decode(), object_pairs_hook=unique_fields)
        if (
            not isinstance(header, dict)
            or header.keys() != {"version", "window", "samples", "caller", "assistant"}
            or any(
                type(header[k]) is not int or header[k] != v
                for k, v in (("version", 1), ("window", number), ("samples", samples))
            )
        ):
            raise CorruptRecording
        tracks = {key: _descriptor(header[key], number, samples) for key in ("caller", "assistant")}
        left, right = tracks["caller"].size, tracks["assistant"].size
        start, end = media.windows[number]
        if 4 + len(data) + left + right != end - start:
            raise CorruptRecording
        others = len(media.windows) - 1
        for total, current in ((media.caller_bytes, left), (media.assistant_bytes, right)):
            if not others <= total - current <= others * PART_LIMIT:
                raise CorruptRecording
        return tracks
    except ValueError, RecursionError:
        raise CorruptRecording from None


def _decode(data: bytes, media: Media, number: int, track: str) -> bytes:
    samples = min(WINDOW, media.samples - number * WINDOW)
    try:
        size = struct.unpack_from("<I", data)[0]
        if not 0 < size <= PART_LIMIT:
            raise CorruptRecording
        start = 4 + size
        tracks = _tracks(data[4:start], media, number)
        split = start + tracks["caller"].size
        if split + tracks["assistant"].size != len(data):
            raise CorruptRecording
        caller = _inflate(data[start:split], samples)
        assistant = _inflate(data[split:], samples)
    except struct.error, zlib.error:
        raise CorruptRecording from None
    if track == "both":
        return _mix(caller, assistant)
    return caller if track == "caller" else assistant


class Playback:
    def __init__(self, saturation: Callable[[float], None] | None = None) -> None:
        self._executor = ThreadPoolExecutor(max_workers=STREAMS, thread_name_prefix="playback")
        self._saturation = saturation
        self._active = 0
        self._detached = 0

    def acquire(self) -> bool:
        if self._active + self._detached >= STREAMS:
            return False
        self._active += 1
        self._report()
        return True

    def release(self) -> None:
        self._active -= 1
        self._report()

    def _report(self) -> None:
        if self._saturation:
            self._saturation((self._active + self._detached) / STREAMS)

    def close(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _finished[T](self, job: asyncio.Future[T]) -> None:
        self._detached -= 1
        self._report()
        if not job.cancelled():
            job.exception()

    async def _run[T](self, work: Callable[[], T]) -> T:
        job = asyncio.get_running_loop().run_in_executor(self._executor, work)
        try:
            return await asyncio.shield(job)
        except asyncio.CancelledError:
            # Cancellation does not stop a running thread. Keep its slot until it exits.
            self._detached += 1
            job.add_done_callback(self._finished)
            raise

    async def window_peaks(self, data: bytes, media: Media, number: int, track: str) -> list[int]:
        tracks = await self._run(partial(_tracks, data, media, number))
        return tracks[track].peaks

    async def chunks(
        self,
        reader: WindowReader,
        media: Media,
        track: str,
        start_ms: int,
        first: int,
        stop: int | None,
    ) -> AsyncGenerator[bytes]:
        """Return a half-open byte slice of the suffix WAV, validating before the first byte."""
        size = length(media, start_ms)
        if not size:
            return
        if stop is None:
            stop = size
        prefix = _header(size)[first:stop]
        if stop <= HEADER:
            yield prefix
            return
        origin = 2 * start_ms * (RATE // 1000)
        begin = origin + max(0, first - HEADER)
        end = origin + stop - HEADER
        width = 2 * WINDOW
        for number in range(begin // width, (end - 1) // width + 1):
            data = await reader.read_window(media, number)
            raw = await self._run(partial(_decode, data, media, number, track))
            offset = number * width
            yield prefix + raw[max(0, begin - offset) : end - offset]
            prefix = b""
            del raw, data
