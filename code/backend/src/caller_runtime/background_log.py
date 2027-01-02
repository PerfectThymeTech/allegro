"""Writes the log in a thread, so that a blocked output never holds up a conversation.

The event loop that writes the log also carries the sound of all calls. If nobody reads the output
of the container for a moment, a write waits, and so would every call.
"""

import json
import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from queue import Full, Queue
from threading import Lock, Thread
from typing import TextIO

WAITING_LINES = 4096
END_SECONDS = 2.0
# uvicorn has handlers of its own.
LOGGERS = (None, "uvicorn", "uvicorn.access")


class WaitingStream:
    """Takes lines without waiting; a thread writes them to the real stream in their order."""

    def __init__(self, stream: TextIO, room: int = WAITING_LINES) -> None:
        self._stream = stream
        self._lines: Queue[str | None] = Queue(room)
        self._dropped, self._lock, self._over = 0, Lock(), False
        self._writer = Thread(target=self._write, name="log", daemon=True)
        self._writer.start()

    def write(self, text: str) -> None:
        with self._lock:
            try:
                if self._dropped:
                    self._lines.put_nowait(_missing(self._dropped))
                    self._dropped = 0
                self._lines.put_nowait(text)
            except Full:
                self._dropped += 1

    def flush(self) -> None:
        """The thread flushes after each line."""

    def _write(self) -> None:
        while (text := self._lines.get()) is not None and not self._over:
            with suppress(Exception):
                self._stream.write(text)
                self._stream.flush()

    def close(self, end: float) -> None:
        """Write what still waits, but not longer than until `end` on the monotonic clock."""
        last = [_missing(self._dropped)] if self._dropped else []
        with suppress(Full):
            for line in (*last, None):
                self._lines.put(line, timeout=max(0.0, end - time.monotonic()))
            self._writer.join(max(0.0, end - time.monotonic()))
        self._over = True


def _missing(lines: int) -> str:
    event = {
        "timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "severity": "WARNING",
        "service": "caller-runtime",
        "event": "log.dropped",
        "outcome": "failure",
        "count": str(lines),
    }
    return json.dumps(event) + "\n"


@contextmanager
def background_log() -> Iterator[None]:
    """Let the handlers that write to the output of the process hand their lines to a thread."""
    handlers = [
        (handler, handler.stream)
        for name in LOGGERS
        for handler in logging.getLogger(name).handlers
        if type(handler) is logging.StreamHandler
    ]
    waiting = {id(stream): WaitingStream(stream) for _, stream in handlers}
    for handler, stream in handlers:
        handler.setStream(waiting[id(stream)])
    try:
        yield
    finally:
        # First back to the real output, so that no line comes after the last one of the thread.
        for handler, stream in handlers:
            handler.setStream(stream)
        end = time.monotonic() + END_SECONDS
        for lines in waiting.values():
            lines.close(end)
