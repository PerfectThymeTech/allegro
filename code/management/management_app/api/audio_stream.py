"""What test recordings and clips share when a browser plays them: one range, sent in parts."""

import asyncio
import re
from collections.abc import AsyncGenerator

from fastapi import Response
from starlette.types import Message, Receive, Scope, Send

WRITE_TIMEOUT = 10
PRIVATE = {
    "Cache-Control": "private, no-store",
    "Cross-Origin-Resource-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
}


def decimal(value: str) -> int:
    # Even the longest possible audio fits in eight decimal digits.
    digits = value.lstrip("0")
    return int(digits or "0") if len(digits) <= 8 else 100_000_000


def byte_range(fields: list[str], size: int) -> tuple[int, int] | None:
    """Where the asked part starts and ends; None if nothing can answer it."""
    if not size:
        return None
    if not fields:
        return 0, size
    match = re.fullmatch(r"(?i:bytes)=([0-9]*)-([0-9]*)", fields[0])
    if len(fields) != 1 or not match:
        return None
    start, last = match.groups()
    if start:
        first = decimal(start)
        stop = min(size, decimal(last) + 1) if last else size
    else:
        first, stop = max(0, size - decimal(last)), size
    return (first, stop) if first < stop else None


def range_headers(fields: list[str], first: int, stop: int, size: int) -> dict[str, str]:
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Disposition": "inline",
        "Content-Length": str(stop - first),
    }
    if fields:
        headers["Content-Range"] = f"bytes {first}-{stop - 1}/{size}"
    return headers


async def _disconnect(receive: Receive) -> None:
    while (await receive())["type"] != "http.disconnect":
        pass


class AudioStream(Response):
    """Send the parts one after another, and stop as soon as the browser leaves."""

    interrupted = "audio_stream_interrupted"

    def __init__(
        self,
        chunks: AsyncGenerator[bytes],
        status: int,
        headers: dict[str, str],
        write_timeout: float = WRITE_TIMEOUT,
    ) -> None:
        super().__init__(status_code=status, headers=PRIVATE | headers, media_type="audio/wav")
        self.chunks, self.write_timeout = chunks, write_timeout

    def unavailable(self) -> Response:
        """The answer if not even the first part can be read."""
        raise NotImplementedError

    def sent(self) -> None:
        """Called after each part."""

    def ended(self, error: Exception | None) -> None:
        """Called after the last part, or with what stopped the stream."""

    async def _write(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def write(message: Message) -> None:
            async with asyncio.timeout(self.write_timeout):
                await send(message)

        remaining = int(self.headers["content-length"])
        started = False
        try:
            async for chunk in self.chunks:
                if not started:
                    started = True
                    await write(
                        {
                            "type": "http.response.start",
                            "status": self.status_code,
                            "headers": self.raw_headers,
                        }
                    )
                remaining -= len(chunk)
                await write(
                    {"type": "http.response.body", "body": chunk, "more_body": remaining > 0}
                )
                self.sent()
                if not remaining:
                    self.ended(None)
                    return
                del chunk
        except Exception as error:
            self.ended(error)
            if isinstance(error, OSError) and not isinstance(error, TimeoutError):
                return
        if not started:
            await self.unavailable()(scope, receive, write)
            return
        # Never append an error body to a partially delivered WAV.
        raise RuntimeError(self.interrupted) from None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        writer = asyncio.create_task(self._write(scope, receive, send))
        watcher = asyncio.create_task(_disconnect(receive))
        try:
            done, _ = await asyncio.wait((writer, watcher), return_when=asyncio.FIRST_COMPLETED)
            if writer in done:
                writer.result()
        finally:
            watcher.cancel()
            writer.cancel()
            await asyncio.gather(watcher, writer, return_exceptions=True)
            await self.chunks.aclose()
