"""GPT-Live client-delegation adapter on the OpenAI SDK, with strict validation of every event.

`sdk_socket` opens the session through `AsyncOpenAI(...).live.connect()` with bounded frames, no
proxy and no redirect to another origin. `GptLiveProtocol` validates each raw frame (size, duplicate
keys, shape, exact started configuration) because the SDK does not; `GptLiveAdapter` and
`GptLiveSession` add admission, deadlines and a closure receipt. Failures are fixed codes, never
provider text. No Realtime, Responses or other fallback exists.
"""

import asyncio
import base64
import binascii
import hashlib
import json
import logging
import math
import re
import ssl
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from functools import partial
from typing import Any, Protocol, cast
from urllib.parse import urlsplit
from uuid import uuid4

from azure.core.credentials import AccessToken
from openai import AsyncOpenAI
from openai.resources.live.live import AsyncLiveConnection
from openai.types.websocket_connection_options import WebSocketConnectionOptions

from caller_runtime.adapters.strict_json import unique_object
from caller_runtime.domain.conversation import (
    UNCONFIRMED_PREFIX,
    AttemptIntent,
    ClosureReceipt,
    TestSlot,
    WorkBudget,
    utc,
)
from caller_runtime.domain.sound_marks import SoundMarks
from caller_runtime.domain.voice_commands import LIVE_MODEL, LiveModel
from caller_runtime.observability import Telemetry
from caller_runtime.services.admission import (
    AdmissionError,
    SettlementObserver,
    TestAdmissionService,
)

EVENT_LIMIT = 256 * 1024
# GPT-Live gets this long to confirm `session.closed`; then the runtime closes the socket itself.
CLOSE_CONFIRM_SECONDS = 5.0
IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
CLOSE_REASONS = frozenset(
    {"close_requested", "expired", "content", "remote_hangup", "connection_lost"}
)
PCM_FORMAT = {"type": "audio/pcm", "rate": 24000}
# The refusals in the logs of #696 pass quickly and look random, so a longer pause gains nothing.
SECOND_ATTEMPT_PAUSE_SECONDS = 1.0
# The service publishes no list of its codes: these mean that the sign-in was refused.
SIGN_IN_REJECTIONS = frozenset(
    "provider_" + code
    for code in (
        "invalid_api_key",
        "authentication_error",
        "permission_error",
        "permission_denied",
        "unauthorized",
        "forbidden",
    )
)
# GPT-Live waits this long before it asks the voice for its own "let me check". A quiet note in that
# time cancels it. 800 is the longest wait that OpenAI's reference allows.
DELAY = "acknowledgement_delay_ms"
DELAY_MS = 800
# A refusal that names one of these parts can mean the wait; any other part has its own fault.
DELAY_PARTS = frozenset({"", "session", "session.delegation", "delegation"})
# Azure writes codes in two forms (`RateLimitExceeded`), so they are compared in `plain` form.
OTHER_REFUSALS = frozenset(
    {
        "modelnotdeployed",
        "modelnotfound",
        "deploymentnotfound",
        "ratelimitexceeded",
        "ratelimitreached",
        "toomanyrequests",
        "insufficientquota",
        "quotaexceeded",
        "servererror",
        "internalerror",
        "internalservererror",
        "serviceunavailable",
    }
    | {code.removeprefix("provider_").replace("_", "") for code in SIGN_IN_REJECTIONS}
)
INVALID_REQUEST = re.compile(
    "invalid|badrequest|unknown|unrecognized|unsupported|notsupported|unexpected"
)
# Close codes that this side sends when a frame is malformed, not text, or too large.
INVALID_FRAME_CODES = frozenset({1002, 1007, 1009})
# Fixed codes only: a rejection reason or a provider error code, never provider text.
REJECTION = re.compile(r"[a-z][a-z0-9_]{0,63}")
PROVIDER_CODE = re.compile(r"[a-z][a-z0-9_]{0,40}")


def keys(document: dict[str, Any], required: set[str], optional: set[str] | None = None) -> None:
    if not required <= document.keys() or not document.keys() <= required | (optional or set()) | {
        "event_id"
    }:
        raise ValueError("invalid_live_shape")
    event_id = document.get("event_id")
    if event_id is not None and (
        not isinstance(event_id, str) or not IDENTIFIER.fullmatch(event_id)
    ):
        raise ValueError("invalid_live_event_id")


def timeline(document: dict[str, Any]) -> None:
    for name in ("start_ms", "end_ms"):
        value = document[name]
        if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 3600000:
            raise ValueError("invalid_live_timeline")
    if document["end_ms"] <= document["start_ms"]:
        raise ValueError("invalid_live_timeline")


def refuses_delay(detail: dict[str, Any]) -> bool:
    """Whether an error refuses the wait, for a start that asked for it."""

    def text(name: str) -> str:
        value = detail.get(name)
        return value if isinstance(value, str) else ""

    def plain(value: str) -> str:
        return re.sub("[^a-z0-9]", "", value.lower())

    if DELAY in text("param") or DELAY in text("message"):
        return True
    code = plain(text("code"))
    return (
        text("param") in DELAY_PARTS
        and code not in OTHER_REFUSALS
        and INVALID_REQUEST.search(plain(text("type")) + " " + code) is not None
    )


class GptLiveProtocol:
    def __init__(
        self,
        *,
        instructions: str,
        voice: str,
        deployment: str = LIVE_MODEL,
        model: LiveModel = LIVE_MODEL,
        acknowledgement_delay: bool = False,
    ) -> None:
        if (
            not isinstance(instructions, str)
            or not instructions.strip()
            or len(instructions.encode("utf-8")) > 16 * 1024
            or not isinstance(voice, str)
            or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", voice)
        ):
            raise ValueError("invalid_live_configuration")
        self._instructions, self._voice = instructions, voice
        self._deployment, self._model = deployment, model
        self.provider_session_id: str | None = None
        self.voice_seconds = 0.0
        self.closed = False
        self.rejection: str | None = None
        self.asks_for_delay = acknowledgement_delay
        self.delay_refused = self.delay_confirmed = False
        self._delegations: set[str] = set()
        # The pieces of the two speakers come in turn, so each has its own.
        self._sound_marks = {
            "session.input_transcript.delta": SoundMarks(),
            "session.output_transcript.delta": SoundMarks(),
        }

    def start_event(self) -> dict[str, Any]:
        delegation: dict[str, Any] = {"type": "client"}
        if self.asks_for_delay:
            delegation[DELAY] = DELAY_MS
        return {
            "type": "session.start",
            "session": {
                "model": self._deployment,
                "instructions": self._instructions,
                "audio": {"output": {"voice": self._voice}},
                "delegation": delegation,
            },
        }

    def audio_event(self, pcm: bytes) -> dict[str, str]:
        if (
            self.provider_session_id is None
            or self.closed
            or not isinstance(pcm, bytes)
            or not pcm
            or len(pcm) % 2
            or len(pcm) > 1920
        ):
            raise ValueError("invalid_live_audio")
        return {
            "type": "session.input_audio.append",
            "audio": base64.b64encode(pcm).decode("ascii"),
        }

    def context_event(
        self,
        delegation_id: str | None,
        content: str,
        *,
        quiet: bool = False,
        event_id: str | None = None,
    ) -> dict[str, Any]:
        if (
            self.provider_session_id is None
            or self.closed
            or (delegation_id is not None and delegation_id not in self._delegations)
            or not isinstance(content, str)
            or not content.strip()
            or len(content.encode("utf-8")) > 500
            or type(quiet) is not bool
            or (
                event_id is not None
                and (not isinstance(event_id, str) or not IDENTIFIER.fullmatch(event_id))
            )
        ):
            raise ValueError("invalid_live_context")
        event: dict[str, Any] = {
            "type": "session.thinking.append" if quiet else "session.commentary.append",
            "delegation_id": delegation_id,
            "content": content,
        }
        if event_id is not None:
            # The provider echoes it as `client_event_id` in the matching `.appended` event.
            event["event_id"] = event_id
        return event

    def instructions_event(self, content: str, *, event_id: str) -> dict[str, Any]:
        """A delegation update (feature 007): application text that extends the instructions."""
        if (
            self.provider_session_id is None
            or self.closed
            or not isinstance(content, str)
            or not content.strip()
            or len(content.encode("utf-8")) > 500
            or not isinstance(event_id, str)
            or not IDENTIFIER.fullmatch(event_id)
        ):
            raise ValueError("invalid_live_instructions")
        return {
            "type": "session.instructions.append",
            "delegation_id": None,
            "content": content,
            "event_id": event_id,
        }

    def accept(self, raw: str | bytes) -> dict[str, Any]:
        try:
            if not isinstance(raw, (str, bytes)):
                raise ValueError("invalid_live_message")
            content = raw.encode("utf-8") if isinstance(raw, str) else raw
            if len(content) > EVENT_LIMIT or self.closed:
                raise ValueError("invalid_live_message")
            event = json.loads(
                content,
                object_pairs_hook=unique_object,
                parse_constant=lambda _value: (_ for _ in ()).throw(
                    ValueError("nonfinite_live_value")
                ),
            )
            if not isinstance(event, dict) or not isinstance(event.get("type"), str):
                raise ValueError("invalid_live_shape")
            kind = event["type"]
            if kind == "error":
                detail = event.get("error")
                if self.asks_for_delay and isinstance(detail, dict):
                    self.delay_refused = refuses_delay(detail)
                code = detail.get("code") if isinstance(detail, dict) else None
                if isinstance(code, str) and PROVIDER_CODE.fullmatch(code):
                    raise ValueError("provider_" + code)
                raise ValueError("live_provider_error")
            if kind == "session.started":
                keys(event, {"type", "session"})
                if self.provider_session_id is not None or not isinstance(event["session"], dict):
                    raise ValueError("duplicate_live_start")
                session = event["session"]
                expected = self.start_event()["session"]
                keys(
                    session,
                    {"id", *expected},
                    {"expires_at", "status", "input", "context_management"},
                )
                if not isinstance(session["id"], str) or not IDENTIFIER.fullmatch(session["id"]):
                    raise ValueError("invalid_live_session")
                audio, delegation = session["audio"], session["delegation"]
                if not isinstance(audio, dict) or not isinstance(delegation, dict):
                    raise ValueError("changed_live_configuration")
                keys(audio, {"output"}, {"format"})
                if (
                    any(
                        session[key] != expected[key]
                        for key in expected
                        if key not in {"model", "audio", "delegation"}
                    )
                    # A call never ends because of the wait: any time, or none, is fine.
                    or {key: value for key, value in delegation.items() if key != DELAY}
                    != {"type": "client"}
                    # Foundry doesn't document which of the two names it returns.
                    or session["model"] not in (self._deployment, self._model)
                    or audio["output"] != expected["audio"]["output"]
                    or audio.get("format", PCM_FORMAT) != PCM_FORMAT
                    or session.get("status", "active") != "active"
                    or session.get("input", []) != []
                    or not isinstance(session.get("context_management", {}), dict)
                ):
                    raise ValueError("changed_live_configuration")
                if "expires_at" in session and (
                    type(session["expires_at"]) is not int or session["expires_at"] <= 0
                ):
                    raise ValueError("invalid_live_expiry")
                self.provider_session_id = session["id"]
                self.delay_confirmed = delegation.get(DELAY) == DELAY_MS
                return event
            if self.provider_session_id is None:
                raise ValueError("live_not_started")
            if kind in {
                "session.output_audio.delta",
                "session.input_transcript.delta",
                "session.output_transcript.delta",
            }:
                if kind == "session.output_audio.delta":
                    # Live audio deltas carry no timeline; transcripts always do.
                    keys(event, {"type", "delta"}, {"start_ms", "end_ms"})
                    if ("start_ms" in event) != ("end_ms" in event):
                        raise ValueError("invalid_live_timeline")
                else:
                    keys(event, {"type", "delta", "start_ms", "end_ms"})
                if "start_ms" in event:
                    timeline(event)
                if not isinstance(event["delta"], str):
                    raise ValueError("invalid_live_delta")
                if kind == "session.output_audio.delta":
                    if len(event["delta"]) > 32000:
                        raise ValueError("live_audio_queue_limit")
                    pcm = base64.b64decode(event["delta"], validate=True)
                    if not pcm or len(pcm) % 2 or len(pcm) > 24000:
                        raise ValueError("invalid_live_pcm")
                    event["pcm"] = pcm
                elif len(event["delta"].encode("utf-8")) > 8 * 1024:
                    raise ValueError("live_transcript_limit")
                else:
                    # A piece without words stays an event: its times still count.
                    event["delta"] = self._sound_marks[kind].feed(event["delta"])
                return event
            if kind == "session.delegation.created":
                keys(event, {"type", "delegation", "offset_ms"})
                delegation = event["delegation"]
                if not isinstance(delegation, dict):
                    raise ValueError("invalid_client_delegation")
                keys(delegation, {"id", "type", "target"})
                if (
                    delegation["type"] != "delegation"
                    or delegation["target"] != "client"
                    or not isinstance(delegation["id"], str)
                    or not IDENTIFIER.fullmatch(delegation["id"])
                    or type(event["offset_ms"]) not in (int, float)
                    or not math.isfinite(event["offset_ms"])
                    or not 0 <= event["offset_ms"] <= 3600000
                ):
                    raise ValueError("invalid_client_delegation")
                if delegation["id"] not in self._delegations and len(self._delegations) >= 64:
                    raise ValueError("client_delegation_limit")
                self._delegations.add(delegation["id"])
                return event
            if kind in {"session.usage.updated", "session.closed"}:
                keys(
                    event,
                    {"type", "usage"} | ({"reason"} if kind == "session.closed" else set()),
                    {"context_window"} if kind == "session.usage.updated" else {"session"},
                )
                if "session" in event and (
                    not isinstance(event["session"], dict)
                    or event["session"].get("id") != self.provider_session_id
                ):
                    raise ValueError("invalid_live_session")
                usage = event["usage"]
                if not isinstance(usage, dict) or set(usage) != {"seconds"}:
                    raise ValueError("invalid_live_usage")
                seconds = usage["seconds"]
                if (
                    type(seconds) not in (int, float)
                    or not math.isfinite(seconds)
                    or not 0 <= seconds <= 2**31
                ):
                    raise ValueError("invalid_live_usage")
                if "context_window" in event:
                    window = event["context_window"]
                    if (
                        not isinstance(window, dict)
                        or set(window) != {"usage_ratio"}
                        or type(window["usage_ratio"]) not in (int, float)
                        or not 0 <= window["usage_ratio"] <= 1
                    ):
                        raise ValueError("invalid_live_context_usage")
                self.voice_seconds = max(self.voice_seconds, float(seconds))
                if kind == "session.closed":
                    if event["reason"] not in CLOSE_REASONS:
                        raise ValueError("invalid_live_close_reason")
                    self.closed = True
                    event["provider_session_id"] = self.provider_session_id
                return event
            if kind in {
                "session.instructions.appended",
                "session.thinking.appended",
                "session.commentary.appended",
            }:
                keys(event, {"type"}, {"client_event_id", "start_ms", "end_ms"})
                if ("start_ms" in event) != ("end_ms" in event):
                    raise ValueError("invalid_context_ack")
                if "start_ms" in event:
                    timeline(event)
                return event
            raise ValueError("unsupported_live_event")
        except (
            ValueError,
            TypeError,
            KeyError,
            RecursionError,
            UnicodeError,
            binascii.Error,
        ) as error:
            reason = str(error) if type(error) is ValueError else ""
            self.rejection = reason if REJECTION.fullmatch(reason) else "invalid_live_event"
            raise ValueError("invalid_live_event") from None


class LiveCredential(Protocol):
    async def get_token(self, *scopes: str) -> AccessToken: ...


class LiveSocket(Protocol):
    async def send(self, message: str) -> None: ...
    async def recv(self) -> str | bytes: ...
    async def close(self) -> None: ...


class _SdkSocket:
    def __init__(self, client: AsyncOpenAI, connection: AsyncLiveConnection) -> None:
        self._client, self._connection = client, connection

    async def send(self, message: str) -> None:
        await self._connection.send_raw(message)

    async def recv(self) -> str | bytes:
        # Raw bytes keep the strict duplicate-key and size validation in GptLiveProtocol.
        return await self._connection.recv_bytes()

    async def close(self) -> None:
        try:
            await self._connection.close()
        finally:
            await self._client.close()


async def sdk_socket(base_url: str, *, token: str, **options: Any) -> LiveSocket:
    # No retries or reconnects: a dropped Live session must end, never silently resume.
    client = AsyncOpenAI(api_key=token, base_url=base_url, max_retries=0)
    try:
        connection = await client.live.connect(
            websocket_connection_options=cast(WebSocketConnectionOptions, options)
        ).enter()
    except BaseException:
        await client.close()
        raise
    return _SdkSocket(client, connection)


@dataclass
class AcknowledgementDelay:
    """What the service did with the wait, for all voice starts of this replica."""

    refused: bool = False
    accepted: bool = False

    def asked_for(self, *, second: bool) -> bool:
        """The last attempt of a start takes no risk until the service has accepted the wait."""
        return not self.refused and (self.accepted or not second)

    def learn(self, protocol: GptLiveProtocol) -> None:
        if protocol.delay_refused:
            self.refused = True
        elif protocol.asks_for_delay and protocol.provider_session_id is not None:
            self.accepted = True


@dataclass
class _Attempt:
    """One attempt to start a session, and how far it got."""

    protocol: GptLiveProtocol
    intent: AttemptIntent | None = None
    socket: LiveSocket | None = None
    dispatched: bool = False
    answered: bool = False
    stage: str = "identity"
    # Why it failed, if it can be repeated.
    failure: Exception | None = None

    def can_be_repeated(self, error: Exception) -> bool:
        """Whether the service refused the start, or the connection broke before its answer."""
        if isinstance(error, (AdmissionError, PermissionError, TimeoutError)):
            return False
        if self.answered:
            if self.protocol.delay_refused:
                # Also with a code for a refused sign-in, which then isn't what was refused.
                return True
            rejection = self.protocol.rejection or ""
            return rejection not in SIGN_IN_REJECTIONS and (
                rejection.startswith("provider_") or rejection == "live_provider_error"
            )
        if self.stage == "connect":
            status = getattr(getattr(error, "response", None), "status_code", None)
            return status not in {401, 403}
        ended = getattr(error, "sent", None)
        return not (
            getattr(ended, "code", None) in INVALID_FRAME_CODES
            and getattr(error, "rcvd_then_sent", None) is not True
        )

    async def closed(self, *, within: float) -> bool:
        """Close the attempt's socket; False if that fails."""
        if self.socket is None:
            return True
        try:
            async with asyncio.timeout(within):
                await self.socket.close()
        except Exception:
            return False
        self.socket = None
        return True


class GptLiveAdapter:
    def __init__(
        self,
        *,
        endpoint: str,
        approved_hosts: frozenset[str],
        credential: LiveCredential,
        admission: TestAdmissionService,
        utc_now: Callable[[], datetime],
        voice: str,
        socket_factory: Callable[..., Awaitable[LiveSocket]] = sdk_socket,
        settlement_observer: SettlementObserver | None = None,
        telemetry: Telemetry | None = None,
        call_observer: Callable[[bool], None] | None = None,
        deployment: str = LIVE_MODEL,
        model: LiveModel = LIVE_MODEL,
        acknowledgement_delay: AcknowledgementDelay | None = None,
    ) -> None:
        try:
            parts = urlsplit(endpoint)
            if (
                parts.scheme != "https"
                or parts.hostname not in approved_hosts
                or not parts.hostname
                or not parts.hostname.endswith((".openai.azure.com", ".services.ai.azure.com"))
                or parts.username is not None
                or parts.password is not None
                or parts.path not in {"", "/"}
                or parts.query
                or parts.fragment
                or parts.port not in {None, 443}
                or "\\" in endpoint
                or any(ord(character) < 33 for character in endpoint)
                or credential is None
                or admission is None
                or socket_factory is None
                or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", voice)
            ):
                raise ValueError("invalid_binding")
        except ValueError, TypeError:
            raise ValueError("invalid_live_binding") from None
        self._url = "https://" + (parts.netloc or "") + "/openai/v1"
        self._credential, self.admission, self.utc_now = credential, admission, utc_now
        self._voice, self._factory = voice, socket_factory
        self._deployment, self._model = deployment, model
        self._delay = acknowledgement_delay or AcknowledgementDelay()
        self._settlement_observer = settlement_observer
        self._call_observer = call_observer
        self._telemetry = telemetry
        self._sessions: dict[str, GptLiveSession] = {}
        self._failed_starts: list[AttemptIntent] = []
        self._closed = False
        self._logger = logging.getLogger("caller-runtime.live.transport")
        self._logger.disabled = True
        self.binding_hash = hashlib.sha256(
            json.dumps(
                {
                    "endpoint": endpoint.rstrip("/"),
                    "model": deployment,
                    "voice": voice,
                    "delegation": "client",
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()

    async def start(
        self, slot: TestSlot, *, instructions: str, work: WorkBudget | None = None
    ) -> GptLiveSession:
        if self._closed or slot.mode != "speech":
            raise PermissionError("mode_mismatch")
        if slot.session_id in self._sessions or len(self._sessions) >= 5:
            raise PermissionError("live_session_busy")
        attempt = first = _Attempt(self._protocol(instructions))
        boundary = min(
            slot.auth_expires_at,
            slot.expires_at,
            slot.idle_expires_at,
            work.work_deadline_utc if work is not None else slot.admission_deadline_utc,
        )
        remaining = min(10.0, (boundary - utc(self.utc_now())).total_seconds())
        if remaining <= 0:
            raise PermissionError("live_deadline_exceeded")
        try:
            async with asyncio.timeout(remaining) as limit:
                token = await self._credential.get_token("https://ai.azure.com/.default")
                # The token must outlive the session boundary; the SDK cannot refresh it.
                if (
                    not token.token
                    or not math.isfinite(token.expires_on)
                    or token.expires_on <= boundary.timestamp()
                ):
                    raise PermissionError("live_identity_unavailable")
                record = partial(
                    self.admission.begin_attempt,
                    slot.session_id,
                    slot.owner_epoch,
                    kind="live",
                    binding_hash=self.binding_hash,
                    generation=slot.generation,
                    work=work,
                )
                send = partial(self._send, slot, token=token.token, open_timeout=remaining)
                first.intent = await record()
                try:
                    return await send(first, first.intent, work=work)
                except Exception as error:
                    if not first.can_be_repeated(error):
                        raise
                    failure = first.failure = error
                if not await first.closed(within=2):
                    raise failure
                left = cast(float, limit.when()) - asyncio.get_running_loop().time()
                if left <= SECOND_ATTEMPT_PAUSE_SECONDS:
                    raise failure
                # No lock is held here, so the call can end during the pause.
                await asyncio.sleep(SECOND_ATTEMPT_PAUSE_SECONDS)
                try:
                    second = await record(replaces=first.intent)
                except AdmissionError:
                    raise failure from None
                attempt = _Attempt(self._protocol(instructions, second=True), second)
                return await send(attempt, second, work=work)
        except AdmissionError as error:
            raise PermissionError(error.code) from None
        except PermissionError:
            raise
        except Exception as error:
            # If the second attempt was never recorded, the first one is the reason.
            self._log_start("test.live.failure", attempt, attempt.failure or error)
            raise PermissionError("live_unavailable") from None
        finally:
            began = slot.session_id in self._sessions
            # An attempt that was recorded but never sent has no entry.
            if attempt is not first and attempt.dispatched and first.failure is not None:
                self._log_start(
                    "test.live.second_attempt",
                    first,
                    first.failure,
                    outcome="success" if began else "failure",
                )
            if not began:
                if first.dispatched:
                    self._observe_call(False)
                # A socket opened by a start that failed must not outlive it.
                await attempt.closed(within=1)
                if attempt.intent is not None:
                    # Its socket is closed, so GPT-Live ends any session it began; the close
                    # settles the attempt as unconfirmed (FR-016).
                    self._failed_starts.append(attempt.intent)

    def _protocol(self, instructions: str, *, second: bool = False) -> GptLiveProtocol:
        return GptLiveProtocol(
            instructions=instructions,
            voice=self._voice,
            deployment=self._deployment,
            model=self._model,
            acknowledgement_delay=self._delay.asked_for(second=second),
        )

    async def _send(
        self,
        slot: TestSlot,
        attempt: _Attempt,
        intent: AttemptIntent,
        *,
        token: str,
        open_timeout: float,
        work: WorkBudget | None,
    ) -> GptLiveSession:
        """Dispatch one recorded attempt and bind the session that it begins."""
        protocol = attempt.protocol
        attempt.stage = "connect"

        async def begin() -> LiveSocket:
            attempt.dispatched = True
            socket = attempt.socket = await self._factory(
                self._url,
                token=token,
                ssl=ssl.create_default_context(),
                proxy=None,
                compression=None,
                max_size=EVENT_LIMIT,
                max_queue=1,
                write_limit=12000,
                open_timeout=open_timeout,
                close_timeout=1,
                # A dead connection is noticed within 15 s (feature 008, R7).
                ping_interval=10,
                # Reads pause for up to 2 s while playback credit is exhausted.
                ping_timeout=5,
                logger=self._logger,
            )
            attempt.stage = "send_start"
            await socket.send(json.dumps(protocol.start_event(), allow_nan=False))
            attempt.stage = "await_started"
            raw = await socket.recv()
            attempt.answered = True
            try:
                event = protocol.accept(raw)
            finally:
                # Here, so that it also counts for a start that ends now and for other calls.
                self._delay.learn(protocol)
                self._log_delay(protocol)
            if event["type"] != "session.started":
                raise ValueError("live_not_started")
            return socket

        connected = await self.admission.perform(intent, begin, work=work)
        attempt.stage = "bind"
        provider_id = protocol.provider_session_id
        if provider_id is None:
            raise ValueError("live_not_started")
        bound = await self.admission.bind_live_session(intent, provider_session_id=provider_id)
        session = GptLiveSession(adapter=self, socket=connected, protocol=protocol, intent=bound)
        self._sessions[slot.session_id] = session
        return session

    def _log_start(
        self, name: str, attempt: _Attempt, error: Exception, *, outcome: str = "failure"
    ) -> None:
        """Name why an attempt failed: exception class and one fixed code, no provider text."""
        if self._telemetry is None:
            return
        stage, rejection = attempt.stage, attempt.protocol.rejection
        status = getattr(getattr(error, "response", None), "status_code", None)
        if stage == "await_started" and rejection is not None:
            code = rejection
        elif stage == "connect" and type(status) is int:
            code = f"connect_http_{status}"
        elif type(error) is ValueError and REJECTION.fullmatch(str(error)):
            code = str(error)
        else:
            code = stage
        try:
            self._telemetry.diagnostic(
                name, mode="speech", outcome=outcome, error=type(error).__name__, code=code
            )
        except Exception:
            pass

    def _log_delay(self, protocol: GptLiveProtocol) -> None:
        """Report a wait that was refused or not confirmed, with a fixed code only."""
        if protocol.delay_refused:
            code = "refused"
        elif (
            protocol.asks_for_delay
            and protocol.provider_session_id is not None
            and not protocol.delay_confirmed
        ):
            code = "unconfirmed"
        else:
            return
        if self._telemetry is not None:
            try:
                self._telemetry.diagnostic(
                    "test.live.acknowledgement_delay", mode="speech", code=code
                )
            except Exception:
                pass

    def _observe_call(self, success: bool) -> None:
        if self._call_observer is not None:
            try:
                self._call_observer(success)
            except Exception:
                pass

    async def close(self) -> None:
        self._closed = True
        sessions = tuple(self._sessions.values())
        if sessions:
            async with asyncio.timeout(10):
                await asyncio.gather(
                    *(session.close() for session in sessions), return_exceptions=True
                )

    async def settle_failed_starts(self) -> bool:
        """Settle the attempts of failed starts as unconfirmed, behind the fence (FR-016)."""
        settled = False
        for intent in tuple(self._failed_starts):
            reference = UNCONFIRMED_PREFIX + uuid4().hex
            if self._settlement_observer is not None:
                self._settlement_observer.record(intent, reference)
            await self.admission.settle_attempt(intent, settlement_ref=reference)
            self._failed_starts.remove(intent)
            settled = True
        return settled


class GptLiveSession:
    def __init__(
        self,
        *,
        adapter: GptLiveAdapter,
        socket: LiveSocket,
        protocol: GptLiveProtocol,
        intent: AttemptIntent,
    ) -> None:
        self.adapter, self._socket, self.protocol, self.intent = adapter, socket, protocol, intent
        self._read_lock, self._write_lock, self._close_lock = (
            asyncio.Lock(),
            asyncio.Lock(),
            asyncio.Lock(),
        )
        self._receipt: ClosureReceipt | None = None
        self._settlement_ref: str | None = None
        self._unconfirmed_ref: str | None = None
        self._closure_confirmed = False
        self._disposed = False
        self._transport_disposed = False
        self._retired = False
        self._lost = False
        self._observed = False
        # Context appends waiting for their `.appended` event, keyed by client event id.
        self._acks: dict[str, asyncio.Event] = {}

    def _terminal(self, success: bool) -> None:
        if not self._observed:
            self._observed = True
            self.adapter._observe_call(success)

    @property
    def provider_session_id(self) -> str:
        if self.intent.provider_session_id is None:
            raise PermissionError("live_unavailable")
        return self.intent.provider_session_id

    async def _send(
        self, event: dict[str, Any], *, still: Callable[[], bool] | None = None
    ) -> bool:
        """Write one event; `still` is asked right before that and can withhold it (`False`)."""
        if self._retired and event["type"] != "session.close":
            raise PermissionError("stale_generation")
        raw = json.dumps(event, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        if len(raw.encode("utf-8")) > EVENT_LIMIT:
            raise PermissionError("live_message_limit")
        async with asyncio.timeout(1):
            async with self._write_lock:
                if self._retired and event["type"] != "session.close":
                    raise PermissionError("stale_generation")
                if still is not None and not still():
                    return False
                await self._socket.send(raw)
                return True

    async def _receive(self) -> dict[str, Any]:
        async with self._read_lock:
            if self.protocol.closed:
                if self._receipt is None:
                    raise PermissionError("live_closure_unverified")
                return {"type": "session.closed"}
            event = self.protocol.accept(await self._socket.recv())
            if event["type"] in {
                "session.instructions.appended",
                "session.thinking.appended",
                "session.commentary.appended",
            }:
                waiter = self._acks.get(str(event.get("client_event_id", "")))
                if waiter is not None:
                    waiter.set()
            if self.adapter._telemetry is not None and event["type"] in {
                "session.usage.updated",
                "session.closed",
            }:
                self.adapter._telemetry.event(
                    "test.usage",
                    "success",
                    mode="speech",
                    reason="stopped" if event["type"] == "session.closed" else "ready",
                    measurement="voice_seconds_final"
                    if event["type"] == "session.closed"
                    else "voice_seconds_snapshot",
                    value=self.protocol.voice_seconds,
                )
            if event["type"] == "session.closed":
                self._terminal(event["reason"] in {"close_requested", "expired"})
                self._receipt = ClosureReceipt(
                    sessionId=self.intent.session_id,
                    providerSessionId=self.provider_session_id,
                    ownerId=self.intent.owner_id,
                    ownerEpoch=self.intent.owner_epoch,
                    generation=self.intent.generation,
                    observedAt=utc(self.adapter.utc_now()),
                    provenanceRef=self.intent.provenance_ref,
                    reason=event["reason"],
                    voiceSeconds=self.protocol.voice_seconds,
                    authenticated=True,
                )
                try:
                    await self._confirm_closure()
                except Exception:
                    # The provider's close event is already proven; close() settles it again, so
                    # one transient authority failure must not leave the slot held as unverified.
                    pass
            return event

    async def _confirm_closure(self) -> None:
        if self._closure_confirmed:
            return
        if self._receipt is None:
            raise PermissionError("live_closure_unverified")
        if self._settlement_ref is None:
            self._settlement_ref = "live-" + uuid4().hex
        if self.adapter._settlement_observer is not None:
            self.adapter._settlement_observer.record(
                self.intent, self._settlement_ref, closure=self._receipt
            )
        await self.adapter.admission.settle_attempt(
            self.intent,
            settlement_ref=self._settlement_ref,
            closure=self._receipt,
        )
        self._closure_confirmed = True

    @staticmethod
    def _raise_expiry(error: Exception) -> None:
        """An expired session keeps its reason, whichever part notices it first."""
        if isinstance(error, AdmissionError) and error.code == "session_expired":
            raise error

    async def send_audio(self, pcm: bytes) -> None:
        try:
            event = self.protocol.audio_event(pcm)
            await self.adapter.admission.check_media(
                self.intent.session_id, self.intent.owner_epoch, generation=self.intent.generation
            )
            await self._send(event)
        except PermissionError:
            raise
        except Exception as error:
            self._raise_expiry(error)
            if self.adapter._telemetry is not None and not self._retired:
                self.adapter._telemetry.event(
                    "test.session", "failure", mode="speech", reason="unavailable"
                )
            raise PermissionError("live_unavailable") from None

    async def append_context(
        self,
        delegation_id: str | None,
        content: str,
        *,
        quiet: bool = False,
        work: WorkBudget | None = None,
        event_id: str | None = None,
        still: Callable[[], bool] | None = None,
    ) -> bool:
        """Returns whether the text was sent; only `still` can withhold it."""
        try:
            if work is not None:
                work.require(utc(self.adapter.utc_now()))
            event = self.protocol.context_event(
                delegation_id, content, quiet=quiet, event_id=event_id
            )
            await self.adapter.admission.check_output(
                self.intent.session_id, self.intent.owner_epoch, generation=self.intent.generation
            )
            if event_id is not None:
                if len(self._acks) >= 16:
                    raise PermissionError("live_context_busy")
                self._acks[event_id] = asyncio.Event()
            sent = await self._send(event, still=still)
            if not sent and event_id is not None:
                self._acks.pop(event_id, None)
            return sent
        except Exception as error:
            if event_id is not None:
                self._acks.pop(event_id, None)
            self._raise_expiry(error)
            raise PermissionError("live_context_unavailable") from None

    async def append_instructions(
        self,
        content: str,
        *,
        work: WorkBudget | None = None,
        still: Callable[[], bool] | None = None,
    ) -> str:
        """Send one part of a text; returns the id its acknowledgement carries.

        The id is empty if `still` withheld the part.
        """
        event_id = "update_" + uuid4().hex
        try:
            if work is not None:
                work.require(utc(self.adapter.utc_now()))
            event = self.protocol.instructions_event(content, event_id=event_id)
            await self.adapter.admission.check_output(
                self.intent.session_id, self.intent.owner_epoch, generation=self.intent.generation
            )
            if len(self._acks) >= 16:
                raise PermissionError("live_context_busy")
            self._acks[event_id] = asyncio.Event()
            if await self._send(event, still=still):
                return event_id
            self._acks.pop(event_id, None)
            return ""
        except Exception:
            self._acks.pop(event_id, None)
            raise PermissionError("live_context_unavailable") from None

    async def acknowledged(self, event_id: str, *, within: float = 2.0) -> bool:
        """Wait for the `.appended` event of one append; `False` after `within` seconds without it.

        The acknowledgement only means the provider took the text; it never means it was spoken.
        """
        waiter = self._acks.get(event_id)
        if waiter is None:
            return False
        try:
            async with asyncio.timeout(within):
                await waiter.wait()
            return True
        except TimeoutError:
            return False
        finally:
            self._acks.pop(event_id, None)

    async def next_event(self) -> dict[str, Any]:
        if self.protocol.closed or self._disposed or self._retired:
            raise PermissionError("live_unavailable")
        try:
            while True:
                await self.adapter.admission.check_output(
                    self.intent.session_id,
                    self.intent.owner_epoch,
                    generation=self.intent.generation,
                )
                try:
                    async with asyncio.timeout(1):
                        event = await self._receive()
                except TimeoutError:
                    continue
                await self.adapter.admission.check_output(
                    self.intent.session_id,
                    self.intent.owner_epoch,
                    generation=self.intent.generation,
                )
                if self._retired:
                    raise PermissionError("stale_generation")
                return event
        except Exception as error:
            self._raise_expiry(error)
            if not isinstance(error, (PermissionError, AdmissionError)):
                self._lost = True
                self._terminal(False)
                self._read_failed(error)
            raise PermissionError("live_unavailable") from None

    def _read_failed(self, error: Exception) -> None:
        """Name why reading GPT-Live failed: class and one fixed code, no provider text."""
        if self.adapter._telemetry is None:
            return
        received = getattr(getattr(error, "rcvd", None), "code", None)
        if type(error) is ValueError and self.protocol.rejection is not None:
            code = self.protocol.rejection
        elif type(received) is int:
            code = f"read_ws_{received}"
        else:
            code = "read"
        try:
            self.adapter._telemetry.diagnostic(
                "test.live.failure", mode="speech", error=type(error).__name__, code=code
            )
        except Exception:
            pass

    def retire_output(self) -> None:
        self._retired = True

    @property
    def lost(self) -> bool:
        """Reading failed in the transport, not because of a fence, retirement or expiry."""
        return self._lost

    @property
    def disposed(self) -> bool:
        return self._transport_disposed

    def _close_failed(self, error: Exception, stage: str) -> None:
        """Name why GPT-Live's close was not confirmed: class and one fixed code, no text."""
        if self.adapter._telemetry is None:
            return
        rejection = self.protocol.rejection
        received = getattr(getattr(error, "rcvd", None), "code", None)
        if stage == "await_closed" and rejection is not None:
            code = rejection
        elif type(received) is int:
            code = f"close_{stage}_ws_{received}"
        else:
            code = f"close_{stage}"
        try:
            self.adapter._telemetry.diagnostic(
                "test.live.failure", mode="speech", error=type(error).__name__, code=code
            )
        except Exception:
            pass

    async def close(self, *, deadline: float | None = None) -> ClosureReceipt | None:
        """Close the session; None when GPT-Live did not confirm `session.closed` within 5 s.

        Then the socket is closed here (GPT-Live ends a session whose socket closes) and the
        attempt is left for `settle_unconfirmed` at release. A receipt whose settlement failed
        raises, as before.
        """
        self.retire_output()
        now = asyncio.get_running_loop().time()
        deadline = min(deadline or float("inf"), now + 10)
        async with self._close_lock:
            stage = "send"
            self.protocol.rejection = None
            try:
                try:
                    async with asyncio.timeout_at(min(deadline, now + CLOSE_CONFIRM_SECONDS)):
                        if not self.protocol.closed:
                            await self._send({"type": "session.close"})
                        stage = "await_closed"
                        # Only the provider's close event proves usage ended.
                        while self._receipt is None:
                            await self._receive()
                except Exception as error:
                    if self._receipt is None:
                        self._close_failed(error, stage)
                if self._receipt is not None:
                    stage = "confirm"
                    async with asyncio.timeout_at(deadline):
                        for attempt in range(3):
                            try:
                                await self._confirm_closure()
                                break
                            except Exception:
                                if attempt == 2:
                                    raise
                                await asyncio.sleep(0.05 * (attempt + 1))
            except Exception as error:
                self._close_failed(error, stage)
                raise PermissionError("live_closure_unverified") from None
            finally:
                self._terminal(False)
                if not self._disposed:
                    self._disposed = True
                    try:
                        async with asyncio.timeout_at(
                            min(deadline, asyncio.get_running_loop().time() + 1)
                        ):
                            await self._socket.close()
                            self._transport_disposed = True
                    except Exception:
                        pass
                if self._transport_disposed:
                    self.adapter._sessions.pop(self.intent.session_id, None)
            if not self._transport_disposed:
                raise PermissionError("live_closure_unverified")
            return self._receipt

    @property
    def unconfirmed(self) -> bool:
        """The socket is closed, but GPT-Live never confirmed `session.closed`."""
        return self._transport_disposed and self._receipt is None

    async def settle_unconfirmed(self) -> bool:
        """Settle the attempt at release, behind the fence, without a receipt (FR-016)."""
        if not self.unconfirmed:
            return False
        if self._unconfirmed_ref is None:
            self._unconfirmed_ref = UNCONFIRMED_PREFIX + uuid4().hex
        if self.adapter._settlement_observer is not None:
            self.adapter._settlement_observer.record(self.intent, self._unconfirmed_ref)
        await self.adapter.admission.settle_attempt(
            self.intent, settlement_ref=self._unconfirmed_ref
        )
        return True
