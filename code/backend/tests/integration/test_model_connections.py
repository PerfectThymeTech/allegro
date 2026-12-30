"""The connections of a conversation to the model, against a local server that counts them.

The adapter uses its real connections. Only the address changes, from the approved host to the local
server, so nothing here needs a certificate.
"""

import asyncio
import json
from types import SimpleNamespace

import httpx2
import pytest
from agents import ModelSettings
from agents.models.interface import ModelTracing

from caller_runtime.adapters import foundry_text
from caller_runtime.adapters.foundry_text import FoundryTextAdapter
from tests.integration.test_text_models import FAST, STRONG
from tests.integration.test_text_models import talk as talk
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import model_reply, model_stream
from tests.unit.test_conversation import text_execution_case as text_execution_case

pytestmark = pytest.mark.anyio

POOL = foundry_text.connection_pool
PROMPT = {"instructions": "Synthetic instructions", "prompt": "Synthetic question"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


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


@pytest.fixture
async def server(monkeypatch):
    server = ModelServer()
    listener = await asyncio.start_server(server.serve, "127.0.0.1", 0)
    port = listener.sockets[0].getsockname()[1]
    monkeypatch.setattr(foundry_text, "connection_pool", lambda: ToLocal(port))
    yield server
    server.over.set()
    listener.close()
    for _, writer in server.connections:
        writer.close()


@pytest.fixture
async def conversation(talk, server):
    """Conversations that each have an adapter of their own, with its own connections."""
    tokens = iter(range(100))
    opened = []

    class Credential:
        async def get_token(self, scope):
            return SimpleNamespace(
                token=f"token-{next(tokens)}", expires_on=talk.clock.utc_now().timestamp() + 900
            )

    await talk.start("text")
    slot = talk.controller.policy.slot

    def start():
        adapter = FoundryTextAdapter(
            endpoint="https://approved-fixture.openai.azure.com",
            deployment=STRONG,
            fast_deployment=FAST,
            approved_hosts=frozenset({"approved-fixture.openai.azure.com"}),
            credential=Credential(),
            admission=talk.service,
            utc_now=talk.clock.utc_now,
            max_input_tokens=16384,
            max_output_tokens=512,
        )
        opened.append(adapter)

        async def ask(fast=False):
            """One streamed answer, up to its last event."""
            events = adapter.model_for(slot, talk.work(), fast=fast).stream_response(
                system_instructions="Synthetic instructions",
                input="Synthetic question",
                model_settings=ModelSettings(),
                tools=[],
                output_schema=None,
                handoffs=[],
                tracing=ModelTracing.DISABLED,
            )
            return [event.type async for event in events][-1]

        async def ready():
            await adapter.ready(slot, talk.work(), instructions="Synthetic instructions")

        async def greeting(fast):
            return await adapter.greeting(slot, talk.work(), fast=fast, **PROMPT)

        return SimpleNamespace(adapter=adapter, ask=ask, ready=ready, greeting=greeting)

    yield start
    for adapter in opened:
        await adapter.settle_abandoned()
        await adapter.close()


async def test_five_turns_with_both_models_use_one_connection(conversation, server):
    call = conversation()
    for fast in (True, False, False, True, False):
        assert await call.ask(fast) == "response.completed"
    assert server.used == [1] * 5
    assert [request.model for request in server.requests] == [FAST, STRONG, STRONG, FAST, STRONG]
    # Each request signs in for itself.
    assert len({request.token for request in server.requests}) == 5


async def test_a_request_that_follows_at_once_waits_for_the_end_of_the_answer(
    conversation, server, monkeypatch
):
    monkeypatch.setattr(foundry_text, "CONNECTION_WAIT_SECONDS", 5)
    call, server.end = conversation(), asyncio.Event()
    await call.ask()
    following = asyncio.create_task(call.ask(fast=True))
    await until(lambda: call.adapter._active_operations)
    assert len(server.requests) == 1
    server.end.set()
    await following
    assert server.used == [1, 1]


async def test_after_the_wait_a_request_opens_a_second_connection_and_both_stay(
    conversation, server, monkeypatch
):
    assert foundry_text.CONNECTION_WAIT_SECONDS == 0.05
    monkeypatch.setattr(foundry_text, "ANSWER_END_SECONDS", 30)
    call, server.end = conversation(), asyncio.Event()
    clock = asyncio.get_running_loop().time
    await call.ask()
    started = clock()
    await call.ask()
    assert clock() - started >= 0.05
    assert server.used == [1, 2]
    server.end.set()
    await until(lambda: not call.adapter._endings)
    server.end = asyncio.Event()
    await call.ask()
    await call.ask()
    assert sorted(server.used[2:]) == [1, 2]


@pytest.mark.parametrize("fast", [True, False])
async def test_the_check_before_a_voice_call_opens_the_connection_of_the_greeting(
    conversation, server, fast
):
    call = conversation()
    await call.ready()
    assert await call.greeting(fast) == "Synthetic greeting"
    assert server.used == [1, 1]
    assert [request.model for request in server.requests] == [STRONG, FAST if fast else STRONG]


async def test_without_a_check_the_greeting_opens_the_connection_of_the_first_turn(
    conversation, server
):
    call = conversation()
    await call.greeting(True)
    await call.ask()
    assert server.used == [1, 1]


@pytest.mark.parametrize("hold", ["before", "middle"])
async def test_a_cut_request_closes_its_connection_and_is_not_sent_again(
    conversation, server, hold
):
    call, server.hold = conversation(), hold
    call.adapter._request_cap = 0.5
    asking = asyncio.create_task(call.ask())
    await server.held.wait()
    asking.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asking
    await until(lambda: not server.open(1))
    await call.adapter.drained()
    assert server.used == [1]
    server.hold = None
    await call.ask()
    assert server.used == [1, 2]


async def test_a_connection_that_the_service_closed_is_replaced(conversation, server):
    call = conversation()
    await call.ask()
    await until(lambda: not call.adapter._endings)
    _, writer = server.connections[0]
    writer.close()
    await writer.wait_closed()
    assert await call.ask() == "response.completed"
    assert server.used == [1, 2]


async def test_a_connection_is_closed_after_its_time_without_use(conversation, server, monkeypatch):
    assert foundry_text.IDLE_CONNECTION_SECONDS == 60
    monkeypatch.setattr(foundry_text, "IDLE_CONNECTION_SECONDS", 0)
    call = conversation()
    await call.ask()
    await call.ask()
    assert server.used == [1, 2]


async def test_an_answer_that_does_not_end_is_cut_and_holds_nothing_up(conversation, server):
    assert foundry_text.ANSWER_END_SECONDS == 1
    call, server.end = conversation(), asyncio.Event()
    assert await call.ask() == "response.completed"
    # The answer is there, and nothing counts as running any more.
    assert server.open(1) and not call.adapter._active_operations and not call.adapter.draining
    await until(lambda: not server.open(1))
    assert not call.adapter._endings
    await call.adapter.close()
    assert call.adapter.disposed


async def test_the_end_of_a_conversation_does_not_wait_for_the_end_of_an_answer(
    conversation, server, monkeypatch
):
    monkeypatch.setattr(foundry_text, "ANSWER_END_SECONDS", 30)
    call, server.end = conversation(), asyncio.Event()
    await call.ask()
    async with asyncio.timeout(5):
        await call.adapter.close()
    assert call.adapter.disposed
    await until(lambda: not server.open(1))


async def test_two_conversations_never_share_a_connection(conversation, server):
    first, second = conversation(), conversation()
    for call in (first, second, first, second):
        await call.ask()
    assert server.used == [1, 2, 1, 2]
    # The end of one leaves the other one's connection open.
    await first.adapter.close()
    await until(lambda: not server.open(1))
    await second.ask()
    assert server.used == [1, 2, 1, 2, 2]


async def test_a_request_that_outlives_its_conversation_closes_the_connections(
    conversation, server
):
    call, server.hold = conversation(), "middle"
    call.adapter._request_cap = 0.5
    asking = asyncio.create_task(call.ask())
    await server.held.wait()
    asking.cancel()
    with pytest.raises(asyncio.CancelledError):
        await asking
    await call.adapter.close()
    assert not call.adapter.disposed and server.open(1)
    await call.adapter.drained()
    assert call.adapter.disposed
    await until(lambda: not server.open(1))
