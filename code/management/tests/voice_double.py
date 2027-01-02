"""A made-up runtime for spoken calls: two voice sessions in memory, spoken in real time.

Like the real voice model, each side sends sound for the whole call, silence included.
"""

import asyncio
import base64
import json
import struct
from collections import deque
from statistics import fmean
from types import SimpleNamespace
from unittest.mock import AsyncMock

from websockets.exceptions import ConcurrencyError, ConnectionClosedOK

from management_app.adapters.backend_connection import TurnPermits
from management_app.adapters.caller_voice_client import CallerVoiceClient, samples_of

LOUD = struct.pack("<h", 4000) * 480
# The silence of the voice model has peaks of up to 34.
QUIET = struct.pack("<h", 34) * 480
# The runtime holds sound back while this many frames, half a second, weren't played.
AHEAD = 25


def written(pcm):
    """The first samples as a log line, a span or a record would show them."""
    start = bytes(pcm[:12])
    return [repr(start)[2:-1], start.hex(), base64.b64encode(start).decode()]


class Session:
    """One voice session, seen from the runtime."""

    def __init__(self, runtime, url, start=None):
        self.runtime, self.simulated = runtime, url.endswith("/caller-voice")
        self.waiting, self.sequence = asyncio.Queue(), 0
        # How many loud frames there were up to each one, and until when the sound reaches.
        self.loud, self.sent_until = [0], 0.0
        self.acked, self.held = 0, deque()
        self.generation = 1
        self.controls, self.heard, self.played, self.closed_at = [], 0, 0, None
        self.received = []
        self.ended = self.reading = False
        self.id = "session-caller" if self.simulated else "session-allegro"

    async def recv(self):
        # Like the library, which refuses a second reader until the first one has ended.
        if self.reading:
            raise ConcurrencyError("recv() is already running")
        if self.ended and self.waiting.empty():
            raise ConnectionClosedOK(None, None)
        self.reading = True
        try:
            found = await self.waiting.get()
        finally:
            self.reading = False
        if isinstance(found, Exception):
            raise found
        return found

    async def send(self, data):
        assert self.closed_at is None
        if self.ended:
            raise ConnectionClosedOK(None, None)
        if isinstance(data, bytes):
            assert not self.simulated, "the caller's side gets no sound"
            self.received.append(data[9:])
            # The voice also counts through noise, which swings around zero.
            if fmean(samples_of(data[9:])) > 2000:
                self.heard += 1
                self.runtime.hears()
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
        if message["type"] == "audio.played" and message["generation"] == self.generation:
            self.acked = message["audioSequence"]
            self.played = self.loud[self.acked]
            while self.held and len(self.loud) <= self.acked + AHEAD:
                self._send(self.held.popleft())
        elif message["type"] == "turn" and not isinstance(message["id"], str):
            self.put("error", code="invalid_request")
        elif message["type"] == "turn":
            self.runtime.asked.append(message)
            self.runtime.work(self.runtime.reply(message))
        elif message["type"] == "drop" and message["id"] != self.runtime.asked[-1]["id"]:
            self.put("error", code="invalid_control")
        elif message["type"] == "stop" and not self.runtime.silent:
            for timing in [] if self.simulated else self.runtime.last_times:
                self.put("turn.timing", timing=timing)
            self.put("ended", code="stopped")
        elif message["type"] == "drop":
            self.runtime.dropped.append(message["id"])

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

    def words(self, text, seconds=0.1):
        start = round(asyncio.get_running_loop().time() * 1000)
        self.put(
            "transcript.delta",
            speaker="assistant",
            fragment=text,
            start_ms=start,
            end_ms=start + round(seconds * 1000),
        )

    def sound(self, pcm=LOUD):
        self.sent_until = max(self.sent_until, asyncio.get_running_loop().time()) + 0.02
        self._frame(pcm)

    def _frame(self, pcm):
        if self.held or len(self.loud) > self.acked + AHEAD:
            self.held.append(pcm)
        else:
            self._send(pcm)

    def _send(self, pcm):
        header = struct.pack(">BII", 1, self.generation, len(self.loud))
        self.loud.append(self.loud[-1] + (pcm == LOUD))
        self.waiting.put_nowait(header + pcm)

    async def line(self):
        """Silence, whenever nobody speaks, until the session ends."""
        loop = asyncio.get_running_loop()
        self.sent_until = loop.time()
        while not self.ended and self.closed_at is None:
            while self.sent_until < loop.time() - 0.01:
                self.sent_until += 0.02
                self._frame(QUIET)
            await asyncio.sleep(0.02)

    def interrupted(self):
        self.generation, self.loud = self.generation + 1, [0]
        self.acked = 0
        self.held.clear()
        self.sent_until = asyncio.get_running_loop().time()
        self.put("generation.changed", reason="interrupted")
        self.put("audio.credit", availableSamples=6000, acceptedAudioSequence=0)

    async def say(self, text, seconds=1.0, pcm=LOUD):
        if text:
            self.words(text, max(seconds, 0.1))
        for _ in range(round(seconds * 50)):
            self.sound(pcm)
            await asyncio.sleep(0.02)


class Voices:
    """The runtime: greets, lets the caller say its `lines`, and answers each with `answers`."""

    def __init__(self, lines=(), answers=("An answer",)):
        self.lines, self.answers = list(lines), list(answers)
        self.asked, self.sessions, self.tasks, self.refusals = [], [], set(), {}
        self.credit_until = 10**9
        # Allegro answers half a second after it heard the caller last.
        self.answering = None
        self.greeting = "Hello"
        # What `ready` says about a recording: an answer, or a function of the claim.
        self.recording = None
        # What the text model says about interrupting the next answer, turn by turn.
        self.interrupts = []
        # The turns whose words the app took back, and how long words arrive before their sound.
        self.dropped, self.breath = [], 0.0
        # The times that come only when the call stops, and whether a stop has no effect.
        self.last_times, self.silent = [], False

    @property
    def caller(self):
        return [session for session in self.sessions if session.simulated][-1]

    @property
    def allegro(self):
        return [session for session in self.sessions if not session.simulated][-1]

    def client(self, clock, telemetry=None):
        signer = SimpleNamespace(sign=lambda claims: claims.model_dump_json(by_alias=True))
        token = SimpleNamespace(token="synthetic-workload-token", expires_on=1e12)
        return CallerVoiceClient(
            origin="runtime.example",
            audience="made-up-audience",
            credential=SimpleNamespace(get_token=AsyncMock(return_value=token)),
            permits=TurnPermits(signer, clock),
            socket_factory=self.connect,
            telemetry=telemetry,
        )

    async def connect(self, url, **_):
        # While one side opens, the other one is open already.
        await asyncio.sleep(0.5)
        self.sessions.append(Session(self, url))
        return self.sessions[-1]

    def begin(self, session):
        if refusal := self.refusals.get("caller" if session.simulated else "allegro"):
            # No model worked at the start: an end in the place of `ready`.
            ended = refusal == "service_unavailable"
            session.put("ended" if ended else "error", code=refusal)
            return
        self.work(session.line())
        if session.simulated:
            session.put("ready", expiresAt="made-up")
            return
        claim = json.loads(session.start["permit"]).get("recording")
        named = {}
        if claim is not None and self.recording is not None:
            named = {"recording": self.recording(claim)}
        session.put("ready", agentId="agent-welcome", **named)
        session.put("audio.credit", availableSamples=6000, acceptedAudioSequence=0)
        self.work(self.greet())

    async def greet(self):
        await asyncio.sleep(0.5)
        self.allegro.put("agent.changed", agentId="agent-cards", communityId=None)
        if self.greeting:
            await self.allegro.say(self.greeting)

    async def reply(self, turn):
        then, text = self.lines.pop(0) if self.lines else ("go_on", "More")
        interrupts = self.interrupts.pop(0) if self.interrupts else False
        await asyncio.sleep(0.5)
        self.caller.put("turn", id=turn["id"], next=then, interruptNext=interrupts)
        if then == "wait" or turn["id"] in self.dropped:
            return
        # The voice can't be stopped, so the sound of words that are dropped later still arrives.
        self.caller.words(text, 1.0)
        await asyncio.sleep(self.breath)
        await self.caller.say("", 1.0 if text else 0)

    def hears(self):
        if self.answering is not None:
            self.answering.cancel()
        self.answering = asyncio.get_running_loop().call_later(
            0.5, lambda: self.work(self.answer())
        )

    async def answer(self):
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if callable(answer):
            await answer(self.allegro)
        elif answer:
            await self.allegro.say(answer)

    def work(self, coroutine):
        task = asyncio.create_task(coroutine)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)


class Apart(Voices):
    """A runtime for calls at the same time: each one is a conversation of its own.

    `made` gives what a conversation says to a caller with these instructions.
    """

    def __init__(self, made):
        super().__init__()
        self.made, self.calls, self.most = made, [], 0
        self._begun = {}

    async def connect(self, url, **_):
        # One task opens both sides of a call, the one of the caller first.
        task = asyncio.current_task()
        if url.endswith("/caller-voice"):
            self._begun[task] = _OfOneCall(self)
            self.calls.append(self._begun[task])
        session = await self._begun[task].connect(url)
        self.sessions.append(session)
        self.most = max(self.most, len(self.open()))
        return session

    def open(self):
        return [side for side in self.sessions if side.closed_at is None and not side.ended]

    def speaking(self):
        """The names of the callers who Allegro is in the middle of a long answer to."""
        return {
            call.name
            for call in self.calls
            if len(call.sessions) == 2 and call.allegro in self.open() and call.allegro.played > 200
        }


class _OfOneCall(Voices):
    def __init__(self, runtime):
        super().__init__()
        self.runtime, self.name, self.actors, self.moment = runtime, None, [], None

    async def greet(self):
        if self.moment:
            await self.moment(SimpleNamespace(voices=self))
        else:
            await super().greet()

    def begin(self, session):
        if session.simulated:
            self.name = json.loads(session.start["caller"])["instructions"]
            for field, value in self.runtime.made(self.name).items():
                setattr(self, field, value)
        actor = json.loads(session.start["permit"])["actorId"]
        # Like the runtime, which lets each identity have one session at a time.
        used = [
            name
            for call in self.runtime.calls
            for name, side in call.actors
            if side in self.runtime.open()
        ]
        self.actors.append((actor, session))
        if actor in used:
            session.put("error", code="identity_busy")
            return
        super().begin(session)
