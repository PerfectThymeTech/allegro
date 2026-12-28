"""A made-up runtime for spoken calls: two voice sessions in memory, spoken in real time."""

import asyncio
import json
import struct
from types import SimpleNamespace
from unittest.mock import AsyncMock

from websockets.exceptions import ConnectionClosedOK

from management_app.adapters.backend_connection import TurnPermits
from management_app.adapters.caller_voice_client import CallerVoiceClient

LOUD = struct.pack("<h", 4000) * 480
QUIET = bytes(960)


class Session:
    """One voice session, seen from the runtime."""

    def __init__(self, runtime, url, start=None):
        self.runtime, self.simulated = runtime, url.endswith("/caller-voice")
        self.waiting, self.sequence, self.frames = asyncio.Queue(), 0, 0
        self.generation = 1
        self.controls, self.heard, self.played, self.closed_at = [], 0, 0, None
        self.ended = False
        self.id = "session-caller" if self.simulated else "session-allegro"

    async def recv(self):
        found = await self.waiting.get()
        if isinstance(found, Exception):
            raise found
        return found

    async def send(self, data):
        assert self.closed_at is None
        if self.ended:
            raise ConnectionClosedOK(None, None)
        if isinstance(data, bytes):
            assert not self.simulated, "the caller's side gets no sound"
            self.heard += data[9:] == LOUD
            _, generation, sequence = struct.unpack(">BII", data[:9])
            if generation < self.generation:
                # On its way when an interruption began a new one; the runtime drops it too.
                return
            if sequence > self.runtime.credit_until:
                return
            self.put("audio.credit", availableSamples=6000, acceptedAudioSequence=sequence)
            return
        message = json.loads(data)
        if "permit" in message:
            self.start = message
            self.runtime.begin(self)
            return
        self.controls.append(message)
        if message["type"] == "audio.played":
            self.played = message["audioSequence"]
        elif message["type"] == "turn":
            self.runtime.asked.append(message)
            self.runtime.work(self.runtime.reply(message))

    async def close(self):
        self.closed_at = asyncio.get_running_loop().time()

    def put(self, kind, **fields):
        self.sequence += 1
        self.waiting.put_nowait(
            json.dumps(
                {
                    "type": kind,
                    "sessionId": self.id,
                    "sequence": self.sequence,
                    "generation": self.generation,
                }
                | fields
            )
        )
        # The runtime closes the connection right after its last message.
        self.ended = self.ended or kind in {"ended", "error"}

    def words(self, text):
        self.put("transcript.delta", speaker="assistant", fragment=text)

    def sound(self, pcm=LOUD):
        self.frames += 1
        self.waiting.put_nowait(struct.pack(">BII", 1, self.generation, self.frames) + pcm)

    def interrupted(self):
        self.generation, self.frames = self.generation + 1, 0
        self.put("generation.changed", reason="interrupted")
        self.put("audio.credit", availableSamples=6000, acceptedAudioSequence=0)

    async def say(self, text, seconds=1.0, pcm=LOUD):
        if text:
            self.words(text)
        for _ in range(round(seconds * 50)):
            self.sound(pcm)
            await asyncio.sleep(0.02)


class Voices:
    """The runtime: greets, lets the caller say its `lines`, and answers each with `answers`."""

    def __init__(self, lines=(), answers=("An answer",)):
        self.lines, self.answers = list(lines), list(answers)
        self.asked, self.sessions, self.tasks, self.refusals = [], [], set(), {}
        self.credit_until = 10**9
        self.greeting = "Hello"
        # What the text model says about interrupting the next answer, turn by turn.
        self.interrupts = []

    @property
    def caller(self):
        return self.sessions[0]

    @property
    def allegro(self):
        return self.sessions[1]

    def client(self, clock):
        signer = SimpleNamespace(sign=lambda claims: claims.model_dump_json(by_alias=True))
        token = SimpleNamespace(token="synthetic-workload-token", expires_on=1e12)
        return CallerVoiceClient(
            origin="runtime.example",
            audience="made-up-audience",
            credential=SimpleNamespace(get_token=AsyncMock(return_value=token)),
            permits=TurnPermits(signer, clock),
            socket_factory=self.connect,
        )

    async def connect(self, url, **_):
        self.sessions.append(Session(self, url))
        return self.sessions[-1]

    def begin(self, session):
        if refusal := self.refusals.get("caller" if session.simulated else "allegro"):
            session.put("error", code=refusal)
            return
        if session.simulated:
            session.put("ready", expiresAt="made-up")
            return
        session.put("ready", agentId="agent-welcome")
        session.put("audio.credit", availableSamples=6000, acceptedAudioSequence=0)
        self.work(self.greet())

    async def greet(self):
        await asyncio.sleep(0.5)
        if self.greeting:
            await self.allegro.say(self.greeting)

    async def reply(self, turn):
        then, text = self.lines.pop(0) if self.lines else ("go_on", "More")
        interrupts = self.interrupts.pop(0) if self.interrupts else False
        await asyncio.sleep(0.5)
        self.caller.put("turn", id=turn["id"], next=then, interruptNext=interrupts)
        if then == "wait":
            return
        await self.caller.say(text, 1.0 if text else 0)
        if then == "go_on":
            await asyncio.sleep(0.5)
            await self.answer(self.answers.pop(0) if len(self.answers) > 1 else self.answers[0])

    async def answer(self, answer):
        if callable(answer):
            await answer(self.allegro)
        elif answer:
            await self.allegro.say(answer)

    def work(self, coroutine):
        task = asyncio.create_task(coroutine)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
