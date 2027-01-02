"""The voice conversation endpoint: speech over one WebSocket, authenticated by the first message.

The workload credential rides in `Authorization` on the upgrade and the signed start permit in the
first message. Rejections before the upgrade are plain HTTP denials; later failures send one
`error` message and close with the code the shared contract assigns to that error.
"""

import asyncio
import hashlib
import json
import math
import re
import struct
import sys
import time
from array import array
from collections import OrderedDict, deque
from collections.abc import Awaitable, Callable
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any, ClassVar, Literal, Protocol, cast

from fastapi import APIRouter, WebSocket
from pydantic import Field
from starlette.websockets import WebSocketDisconnect, WebSocketState

from caller_runtime.adapters.strict_json import unique_object
from caller_runtime.api.connection import (
    FIRST_MESSAGE_SECONDS,
    MAX_CONTROL_BYTES,
    PermitVerifier,
    PublicError,
    WorkloadIdentity,
    parse_settings,
    public_error,
    public_error_for,
    verify_conversation_permit,
)
from caller_runtime.domain.conversation import (
    ClosingReason,
    Identifier,
    Metadata,
    StartPermit,
    WorkBudget,
)
from caller_runtime.domain.records import EndReason
from caller_runtime.domain.shared_history import HISTORY_LIMIT
from caller_runtime.observability import Telemetry, sanitize_correlation_id, slot_failure
from caller_runtime.services.admission import AdmissionError
from caller_runtime.services.channel_switch import ChannelSwitch, SwitchFailed
from caller_runtime.services.conversation import PROGRESS_STATES, ConversationExecutor
from caller_runtime.services.greeting import VOICE_GREETING_SECONDS, GreetingState
from caller_runtime.services.listening import ListeningState
from caller_runtime.services.listening_sounds import CallerSounds
from caller_runtime.services.record_writer import Observer
from caller_runtime.services.recording import DISABLED, Decision, RecordingPolicy, Reservation
from caller_runtime.services.session_end import Delivery, EndRecord, due, end_session
from caller_runtime.services.speech_parts import greeting_parts

PATH = "/v1/conversations/voice"
SUBPROTOCOL = "caller.voice.v1"
# Live sends speech faster than real time; only playback that stalls this long is an overflow.
# A browser's playback can pause for seconds (a Bluetooth headset switching profile when the
# microphone opens); the playback queue keeps Live's output meanwhile.
PLAYBACK_WAIT_SECONDS = 8.0
# Live generated a 100-s answer within seconds; reading must not wait for it to play out.
PLAYBACK_QUEUE_BYTES = 120 * 48000
# The browser streams capture audio and pings, so this long without any frame means it is gone
# (feature 008, R7.4).
CLIENT_SILENCE_SECONDS = 10.0
# `ended` codes: the tester stopped, the service ended the call after a goodbye (R9), or no model
# worked (feature 740).
ENDED_CODES = frozenset(
    {"stopped", "inactivity", "time_limit", "ended_by_server", "service_unavailable"}
)
# The start has its own limit, which also knows whether a model answered. This one comes later.
START_MARGIN_SECONDS = 2.0
# How often the voice session checks whether the service must end it.
END_CHECK_SECONDS = 0.25
# The caller's speech brings the history this close to its limit: the service says goodbye while
# there is still room for it (R9, `other`).
CONTEXT_END_BYTES = HISTORY_LIMIT - 16 * 1024
# Closes of voice sessions whose handler was cancelled, held strongly until they finish.
_CLOSES: set[asyncio.Future[bool]] = set()
# GPT-Live streams output audio in real time for the whole call, silence included (int probe,
# 2026-12-07: sample peaks of 0 to 34 between replies, thousands in speech). Only output with a
# sample at least this loud counts as the assistant speaking.
AUDIBLE_PEAK = 256


def audible(pcm: bytes) -> bool:
    """Whether 16-bit little-endian PCM has a sample of at least `AUDIBLE_PEAK`."""
    samples = array("h", pcm[: len(pcm) - len(pcm) % 2])
    if sys.byteorder == "big":
        samples.byteswap()
    return bool(samples) and max(max(samples), -min(samples)) >= AUDIBLE_PEAK


# Live transcribed within about 3 s of the audio on int.
SPEECH_RECENCY_SECONDS = 10.0
# Live's session clock also moves forward with every text the runtime appends, so it runs further
# ahead of the time since the first forwarded frame the longer a call lasts: 13.9 s after 148 s on
# int. It can't tell whether the caller spoke. A clock beyond this is only logged.
CLOCK_AHEAD_RATIO = 1.02
CLOCK_AHEAD_MS = 10000


def observed_speech(frames: tuple[float, float] | None, now: float) -> bool:
    """Whether a provider transcript can belong to audio this session forwarded.

    `frames` holds the loop times of the first and the latest forwarded frame.
    """
    return frames is not None and now - frames[1] <= SPEECH_RECENCY_SECONDS


def clock_far_ahead(end_ms: float, frames: tuple[float, float], now: float) -> bool:
    """Whether Live's clock is unusually far ahead of the time since the first forwarded frame."""
    return end_ms > (now - frames[0]) * 1000 * CLOCK_AHEAD_RATIO + CLOCK_AHEAD_MS


class OversizedFrame(PermissionError):
    pass


class WirePressure(PermissionError):
    pass


class PlaybackQueue:
    """Live output waiting for playback room, so other Live events are read as they arrive."""

    def __init__(self, limit: int) -> None:
        self._items: deque[tuple[int, bytes, bool, float | None]] = deque()
        self._bytes, self._audible_bytes, self._limit = 0, 0, limit
        self._ready = asyncio.Event()

    @property
    def retained_bytes(self) -> int:
        return self._bytes

    @property
    def retained_audible_bytes(self) -> int:
        return self._audible_bytes

    def has_audible(self, generation: int) -> bool:
        return bool(self._items and self._items[0][0] == generation and self._audible_bytes)

    def put(self, generation: int, pcm: bytes, received: float | None = None) -> None:
        """Queue output; `received` is when an audible delta arrived, for the turn timing."""
        if self._items and self._items[0][0] < generation:
            self._items = deque(item for item in self._items if item[0] >= generation)
            self._bytes = sum(len(item[1]) for item in self._items)
            self._audible_bytes = sum(len(item[1]) for item in self._items if item[2])
        if self._bytes + len(pcm) > self._limit:
            raise WirePressure("playback_credit_exhausted")
        loud = audible(pcm)
        self._items.append((generation, pcm, loud, received))
        self._bytes += len(pcm)
        self._audible_bytes += len(pcm) if loud else 0
        self._ready.set()

    def clear(self) -> None:
        self._items.clear()
        self._bytes = self._audible_bytes = 0

    async def get(self) -> tuple[int, bytes, bool, float | None]:
        while not self._items:
            self._ready.clear()
            await self._ready.wait()
        generation, pcm, loud, received = self._items.popleft()
        self._bytes -= len(pcm)
        self._audible_bytes -= len(pcm) if loud else 0
        return generation, pcm, loud, received


def finished_in_priority(
    completed: Any, *, reader: asyncio.Task[Any], watcher: asyncio.Task[Any]
) -> list[asyncio.Task[Any]]:
    # `asyncio.wait` returns a set, so two tasks failing in one tick would otherwise pick the
    # client's error by chance: the client's own refusal first, then authority loss, then the rest.
    done = list(completed)
    return [task for task in (reader, watcher) if task in done] + [
        task for task in done if task is not reader and task is not watcher
    ]


async def receive_text(socket: WebSocket, limit: int = MAX_CONTROL_BYTES) -> str:
    message = await socket.receive()
    if message["type"] == "websocket.disconnect":
        raise WebSocketDisconnect(message.get("code", 1000))
    raw = message.get("text")
    if not isinstance(raw, str):
        raise PermissionError("invalid_control")
    if len(raw.encode("utf-8")) > limit:
        raise OversizedFrame("control_limit")
    return raw


class ConversationService(Protocol):
    async def start(
        self, permit: StartPermit, *, emit: Callable[[dict[str, Any]], Awaitable[None]]
    ) -> ConversationExecutor: ...


class Authenticate(Metadata):
    type: Literal["authenticate"]
    permit: str = Field(min_length=1, max_length=6144, repr=False)
    request_id: Identifier = Field(alias="requestId")
    settings: Any = None


def control(raw: str, limit: int = MAX_CONTROL_BYTES) -> dict[str, Any]:
    try:
        if not isinstance(raw, str) or len(raw.encode("utf-8")) > limit:
            raise ValueError("invalid_control")
        value = json.loads(raw, object_pairs_hook=unique_object)
        if not isinstance(value, dict):
            raise ValueError("invalid_control")
        json.dumps(value, allow_nan=False)
        return value
    except Exception:
        raise PermissionError("invalid_control") from None


def server_control(event: dict[str, Any]) -> dict[str, Any]:
    shapes = {
        "ready": (
            {
                "mode",
                "revisionId",
                "revisionNumber",
                "agentId",
                "expiresAt",
                "idleExpiresAt",
                "bounds",
            },
            {"audioFormat"},
        ),
        "transcript.delta": ({"speaker", "fragment", "start_ms", "end_ms"}, set()),
        "agent.changed": ({"agentId", "communityId"}, set()),
        "history.condensed": (set(), set()),
        "progress": ({"state", "text"}, set()),
        "turn.timing": ({"timing"}, set()),
        "request.status": ({"state"}, set()),
        "audio.credit": ({"availableSamples"}, {"acceptedAudioSequence"}),
        "command.ack": ({"acceptedSequence"}, set()),
        "pong": ({"nonce"}, set()),
        "ping": ({"nonce"}, set()),
        "error": ({"code"}, {"reason", "cleanupStatus", "correlationId", "messageId"}),
        "ended": ({"code", "cleanupStatus"}, {"correlationId", "conversationId"}),
        "switch.failed": ({"mayBeKept"}, set()),
    }
    kind = event.get("type")
    if not isinstance(kind, str) or kind not in shapes:
        raise PermissionError("invalid_server_control")
    required, optional = shapes[kind]
    if (
        not {"type"} | required <= event.keys()
        or not event.keys() <= {"type", "generation"} | required | optional
    ):
        raise PermissionError("invalid_server_control")
    checked = dict(event)
    if kind == "request.status" and checked["state"] not in ("started", "ended"):
        raise PermissionError("invalid_server_control")
    if kind == "switch.failed" and type(checked["mayBeKept"]) is not bool:
        raise PermissionError("invalid_server_control")
    if kind == "error":
        public = public_error(str(checked["code"]))
        checked["code"] = public.code
        if public.reason is not None:
            checked["reason"] = public.reason
        checked.setdefault("cleanupStatus", "active" if public.reason == "work_busy" else "pending")
    if kind == "ended" and checked["code"] not in ENDED_CODES:
        raise PermissionError("invalid_server_control")
    if kind in {"error", "ended"}:
        if checked["cleanupStatus"] not in {"active", "complete", "pending"}:
            raise PermissionError("invalid_server_control")
        checked["correlationId"] = sanitize_correlation_id(checked.get("correlationId"))
    if kind == "progress" and (
        checked["state"] not in PROGRESS_STATES
        or not isinstance(checked["text"], str)
        or not 1 <= len(checked["text"]) <= 200
    ):
        raise PermissionError("invalid_server_control")
    for field in ("messageId", "agentId", "revisionId", "communityId", "conversationId"):
        value = checked.get(field)
        if field in checked and not (field == "communityId" and value is None):
            if (
                not isinstance(value, str)
                or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", value) is None
            ):
                raise PermissionError("invalid_server_control")
    for field in (
        "generation",
        "acceptedSequence",
        "acceptedAudioSequence",
        "revisionNumber",
        "availableSamples",
    ):
        if field in checked:
            value = checked[field]
            minimum = 0 if field in {"acceptedAudioSequence", "availableSamples"} else 1
            maximum = 6000 if field == "availableSamples" else 2**32 - 1
            if type(value) is not int or not minimum <= value <= maximum:
                raise PermissionError("invalid_server_control")
    if kind in {"ping", "pong"} and (
        not isinstance(checked["nonce"], str)
        or re.fullmatch(r"[A-Za-z0-9_-]{1,64}", checked["nonce"]) is None
    ):
        raise PermissionError("invalid_server_control")
    if kind == "transcript.delta":
        if (
            checked["speaker"] not in {"user", "assistant"}
            or not isinstance(checked["fragment"], str)
            or len(checked["fragment"].encode("utf-8")) > 4096
            or any(
                type(checked[field]) not in (int, float) or not math.isfinite(checked[field])
                for field in ("start_ms", "end_ms")
            )
            or not 0 <= checked["start_ms"] <= checked["end_ms"] <= 3600000
        ):
            raise PermissionError("invalid_server_control")
    if kind == "ready":
        if checked["mode"] != "speech" or checked["bounds"] != {
            "controlBytes": 8192,
            "textBytes": 4096,
            "replyBytes": 65536,
            "captureBytes": 12000,
            "playbackBytes": 24000,
            "inputFrameBytes": 1920,
        }:
            raise PermissionError("invalid_server_control")
        if (
            checked.get("audioFormat") != {"codec": "pcm16le", "sampleRate": 24000, "channels": 1}
            or type(checked["audioFormat"]["channels"]) is not int
        ):
            raise PermissionError("invalid_server_control")
        times = []
        for field in ("expiresAt", "idleExpiresAt"):
            if not isinstance(checked[field], str) or len(checked[field]) > 64:
                raise PermissionError("invalid_server_control")
            try:
                timestamp = datetime.fromisoformat(checked[field].replace("Z", "+00:00"))
            except ValueError:
                raise PermissionError("invalid_server_control") from None
            if timestamp.tzinfo is None or timestamp.utcoffset() != timedelta(0):
                raise PermissionError("invalid_server_control")
            times.append(timestamp)
        if times[1] > times[0]:
            raise PermissionError("invalid_server_control")
    return checked


class AudioFlow:
    def __init__(self, *, generation: int, monotonic: Callable[[], float] = time.monotonic) -> None:
        if type(generation) is not int or not 1 <= generation <= 2**32 - 1 or monotonic is None:
            raise ValueError("invalid_audio_flow")
        self.generation, self._clock = generation, monotonic
        self._observed = monotonic()
        if not math.isfinite(self._observed):
            raise ValueError("invalid_audio_flow")
        self._input_sequence = 0
        self._input_samples = 6000.0
        self._output_sequence = 0
        self._sent_sequence = 0
        self._played_sequence = 0
        self._pending: OrderedDict[int, tuple[int, bool]] = OrderedDict()
        self._pending_bytes = 0
        self._pending_audible_bytes = 0

    @property
    def input_sequence(self) -> int:
        return self._input_sequence

    @property
    def available_samples(self) -> int:
        observed = self._clock()
        if not math.isfinite(observed) or observed < self._observed:
            raise PermissionError("audio_clock_invalid")
        self._input_samples = min(6000.0, self._input_samples + (observed - self._observed) * 24000)
        self._observed = observed
        return int(self._input_samples)

    @property
    def pending_bytes(self) -> int:
        return self._pending_bytes

    @property
    def pending_audible_bytes(self) -> int:
        """Unplayed bytes of fragments with audible output, see `audible`."""
        return self._pending_audible_bytes

    def input(self, raw: bytes) -> tuple[int, bytes] | None:
        """Account one client capture frame; `None` drops a frame of a retired generation that
        was already on the wire when the generation changed."""
        if not isinstance(raw, bytes) or len(raw) < 11 or (len(raw) - 9) % 2:
            raise PermissionError("invalid_audio_frame")
        if len(raw) - 9 > 1920:
            raise OversizedFrame("audio_frame_limit")
        protocol, generation, sequence = struct.unpack(">BII", raw[:9])
        if protocol != 1:
            raise PermissionError("invalid_audio_frame")
        if 1 <= generation < self.generation:
            return None
        if generation != self.generation:
            raise PermissionError("stale_generation")
        if sequence != self._input_sequence + 1:
            raise PermissionError("invalid_audio_sequence")
        samples = (len(raw) - 9) // 2
        if samples > self.available_samples:
            raise PermissionError("capture_credit_exhausted")
        self._input_samples -= samples
        self._input_sequence = sequence
        return sequence, raw[9:]

    def output(self, pcm: bytes, *, generation: int) -> list[bytes]:
        if generation != self.generation:
            raise PermissionError("stale_generation")
        if not isinstance(pcm, bytes) or not pcm or len(pcm) % 2 or len(pcm) > 24000:
            raise PermissionError("invalid_audio_frame")
        if len(pcm) + self._pending_bytes > 24000:
            raise PermissionError("playback_credit_exhausted")
        count = (len(pcm) + 959) // 960
        if self._output_sequence + count > 2**32 - 1:
            raise PermissionError("audio_sequence_exhausted")
        frames = []
        for offset in range(0, len(pcm), 960):
            self._output_sequence += 1
            fragment = pcm[offset : offset + 960]
            loud = audible(fragment)
            self._pending[self._output_sequence] = (len(fragment), loud)
            self._pending_bytes += len(fragment)
            self._pending_audible_bytes += len(fragment) if loud else 0
            frames.append(struct.pack(">BII", 1, generation, self._output_sequence) + fragment)
        return frames

    def sent(self, sequence: int, *, generation: int) -> None:
        if generation != self.generation:
            raise PermissionError("stale_generation")
        if (
            type(sequence) is not int
            or sequence != self._sent_sequence + 1
            or sequence > self._output_sequence
        ):
            raise PermissionError("invalid_audio_sequence")
        self._sent_sequence = sequence

    def played(self, sequence: int, *, generation: int) -> None:
        if generation != self.generation:
            raise PermissionError("stale_generation")
        if (
            type(sequence) is not int
            or not self._played_sequence <= sequence <= self._sent_sequence
        ):
            raise PermissionError("invalid_played_ack")
        if sequence == self._played_sequence:
            return
        self._played_sequence = sequence
        while self._pending:
            first = next(iter(self._pending))
            if first > sequence:
                break
            size, loud = self._pending.pop(first)
            self._pending_bytes -= size
            self._pending_audible_bytes -= size if loud else 0

    def reset(self, generation: int) -> None:
        if type(generation) is not int or not self.generation < generation <= 2**32 - 1:
            raise PermissionError("stale_generation")
        self.generation = generation
        self._input_sequence = self._output_sequence = self._sent_sequence = (
            self._played_sequence
        ) = 0
        self._input_samples = 6000.0
        self._pending.clear()
        self._pending_bytes = 0
        self._pending_audible_bytes = 0
        self._observed = self._clock()
        if not math.isfinite(self._observed):
            raise PermissionError("audio_clock_invalid")

    def dispose(self) -> None:
        self._pending.clear()
        self._pending_bytes = 0
        self._pending_audible_bytes = 0
        self._input_samples = 0


class VoiceWire:
    # The fields of each client message besides `type`, `sequence` and `sessionId`.
    COMMANDS: ClassVar[dict[str, frozenset[str]]] = {
        "stop": frozenset(),
        "switch": frozenset(),
        "ping": frozenset({"nonce"}),
        "pong": frozenset({"nonce"}),
        "audio.played": frozenset({"audioSequence", "generation"}),
    }
    COMMAND_BYTES: ClassVar[int] = MAX_CONTROL_BYTES
    checked = staticmethod(server_control)

    def __init__(self, socket: WebSocket) -> None:
        self.socket = socket
        self.reservation: Reservation | None = None
        self.session: ConversationExecutor | None = None
        self._outbound: asyncio.Queue[tuple[int, str | bytes]] = asyncio.Queue(maxsize=64)
        self._server_sequence = 0
        self._client_sequence = 0
        self._seen: OrderedDict[int, str] = OrderedDict()
        self._generation = 1
        self.audio = AudioFlow(generation=1)
        self._inflight_audio = 0
        self._inflight_generation = 1
        self._room = asyncio.Event()
        # Monotonic times of the last playback acknowledgement that freed room and of the last
        # frame read from the client, for the stall diagnostic.
        self.played_at: float | None = None
        self.client_at: float | None = None

    def played(self, sequence: int, *, generation: int) -> None:
        pending = self.audio.pending_bytes
        self.audio.played(sequence, generation=generation)
        if self.audio.pending_bytes < pending:
            self.played_at = time.monotonic()
        self._room.set()

    def stall_numbers(self) -> dict[str, int | None]:
        """How long acknowledgements and client frames had stopped, and the unacknowledged bytes."""
        now = time.monotonic()
        return {
            "since_played_ms": None
            if self.played_at is None
            else round((now - self.played_at) * 1000),
            "since_client_ms": None
            if self.client_at is None
            else round((now - self.client_at) * 1000),
            "pending_bytes": self.audio.pending_bytes,
        }

    def _advance(self, generation: int) -> None:
        if generation <= self._generation:
            return
        self._generation = generation
        self.audio.reset(generation)
        self._room.set()
        retained = []
        while not self._outbound.empty():
            item = self._outbound.get_nowait()
            self._outbound.task_done()
            if item[0] >= generation:
                retained.append(item)
        for item in retained:
            self._outbound.put_nowait(item)

    async def emit(self, event: dict[str, Any], *, decision: Decision | None = None) -> None:
        if self.session is None:
            raise PermissionError("conversation_not_ready")
        event = self.checked(event)
        if decision is not None and event["type"] == "ready":
            event["recording"] = decision.ready()
        if self.session.ended and event["type"] not in {"error", "ended"}:
            return
        slot = self.session.policy.slot
        generation = event.get("generation", slot.generation)
        if type(generation) is not int or not 1 <= generation <= 2**32 - 1:
            raise PermissionError("invalid_output_generation")
        self._advance(generation)
        self._server_sequence += 1
        if self._server_sequence > 2**32 - 1:
            raise PermissionError("server_sequence_exhausted")
        document = dict(event) | {
            "sessionId": slot.session_id,
            "sequence": self._server_sequence,
            "generation": generation,
        }
        raw = json.dumps(document, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        if len(raw.encode("utf-8")) > MAX_CONTROL_BYTES:
            raise PermissionError("control_limit")
        try:
            self._outbound.put_nowait((generation, raw))
        except asyncio.QueueFull:
            raise WirePressure("control_queue_full") from None

    async def audio_output(
        self, pcm: bytes, *, generation: int, sent: Callable[[], None] | None = None
    ) -> None:
        """Send audio as playback room allows; `sent` is called when its first frame is queued."""
        if self.session is None or self.session.policy.slot.mode != "speech":
            raise PermissionError("mode_mismatch")
        if generation < self._generation:
            return
        try:
            await self.session.policy.admission.check_output(
                self.session.policy.slot.session_id,
                self.session.policy.slot.owner_epoch,
                generation=generation,
            )
        except AdmissionError as error:
            if error.code == "stale_generation":
                return
            raise
        self._advance(generation)
        for offset in range(0, len(pcm), 960):
            chunk = pcm[offset : offset + 960]
            deadline = asyncio.get_running_loop().time() + PLAYBACK_WAIT_SECONDS
            while True:
                if self.session is None or generation < self._generation:
                    return
                extra = self._inflight_audio if self._inflight_generation != generation else 0
                if len(chunk) + self.audio.pending_bytes + extra <= 24000:
                    break
                self._room.clear()
                try:
                    async with asyncio.timeout_at(deadline):
                        await self._room.wait()
                except TimeoutError:
                    raise WirePressure("playback_credit_exhausted") from None
            frames = self.audio.output(chunk, generation=generation)
            try:
                for frame in frames:
                    self._outbound.put_nowait((generation, frame))
            except asyncio.QueueFull:
                raise WirePressure("control_queue_full") from None
            if sent is not None:
                sent()
                sent = None

    def audio_input(self, raw: bytes) -> tuple[int, bytes] | None:
        accepted = self.audio.input(raw)
        if self.reservation is not None and accepted is not None:
            with suppress(Exception):
                self.reservation.offer("caller", accepted[1])
        return accepted

    async def write(self) -> None:
        while True:
            generation, raw = await self._outbound.get()
            try:
                if generation < self._generation:
                    continue
                if self.session is None:
                    raise PermissionError("conversation_not_ready")
                kind = json.loads(raw)["type"] if isinstance(raw, str) else None
                # The timing of the last turn goes out between the fence of a stop and `ended`, and
                # so does the agent that a switch goes on with.
                terminal = kind in {"error", "ended"} or (
                    kind in {"turn.timing", "agent.changed"} and self.session.ended
                )
                if self.session.ended and not terminal:
                    continue
                if not terminal:
                    try:
                        await self.session.policy.admission.check_output(
                            self.session.policy.slot.session_id,
                            self.session.policy.slot.owner_epoch,
                            generation=generation,
                        )
                    except AdmissionError as error:
                        if error.code == "stale_generation" or self.session.ended:
                            continue
                        raise
                async with asyncio.timeout(1):
                    if isinstance(raw, bytes):
                        self._inflight_audio, self._inflight_generation = len(raw) - 9, generation
                        try:
                            await self.socket.send_bytes(raw)
                            if self.reservation is not None:
                                with suppress(Exception):
                                    self.reservation.offer("assistant", raw[9:])
                            if self.audio.generation == generation:
                                self.audio.sent(
                                    struct.unpack(">BII", raw[:9])[2], generation=generation
                                )
                        finally:
                            self._inflight_audio = 0
                    else:
                        await self.socket.send_text(raw)
                        if kind == "ready" and self.reservation is not None:
                            with suppress(Exception):
                                self.reservation.start()
            finally:
                self._outbound.task_done()

    def discard(self) -> None:
        while not self._outbound.empty():
            self._outbound.get_nowait()
            self._outbound.task_done()

    async def flushed(self) -> None:
        await self._outbound.join()

    def dispose(self) -> None:
        self.discard()
        self.audio.dispose()
        self._seen.clear()
        self.session = None
        self._room.set()

    def command(self, raw: str) -> tuple[dict[str, Any], bool]:
        if self.session is None:
            raise PermissionError("conversation_not_ready")
        value = control(raw, self.COMMAND_BYTES)
        kind = value.get("type")
        fields = self.COMMANDS
        if (
            not isinstance(kind, str)
            or kind not in fields
            or set(value) != {"type", "sequence", "sessionId"} | fields[kind]
        ):
            raise PermissionError("invalid_control")
        sequence = value["sequence"]
        if (
            type(sequence) is not int
            or not 1 <= sequence <= 2**32 - 1
            or value["sessionId"] != self.session.policy.slot.session_id
        ):
            raise PermissionError("invalid_sequence")
        if sequence in self._seen:
            fingerprint = hashlib.sha256(
                json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            if self._seen[sequence] != fingerprint:
                raise PermissionError("invalid_sequence")
            return value, True
        if kind in {"ping", "pong"} and (
            not isinstance(value["nonce"], str)
            or not 1 <= len(value["nonce"]) <= 64
            or any(
                not character.isascii() or not (character.isalnum() or character in "-_")
                for character in value["nonce"]
            )
        ):
            raise PermissionError("invalid_control")
        if kind == "audio.played" and (
            type(value["generation"]) is not int or not 1 <= value["generation"] <= self._generation
        ):
            raise PermissionError("stale_generation")
        if kind == "audio.played" and (
            type(value["audioSequence"]) is not int or value["audioSequence"] < 0
        ):
            raise PermissionError("invalid_control")
        digest = hashlib.sha256(
            json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        if sequence != self._client_sequence + 1:
            raise PermissionError("invalid_sequence")
        self._seen[sequence] = digest
        self._client_sequence = sequence
        if len(self._seen) > 64:
            self._seen.popitem(last=False)
        return value, False


def create_router(
    *,
    service: ConversationService,
    workload_identity: WorkloadIdentity,
    permits: PermitVerifier,
    telemetry: Telemetry | Callable[[], Telemetry],
    recording: RecordingPolicy = DISABLED,
    channel_switch: ChannelSwitch | None = None,
    utc_now: Callable[[], datetime] = lambda: datetime.now(UTC),
    max_clock_skew_seconds: float = 1,
) -> APIRouter:
    if any(port is None for port in (service, workload_identity, permits, telemetry, utc_now)) or (
        type(max_clock_skew_seconds) not in (int, float)
        or not math.isfinite(max_clock_skew_seconds)
        or not 0 <= max_clock_skew_seconds <= 1
    ):
        raise ValueError("explicit_test_socket_ports_required")
    router = APIRouter()
    pre_auth = 0
    pre_auth_by_actor: dict[str, int] = {}

    @router.websocket(PATH)
    async def voice_session(socket: WebSocket) -> None:
        nonlocal pre_auth
        session: ConversationExecutor | None = None
        observer: Observer | None = None
        decision: Decision | None = None
        wire = VoiceWire(socket)
        tasks: set[asyncio.Future[Any]] = set()
        cancelled: set[asyncio.Task[Any]] = set()
        # The greeting request ends on its own, so it is kept out of the tasks the handler awaits.
        greeters: set[asyncio.Task[None]] = set()
        stopped = asyncio.Event()
        pre_auth_counted = False
        verified_actor: str | None = None
        # The closed category and loop time of the failure that ended the test, if any.
        failure: str | None = None
        recording_failure: str | None = "model_failure"
        failed_at: float | None = None

        def release_pre_auth() -> None:
            nonlocal pre_auth, pre_auth_counted, verified_actor
            if pre_auth_counted:
                pre_auth -= 1
                pre_auth_counted = False
            if verified_actor is not None:
                remaining = pre_auth_by_actor.get(verified_actor, 1) - 1
                if remaining > 0:
                    pre_auth_by_actor[verified_actor] = remaining
                else:
                    pre_auth_by_actor.pop(verified_actor, None)
                verified_actor = None

        def terminate_local() -> None:
            if session is not None:
                session.fence()

        def end_record(reason: EndReason) -> None:
            if observer and session is not None:
                # An answered turn counts however the call ends. Without a record, the timing
                # ends when the session closes.
                session.timing.finish()
                observer.end(reason)

        async def refuse(error: Exception) -> None:
            """Send one `error` message and close with the code assigned to that error."""
            public: PublicError = public_error_for(error)
            reason, close_code = public.reason or public.code, public.close_code
            message = {"type": "error"} | public.body()["error"]
            if error.args == ("service_unavailable",):
                reason, close_code = "service_unavailable", 1000
                message = {"type": "ended", "code": reason, "cleanupStatus": "pending"}
            state = socket.application_state
            if state == WebSocketState.CONNECTED:
                for task in tasks:
                    task.cancel()
                if tasks:
                    await asyncio.wait(tasks)
                try:
                    async with asyncio.timeout(1):
                        await socket.send_text(json.dumps(message))
                except Exception:
                    pass
            if state != WebSocketState.DISCONNECTED:
                await socket.close(code=close_code, reason=reason)

        try:
            if socket.scope.get("scheme") != "wss" or socket.query_params:
                await refuse(PermissionError("insecure_transport"))
                return
            if socket.scope.get("subprotocols", []).count(SUBPROTOCOL) != 1:
                await refuse(PermissionError("invalid_control"))
                return
            if pre_auth >= 10:
                # Unauthenticated sockets are capped so a flood cannot hold server resources.
                await refuse(WirePressure("pre_auth_full"))
                return
            pre_auth += 1
            pre_auth_counted = True
            first_deadline = asyncio.get_running_loop().time() + FIRST_MESSAGE_SECONDS
            try:
                async with asyncio.timeout_at(first_deadline):
                    principal = await workload_identity.require_runtime(socket)
                    if (
                        not isinstance(principal, str)
                        or not principal.strip()
                        or len(principal) > 128
                    ):
                        raise PermissionError("unverified_workload")
                    # Accept only once the workload credential is verified; bad callers get HTTP.
                    await socket.accept(
                        subprotocol=SUBPROTOCOL, headers=[(b"cache-control", b"no-store")]
                    )
                    first = await receive_text(socket)
                    assertion = Authenticate.model_validate_json(
                        json.dumps(control(first), allow_nan=False)
                    )
                    permit = await verify_conversation_permit(permits, assertion.permit)
                    if permit.request_id != assertion.request_id:
                        raise PermissionError("invalid_test_permit")
                    if permit.mode != "speech":
                        raise PermissionError("mode_mismatch")
                    settings = parse_settings(assertion.settings)
                    if pre_auth_by_actor.get(permit.actor_key, 0) >= 2:
                        # One manager cannot fill the pre-auth pool with unfinished starts.
                        raise WirePressure("actor_pre_auth_full")
                    verified_actor = permit.actor_key
                    pre_auth_by_actor[verified_actor] = pre_auth_by_actor.get(verified_actor, 0) + 1
            except TimeoutError:
                raise PermissionError("unverified_workload") from None
            activity = telemetry() if callable(telemetry) else telemetry
            remaining = min(
                10.0,
                (permit.admission_deadline_utc - utc_now()).total_seconds()
                - max_clock_skew_seconds,
            )
            if remaining <= 0:
                raise TimeoutError("admission_deadline_exceeded")
            admission_deadline = asyncio.get_running_loop().time() + remaining
            async with asyncio.timeout_at(admission_deadline + START_MARGIN_SECONDS):
                session = await service.start(permit, emit=wire.emit)
            first = ""
            del assertion
            session.timing.asked = settings.turn_timing
            wire.session = session
            activity.event("test.admission", "success", mode=permit.mode, reason="ready")
            release_pre_auth()
            slot = session.policy.slot
            metrics = getattr(socket.app.state, "metrics", None)
            decision = recording.decide(
                permit, slot, session.policy.snapshot.revision_number, metrics=metrics
            )
            if decision is not None:
                wire.reservation = decision.reservation
                if wire.reservation is None:
                    activity.event("recording.refused", "failure", reason=decision.reason)
                    if metrics is not None:
                        metrics.recording("refused")
            writer = asyncio.create_task(wire.write())
            tasks.add(writer)
            work_ready = asyncio.Event()
            greeting = GreetingState(
                asyncio.get_running_loop().time(), deadline=VOICE_GREETING_SECONDS
            )
            await wire.emit(
                {
                    "type": "ready",
                    "mode": slot.mode,
                    "revisionId": slot.revision_id,
                    "revisionNumber": session.policy.snapshot.revision_number,
                    "agentId": slot.active_agent_id,
                    "expiresAt": slot.expires_at.isoformat(),
                    "idleExpiresAt": slot.idle_expires_at.isoformat(),
                    "bounds": {
                        "controlBytes": 8192,
                        "textBytes": 4096,
                        "replyBytes": 65536,
                        "captureBytes": 12000,
                        "playbackBytes": 24000,
                        "inputFrameBytes": 1920,
                    },
                    "audioFormat": {"codec": "pcm16le", "sampleRate": 24000, "channels": 1},
                },
                decision=decision,
            )
            async with asyncio.timeout_at(admission_deadline):
                await wire._outbound.join()
            if not writer.done():
                observer = session.policy.observe(
                    getattr(service, "records", None), slot.session_id, new=True
                )
                summaries, call = getattr(service, "summaries", None), session
                if observer and summaries:
                    # The words are taken when the call ends, before the session forgets them.
                    observer.summarize = lambda turn, at: summaries.ended(
                        call.spoken_words(), turn, at
                    )
            closing = False
            playback = PlaybackQueue(PLAYBACK_QUEUE_BYTES)
            # The newest slot the authority watcher saw, and a server-side end asked for by the
            # session itself (the conversation reached its size limit).
            latest = [slot]
            end_requested: list[ClosingReason] = []

            async def renew() -> datetime | None:
                try:
                    renewed = await session.policy.admission.renew_idle(
                        slot.session_id, slot.owner_epoch, generation=slot.generation
                    )
                except AdmissionError as error:
                    if error.code == "session_closing":
                        return None
                    raise
                return renewed.idle_expires_at

            listening = ListeningState(
                renew=renew,
                idle_deadline=slot.idle_expires_at,
                pending_bytes=lambda: (
                    wire.audio.pending_audible_bytes + playback.retained_audible_bytes
                ),
                working=lambda: session.working,
            )
            session.listening = listening
            delivery = Delivery(
                lambda: wire.audio.pending_audible_bytes + playback.retained_audible_bytes
            )
            tasks.add(asyncio.create_task(listening.run(stopped)))

            def stop_caller_audio() -> None:
                nonlocal closing
                closing = True
                # The last turn ends before the goodbye.
                session.timing.finish()
                greeters.add(asyncio.create_task(session.send_timing(wire.emit)))

            async def ender() -> EndRecord:
                """Say goodbye and end when the service must end the call (R9).

                A silent caller is asked first whether they are still there (feature 584).
                """
                while True:
                    await asyncio.sleep(END_CHECK_SECONDS)
                    if (session.context_limit or session.no_model) and not end_requested:
                        end_requested.append("other")
                    reason = (
                        end_requested[0]
                        if end_requested
                        else due(
                            latest[0],
                            utc_now(),
                            listening=listening.listening,
                            idle_deadline=listening.idle_deadline,
                        )
                    )
                    segments = session.speech_segments
                    if segments is None:
                        continue
                    if reason in (None, "inactivity"):
                        step = session.idle_question.look(
                            utc_now(), listening=listening.listening, reached=reason is not None
                        )
                        if step in ("ask", "wait"):
                            # The next idle limit starts now, also if nobody hears the question.
                            deadline = await renew()
                            if deadline is not None:
                                listening.renewed(deadline)
                                if step == "ask":
                                    await session.ask_idle_question(segments.current)
                        if step != "goodbye":
                            continue
                        reason = "inactivity"
                    # From here on, this end wins over a switch to text.
                    end_requested[:] = [reason]
                    return await end_session(
                        session=session,
                        segment=segments.current,
                        reason=reason,
                        delivery=delivery,
                        utc_now=utc_now,
                        stop_caller_audio=stop_caller_audio,
                        telemetry=activity,
                    )

            ending = asyncio.create_task(ender())
            tasks.add(ending)

            request_open = False

            async def request_started() -> None:
                """Tell a client that asked for it that a request is being worked on."""
                nonlocal request_open
                # The worker can be done before the acceptance is; then nothing starts.
                if settings.request_status and session.working:
                    request_open = True
                    await wire.emit({"type": "request.status", "state": "started"})

            async def request_ended() -> None:
                """Tell the client that no accepted request is left, however the last one ended."""
                nonlocal request_open
                if request_open and not session.working:
                    request_open = False
                    await wire.emit({"type": "request.status", "state": "ended"})

            async def work() -> None:
                while True:
                    await work_ready.wait()
                    work_ready.clear()
                    more = True
                    while more:
                        more = await session.process_next(emit=wire.emit)
                        await request_ended()
                    if session.ended:
                        return

            worker = asyncio.create_task(work())
            tasks.add(worker)

            async def observed(current: Any) -> None:
                latest[0] = current
                if await workload_identity.require_runtime(socket) != principal:
                    raise PermissionError("workload_identity_changed")

            watcher = asyncio.create_task(
                session.policy.admission.watch(
                    slot.session_id, slot.owner_epoch, stopped=stopped, observed=observed
                )
            )
            tasks.add(watcher)
            forwarded: dict[int, tuple[float, float]] = {}
            speech_end: dict[int, float] = {}
            caller_sounds: dict[int, CallerSounds] = {}
            unobserved_logged: set[bool] = set()

            def greeting_event(outcome: str, reason: str, seconds: float | None = None) -> None:
                activity.event(
                    "test.greeting",
                    outcome,
                    mode="speech",
                    reason=reason,
                    measurement=None if seconds is None else "greeting_seconds",
                    value=seconds,
                )

            def greeting_output() -> None:
                seconds = greeting.output(asyncio.get_running_loop().time())
                if seconds is not None:
                    session.introduced = True
                    greeting_event("success", "ready", seconds)

            def skip_greeting() -> None:
                if greeting.user_input(asyncio.get_running_loop().time()):
                    for task in greeters - {switching}:
                        task.cancel()
                    greeting_event("success", "skipped")

            async def leave_welcome() -> None:
                """After the greeting, delivered, skipped or missed, Welcome hands over (FR-030)."""
                try:
                    await session.leave_welcome(wire.emit)
                except Exception:
                    # The next request makes the move instead.
                    pass

            async def greet() -> None:
                """Have the Welcome agent write the greeting; never send it after the deadline."""
                loop = asyncio.get_running_loop()
                deadline = greeting.expires_at
                listening.producing(True)
                try:
                    await greet_once(loop, deadline)
                finally:
                    listening.producing(False)

            async def greet_once(loop: asyncio.AbstractEventLoop, deadline: float) -> None:
                try:
                    async with asyncio.timeout_at(deadline) as limit:
                        now = utc_now()
                        budget = WorkBudget(
                            now,
                            min(
                                now + timedelta(seconds=VOICE_GREETING_SECONDS),
                                slot.auth_expires_at,
                                slot.expires_at,
                                slot.idle_expires_at,
                            ),
                        )
                        text = await session.greeting_text("speech", budget, limit=limit)
                        segments = session.speech_segments
                        if segments is None or not greeting.pending:
                            return
                        current = segments.current
                        # Spoken on time, late or after the caller, it answers nothing.
                        session.timing.other_line()
                        for part in greeting_parts(text):
                            await current.append_context(None, part)
                        session.record_greeting(text)
                        greeting.sent()
                    await leave_welcome()
                    await asyncio.sleep(max(0.0, deadline - loop.time()))
                except TimeoutError:
                    pass
                except Exception:
                    if greeting.fail():
                        greeting_event("failure", "deadline", VOICE_GREETING_SECONDS)
                    await leave_welcome()
                    return
                # The loop may wake within its clock resolution before the deadline.
                if greeting.expire(max(loop.time(), deadline)):
                    greeting_event("failure", "deadline", VOICE_GREETING_SECONDS)
                await leave_welcome()

            async def credit() -> None:
                while True:
                    await wire.emit(
                        {
                            "type": "audio.credit",
                            "availableSamples": wire.audio.available_samples,
                            "acceptedAudioSequence": wire.audio.input_sequence,
                        }
                    )
                    try:
                        async with asyncio.timeout(0.05):
                            await stopped.wait()
                    except TimeoutError:
                        continue
                    return

            playing_generation: int | None = None

            def output_pending(generation: int) -> bool:
                return (
                    playback.has_audible(generation)
                    or playing_generation == generation
                    or (
                        wire.audio.generation == generation and wire.audio.pending_audible_bytes > 0
                    )
                )

            async def voice() -> None:
                interrupted_generation: int | None = None
                awaiting_reply_audio: int | None = None
                shown_speaker: str | None = None
                segments = session.speech_segments
                if segments is None:
                    raise PermissionError("speech_transition_unavailable")
                while True:
                    generation, event = await segments.next_event()
                    if generation != session.policy.slot.generation:
                        continue
                    kind = event["type"]
                    if kind == "session.output_audio.delta":
                        received = None
                        if audible(event["pcm"]):
                            # Replies can overlap in the playback buffer. A new delegation
                            # starts a fresh interruption window only once audio is audible.
                            if interrupted_generation == generation and (
                                awaiting_reply_audio == generation or not output_pending(generation)
                            ):
                                interrupted_generation = None
                            awaiting_reply_audio = None
                            greeting_output()
                            listening.output()
                            delivery.output()
                            received = session.timing.audio_received()
                        playback.put(generation, event["pcm"], received)
                    elif kind in {
                        "session.input_transcript.delta",
                        "session.output_transcript.delta",
                    }:
                        now = asyncio.get_running_loop().time()
                        frames = forwarded.get(generation)
                        observed = kind == "session.input_transcript.delta" and observed_speech(
                            frames, now
                        )
                        input_speech = observed and event["end_ms"] > speech_end.get(generation, -1)
                        if kind == "session.output_transcript.delta":
                            greeting_output()
                            listening.output()
                            delivery.output()
                        elif input_speech and event["delta"].strip():
                            skip_greeting()
                            sounds = caller_sounds.setdefault(generation, CallerSounds())
                            if session.after_request(
                                generation, event["end_ms"]
                            ) and not sounds.only_listens(
                                event["delta"], event["start_ms"], event["end_ms"]
                            ):
                                session.interrupt_speech()
                            session.timing.caller_words(
                                event["start_ms"], event["end_ms"], generation=generation
                            )
                            await session.send_timing(wire.emit)
                            if (
                                observer
                                and interrupted_generation != generation
                                and output_pending(generation)
                            ):
                                observer.interrupt()
                                interrupted_generation = generation
                        if (
                            kind == "session.input_transcript.delta"
                            and (
                                not observed
                                or frames is not None
                                and clock_far_ahead(event["end_ms"], frames, now)
                            )
                            and observed not in unobserved_logged
                        ):
                            # Timing only, never content: once for speech that didn't count and
                            # once for a clock far ahead, which drops nothing.
                            unobserved_logged.add(observed)
                            activity.diagnostic(
                                "test.speech.unobserved",
                                mode="speech",
                                numbers={
                                    "end_ms": round(event["end_ms"]),
                                    "since_first_frame_ms": round((now - frames[0]) * 1000)
                                    if frames
                                    else None,
                                    "since_last_frame_ms": round((now - frames[1]) * 1000)
                                    if frames
                                    else None,
                                },
                            )
                        await session.accept_transcript(
                            event, generation=generation, input_audio_accepted=input_speech
                        )
                        if input_speech:
                            speech_end[generation] = event["end_ms"]
                            if event["delta"]:
                                # An empty piece (only a mark) would drop the words before it.
                                session.speech_fragments.append(
                                    event["delta"],
                                    start_ms=event["start_ms"],
                                    end_ms=event["end_ms"],
                                    generation=generation,
                                    accepted=True,
                                )
                            if session.retained_bytes > CONTEXT_END_BYTES and not end_requested:
                                # The service ends the call with a goodbye (R9, `other`).
                                end_requested.append("other")
                        speaker = (
                            "user" if kind == "session.input_transcript.delta" else "assistant"
                        )
                        # A piece without words, such as a mark for a sound, starts no line.
                        if speaker != shown_speaker and not event["delta"].strip():
                            continue
                        shown_speaker = speaker
                        for offset in range(0, len(event["delta"]), 512):
                            await wire.emit(
                                {
                                    "type": "transcript.delta",
                                    "speaker": speaker,
                                    "fragment": event["delta"][offset : offset + 512],
                                    "start_ms": event["start_ms"],
                                    "end_ms": event["end_ms"],
                                    "generation": generation,
                                }
                            )
                    elif kind == "session.delegation.created":
                        if closing:
                            # The goodbye is under way; no new request is taken (R9).
                            continue
                        skip_greeting()
                        session.interrupt_speech()
                        # The caller's words usually arrive after this; the work item takes them.
                        try:
                            accepted = await session.submit_delegation(
                                segments.current, event, task_text=None
                            )
                        except PermissionError as error:
                            if error.args[:1] == ("session_closing",):
                                continue
                            raise
                        await session.send_timing(wire.emit)
                        if not accepted.duplicate:
                            awaiting_reply_audio = generation
                            await request_started()
                        work_ready.set()

            if session.speech_segments is None:
                raise PermissionError("speech_transition_unavailable")

            async def play() -> None:
                nonlocal playing_generation
                while True:
                    generation, pcm, loud, received = await playback.get()
                    playing_generation = generation if loud else None
                    try:
                        await wire.audio_output(
                            pcm,
                            generation=generation,
                            sent=None
                            if received is None
                            else partial(session.timing.audio_sent, received),
                        )
                    finally:
                        playing_generation = None
                    await session.send_timing(wire.emit)

            tasks.add(asyncio.create_task(credit()))
            tasks.add(asyncio.create_task(voice()))
            tasks.add(asyncio.create_task(play()))
            # After ready, outside the admission budget; later segments never greet.
            greeters.add(asyncio.create_task(greet()))

            # The id of the stored conversation, once the call goes on by text (feature 121).
            switched: asyncio.Future[str] = asyncio.get_running_loop().create_future()
            tasks.add(switched)
            switching: asyncio.Task[None] | None = None

            async def end_call() -> None:
                """Only queues messages, so nothing new can arrive in between."""
                if observer:
                    observer.facts(working=session.working)
                session.timing.finish()
                await session.send_timing(wire.emit)
                # Before the fence, or running work would report the stop as its failure.
                worker.cancel()
                cancelled.add(worker)
                terminate_local()

            async def switch_to_text() -> None:
                """Store the call for text and end it. After a failure it goes on."""

                def ends() -> bool:
                    return bool(closing or end_requested or session.context_limit or session.ended)

                clock = asyncio.get_running_loop().time
                began, identifier, kept, done = clock(), None, False, False
                try:
                    # Only a person in Test Lab can go on by text, and never while the call ends.
                    if channel_switch is not None and permit.origin is None and not ends():
                        try:
                            identifier, kept = await channel_switch.save(session), True
                        except SwitchFailed as error:
                            kept = error.may_be_kept
                    if ends():
                        identifier = None
                    if identifier:
                        # A handover can be stored before its own notice has gone out.
                        await wire.emit(
                            {
                                "type": "agent.changed",
                                "agentId": session.policy.active_agent_id,
                                "communityId": session.policy.active_community_id,
                                "generation": wire.audio.generation,
                            }
                        )
                        await end_call()
                        switched.set_result(identifier)
                        done = True
                    else:
                        await wire.emit(
                            {
                                "type": "switch.failed",
                                "mayBeKept": kept,
                                "generation": wire.audio.generation,
                            }
                        )
                except Exception as error:
                    if not switched.done():
                        switched.set_exception(error)
                finally:
                    # Also if the call ended during the save: the words may be stored by then.
                    activity.event(
                        "test.switch",
                        "success" if done else "failure",
                        reason="ready" if done else "unavailable",
                        mode="text",
                        measurement="switch_seconds",
                        value=clock() - began,
                    )

            async def read() -> None:
                nonlocal switching

                async def reply(event: dict[str, Any]) -> None:
                    await wire.emit(event | {"generation": wire.audio.generation})

                while True:
                    frame = await socket.receive()
                    wire.client_at = time.monotonic()
                    if frame["type"] == "websocket.disconnect":
                        raise WebSocketDisconnect(frame.get("code", 1000))
                    if frame.get("bytes") is not None:
                        if session.speech_segments is None:
                            raise PermissionError("mode_mismatch")
                        accepted = wire.audio_input(frame["bytes"])
                        if accepted is None:
                            continue
                        sequence, pcm = accepted
                        if closing:
                            # Credited but not forwarded: the goodbye is not interrupted (R9).
                            continue
                        current_segment = session.speech_segments.current
                        if current_segment.intent.generation != wire.audio.generation:
                            raise PermissionError("stale_generation")
                        await current_segment.send_audio(pcm)
                        arrived = asyncio.get_running_loop().time()
                        if wire.audio.generation not in forwarded:
                            forwarded.clear()
                            speech_end.clear()
                        first = forwarded.get(wire.audio.generation, (arrived, arrived))[0]
                        forwarded[wire.audio.generation] = (first, arrived)
                        continue
                    raw = frame.get("text")
                    if not isinstance(raw, str):
                        raise PermissionError("invalid_control")
                    if len(raw.encode("utf-8")) > MAX_CONTROL_BYTES:
                        raise OversizedFrame("control_limit")
                    message, duplicate = wire.command(raw)
                    if message["type"] != "stop":
                        await session.policy.admission.check_output(
                            session.policy.slot.session_id,
                            session.policy.slot.owner_epoch,
                            generation=session.policy.slot.generation,
                        )
                    if duplicate:
                        await reply(
                            {"type": "command.ack", "acceptedSequence": message["sequence"]}
                        )
                        continue
                    if message["type"] == "stop":
                        await end_call()
                        return
                    if message["type"] == "switch":
                        # Saving is a task of its own, so that `stop` and playback work meanwhile.
                        if switching is None or switching.done():
                            switching = asyncio.create_task(switch_to_text())
                            greeters.add(switching)
                        continue
                    if message["type"] == "ping":
                        await reply({"type": "pong", "nonce": message["nonce"]})
                    elif message["type"] == "audio.played":
                        if message["generation"] == wire.audio.generation:
                            wire.played(message["audioSequence"], generation=message["generation"])
                    elif message["type"] != "pong":
                        raise PermissionError("unsupported_control")

            reader = asyncio.create_task(read())
            tasks.add(reader)
            reading_since = time.monotonic()

            async def browser_alive() -> None:
                while True:
                    last = wire.client_at if wire.client_at is not None else reading_since
                    remaining = last + CLIENT_SILENCE_SECONDS - time.monotonic()
                    if remaining <= 0:
                        raise PermissionError("browser_silent")
                    await asyncio.sleep(remaining)

            tasks.add(asyncio.create_task(browser_alive()))
            completed, _pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            ended_code = "stopped"
            ended: dict[str, str] = {}
            if switched in completed and switched.exception() is None:
                ended = {"conversationId": switched.result()}
                if observer:
                    observer.link(ended["conversationId"])
            elif reader in completed and not reader.cancelled() and reader.exception() is None:
                # The reader returns only after a handled stop. The stop fences the call, so
                # another task may fail or finish with it: that is an effect, not the result.
                pass
            elif ending in completed and not ending.cancelled() and ending.exception() is None:
                # The service ended the call after its goodbye.
                ended_code = ending.result().code
            else:
                try:
                    if watcher in completed and reader not in completed:
                        watcher.result()
                        raise AdmissionError("terminal")
                    for finished in finished_in_priority(completed, reader=reader, watcher=watcher):
                        finished.result()
                    if reader not in completed:
                        raise AdmissionError("terminal")
                except (AdmissionError, PermissionError) as error:
                    segments = session.speech_segments
                    if (
                        error.args[0] not in {"terminal", "live_unavailable"}
                        or segments is None
                        or not segments.lost
                    ):
                        raise
                    # GPT-Live failed and fenced the slot before its relay task raised (T116).
                    ended_code = "service_unavailable"
                    failure, failed_at = "live_connection", asyncio.get_running_loop().time()
                    activity.diagnostic(
                        "test.session.failure",
                        mode="speech",
                        error="PermissionError",
                        code="live_unavailable",
                    )
                    session.fence()
                    if writer.done():
                        # The fenced slot stopped it, but `ended` still has to go out.
                        writer = asyncio.create_task(wire.write())
                        tasks.add(writer)
            recording_failure = None
            if decision is not None and decision.reservation is not None:
                # The recording is complete, however the connection closes.
                with suppress(Exception):
                    decision.reservation.release(recording_failure)
            if ended_code == "service_unavailable":
                activity.event("test.alert", "failure", mode="speech", reason=ended_code)
            end_record(cast(EndReason, ended_code))
            stopped.set()
            background = (tasks | greeters) - {writer, reader}
            # A second cancel would interrupt the cleanup of work that the stop already cancelled.
            for task in background - cancelled:
                task.cancel()
            if background:
                await asyncio.wait(background)
            released = await session.close(failure=failure, failed_at=failed_at)
            try:
                if socket.application_state == WebSocketState.CONNECTED:
                    await wire.emit(
                        {
                            "type": "ended",
                            "code": ended_code,
                            "cleanupStatus": "complete" if released else "pending",
                        }
                        | ended
                    )
                    async with asyncio.timeout(1):
                        await wire._outbound.join()
                    await socket.close(code=1000, reason=ended_code)
            except Exception:
                # A caller that closes right after its stop doesn't wait for the answer.
                if socket.application_state == WebSocketState.CONNECTED:
                    raise
        except WebSocketDisconnect:
            recording_failure = "disconnect"
            terminate_local()
            failure, failed_at = "browser", asyncio.get_running_loop().time()
        except asyncio.CancelledError:
            # The server cancelled the handler after the browser left (or at shutdown).
            recording_failure = "cancelled"
            if failure is None:
                failure, failed_at = "browser", asyncio.get_running_loop().time()
            raise
        except Exception as error:
            terminate_local()
            failure, failed_at = (
                slot_failure(error.code if isinstance(error, AdmissionError) else error.args[0])
                if isinstance(error, AdmissionError) or error.args
                else "other",
                asyncio.get_running_loop().time(),
            )
            if session is not None:
                activity = telemetry() if callable(telemetry) else telemetry
                activity.diagnostic(
                    "test.session.failure",
                    mode="speech",
                    error=type(error).__name__,
                    code=error.args[0] if error.args else None,
                    numbers=wire.stall_numbers()
                    if isinstance(error, WirePressure)
                    and error.args[:1] == ("playback_credit_exhausted",)
                    else None,
                )
            end_record(cast(EndReason, public_error_for(error).code))
            await refuse(error)
        finally:
            end_record("lost_client")
            terminate_local()
            if session is not None:
                session.forget_words()
            stopped.set()
            release_pre_auth()
            for task in tasks | greeters:
                task.cancel()
            try:
                # Not gather: it re-raises a child's bare CancelledError, which hides a server
                # cancel.
                if tasks or greeters:
                    await asyncio.wait(tasks | greeters)
            finally:
                wire.dispose()
                if decision is not None and decision.reservation is not None:
                    with suppress(Exception):
                        decision.reservation.release(recording_failure)
                if session is not None:
                    # A cancelled handler still releases its slot (R7): the close runs on.
                    closing_task = asyncio.ensure_future(
                        session.close(failure=failure, failed_at=failed_at)
                    )
                    _CLOSES.add(closing_task)
                    closing_task.add_done_callback(_CLOSES.discard)
                    await asyncio.shield(closing_task)

    return router
