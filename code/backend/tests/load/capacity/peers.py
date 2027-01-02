"""Stand-ins for the database, the text model and the voice model (feature 735).

One small web server on this computer. It answers as slowly as the services did in `int`, with the
same spread in each run, and keeps the times that only it can see.
"""

import asyncio
import base64
import json
import math
import random
import re
import struct
import sys
import time
from collections.abc import Iterable
from typing import Any

from aiohttp import WSMsgType, web

from tests.doubles import live_closed, live_started, model_reply, model_stream

INT = "measured in int"
# Seconds, and where the number comes from. docs/capacity.md and research.md name the issues.
TIMES: dict[str, tuple[float, str]] = {
    "read of the database": (0.020, "a note, not a measurement"),
    "write to the database": (0.030, f"{INT}, 30 December to 2 January"),
    "one write in a hundred": (0.140, f"{INT}, 30 December to 2 January"),
    "routing agent": (1.3, f"{INT}: 2.9 s with a handover, less the answer"),
    "answer of an agent": (1.6, f"{INT}, #674"),
    "slower handover, one call in ten": (1.2, f"{INT}: 4.1 s instead of 2.9 s"),
    "greeting": (1.0, f"{INT}: sound after 2.4 s, less the first words"),
    "first words of the voice": (1.4, f"{INT}, #587"),
}
PIECE_SECONDS, PIECE_BYTES = 0.02, 960
SPEECH_SECONDS, REQUEST_SECONDS = 5.0, 10.0
CASE = re.compile(r"case (\d+) (\d+)( handover)?")


def piece(due: float) -> bytes:
    """20 ms of sound that carry the time at which they were due."""
    return struct.pack(">d", due).ljust(PIECE_BYTES, b"\x10")


def due_of(sound: bytes) -> float:
    return float(struct.unpack(">d", sound[:8])[0])


def seconds(name: str) -> float:
    return TIMES[name][0]


class Window:
    """The measured time; everything outside it doesn't count."""

    def __init__(self) -> None:
        self.start = self.end = math.inf

    def __contains__(self, moment: float) -> bool:
        return self.start <= moment < self.end


class Database:
    """As much of Cosmos DB as the real client needs; every other request is an error."""

    def __init__(self, window: Window, slower: float = 0.0) -> None:
        self.window, self.slower = window, slower
        self.documents: dict[tuple[str, str], dict[str, Any]] = {}
        self.counts = {"reads": 0, "writes": 0, "repeated": 0}
        self.version, self.chance = 0, random.Random(735)

    def count(self, kind: str) -> None:
        if time.monotonic() in self.window:
            self.counts[kind] += 1

    async def read(self) -> None:
        self.count("reads")
        await asyncio.sleep(seconds("read of the database") + self.slower)

    async def write(self) -> None:
        self.count("writes")
        slow = self.chance.random() < 0.01
        name = "one write in a hundred" if slow else "write to the database"
        await asyncio.sleep(seconds(name) + self.slower)

    def keep(self, key: tuple[str, str], document: dict[str, Any], status: int) -> web.Response:
        self.version += 1
        etag = f'"{self.version}"'
        self.documents[key] = {**document, "_etag": etag, "_ts": int(time.time())}
        return web.json_response(self.documents[key], status=status, headers={"etag": etag})

    async def account(self, request: web.Request) -> web.Response:
        places = [{"name": "here", "databaseAccountEndpoint": str(request.url.origin())}]
        return web.json_response(
            {
                "id": "capacity",
                "writableLocations": places,
                "readableLocations": places,
                "userConsistencyPolicy": {"defaultConsistencyLevel": "Strong"},
            }
        )

    async def container(self, request: web.Request) -> web.Response:
        name = request.match_info["container"]
        key = {"paths": ["/id"], "kind": "Hash", "version": 2}
        return web.json_response({"id": name, "_rid": "capacity", "partitionKey": key})

    async def ranges(self, _request: web.Request) -> web.Response:
        only = {"id": "0", "_rid": "capacity", "minInclusive": "", "maxExclusive": "FF"}
        return web.json_response({"_rid": "capacity", "PartitionKeyRanges": [only], "_count": 1})

    async def create(self, request: web.Request) -> web.Response:
        if request.headers.get("x-ms-documentdb-isquery", "").lower() == "true":
            await self.read()
            return web.json_response({"_rid": "capacity", "Documents": [], "_count": 0})
        document = await request.json()
        await self.write()
        key = request.match_info["container"], document["id"]
        if key in self.documents:
            return web.json_response({"code": "Conflict"}, status=409)
        return self.keep(key, document, 201)

    async def document(self, request: web.Request) -> web.Response:
        key = request.match_info["container"], request.match_info["document"]
        if request.method == "GET":
            await self.read()
        else:
            document = await request.json()
            await self.write()
        found = self.documents.get(key)
        if found is None:
            return web.json_response({"code": "NotFound"}, status=404)
        if request.method == "GET":
            return web.json_response(found, headers={"etag": found["_etag"]})
        if request.headers.get("if-match", found["_etag"]) != found["_etag"]:
            self.count("repeated")
            return web.json_response({"code": "PreconditionFailed"}, status=412)
        return self.keep(key, document, 200)

    def routes(self) -> Iterable[web.RouteDef]:
        # The client ends every address with a slash.
        container = "/dbs/{database}/colls/{container}"
        return [
            web.get("/", self.account),
            web.get(container + "/", self.container),
            web.get(container + "/pkranges/", self.ranges),
            web.post(container + "/docs/", self.create),
            web.get(container + "/docs/{document}/", self.document),
            web.put(container + "/docs/{document}/", self.document),
        ]


class Models:
    """The text model and the voice model, and what they saw of each request."""

    def __init__(self, window: Window, slower: float = 0.0) -> None:
        self.window, self.slower = window, slower
        self.calls = 0
        # For each request: when it was handed over, when the answer came, and the model's work.
        self.asked: dict[tuple[int, int], float] = {}
        self.answered: dict[tuple[int, int], float] = {}
        self.working: dict[tuple[int, int], list[tuple[float, float]]] = {}
        self.handovers = 0
        self.sound_in: list[float] = []
        self.open: set[Call] = set()
        self.own: list[float] = []

    async def text(self, request: web.Request) -> web.StreamResponse:
        start, raw = time.monotonic(), await request.text()
        body, cases = json.loads(raw), CASE.findall(raw)
        if not cases:
            await asyncio.sleep(seconds("greeting") + self.slower)
            reply, call = "Hello, how can I help you?", None
        else:
            case, number, handover = cases[-1]
            routing = handover and "Synthetic routing prompt" in body["instructions"]
            wait = seconds("routing agent" if routing else "answer of an agent")
            if routing and int(case) % 10 == 0:
                wait += seconds("slower handover, one call in ten")
            await asyncio.sleep(wait + self.slower)
            reply = None if routing else f"This is the answer to case {case} {number}."
            call = (self.destination(body), {}) if routing else None
            self.handovers += bool(routing)
            span = start, time.monotonic()
            self.working.setdefault((int(case), int(number)), []).append(span)
        if not body.get("stream"):
            return web.json_response(model_reply(reply, call))
        events = b"".join(model_stream(reply, call))
        return web.Response(body=events, content_type="text/event-stream")

    def waiting(self) -> list[float]:
        """Pieces from callers that are still on their way, with their delay so far."""
        now, found = time.monotonic(), []
        for call in self.open:
            due = max(self.window.start, (call.heard or 0.0) + PIECE_SECONDS)
            while due < self.window.end:
                found.append((now - due) * 1000)
                due += PIECE_SECONDS
        return found

    @staticmethod
    def destination(body: dict[str, Any]) -> str:
        """The handover tool whose description names the entry of the other community."""
        found: list[str] = [
            tool["name"]
            for tool in body["tools"]
            if tool["name"].startswith("handover_")
            and "Synthetic beta routing" in tool["description"]
        ]
        return found[0]

    async def voice(self, request: web.Request) -> web.WebSocketResponse:
        socket = web.WebSocketResponse(max_msg_size=2**20)
        await socket.prepare(request)
        call = Call(self, socket, self.calls)
        self.calls += 1
        self.open.add(call)
        tasks = [asyncio.create_task(call.speak()), asyncio.create_task(call.ask())]
        try:
            async for message in socket:
                if message.type is WSMsgType.TEXT:
                    await call.receive(json.loads(message.data))
        finally:
            self.open.discard(call)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        return socket


class Call:
    """One connection to the voice model."""

    def __init__(self, models: Models, socket: web.WebSocketResponse, number: int) -> None:
        self.models, self.socket, self.number = models, socket, number
        self.start: dict[str, Any] = {}
        self.began = time.monotonic()
        self.events = 0
        self.speaking = asyncio.Event()
        self.first = self.until = 0.0
        self.heard: float | None = None
        self.sent: list[float] = []

    async def send(self, kind: str, **fields: Any) -> None:
        self.events += 1
        event = {"event_id": f"event_{self.number}_{self.events}", "type": kind, **fields}
        await self.socket.send_str(json.dumps(event))

    def milliseconds(self) -> float:
        return (time.monotonic() - self.began) * 1000

    async def receive(self, event: dict[str, Any]) -> None:
        kind, now = event["type"], time.monotonic()
        if kind == "session.input_audio.append":
            due = due_of(base64.b64decode(event["audio"]))
            if due in self.models.window:
                self.models.sound_in.append((now - due) * 1000)
            self.heard = due
        elif kind == "session.start":
            self.start, self.began = event, now
            await self.socket.send_str(live_started(event, f"live_{self.number}"))
        elif kind == "session.close":
            length = self.milliseconds() / 1000
            await self.socket.send_str(live_closed(self.start, f"live_{self.number}", length))
            await self.socket.close()
        elif kind.endswith(".append"):
            if "event_id" in event:
                await self.send(f"{kind}ed", client_event_id=event["event_id"])
            if kind == "session.commentary.append":
                self.say(event["content"], now)

    def say(self, content: str, now: float) -> None:
        for case, number, _ in CASE.findall(content):
            self.models.answered.setdefault((int(case), int(number)), now)
        first = now + seconds("first words of the voice") + self.models.slower
        if first > self.until:
            self.first = first
        self.until = first + SPEECH_SECONDS
        self.speaking.set()

    async def speak(self) -> None:
        """Speak in pieces that are due every 20 ms, with their words once a second."""
        count = 0
        while True:
            await self.speaking.wait()
            due = self.first
            while due < self.until:
                await asyncio.sleep(due - time.monotonic())
                now = time.monotonic()
                if due in self.models.window:
                    self.sent.append(due)
                    self.models.own.append((now - due) * 1000)
                if count % 50 == 0:
                    at = self.milliseconds()
                    await self.send(
                        "session.output_transcript.delta",
                        delta=" and so on",
                        start_ms=at,
                        end_ms=at + 1000,
                    )
                sound = base64.b64encode(piece(due)).decode()
                await self.send("session.output_audio.delta", delta=sound)
                count, due = count + 1, due + PIECE_SECONDS
            self.speaking.clear()

    async def ask(self) -> None:
        """Hand over a request every ten seconds; the first one asks for the handover."""
        while self.models.window.start == math.inf:  # noqa: ASYNC110
            await asyncio.sleep(0.05)
        # Spread over the first seconds, as calls in an environment are.
        due = self.models.window.start + self.number % 10 * 0.5
        number = 0
        while due < self.models.window.end:
            await asyncio.sleep(due - time.monotonic())
            # The caller speaks now, so the voice stops.
            self.until = 0.0
            wish = " handover" if number == 0 else ""
            at = self.milliseconds()
            await self.send(
                "session.input_transcript.delta",
                delta=f" Please help me with case {self.number} {number}{wish}",
                start_ms=max(0.0, at - 800),
                end_ms=at,
            )
            self.models.asked[self.number, number] = time.monotonic()
            await self.send(
                "session.delegation.created",
                offset_ms=at,
                delegation={
                    "id": f"request_{self.number}_{number}",
                    "type": "delegation",
                    "target": "client",
                },
            )
            number, due = number + 1, due + REQUEST_SECONDS


def application(*, slower_model: float = 0.0, slower_database: float = 0.0) -> web.Application:
    window = Window()
    database, models = Database(window, slower_database), Models(window, slower_model)

    async def measure(request: web.Request) -> web.Response:
        window.start, window.end = await request.json()
        return web.json_response(None)

    async def unanswered(_request: web.Request) -> web.Response:
        return web.json_response(len(models.asked.keys() - models.answered.keys()))

    async def figures(_request: web.Request) -> web.Response:
        requests = [
            [asked, models.answered.get(case), models.working.get(case, [])]
            for case, asked in models.asked.items()
        ]
        return web.json_response(
            {
                "database": database.counts,
                "requests": requests,
                "handovers": models.handovers,
                "sound_in": models.sound_in + models.waiting(),
                "sent": [due for call in models.open for due in call.sent],
                "own": models.own,
            }
        )

    app = web.Application(client_max_size=2**24)
    app.add_routes(
        [
            web.post("/measure", measure),
            web.get("/measure", unanswered),
            web.get("/figures", figures),
            *database.routes(),
            web.post("/{path:.*}/responses", models.text),
            web.get("/live{rest:.*}", models.voice),
        ]
    )
    return app


if __name__ == "__main__":
    given = json.loads(sys.argv[1])
    web.run_app(
        application(slower_model=given["model"], slower_database=given["database"]),
        host="127.0.0.1",
        port=given["port"],
        print=None,
        access_log=None,
    )
