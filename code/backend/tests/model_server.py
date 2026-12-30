"""A local model server that counts connections and requests.

The adapter uses its real connections. Only the address changes, from the approved host to the local
server, so nothing here needs a certificate.
"""

import asyncio
import json
from types import SimpleNamespace

import httpx2

from caller_runtime.adapters import foundry_text
from tests.doubles import model_reply, model_stream

POOL = foundry_text.connection_pool


class ToLocal(httpx2.AsyncBaseTransport):
    """The adapter's own connections, sent to the local server."""

    def __init__(self, port):
        self.port, self.pool = port, POOL()

    async def handle_async_request(self, request):
        request.url = request.url.copy_with(scheme="http", host="127.0.0.1", port=self.port)
        return await self.pool.handle_async_request(request)

    async def aclose(self):
        await self.pool.aclose()


async def until(condition):
    async with asyncio.timeout(5):
        while not condition():  # noqa: ASYNC110
            await asyncio.sleep(0.001)


class ModelServer:
    """`hold` stops an answer before it starts or in the middle, `end` only its very end."""

    def __init__(self):
        self.connections, self.requests = [], []
        self.hold, self.end = None, None
        self.held, self.over = asyncio.Event(), asyncio.Event()

    @property
    def used(self):
        """The number of the connection that each request used."""
        return [request.connection for request in self.requests]

    def open(self, number):
        reader, writer = self.connections[number - 1]
        return not reader.at_eof() and not writer.is_closing()

    async def serve(self, reader, writer):
        self.connections.append((reader, writer))
        number = len(self.connections)
        try:
            while True:
                head = (await reader.readuntil(b"\r\n\r\n")).decode()
                headers = dict(
                    line.lower().split(": ", 1) for line in head.splitlines()[1:] if line
                )
                body = json.loads(await reader.readexactly(int(headers["content-length"])))
                self.requests.append(
                    SimpleNamespace(
                        model=body["model"], token=headers["authorization"], connection=number
                    )
                )
                await self.answer(writer, body.get("stream"))
        except ConnectionError, asyncio.IncompleteReadError:
            pass
        finally:
            writer.close()

    async def answer(self, writer, stream):
        if self.hold == "before":
            self.held.set()
            await self.over.wait()
        if not stream:
            data = json.dumps(model_reply("Synthetic greeting")).encode()
            kind = "Content-Type: application/json\r\nContent-Length: " + str(len(data))
            writer.write(f"HTTP/1.1 200 OK\r\n{kind}\r\n\r\n".encode() + data)
            return
        kind = "Content-Type: text/event-stream\r\nTransfer-Encoding: chunked"
        writer.write(f"HTTP/1.1 200 OK\r\n{kind}\r\n\r\n".encode())
        for count, data in enumerate(model_stream("Synthetic answer", None)):
            writer.write(f"{len(data):x}\r\n".encode() + data + b"\r\n")
            if self.hold == "middle" and count == 1:
                self.held.set()
                await self.over.wait()
        if self.end is not None:
            await self.end.wait()
        writer.write(b"0\r\n\r\n")
