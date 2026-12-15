"""Render time-aligned PCM into bounded, independently readable v1 append blocks."""

import json
import struct
import sys
import zlib
from array import array
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Literal

type Direction = Literal["caller", "assistant"]
RATE = 24_000
WINDOW = 5 * RATE
LIMIT = 600 * RATE
TRACK_LIMIT = 28 * 1024**2


def _json(value: object, limit: int) -> bytes:
    payload = json.dumps(value, separators=(",", ":")).encode()
    if len(payload) > limit:
        raise ValueError("recording_format_limit")
    return payload


@dataclass
class _Track:
    pcm: bytearray = field(default_factory=bytearray)
    frames: list[tuple[int, int, int]] = field(default_factory=list)

    def encode(self, samples: int) -> tuple[dict[str, object], bytes]:
        raw = self.pcm.ljust(samples * 2, b"\0")
        data = zlib.compress(raw, 1)
        if len(data) > 256 * 1024:
            raise ValueError("recording_stream_limit")
        amplitudes = array("h", raw)
        if sys.byteorder == "big":
            amplitudes.byteswap()
        peaks = [max(map(abs, amplitudes[i : i + 480])) for i in range(0, samples, 480)]
        return {"bytes": len(data), "frames": self.frames, "peaks": peaks}, data


class Encoder:
    """Consume observations in FIFO order. Drain each iterator before the next call."""

    def __init__(self) -> None:
        self.reason: str | None = None
        self.samples = self.caller_bytes = self.assistant_bytes = self._position = 0
        self._ends: dict[Direction, int] = {"caller": 0, "assistant": 0}
        self._pending: dict[tuple[Direction, int], _Track] = {}
        self._windows: list[tuple[int, int]] = []

    def push(self, observed: int, direction: Direction, pcm: bytes) -> Iterator[bytes]:
        if self.reason:
            return
        if observed < self.samples or not pcm or len(pcm) % 2:
            raise ValueError("invalid_recording_frame")
        if observed >= LIMIT:
            self.reason = "duration_limit"
            return
        yield from self.advance(observed)
        if self.reason:
            return

        start = max(observed, self._ends[direction])
        while pcm and start < LIMIT:
            number, offset = divmod(start, WINDOW)
            if number >= len(self._windows) + 2:
                self.reason = "queue_full"
                return
            track = self._pending.setdefault((direction, number), _Track())
            if len(track.frames) >= 4096:
                self.reason = "queue_full"
                return
            count = min(len(pcm) // 2, WINDOW - offset)
            track.frames.append((observed, offset, count))
            track.pcm.extend(bytes(offset * 2 - len(track.pcm)))
            track.pcm.extend(pcm[: count * 2])
            pcm = pcm[count * 2 :]
            start += count
            self._ends[direction] = start
        if start >= LIMIT:
            self.reason = "duration_limit"

    def advance(self, observed: int) -> Iterator[bytes]:
        while not self.reason and self.samples + WINDOW <= min(observed, LIMIT):
            yield from self._flush(WINDOW)

    def finish(self, elapsed: int, complete: bool) -> Iterator[bytes]:
        last = max(self._ends.values())
        if not last:
            return
        if elapsed >= LIMIT:
            self.reason = self.reason or "duration_limit"
        end = min(LIMIT, max(last, elapsed))
        while self.samples < end and self.reason != "size_limit":
            yield from self._flush(min(WINDOW, end - self.samples))
        yield self.terminal(complete)

    def terminal(self, complete: bool) -> bytes:
        if not self.samples:
            return self._index("failed")
        return self._index("complete" if complete and not self.reason else "incomplete")

    def _flush(self, samples: int) -> Iterator[bytes]:
        number = len(self._windows)
        caller, left = self._pending.pop(("caller", number), _Track()).encode(samples)
        assistant, right = self._pending.pop(("assistant", number), _Track()).encode(samples)
        largest = max(self.caller_bytes + len(left), self.assistant_bytes + len(right))
        if largest >= TRACK_LIMIT:
            self.reason = "size_limit"
            if largest > TRACK_LIMIT:
                return
        header = _json(
            {
                "version": 1,
                "window": number,
                "samples": samples,
                "caller": caller,
                "assistant": assistant,
            },
            256 * 1024,
        )
        data = struct.pack("<I", len(header)) + header + left + right
        self._windows.append((self._position, self._position + len(data)))
        self.caller_bytes += len(left)
        self.assistant_bytes += len(right)
        self.samples += samples
        block = data + self._index("open")
        self._position += len(block)
        yield block

    def _index(self, state: str) -> bytes:
        payload = _json(
            {
                "state": state,
                "samples": self.samples,
                "callerBytes": self.caller_bytes,
                "assistantBytes": self.assistant_bytes,
                "windows": self._windows,
            },
            8192,
        )
        return payload + struct.pack("<I", len(payload)) + b"REC1"
