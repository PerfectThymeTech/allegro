"""The caller's side of a spoken call between a simulated caller and the live version.

The management app says what the caller heard. The text model writes the caller's next words, and
one GPT-Live session says them. This side does no agent work: a delegation event is ignored. Its
log lines have codes, counts and durations only.
"""

import asyncio
import hashlib
import hmac
import json
import time
from collections.abc import Awaitable, Callable
from contextlib import suppress
from datetime import datetime, timedelta
from functools import partial
from typing import Any, Literal, Protocol
from uuid import uuid4

from fastapi import APIRouter, WebSocket
from pydantic import Field
from starlette.websockets import WebSocketDisconnect, WebSocketState

from caller_runtime.api.connection import (
    FIRST_MESSAGE_SECONDS,
    MAX_CONTROL_BYTES,
    SIMULATED_CALLERS,
    PermitVerifier,
    WorkloadIdentity,
    public_error_for,
    verify_permit,
)
from caller_runtime.api.voice import (
    CLIENT_SILENCE_SECONDS,
    PLAYBACK_QUEUE_BYTES,
    OversizedFrame,
    PlaybackQueue,
    VoiceWire,
    WirePressure,
    audible,
    control,
    finished_in_priority,
    receive_text,
    server_control,
)
from caller_runtime.domain.caller_voice import (
    READ_END,
    READ_START,
    Caller,
    CallerConversation,
    CallerTurn,
    check_words,
    parse_caller,
    readable,
    words_format,
)
from caller_runtime.domain.conversation import Metadata, StartPermit
from caller_runtime.domain.judging import JudgeRefused
from caller_runtime.observability import Telemetry, slot_failure
from caller_runtime.services.admission import AdmissionError
from caller_runtime.services.conversation import ConversationExecutor
from caller_runtime.services.judging import asked_twice
from caller_runtime.services.speech_parts import PART_BYTES, split_reply

PATH = "/v1/evaluation/caller-voice"
SUBPROTOCOL = "caller.simulated.v1"
MAX_TURN_BYTES = 64 * 1024
MAX_MODEL_REQUESTS = 200
# Connections whose first message isn't verified yet.
MAX_OPENING = 10
# This side has no limit of silence: its idle clock restarts this often.
RENEW_SECONDS = 10.0
# The call ends this long before its slot expires, so that `ended` can still be sent.
LIFETIME_LEAD = timedelta(seconds=2)
# The voice model hears a quiet line: 40 ms of silence at a time.
SILENCE, SILENCE_SECONDS = bytes(1920), 0.04
# The voice model sends sound for the whole call, silence included. Only sound that can be heard
# goes on, with up to two seconds of the silence after it, so that a pause in the words stays exact.
PAUSE_BYTES = 2 * 48000
# The voice can't be stopped. After a drop, the next turn waits until it has been quiet for this
# long, at least this long after it got the dropped words, and until the console has confirmed
# all sound that was sent to it.
DROPPED_PAUSE_SECONDS, DROPPED_BEGIN_SECONDS = 1.0, 3.0
# One append takes 500 bytes, and the order to read takes some of them.
READ_BYTES = PART_BYTES - len(READ_START + READ_END)
# Words without any sound for this long are given to the voice once more.
SOUND_SECONDS = 4.0
# How a call ends regularly. Everything else is a failure.
COMPLETED = frozenset({"stopped", "time_limit"})
# Closes of sessions whose handler was cancelled, held strongly until they finish.
_CLOSES: set[asyncio.Future[bool]] = set()


class CallerService(Protocol):
    async def start(
        self,
        permit: StartPermit,
        *,
        emit: Callable[[dict[str, Any]], Awaitable[None]],
        caller: Caller | None = None,
    ) -> ConversationExecutor: ...


class CallerModel(Protocol):
    async def answer(
        self, instructions: str, document: str, answer_format: dict[str, Any]
    ) -> str: ...


class Start(Metadata):
    type: Literal["start"]
    permit: str = Field(min_length=1, max_length=6144, repr=False)
    caller: str = Field(min_length=1, repr=False)


class CallerWire(VoiceWire):
    """The wire of the voice path with the messages of a caller."""

    # A caller has no conversation of its own that could go on by text.
    COMMANDS = {
        name: VoiceWire.COMMANDS[name] for name in VoiceWire.COMMANDS.keys() - {"switch"}
    } | {
        "turn": frozenset({"id", "heard", "interrupting"}),
        "drop": frozenset({"id"}),
    }
    COMMAND_BYTES = MAX_TURN_BYTES

    @staticmethod
    def checked(event: dict[str, Any]) -> dict[str, Any]:
        return event if event["type"] in {"ready", "turn"} else server_control(event)


def create_router(
    *,
    service: CallerService,
    model: CallerModel,
    workload_identity: WorkloadIdentity,
    permits: PermitVerifier,
    telemetry: Callable[[], Telemetry],
    utc_now: Callable[[], datetime],
    max_clock_skew_seconds: float,
) -> APIRouter:
    router = APIRouter()
    opening = 0

    async def first_message(socket: WebSocket) -> tuple[StartPermit, Caller]:
        start = Start.model_validate(
            control(await receive_text(socket, MAX_TURN_BYTES), MAX_TURN_BYTES)
        )
        permit = await verify_permit(permits, start.permit)
        digest = hashlib.sha256(start.caller.encode("utf-8")).hexdigest()
        if (
            permit.actor_id not in SIMULATED_CALLERS
            or permit.caller_sha256 is None
            or not hmac.compare_digest(permit.caller_sha256, digest)
        ):
            raise PermissionError("invalid_test_permit")
        return permit, parse_caller(start.caller)

    @router.websocket(PATH)
    async def caller_voice(socket: WebSocket) -> None:
        nonlocal opening
        session: ConversationExecutor | None = None
        principal: str | None = None
        wire = CallerWire(socket)
        tasks: set[asyncio.Task[Any]] = set()
        stopped = asyncio.Event()
        counted = False
        began, turns, result = time.monotonic(), 0, "failed"
        second_attempts = silent_turns = 0
        longest_start: float | None = None
        refusal: str | None = None
        failure: str | None = None
        cause: str | None = None
        saying_goodbye = False

        def opened() -> None:
            nonlocal opening, counted
            opening, counted = opening - counted, False

        async def settle() -> None:
            for task in tasks:
                task.cancel()
            if tasks:
                await asyncio.wait(tasks)

        async def refuse(error: Exception) -> None:
            """Send one `error` message and close with the code assigned to that error."""
            public = public_error_for(error)
            state = socket.application_state
            if state == WebSocketState.CONNECTED:
                await settle()
                with suppress(Exception):
                    async with asyncio.timeout(1):
                        await socket.send_text(
                            json.dumps({"type": "error"} | public.body()["error"])
                        )
            if state != WebSocketState.DISCONNECTED:
                await socket.close(code=public.close_code, reason=public.reason or public.code)

        try:
            if socket.scope.get("scheme") != "wss" or socket.query_params:
                raise PermissionError("insecure_transport")
            if socket.scope.get("subprotocols", []).count(SUBPROTOCOL) != 1:
                raise PermissionError("invalid_control")
            if opening >= MAX_OPENING:
                raise WirePressure("pre_auth_full")
            opening, counted = opening + 1, True
            try:
                async with asyncio.timeout(FIRST_MESSAGE_SECONDS):
                    principal = await workload_identity.require_runtime(socket)
                    await socket.accept(
                        subprotocol=SUBPROTOCOL, headers=[(b"cache-control", b"no-store")]
                    )
                    permit, caller = await first_message(socket)
            except TimeoutError:
                raise PermissionError("unverified_workload") from None
            remaining = (permit.admission_deadline_utc - utc_now()).total_seconds()
            async with asyncio.timeout(max(0.0, min(10.0, remaining - max_clock_skew_seconds))):
                session = await service.start(permit, emit=wire.emit, caller=caller)
            opened()
            wire.session = session
            slot, admission = session.policy.slot, session.policy.admission
            segments = session.speech_segments
            if segments is None:
                raise PermissionError("speech_transition_unavailable")
            conversation = CallerConversation(caller)
            playback = PlaybackQueue(PLAYBACK_QUEUE_BYTES)
            asked: asyncio.Queue[CallerTurn] = asyncio.Queue(maxsize=1)
            answering = False
            requests = 0
            # IDs of turns: the last one, the last with words for the voice, and all dropped ones.
            last: str | None = None
            given: str | None = None
            dropped: set[str] = set()
            waiting = playing = False
            given_at = sounded_at = 0.0
            # Not set while the last words, first given to the voice at `words_at`, have no sound.
            heard, words_at = asyncio.Event(), 0.0
            heard.set()
            ends_at = slot.expires_at - LIFETIME_LEAD

            def counts(turn_id: str) -> bool:
                return turn_id not in dropped

            async def attempt(turn_id: str, parts: list[str]) -> None:
                """Ask the voice to say the parts, and wait for sound, a drop or `SOUND_SECONDS`."""
                nonlocal given_at
                until = time.monotonic() + SOUND_SECONDS
                for part in parts:
                    if not heard.is_set() and time.monotonic() >= until:
                        return
                    segment, event_id = segments.current, "words_" + uuid4().hex
                    # Asks the voice to speak; an instruction would only guide it.
                    if not await segment.append_context(
                        None, part, event_id=event_id, still=partial(counts, turn_id)
                    ):
                        return
                    given_at = time.monotonic()
                    # Keeps the parts in order; a late confirmation ends nothing.
                    left = 2.0 if heard.is_set() else until - given_at
                    await segment.acknowledged(event_id, within=max(0.0, min(2.0, left)))
                with suppress(TimeoutError):
                    async with asyncio.timeout(until - time.monotonic()):
                        await heard.wait()

            async def ask(instructions: str, document: str) -> str:
                nonlocal requests
                if requests >= MAX_MODEL_REQUESTS:
                    raise PermissionError("work_step_limit")
                requests += 1
                return await model.answer(instructions, document, words_format())

            async def answer() -> None:
                """Write and say the caller's words, one turn at a time."""
                nonlocal answering, turns, given, waiting, words_at
                nonlocal second_attempts, silent_turns
                silent_in_a_row = 0
                while True:
                    turn = await asked.get()
                    turns += 1
                    if not heard.is_set():  # Only now, because late sound still counts.
                        conversation.unsaid()
                        heard.set()
                    # Built once, because it adds what the caller heard to the conversation.
                    question = conversation.question(turn)
                    try:
                        words = await asked_twice(
                            partial(ask, *question), check_words, when_busy=True
                        )
                    except JudgeRefused as refused:
                        raise PermissionError("caller_failed", refused.code) from None
                    # More sound of the dropped words can arrive while it waits.
                    while waiting:
                        quiet_at = max(
                            given_at + DROPPED_BEGIN_SECONDS, sounded_at + DROPPED_PAUSE_SECONDS
                        )
                        if (left := quiet_at - time.monotonic()) > 0:
                            await asyncio.sleep(left)
                        elif playing or wire.audio.pending_bytes:
                            await asyncio.sleep(0.02)
                        else:
                            waiting = False
                    answering = False
                    await wire.emit(
                        {
                            "type": "turn",
                            "id": turn.id,
                            "next": words.next,
                            "interruptNext": words.interrupt_next,
                        }
                    )
                    message = readable(words.message)
                    if words.next != "wait" and message.strip() and counts(turn.id):
                        given = turn.id
                        conversation.said(message)
                        heard.clear()
                        words_at = time.monotonic()
                        await attempt(
                            turn.id,
                            [
                                f"{READ_START}{part}{READ_END}"
                                for part in split_reply(message, READ_BYTES)
                                if part.strip()
                            ],
                        )
                        if not heard.is_set():
                            second_attempts += 1
                            plain = split_reply(message, PART_BYTES)
                            await attempt(turn.id, [part for part in plain if part.strip()])
                        if not heard.is_set():
                            silent_turns += 1
                            silent_in_a_row += 1
                            if silent_in_a_row == 2:
                                raise PermissionError("caller_silent")
                        elif sounded_at >= words_at:
                            silent_in_a_row = 0

            async def hear() -> None:
                """Pass the voice on; every other event of the voice model means nothing here."""
                nonlocal sounded_at, longest_start
                quiet = PAUSE_BYTES
                while True:
                    generation, event = await segments.next_event()
                    if event["type"] == "session.output_audio.delta":
                        pcm = event["pcm"]
                        quiet = quiet + len(pcm)
                        if audible(pcm):
                            quiet, sounded_at = 0, time.monotonic()
                            if not heard.is_set():
                                heard.set()
                                longest_start = max(longest_start or 0.0, sounded_at - words_at)
                        # Nobody hears or reads the rest of dropped words.
                        if quiet <= PAUSE_BYTES and not waiting:
                            playback.put(generation, pcm)
                    elif event["type"] == "session.output_transcript.delta" and not waiting:
                        for offset in range(0, len(event["delta"]), 512):
                            await wire.emit(
                                {
                                    "type": "transcript.delta",
                                    "speaker": "assistant",
                                    "fragment": event["delta"][offset : offset + 512],
                                    "start_ms": event["start_ms"],
                                    "end_ms": event["end_ms"],
                                    "generation": generation,
                                }
                            )

            async def play() -> None:
                nonlocal playing
                while True:
                    generation, pcm, _, _ = await playback.get()
                    playing = True
                    await wire.audio_output(pcm, generation=generation)
                    playing = False

            async def quiet_line() -> None:
                due = time.monotonic()
                while True:
                    await segments.current.send_audio(SILENCE)
                    # After a slow moment the line goes on from now instead of catching up.
                    due = max(due + SILENCE_SECONDS, time.monotonic())
                    await asyncio.sleep(due - time.monotonic())

            async def renew() -> None:
                while True:
                    await asyncio.sleep(RENEW_SECONDS)
                    await admission.renew_idle(
                        slot.session_id, slot.owner_epoch, generation=slot.generation
                    )

            async def lifetime() -> None:
                while True:
                    await asyncio.sleep(0.25)
                    if utc_now() >= ends_at:
                        return

            async def app_alive() -> None:
                while True:
                    silent = time.monotonic() - (wire.client_at or began)
                    if silent >= CLIENT_SILENCE_SECONDS:
                        raise PermissionError("browser_silent")
                    await asyncio.sleep(CLIENT_SILENCE_SECONDS - silent)

            async def read() -> None:
                nonlocal answering, last, waiting
                while True:
                    raw = await receive_text(socket, MAX_TURN_BYTES)
                    wire.client_at = time.monotonic()
                    message, repeated = wire.command(raw)
                    kind = message["type"]
                    if kind != "turn" and len(raw.encode("utf-8")) > MAX_CONTROL_BYTES:
                        raise OversizedFrame("control_limit")
                    if repeated:
                        raise PermissionError("invalid_sequence")
                    if kind == "stop":
                        return
                    if kind == "turn":
                        if answering:
                            raise PermissionError("invalid_control")
                        answering = True
                        turn = CallerTurn(**{name: message[name] for name in wire.COMMANDS["turn"]})
                        last = turn.id
                        asked.put_nowait(turn)
                    elif kind == "drop":
                        if last is None or message["id"] != last:
                            raise PermissionError("invalid_control")
                        if given == last and counts(last):
                            conversation.unsaid()
                            playback.clear()
                            waiting = True
                            heard.set()
                        dropped.add(last)
                    elif kind == "ping":
                        await wire.emit({"type": "pong", "nonce": message["nonce"]})
                    elif kind == "audio.played" and message["generation"] == wire.audio.generation:
                        wire.played(message["audioSequence"], generation=message["generation"])

            async def observed(_: Any) -> None:
                if await workload_identity.require_runtime(socket) != principal:
                    raise PermissionError("workload_identity_changed")

            wire.client_at = time.monotonic()
            writer = asyncio.create_task(wire.write())
            reader = asyncio.create_task(read())
            watcher = asyncio.create_task(
                admission.watch(
                    slot.session_id, slot.owner_epoch, stopped=stopped, observed=observed
                )
            )
            tasks |= {writer, reader, watcher}
            await wire.emit({"type": "ready", "expiresAt": slot.expires_at.isoformat()})
            tasks |= {
                asyncio.create_task(work())
                for work in (answer, hear, play, quiet_line, renew, lifetime, app_alive)
            }
            completed, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            if reader in completed and reader.exception() is None:
                result = "stopped"
            elif utc_now() >= ends_at:
                # Other tasks can notice the expired slot first.
                result = "time_limit"
            else:
                for finished in finished_in_priority(completed, reader=reader, watcher=watcher):
                    finished.result()
                raise AdmissionError("terminal")
            session.fence()
            stopped.set()
            await settle()
            released = await session.close()
            saying_goodbye = True
            wire.discard()
            writer = asyncio.create_task(wire.write())
            tasks.add(writer)
            # The call is over, and the app may already be gone: a failed goodbye changes nothing.
            with suppress(Exception):
                async with asyncio.timeout(1):
                    await wire.emit(
                        {
                            "type": "ended",
                            "code": result,
                            "cleanupStatus": "complete" if released else "pending",
                        }
                    )
                    await wire.flushed()
            with suppress(Exception):
                await socket.close(code=1000, reason=result)
        except WebSocketDisconnect:
            result, failure, cause = "disconnected", "browser", "browser"
        except asyncio.CancelledError:
            if not saying_goodbye:
                result, failure, cause = "disconnected", "browser", "browser"
            raise
        except Exception as raised:
            error: Exception = raised
            voice = None if session is None else session.speech_segments
            if voice is not None and voice.lost:
                error = PermissionError("live_unavailable")
            code = error.args[0] if error.args and isinstance(error.args[0], str) else "other"
            failure = slot_failure(error.code if isinstance(error, AdmissionError) else code)
            cause = code if code in {"caller_silent", "caller_failed"} else failure
            result = "refused" if session is None else "failed"
            if code == "caller_failed":
                refusal = error.args[1]
            await refuse(error)
        finally:
            opened()
            stopped.set()
            if session is not None:
                session.fence()
            closing = (
                None
                if session is None
                else asyncio.ensure_future(session.close(failure=failure, failed_at=None))
            )
            if closing is not None:
                # A cancelled handler still closes the voice session: the close runs on.
                _CLOSES.add(closing)
                closing.add_done_callback(_CLOSES.discard)
            try:
                await settle()
            finally:
                wire.dispose()
                if principal is not None:
                    with suppress(Exception):
                        telemetry().event(
                            "evaluation.caller_voice",
                            "success" if result in COMPLETED else "failure",
                            reason=result,
                            measurement="latency_ms",
                            value=round((time.monotonic() - began) * 1000),
                            fields={
                                "turns": turns,
                                "second_attempts": second_attempts,
                                "silent_turns": silent_turns,
                            }
                            | (
                                {}
                                if longest_start is None
                                else {"longest_start_seconds": round(longest_start, 1)}
                            )
                            | ({} if refusal is None else {"refusal": refusal})
                            | ({} if cause is None else {"cause": cause}),
                        )
                if closing is not None:
                    await asyncio.shield(closing)

    return router
