"""The two connections of a spoken simulated call, each to one voice session of the runtime.

A side gives its sound, words and agents in the order in which they arrived. It keeps them only
until they are played. It logs only that a time of a turn wasn't valid.
"""

import asyncio
import hashlib
import json
import logging
import ssl
import struct
import sys
from array import array
from collections import deque
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from functools import partial
from typing import Any, Final, Literal

from azure.core.exceptions import AzureError
from websockets.exceptions import ConnectionClosed, InvalidHandshake, InvalidStatus

from management_app.adapters.backend_connection import (
    TurnPermits,
    compose_request,
    correlation_for,
)
from management_app.adapters.backend_errors import BackendRefusal
from management_app.adapters.relay_frames import ENDED_CODES, RelayFrames, parse_control
from management_app.adapters.test_session_client import (
    RuntimeSocket,
    WorkloadCredential,
    direct_socket,
)
from management_app.models.evaluation import Caller
from management_app.models.test_session import StartPermit, TurnTiming, valid_turn_timing
from management_app.observability import Telemetry
from management_app.services.evaluation_talk import Ended, Waits

CALLER_PATH: Final = "/v1/evaluation/caller-voice"
CALLER_SUBPROTOCOL: Final = "caller.simulated.v1"
CALLER_ACTOR: Final = "evaluation-voice-caller"
# 20 ms of PCM 16 bit, 24 kHz, mono.
STEP_BYTES: Final = 960
# The voice model sends sound for the whole call, silence included: its peaks are up to 34 then, and
# thousands in speech. The runtime uses the same limit.
AUDIBLE_PEAK: Final = 256
# A pause of this length stays exact. Longer silence is skipped, so that sound which came while the
# other side opened, or in a slow moment, doesn't delay what is said next for the whole call.
PAUSE_BYTES: Final = 2 * 48000
OPEN_SECONDS: Final = 10
SEND_SECONDS: Final = 5
# An end that another instance asked for is noticed after a second, so both together stay below one.
STOP_SECONDS: Final = 0.4
# The time of a last answer without a handover comes only once the call stops.
LAST_TIME_SECONDS: Final = 1
CLOSE_SECONDS: Final = 0.4
# The start was refused only because the runtime is full, out of reach or busy with another call.
# No model works for now, so a later try can succeed too.
FULL: Final = frozenset(
    {"capacity_unavailable", "manager_busy", "upstream_unavailable", "service_unavailable"}
)


# With these answers the runtime refuses the connection itself, so waiting doesn't help.
REFUSED: Final = frozenset({401, 403, 404})


def samples_of(pcm: bytes | memoryview) -> array[int]:
    samples = array("h")
    samples.frombytes(pcm)
    if sys.byteorder == "big":
        samples.byteswap()
    return samples


def audible(pcm: bytes | memoryview) -> bool:
    samples = samples_of(pcm)
    return max(max(samples), -min(samples)) >= AUDIBLE_PEAK


def caller_text(caller: Caller) -> tuple[str, str]:
    """What the runtime learns about the caller, as the text that is sent, and its hash."""
    text = json.dumps(
        {
            "instructions": caller.instructions,
            "mood": caller.persona.mood,
            "language": caller.persona.language_accent,
            "interruptions": caller.persona.interruptions,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return text, hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class Choice:
    """What the caller does next; its words follow as sound."""

    next: Literal["go_on", "goal_reached", "gave_up", "wait"]
    interrupt_next: bool


@dataclass(frozen=True, slots=True)
class Words:
    """A piece of what is said, with its times in seconds on the clock of the voice."""

    text: str = field(repr=False)
    start: float
    end: float


class Side:
    """One open voice session."""

    def __init__(
        self,
        socket: RuntimeSocket,
        ready: dict[str, Any],
        invalid_time: Callable[[], None] | None = None,
    ) -> None:
        """`invalid_time` belongs to a side that asked for the times of its turns."""
        if (
            ready.get("type") != "ready"
            or ready.get("sequence") != 1
            or not isinstance(ready.get("sessionId"), str)
        ):
            raise ValueError("invalid_ready")
        self._socket = socket
        self.session_id: str = ready["sessionId"]
        # The agent that speaks first; the caller's side has none.
        self.agent: str | None = ready.get("agentId")
        # What the runtime says about a recording. It never decides whether the call goes on.
        self.recording: Any = ready.get("recording")
        self._frames = RelayFrames(
            mode="speech", session_id=self.session_id, generation=ready["generation"]
        )
        self._invalid_time = invalid_time
        # Nothing more is sent or read once the session was stopped or has ended.
        self.stopped = False
        # Whether the runtime confirmed the stop and gave the place back: this side hadn't failed.
        self.confirmed = False
        # What arrived and wasn't played: `sound`, `words`, `agent` and `time`, in this order.
        self._arrived: deque[tuple[str, Any]] = deque()
        # How much silence was played since this side was heard last.
        self._quiet = PAUSE_BYTES
        self._credit = asyncio.Event()
        self._sending = asyncio.Lock()
        self.choices: asyncio.Queue[Choice] = asyncio.Queue()
        # The caller has decided to go, so what it says from now on are its last words.
        self.leaving = False
        # The turn whose words nobody hears any more, until the next one is answered.
        self._dropped: str | None = None

    @property
    def sound_left(self) -> bool:
        """Whether something that can be heard wasn't played yet."""
        return any(kind == "sound" and audible(value[1]) for kind, value in self._arrived)

    async def read(self) -> str:
        """Take what arrives until the runtime ends the session; the code of its end."""
        while True:
            raw = await self._socket.recv()
            if isinstance(raw, bytes):
                if self._frames.from_runtime(raw):
                    sequence = struct.unpack(">BII", raw[:9])[2]
                    self._frames.sent_audio(sequence, generation=self._frames.generation)
                    self._arrived.append(("sound", (sequence, memoryview(raw)[9:])))
                continue
            value = parse_control(raw)
            kind = value.get("type")
            if kind == "error":
                raise BackendRefusal(str(value.get("code")), value.get("reason"))
            if kind in {"generation.changed", "agent.changed", "audio.credit"}:
                generation = self._frames.generation
                self._frames.from_runtime(raw)
                if self._frames.generation != generation:
                    # Nobody hears what an interruption cut off.
                    self._arrived = deque(
                        item for item in self._arrived if item[0] in {"agent", "time"}
                    )
                if kind == "agent.changed":
                    self._arrived.append(("agent", value["agentId"]))
                self._credit.set()
                continue
            if (
                value.get("sessionId") != self.session_id
                or type(value.get("sequence")) is not int
                or value["sequence"] <= self._frames.server_sequence
            ):
                raise PermissionError("invalid_sequence")
            self._frames.server_sequence = value["sequence"]
            if kind == "turn.timing" and self._invalid_time is not None:
                if (
                    set(value) == {"type", "sequence", "sessionId", "generation", "timing"}
                    and type(value["generation"]) is int
                    and 1 <= value["generation"] <= self._frames.generation
                    and valid_turn_timing(value["timing"], "speech")
                ):
                    self._arrived.append(("time", TurnTiming.model_validate(value["timing"])))
                else:
                    self._invalid_time()
                continue
            if kind == "ended" and value.get("code") in ENDED_CODES:
                self.stopped = True
                cleaned = value.get("cleanupStatus") != "pending"
                self.confirmed = value["code"] == "stopped" and cleaned
                return str(value["code"])
            if kind == "transcript.delta":
                if (
                    value["speaker"] == "assistant"
                    and value["generation"] == self._frames.generation
                ):
                    start, end = value["start_ms"] / 1000, value["end_ms"] / 1000
                    self._arrived.append(("words", Words(str(value["fragment"]), start, end)))
            elif kind == "ping":
                await self.send("pong", nonce=value["nonce"])
            elif kind == "turn":
                if value["id"] != self._dropped:
                    self._dropped = None
                    self.leaving = value["next"] in {"goal_reached", "gave_up"}
                self.choices.put_nowait(Choice(value["next"], value["interruptNext"] is True))

    def play(self) -> tuple[list[tuple[str, Any]], bytes, int | None]:
        """The next 20 ms: what came before or within it, sound, and the last frame of it."""
        found: list[tuple[str, Any]] = []
        sound, played = bytearray(), None
        while self._arrived:
            kind, value = self._arrived[0]
            if self._dropped is not None and kind != "agent":
                self._arrived.popleft()
                # The runtime sends only as far ahead as it knows the sound was taken.
                played = value[0] if kind == "sound" else played
                continue
            if kind != "sound":
                found.append((kind, value))
                self._arrived.popleft()
                continue
            if len(sound) == STEP_BYTES:
                break
            sequence, pcm = value
            if not sound and self._quiet >= PAUSE_BYTES and not audible(pcm):
                self._arrived.popleft()
                played = sequence
                continue
            missing = STEP_BYTES - len(sound)
            sound += pcm[:missing]
            if len(pcm) > missing:
                self._arrived[0] = ("sound", (sequence, pcm[missing:]))
            else:
                self._arrived.popleft()
                played = sequence
        step = bytes(sound).ljust(STEP_BYTES, b"\0")
        self._quiet = 0 if audible(step) else self._quiet + STEP_BYTES
        return found, step, played

    async def hear(self, pcm: bytes) -> None:
        """Send 20 ms of sound, once the runtime has room for it."""
        async with asyncio.timeout(SEND_SECONDS):
            while self._frames.capture_samples < len(pcm) // 2:
                self._credit.clear()
                await self._credit.wait()
            frame = (
                struct.pack(">BII", 1, self._frames.generation, self._frames.input_sequence + 1)
                + pcm
            )
            self._frames.from_browser(frame)
            await self._put(frame)

    async def played(self, sequence: int) -> None:
        await self.send("audio.played", audioSequence=sequence, generation=self._frames.generation)

    async def drop(self, turn: str) -> None:
        """Take back the words of the last turn: what the voice still says of them is not played."""
        self._dropped, self.leaving = turn, False
        await self.send("drop", id=turn)

    async def stop(self) -> list[TurnTiming]:
        """End the session; the times that weren't played, with those that come at its end."""
        if not self.stopped:
            self.stopped = True
            with suppress(Exception):
                async with asyncio.timeout(LAST_TIME_SECONDS):
                    await self.send("stop")
                    await self.read()
        return [value for kind, value in self._arrived if kind == "time"]

    async def send(self, kind: str, **fields: Any) -> None:
        async with asyncio.timeout(SEND_SECONDS), self._sending:
            sequence = self._frames.client_sequence + 1
            message = {"type": kind, "sessionId": self.session_id, "sequence": sequence} | fields
            raw = json.dumps(message, ensure_ascii=False, separators=(",", ":"))
            if kind in {"turn", "drop"}:
                self._frames.client_sequence = sequence
            else:
                self._frames.from_browser(raw)
            await self._put(raw)

    async def _put(self, data: str | bytes) -> None:
        # The runtime closes right after its last message, and only `read` knows why.
        with suppress(ConnectionClosed):
            await self._socket.send(data)


class CallerVoiceClient:
    def __init__(
        self,
        *,
        origin: str,
        audience: str,
        credential: WorkloadCredential,
        permits: TurnPermits,
        socket_factory: Callable[..., Awaitable[RuntimeSocket]] = direct_socket,
        telemetry: Telemetry | None = None,
    ) -> None:
        self._telemetry = telemetry
        self._origin, self._audience = origin, audience
        self._credential, self._permits, self._factory = credential, permits, socket_factory
        self._closing: set[asyncio.Task[None]] = set()
        # The library logs the headers and content of a connection at its debug level.
        self._logger = logging.getLogger("management.caller-voice.transport")
        self._logger.disabled = True

    @asynccontextmanager
    async def open(self, permit: StartPermit, caller: str | None = None) -> AsyncGenerator[Side]:
        """One side: the caller's with its description, Allegro's without.

        `Waits` when the runtime is full or out of reach, `Ended` when it refuses the start.
        """
        socket: RuntimeSocket | None = None
        side: Side | None = None
        try:
            try:
                async with asyncio.timeout(OPEN_SECONDS):
                    token = await self._credential.get_token(f"api://{self._audience}/.default")
                    claims, signed = self._permits.mint(permit)
                    correlation = correlation_for(claims.request_id)
                    request = compose_request(
                        "voice",
                        origin=self._origin,
                        token=token.token,
                        signed_permit=signed,
                        request_id=claims.request_id,
                        settings={"turnTiming": True} if caller is None else None,
                        correlation_id=correlation,
                    )
                    url, protocol, first = request.url, request.subprotocols[0], request.message
                    if caller is not None:
                        url = f"wss://{self._origin}{CALLER_PATH}"
                        protocol = CALLER_SUBPROTOCOL
                        first = {"type": "start", "permit": signed, "caller": caller}
                    socket = await self._factory(
                        url,
                        additional_headers=request.headers,
                        subprotocols=[protocol],
                        ssl=ssl.create_default_context(),
                        proxy=None,
                        compression=None,
                        max_size=8192,
                        open_timeout=OPEN_SECONDS,
                        close_timeout=1,
                        logger=self._logger,
                    )
                    await socket.send(json.dumps(first, ensure_ascii=False, separators=(",", ":")))
                    ready = parse_control(await socket.recv())  # type: ignore[arg-type]
                    if ready.get("type") == "error":
                        raise BackendRefusal(str(ready.get("code")), ready.get("reason"))
                    if ready.get("type") == "ended" and ready.get("code") == "service_unavailable":
                        raise BackendRefusal("service_unavailable", None)
                    invalid_time = partial(self._invalid_time, correlation)
                    side = Side(socket, ready, invalid_time if caller is None else None)
            except BackendRefusal as refusal:
                if refusal.code in FULL or refusal.reason in FULL:
                    raise Waits from None
                raise Ended("failed", "refused") from None
            except ConnectionClosed as closed:
                if closed.rcvd is not None and closed.rcvd.code == 4503:
                    raise Waits from None
                raise Ended("failed", "refused") from None
            except KeyError, TypeError, ValueError, PermissionError:
                raise Ended("failed", "refused") from None
            except (OSError, AzureError, InvalidHandshake) as error:
                # A PermissionError is an OSError too, so this comes last.
                if isinstance(error, InvalidStatus) and error.response.status_code in REFUSED:
                    raise Ended("failed", "refused") from None
                raise Waits from None
            yield side
        finally:
            if socket is not None:
                # An ending doesn't wait for the runtime, and a cancelled call still closes.
                task = asyncio.create_task(self._close(socket, side))
                self._closing.add(task)
                task.add_done_callback(self._closing.discard)

    def _invalid_time(self, correlation: str) -> None:
        if self._telemetry is not None:
            self._telemetry.diagnostic(
                "test.turn_timing.dropped", mode="speech", correlation_id=correlation
            )

    @staticmethod
    async def _close(socket: RuntimeSocket, side: Side | None) -> None:
        if side is not None and not side.stopped:
            with suppress(Exception):
                async with asyncio.timeout(STOP_SECONDS):
                    await side.send("stop")
        try:
            async with asyncio.timeout(CLOSE_SECONDS):
                await socket.close()
        except Exception:
            # The runtime takes nothing more. This also drops the sound that waits to be sent.
            if (transport := getattr(socket, "transport", None)) is not None:
                transport.abort()
