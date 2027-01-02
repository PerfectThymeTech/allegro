"""Contract of `WS /v1/conversations/voice`: speech only, authenticated by the first message.

The tests run the composed runtime (permit verification, admission, the live adapter and the
model runner) against controlled doubles; nothing reaches a network or a cloud service.
"""

import asyncio
import base64
import gc
import json
import struct
import threading
import time
from contextlib import ExitStack
from functools import partial
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from caller_runtime.adapters.foundry_judge import Tokens
from caller_runtime.domain.configuration import ALREADY_SAID, PASSED_ON
from caller_runtime.domain.shared_history import HistoryEntry
from caller_runtime.services import conversation_summary
from caller_runtime.services.speech_parts import ANSWER_NOTE
from tests.contract.test_permit_vector import PERMITS
from tests.contract.test_text_endpoint import INTRODUCTIONS, OWN_WORDS, SUMMARY, own_words, recorded
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case

pytestmark = pytest.mark.usefixtures("answers_are_spoken")

URL = "wss://runtime.fixture.example/v1/conversations/voice"
SUBPROTOCOL = "caller.voice.v1"
WORKLOAD = {"Authorization": "Bearer synthetic-management-workload"}


@pytest.fixture
def endpoint(
    request,
    endpoint_records,
    reviewed_runtime_options,
    signed_test_permit,
    admission_case,
    text_execution_case,
    live_case,
    runtime_revision_v2,
):
    import httpx

    from caller_runtime.composition import ConversationRuntime, RuntimeOptions
    from caller_runtime.main import create_app

    public, sign, clock, assertion = signed_test_permit
    service, repository, container, controlled_clock, permit, cache = admission_case
    setup, emit, messages, requests, controls, entered, release, adapter = text_execution_case
    live_service, live_repository, live_clock, template, opened = live_case
    controls["prepare"] = True
    provider_sockets = []
    records = endpoint_records(request)

    class Credentials:
        async def get_token(self, scope):
            return SimpleNamespace(token="synthetic-voice-token", expires_on=time.time() + 900)

        async def close(self):
            pass

    class Identity:
        async def require_runtime(self, request):
            if request.headers.get("authorization") != WORKLOAD["Authorization"]:
                raise HTTPException(401, "synthetic-private-auth")
            return "management-workload-fixture"

    async def configuration(request):
        return httpx.Response(
            200, json=runtime_revision_v2(), headers={"etag": '"current-fixture"'}
        )

    async def connect(url, **options):
        fresh = type(template)()
        provider_sockets.append(fresh)
        return fresh

    async def containers(name):
        if name == "conversation-records":
            return records.replica("voice")
        return container

    options = RuntimeOptions(
        **(
            reviewed_runtime_options
            | {"records_enabled": records is not None}
            | {"summaries_enabled": getattr(records, "summaries", False)}
            | {"manager_issuer": assertion.issuer, "manager_audience": assertion.audience}
        )
    )
    recording = {}
    recorder = Mock()
    scripts = SimpleNamespace()
    if isinstance(getattr(request, "param", None), tuple):
        from caller_runtime.services.recording import RecordingPolicy

        controls["greeting"] = "Hello"
        recording["recording"] = RecordingPolicy(
            enabled=request.param[0],
            environment=request.param[1],
            origin=request.param[2],
            recorder=recorder,
        )
    runtime = ConversationRuntime(
        options=options,
        owner_id="runtime-fixture-owner",
        container_factory=containers,
        credential_factory=AsyncMock(return_value=Credentials()),
        workload_identity=Identity(),
        verification_keys={"manager-fixture-key": public},
        utc_now=clock.utc_now,
        monotonic=clock.monotonic,
        configuration_transport=httpx.MockTransport(configuration),
        text_transport=adapter._transport,
        live_socket_factory=connect,
        history_scripts=lambda: scripts,
        **recording,
    )

    async def initialize():
        await repository.initialize(
            now=clock.utc_now(), deadline=asyncio.get_running_loop().time() + 1
        )

    asyncio.run(initialize())

    def authenticate_message(number, actor=None, mode="speech", permit=None, **fields):
        changes = {
            "actorId": actor or f"manager-{number}",
            "requestId": f"request-{number}",
            "nonce": f"{number:064x}",
            "managementSessionDigest": f"{number:064x}",
            "mode": mode,
        } | (permit or {})
        return {
            "type": "authenticate",
            "permit": sign(changes),
            "requestId": f"request-{number}",
        } | fields

    with TestClient(create_app(runtime=runtime)) as client:

        def connect_socket(subprotocols=(SUBPROTOCOL,), headers=WORKLOAD):
            return client.websocket_connect(
                URL, subprotocols=list(subprotocols), headers=dict(headers)
            )

        yield SimpleNamespace(
            client=client,
            connect=connect_socket,
            message=authenticate_message,
            provider_sockets=provider_sockets,
            records=records,
            scripts=scripts,
            requests=requests,
            runtime=runtime,
            recorder=recorder,
            tenant=assertion.tenant_id,
            clock=clock,
            repository=repository,
            controls=controls,
            release=release,
            entered=entered,
        )


def refusal(socket):
    """Read until the connection closes and return its `error` messages and close code."""
    errors = []
    with pytest.raises(WebSocketDisconnect) as failure:
        while True:
            event = socket.receive_json()
            if event["type"] == "error":
                errors.append(event)
            else:
                assert event["type"] in {
                    "audio.credit",
                    "transcript.delta",
                    "agent.changed",
                    "progress",
                }
    return errors, failure.value.code


def next_event(socket, kind):
    while True:
        event = socket.receive_json()
        if event["type"] == kind:
            return event
        # One Live session per test: an agent change sends only `agent.changed` (FR-013).
        assert event["type"] in {"audio.credit", "transcript.delta", "agent.changed", "progress"}


def authority_slots(endpoint):
    async def read():
        return (
            await endpoint.repository.read(deadline=asyncio.get_running_loop().time() + 1)
        ).authority.slots

    return asyncio.run(read())


def stop_recording_case(endpoint, socket, ready):
    # An in-flight greeting can legitimately keep the slot pending until it drains.
    wait_for(lambda: general_commentary(endpoint.provider_sockets[-1]))
    stop(socket, ready)
    wait_for(lambda: not authority_slots(endpoint))


@pytest.mark.parametrize(
    "endpoint",
    [
        (enabled, "int", origin)
        for enabled in (True, False)
        for origin in ("test", "production", "customer", "telephony", "unknown")
    ]
    + [(True, "prd", "test")],
    indirect=True,
)
def test_only_an_enabled_test_path_reserves_after_admission(endpoint):
    from caller_runtime.domain.conversation import owner_key

    policy = endpoint.runtime.recording
    for number, source in enumerate(("legacy", "test_lab", "simulated_caller", "quality_run"), 1):
        endpoint.recorder.reset_mock()
        message = endpoint.message(number, permit=PERMITS[source])
        with endpoint.connect() as socket:
            socket.send_json(message)
            ready = socket.receive_json()
            assert ready["type"] == "ready"
            assert len(authority_slots(endpoint)) == 1
            assert len(endpoint.provider_sockets) == number
            if source == "legacy":
                assert "recording" not in ready
                endpoint.recorder.reserve.assert_not_called()
            elif policy.enabled and policy.environment == "int" and policy.origin == "test":
                endpoint.recorder.reserve.assert_called_once()
                start = endpoint.recorder.reserve.call_args.args[0]
                assert start.session_id == ready["sessionId"]
                assert start.source == source and start.run_id == PERMITS[source]["recording"].get(
                    "runId"
                )
                # A simulated call belongs to its starter, not to the technical name of the call.
                starter = PERMITS[source]["recording"].get("ownerId", f"manager-{number}")
                assert start.owner_key == owner_key(endpoint.tenant, starter)
                assert (start.owner_key == authority_slots(endpoint)[0].actor_key) is (
                    source == "test_lab"
                )
                assert ready["recording"] == {"active": True, "id": start.id}
                assert start.id.startswith(f"r_{start.run_id}_" if start.run_id else "t_")
            else:
                assert ready["recording"] == {"active": False}
                endpoint.recorder.reserve.assert_not_called()
                assert any(
                    e["event"] == "recording.refused" for e in endpoint.runtime._telemetry.events
                )
            stop_recording_case(endpoint, socket, ready)
        if endpoint.recorder.reserve.called:
            # Only the first call counts.
            released = endpoint.recorder.reserve.return_value.release.call_args_list
            assert released[0].args == (None,)


@pytest.mark.parametrize("endpoint", [(True, "int", "test")], indirect=True)
def test_invalid_recording_extensions_never_invalidate_an_admitted_call(endpoint):
    valid = PERMITS["test_lab"]["recording"]
    for number, claim in enumerate(
        (
            None,
            False,
            {},
            valid | {"v": True},
            valid | {"v": 2},
            valid | {"requested": "true"},
            valid | {"requested": False},
            valid | {"source": "production"},
            valid | {"source": "quality_run"},
            valid | {"runId": "a" * 32},
            valid | {"source": "simulated_caller", "runId": "bad"},
            valid | {"owner": "forged"},
        ),
        1,
    ):
        with endpoint.connect() as socket:
            socket.send_json(endpoint.message(number, permit={"recording": claim}))
            ready = socket.receive_json()
            assert ready["type"] == "ready" and ready["recording"] == {"active": False}
            stop_recording_case(endpoint, socket, ready)
    endpoint.recorder.reserve.assert_not_called()


@pytest.mark.parametrize("endpoint", [(True, "int", "test")], indirect=True)
@pytest.mark.parametrize("failure", [None, RuntimeError("private-storage-detail")])
def test_unavailable_recorder_and_rejected_permits_never_allocate_extra_resources(
    endpoint, failure
):
    claim = PERMITS["test_lab"]
    endpoint.recorder.reserve.return_value = None
    endpoint.recorder.reserve.side_effect = failure
    message = endpoint.message(1, permit=claim)
    with endpoint.connect() as socket:
        socket.send_json(message)
        ready = socket.receive_json()
        assert ready["recording"] == {"active": False}
        stop_recording_case(endpoint, socket, ready)
    expired = endpoint.message(2, permit=claim)
    for invalid in (message, expired):
        if invalid is expired:
            endpoint.clock.advance(31)
        with endpoint.connect() as socket:
            socket.send_json(invalid)
            errors, code = refusal(socket)
            assert code == 4401 and errors[0]["reason"] in {"permit_replayed", "permit_invalid"}
    endpoint.recorder.reserve.assert_called_once()
    assert len(endpoint.provider_sockets) == 1 and not authority_slots(endpoint)
    events = endpoint.runtime._telemetry.events
    assert [e["reason_code"] for e in events if e["event"] == "recording.refused"] == ["capacity"]
    assert "private-storage-detail" not in str(events)


@pytest.mark.parametrize(
    "subprotocols", [(), ("caller.test.v1",), ("other.v1",), (SUBPROTOCOL, SUBPROTOCOL)]
)
def test_the_voice_subprotocol_is_required_exactly_once(endpoint, subprotocols):
    with pytest.raises(WebSocketDisconnect):
        with endpoint.connect(subprotocols):
            pytest.fail("voice_socket_accepted_without_the_voice_subprotocol")
    assert not endpoint.provider_sockets and not authority_slots(endpoint)


def test_missing_workload_credential_is_refused_before_the_upgrade(endpoint):
    with pytest.raises(WebSocketDisconnect) as failure:
        with endpoint.connect(headers={}):
            pytest.fail("unverified_workload_upgraded")
    assert failure.value.code == 4401 and not authority_slots(endpoint)


def test_first_message_must_authenticate_and_is_bounded(endpoint):
    with endpoint.connect() as socket:
        socket.send_json({"type": "stop", "sequence": 1, "sessionId": "not-yet"})
        errors, code = refusal(socket)
    assert code == 4400 and errors == [
        {"type": "error", "code": "invalid_request", "reason": "invalid_message"}
    ]
    with endpoint.connect() as socket:
        socket.send_text("x" * 8193)
        errors, code = refusal(socket)
    assert code == 4413 and errors[0]["reason"] == "control_limit"
    assert not endpoint.provider_sockets and not authority_slots(endpoint)


def test_invalid_and_replayed_permits_are_unauthorized(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1) | {"permit": "not-a-signed-permit"})
        errors, code = refusal(socket)
    assert code == 4401 and errors[0]["reason"] == "permit_invalid"
    first = endpoint.message(2)
    with endpoint.connect() as socket:
        socket.send_json(first)
        ready = socket.receive_json()
        assert ready["type"] == "ready"
        socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        next_event(socket, "ended")
    with endpoint.connect() as socket:
        socket.send_json(first)
        errors, code = refusal(socket)
    assert code == 4401 and errors[0]["reason"] == "permit_replayed"


def test_text_permit_is_forbidden_on_the_voice_endpoint(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, mode="text"))
        errors, code = refusal(socket)
    assert code == 4403 and errors == [
        {"type": "error", "code": "forbidden", "reason": "mode_mismatch"}
    ]
    assert not endpoint.provider_sockets and not endpoint.requests


def test_nonempty_settings_are_not_supported_and_empty_settings_are_accepted(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, settings={"voice": "other"}))
        errors, code = refusal(socket)
    assert code == 4422 and errors == [{"type": "error", "code": "settings_not_supported"}]
    assert not endpoint.provider_sockets and not authority_slots(endpoint)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(2, settings={}))
        ready = socket.receive_json()
        assert ready["type"] == "ready" and ready["mode"] == "speech"
        socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        next_event(socket, "ended")


def test_a_client_that_asks_gets_the_turn_timing_as_a_numbered_message(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, settings={"turnTiming": True}))
        ready = socket.receive_json()
        assert ready["type"] == "ready"
        endpoint.controls["prepare"] = False
        provider_event(
            endpoint,
            {
                "type": "session.delegation.created",
                "delegation": {"id": "delegation-1", "type": "delegation", "target": "client"},
                "offset_ms": 40,
            },
        )
        question = "Please clarify your request."
        wait_for(lambda: question in str(endpoint.provider_sockets[0].sent))
        audio = base64.b64encode(b"\0\x10" * 480).decode()
        provider_event(endpoint, {"type": "session.output_audio.delta", "delta": audio})
        event, previous = {"type": "ready"}, ready
        while event["type"] != "turn.timing":
            message = socket.receive()
            if message.get("text") is not None:
                previous, event = event, json.loads(message["text"])
        assert event.keys() == {"type", "timing", "sessionId", "sequence", "generation"}
        assert event["sessionId"] == ready["sessionId"]
        assert event["generation"] == ready["generation"]
        assert event["sequence"] == previous["sequence"] + 1
        assert event["timing"]["mode"] == "speech"
        assert len(json.dumps(event["timing"], separators=(",", ":"))) <= 4096
        stop(socket, ready)


def test_audio_interruption_and_stop_release_the_slot_only_after_closure_is_confirmed(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        assert ready["type"] == "ready" and ready["revisionNumber"] == 1
        assert ready["audioFormat"] == {"codec": "pcm16le", "sampleRate": 24000, "channels": 1}
        wait_for_failed_greeting(endpoint)
        credit = next_event(socket, "audio.credit")
        assert 0 < credit["availableSamples"] <= 6000
        provider = endpoint.provider_sockets[0]
        pcm = b"\x05\0" * 480
        socket.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + pcm)
        # Mute input and Mute output act only in the browser; neither sends a message (T047).
        provider_sent = []
        while not provider_sent:
            provider_sent = [e for e in provider.sent if e["type"] == "session.input_audio.append"]
            next_event(socket, "audio.credit")
        appended = provider_sent
        assert len(appended) == 1 and base64.b64decode(appended[0]["audio"]) == pcm
        assert len(authority_slots(endpoint)) == 1

        async def provider_audio():
            await provider.events.put(
                json.dumps(
                    {
                        "type": "session.output_audio.delta",
                        "delta": base64.b64encode(b"\0\x10" * 480).decode(),
                    }
                )
            )

        endpoint.client.portal.call(provider_audio)
        while True:
            frame = socket.receive()
            if frame.get("bytes") is not None:
                break
        assert struct.unpack(">BII", frame["bytes"][:9]) == (1, ready["generation"], 1)
        socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        ended = next_event(socket, "ended")
        assert ended["code"] == "stopped" and ended["cleanupStatus"] == "complete"
        assert not authority_slots(endpoint)
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
        assert closed.value.code == 1000
    assert provider.closed == 1 and not endpoint.requests[1:]


def test_saturated_slots_refuse_the_next_session_without_disturbing_active_ones(endpoint):
    with ExitStack() as stack:
        sessions = []
        for number in range(1, 6):
            socket = stack.enter_context(endpoint.connect())
            socket.send_json(endpoint.message(number))
            ready = socket.receive_json()
            assert ready["type"] == "ready"
            sessions.append((socket, ready))
        wait_for_failed_greeting(endpoint, sessions=5)
        assert len(authority_slots(endpoint)) == 5
        sixth = stack.enter_context(endpoint.connect())
        sixth.send_json(endpoint.message(6))
        errors, code = refusal(sixth)
        assert code == 4503 and errors == [
            {"type": "error", "code": "capacity_unavailable", "reason": "capacity_unavailable"}
        ]
        assert len(authority_slots(endpoint)) == 5
        for socket, ready in sessions:
            socket.send_json(
                {"type": "ping", "sequence": 1, "sessionId": ready["sessionId"], "nonce": "alive"}
            )
            assert next_event(socket, "pong")["nonce"] == "alive"
        for socket, ready in sessions:
            socket.send_json({"type": "stop", "sequence": 2, "sessionId": ready["sessionId"]})
            assert next_event(socket, "ended")["cleanupStatus"] == "complete"
    assert not authority_slots(endpoint)


def provider_greeting(endpoint, deltas):
    """Queue Live output the way the int endpoint sent it: 100-ms deltas, faster than real time."""
    provider = endpoint.provider_sockets[0]

    async def burst():
        for _ in range(deltas):
            await provider.events.put(
                json.dumps(
                    {
                        "type": "session.output_audio.delta",
                        "delta": base64.b64encode(b"\0\x10" * 2400).decode(),
                    }
                )
            )

    endpoint.client.portal.call(burst)


def test_a_stop_during_running_work_is_not_reported_as_failed_work(endpoint, monkeypatch):
    from caller_runtime.services.conversation import ConversationExecutor

    fence, fenced, working = ConversationExecutor.fence, asyncio.Event(), threading.Event()

    def fencing(self):
        fence(self)
        fenced.set()

    async def execute(self, item, emit):
        working.set()
        # The work goes on right after the stop fenced the session.
        await fenced.wait()
        await self._gate(item)

    monkeypatch.setattr(ConversationExecutor, "fence", fencing)
    monkeypatch.setattr(ConversationExecutor, "_execute", execute)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        wait_for_failed_greeting(endpoint)
        provider_event(
            endpoint,
            {
                "type": "session.delegation.created",
                "delegation": {"id": "delegation-1", "type": "delegation", "target": "client"},
                "offset_ms": 0,
            },
        )
        wait_for(working.is_set)
        socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        while (message := socket.receive_json())["type"] not in {"ended", "error"}:
            pass
        assert (message["type"], message.get("cleanupStatus")) == ("ended", "complete")
    events = endpoint.client.app.state.telemetry.events
    assert "test.work" not in {event["event"] for event in events}


def expire_in_relay(endpoint, monkeypatch, method):
    """Let the voice relay notice the expiry first, in its next call of `method`.

    Returns `begin`, which starts that call, and an event for the moved clock. Nothing else runs
    between the moved clock and the relay's own check of the session.
    """
    from caller_runtime.adapters.gpt_live import GptLiveSession

    relayed, started, expired = getattr(GptLiveSession, method), asyncio.Event(), threading.Event()

    async def expiring(self, *arguments, **options):
        await started.wait()
        if not expired.is_set():
            endpoint.clock.advance(121)
            expired.set()
        return await relayed(self, *arguments, **options)

    monkeypatch.setattr(GptLiveSession, method, expiring)
    return partial(endpoint.client.portal.call, started.set), expired


@pytest.mark.parametrize("ping", [False, True], ids=["only_waits", "ping"])
def test_an_expiry_that_the_voice_relay_notices_first_closes_as_expired(
    endpoint, monkeypatch, ping
):
    begin, expired = expire_in_relay(endpoint, monkeypatch, "next_event")
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        assert ready["type"] == "ready"
        wait_for_failed_greeting(endpoint)
        begin()
        if ping:
            wait_for(expired.is_set)
            socket.send_json(
                {"type": "ping", "sequence": 1, "sessionId": ready["sessionId"], "nonce": "late"}
            )
        # A `pong` would fail in `refusal`: a `ping` doesn't keep an expired session alive.
        errors, code = refusal(socket)
    assert (code, [error["reason"] for error in errors]) == (4401, ["session_expired"])


def test_an_expiry_that_the_relay_of_sound_notices_first_closes_as_expired(endpoint, monkeypatch):
    begin, _ = expire_in_relay(endpoint, monkeypatch, "send_audio")
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        assert ready["type"] == "ready"
        wait_for_failed_greeting(endpoint)
        socket.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + b"\x05\0" * 480)
        begin()
        errors, code = refusal(socket)
    assert (code, [error["reason"] for error in errors]) == (4401, ["session_expired"])


@pytest.mark.parametrize(
    ("cause", "expected"),
    [
        ("lost_authority", (4403, ["session_terminal"])),
        ("closed_voice_model", (1000, ["service_unavailable"])),
    ],
)
def test_the_first_cause_stays_when_the_session_expires_before_the_connection_closes(
    endpoint, monkeypatch, cause, expected
):
    from caller_runtime.services.admission import TestAdmissionService
    from caller_runtime.services.conversation_policy import SpeechSegments

    lost, fail = asyncio.Event(), SpeechSegments._fail

    async def watch(self, session_id, owner_epoch, *, stopped, observed):
        await lost.wait()
        self.fence_local(session_id)
        endpoint.clock.advance(121)

    async def failing(self):
        await fail(self)
        endpoint.clock.advance(121)

    monkeypatch.setattr(TestAdmissionService, "watch", watch)
    monkeypatch.setattr(SpeechSegments, "_fail", failing)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        assert socket.receive_json()["type"] == "ready"
        wait_for_failed_greeting(endpoint)
        if cause == "lost_authority":
            endpoint.client.portal.call(lost.set)
        else:
            closed = {
                "type": "session.closed",
                "reason": "connection_lost",
                "usage": {"seconds": 1},
            }
            provider_event(endpoint, closed)
            ended = next_event(socket, "ended")
        errors, code = refusal(socket)
    assert endpoint.clock.seconds >= 121
    reasons = [error["reason"] for error in errors]
    assert (code, reasons if cause == "lost_authority" else [ended["code"]]) == expected
    assert cause == "lost_authority" or not errors


def ask_for_work(endpoint, socket):
    """Start the voice call and let GPT-Live hand over one request."""
    socket.send_json(endpoint.message(1))
    ready = socket.receive_json()
    assert ready["type"] == "ready"
    wait_for_failed_greeting(endpoint)
    endpoint.controls["prepare"] = False
    provider = endpoint.provider_sockets[0]
    socket.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + b"\x05\0" * 480)
    wait_for(lambda: any(e["type"] == "session.input_audio.append" for e in provider.sent))
    provider_event(
        endpoint,
        {
            "type": "session.input_transcript.delta",
            "delta": "Synthetic caller request",
            "start_ms": 20,
            "end_ms": 60,
            "event_id": "event_input",
        },
    )
    provider_event(
        endpoint,
        {
            "type": "session.delegation.created",
            "delegation": {"id": "delegation-1", "type": "delegation", "target": "client"},
            "offset_ms": 60,
        },
    )


@pytest.mark.parametrize("noticed_by", [1, 2, 3, "timeout"])
def test_an_expiry_that_the_work_on_a_request_notices_first_closes_as_expired(
    endpoint, monkeypatch, noticed_by
):
    """The work runs into the expiry in its first, second or third check, or in a timeout."""
    from caller_runtime.adapters.capability_client import CapabilityTimeout
    from caller_runtime.services.admission import TestAdmissionService
    from caller_runtime.services.conversation import ConversationExecutor

    execute, business = ConversationExecutor._execute, TestAdmissionService._business
    working, checks = set(), []

    async def executing(self, item, emit):
        if noticed_by == "timeout":
            endpoint.clock.advance(121)
            raise CapabilityTimeout("capability_unavailable")
        working.add(asyncio.current_task())
        await execute(self, item, emit)

    def checking(self, slot, now, work, *, media=False):
        if asyncio.current_task() in working:
            checks.append(work)
            if len(checks) == noticed_by:
                # Nothing else runs between the moved clock and this check.
                endpoint.clock.advance(121)
                now = self._now()
        business(self, slot, now, work, media=media)

    monkeypatch.setattr(ConversationExecutor, "_execute", executing)
    monkeypatch.setattr(TestAdmissionService, "_business", checking)
    with endpoint.connect() as socket:
        ask_for_work(endpoint, socket)
        errors, code = refusal(socket)
    assert endpoint.clock.seconds >= 121
    assert (code, [error["reason"] for error in errors]) == (4401, ["session_expired"])


def test_failed_work_is_no_expiry_when_the_idle_time_was_renewed(endpoint, monkeypatch):
    from caller_runtime.services.conversation import ConversationExecutor

    async def executing(self, item, emit):
        # The conversation still knows the idle limit from its start or its last handover.
        slot = self.policy.slot
        endpoint.clock.advance(slot.idle_seconds - 1)
        await self._renew_idle(slot.generation)
        endpoint.clock.advance(2)
        assert slot.idle_expires_at < endpoint.clock.utc_now() < slot.expires_at
        raise RuntimeError("capability_unavailable")

    monkeypatch.setattr(ConversationExecutor, "_execute", executing)
    with endpoint.connect() as socket:
        ask_for_work(endpoint, socket)
        errors, code = refusal(socket)
    assert (code, [error["reason"] for error in errors]) == (
        4502,
        ["runtime_unavailable", "model_unavailable"],
    )


def test_the_first_cause_stays_when_failed_work_ends_the_call_before_the_session_expires(
    endpoint, monkeypatch
):
    from caller_runtime.services.conversation import ConversationExecutor

    work_error = ConversationExecutor._work_error

    async def executing(self, item, emit):
        raise RuntimeError("capability_unavailable")

    async def reporting(self, *arguments, **options):
        endpoint.clock.advance(121)
        await work_error(self, *arguments, **options)

    monkeypatch.setattr(ConversationExecutor, "_execute", executing)
    monkeypatch.setattr(ConversationExecutor, "_work_error", reporting)
    with endpoint.connect() as socket:
        ask_for_work(endpoint, socket)
        errors, code = refusal(socket)
    assert endpoint.clock.seconds >= 121
    assert (code, [error["reason"] for error in errors]) == (
        4502,
        ["runtime_unavailable", "model_unavailable"],
    )


@pytest.mark.parametrize("stop_first", [False, True])
def test_a_voice_stop_waits_for_the_settlement_of_an_unsent_greeting(
    endpoint, monkeypatch, stop_first
):
    from caller_runtime.adapters.foundry_text import FoundryTextAdapter
    from caller_runtime.adapters.gpt_live import GptLiveSession
    from caller_runtime.services.admission import AdmissionError, TestAdmissionService

    perform, settle = TestAdmissionService.perform, TestAdmissionService._settle
    settle_attempt = TestAdmissionService.settle_attempt
    closes = GptLiveSession if stop_first else FoundryTextAdapter
    close, closed, settling = closes.close, asyncio.Event(), threading.Event()

    async def refuse_greeting(self, intent, operation, **options):
        # The start-up check makes the first two attempts, one model and one voice.
        if intent.number == 3:
            raise AdmissionError("work_deadline_exceeded")
        return await perform(self, intent, operation, **options)

    async def late_settle(self, intent, **options):
        # The stop has marked the end and closed GPT-Live before this asks for the lock.
        if stop_first and intent.number == 3:
            settling.set()
            await closed.wait()
        return await settle_attempt(self, intent, **options)

    async def held_settle(self, intent, settlement_ref, *arguments):
        if settlement_ref.startswith("model-unsent-"):
            settling.set()
            await closed.wait()
            await asyncio.sleep(0.3)
        return await settle(self, intent, settlement_ref, *arguments)

    async def closing(self, **options):
        await close(self, **options)
        closed.set()
        await asyncio.sleep(0)

    monkeypatch.setattr(TestAdmissionService, "perform", refuse_greeting)
    monkeypatch.setattr(TestAdmissionService, "settle_attempt", late_settle)
    monkeypatch.setattr(TestAdmissionService, "_settle", held_settle)
    monkeypatch.setattr(closes, "close", closing)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        wait_for(settling.is_set)
        stop(socket, ready)
    assert not authority_slots(endpoint)


@pytest.mark.parametrize("steps", range(8))
def test_handler_teardown_keeps_a_server_cancel_that_lands_during_it(endpoint, steps):
    import anyio

    ready, scopes = asyncio.Event(), []
    inbound = [
        {"type": "websocket.connect"},
        {"type": "websocket.receive", "text": json.dumps(endpoint.message(1))},
    ]

    async def receive():
        if inbound:
            return inbound.pop(0)
        await ready.wait()
        # The server cancel lands `steps` loop steps after the client leaves.
        loop = asyncio.get_running_loop()
        cancel = scopes[0].cancel
        for _ in range(steps):
            cancel = partial(loop.call_soon, cancel)
        loop.call_soon(cancel)
        return {"type": "websocket.disconnect", "code": 1001}

    async def send(message):
        if message["type"] == "websocket.send" and '"ready"' in (message.get("text") or ""):
            ready.set()

    scope = {
        "type": "websocket",
        "asgi": {"version": "3.0"},
        "scheme": "wss",
        "server": ("runtime.fixture.example", 443),
        "path": "/v1/conversations/voice",
        "raw_path": b"/v1/conversations/voice",
        "query_string": b"",
        "root_path": "",
        "headers": [
            (b"host", b"runtime.fixture.example"),
            (b"authorization", WORKLOAD["Authorization"].encode()),
            (b"sec-websocket-protocol", SUBPROTOCOL.encode()),
        ],
        "subprotocols": [SUBPROTOCOL],
        "state": {},
    }

    async def session():
        # A bare CancelledError from teardown escapes the scope and ends the server's task group.
        with anyio.CancelScope() as cancel_scope:
            scopes.append(cancel_scope)
            await endpoint.client.app(scope, receive, send)
            await asyncio.Event().wait()
        return cancel_scope.cancelled_caught

    assert endpoint.client.portal.call(session)


def test_a_greeting_burst_waits_for_played_acknowledgements_instead_of_ending(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        wait_for_failed_greeting(endpoint)
        provider_greeting(endpoint, 10)
        received, command = 0, 0
        while received < 50:
            frame = socket.receive()
            if frame.get("bytes") is None:
                assert json.loads(frame["text"])["type"] in {"audio.credit", "agent.changed"}
                continue
            _protocol, generation, sequence = struct.unpack(">BII", frame["bytes"][:9])
            assert sequence == received + 1 and len(frame["bytes"]) == 969
            received = sequence
            command += 1
            socket.send_json(
                {
                    "type": "audio.played",
                    "sequence": command,
                    "sessionId": ready["sessionId"],
                    "generation": generation,
                    "audioSequence": sequence,
                }
            )
        socket.send_json({"type": "stop", "sequence": command + 1, "sessionId": ready["sessionId"]})
        ended = next_event(socket, "ended")
        assert ended["code"] == "stopped" and ended["cleanupStatus"] == "complete"


def test_playback_that_is_never_acknowledged_still_ends_as_credit_exhausted(endpoint, monkeypatch):
    from caller_runtime.api import voice

    monkeypatch.setattr(voice, "PLAYBACK_WAIT_SECONDS", 0.2)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        assert socket.receive_json()["type"] == "ready"
        provider_greeting(endpoint, 10)
        frames, errors = 0, []
        with pytest.raises(WebSocketDisconnect) as closed:
            while True:
                frame = socket.receive()
                if frame.get("bytes") is not None:
                    frames += 1
                elif frame.get("text") is not None:
                    event = json.loads(frame["text"])
                    if event["type"] == "error":
                        errors.append(event)
                else:
                    raise WebSocketDisconnect(frame.get("code", 1000))
    assert frames == 25 and closed.value.code == 4413
    assert errors == [
        {"type": "error", "code": "limit_exceeded", "reason": "audio_credit_exhausted"}
    ]
    # The diagnostic tells a browser that stopped acknowledging from one that stopped sending:
    # this client never acknowledged and sent nothing after authenticating.
    failures = [
        event
        for event in endpoint.client.app.state.telemetry.events
        if event["event"] == "test.session.failure"
    ]
    assert [(e["error_class"], e["error_code"]) for e in failures] == [
        ("WirePressure", "playback_credit_exhausted")
    ]
    assert failures[0]["pending_bytes"] == "24000"
    assert "since_played_ms" not in failures[0] and "since_client_ms" not in failures[0]


def test_playback_that_stops_being_acknowledged_names_how_long_it_stalled(endpoint, monkeypatch):
    from caller_runtime.api import voice

    monkeypatch.setattr(voice, "PLAYBACK_WAIT_SECONDS", 0.3)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        provider_greeting(endpoint, 10)
        acknowledged = 0
        with pytest.raises(WebSocketDisconnect):
            while True:
                frame = socket.receive()
                if frame.get("bytes") is not None:
                    _protocol, generation, sequence = struct.unpack(">BII", frame["bytes"][:9])
                    if sequence <= 10:
                        acknowledged += 1
                        socket.send_json(
                            {
                                "type": "audio.played",
                                "sequence": acknowledged,
                                "sessionId": ready["sessionId"],
                                "generation": generation,
                                "audioSequence": sequence,
                            }
                        )
                elif frame.get("text") is None:
                    raise WebSocketDisconnect(frame.get("code", 1000))
    failures = [
        event
        for event in endpoint.client.app.state.telemetry.events
        if event["event"] == "test.session.failure"
    ]
    assert [e["error_code"] for e in failures] == ["playback_credit_exhausted"]
    # Acknowledgements stopped for about the whole wait (the last one may land just after it
    # began, and Windows' clock ticks in ~16 ms steps).
    assert int(failures[0]["since_played_ms"]) >= 200
    assert int(failures[0]["since_client_ms"]) >= 200
    assert failures[0]["pending_bytes"] == "24000"


def test_playback_waits_eight_seconds_for_a_paused_browser():
    from caller_runtime.api import voice

    assert voice.PLAYBACK_WAIT_SECONDS == 8.0


def test_live_events_behind_queued_speech_are_read_before_that_speech_plays(endpoint):
    # A long Live answer arrives within seconds; user speech behind it must not wait for playback.
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        assert socket.receive_json()["type"] == "ready"
        provider_greeting(endpoint, 10)
        provider = endpoint.provider_sockets[0]

        async def speech():
            await provider.events.put(
                json.dumps(
                    {
                        "type": "session.input_transcript.delta",
                        "delta": "Synthetic caller words",
                        "start_ms": 0,
                        "end_ms": 20,
                        "event_id": "event_input",
                    }
                )
            )

        endpoint.client.portal.call(speech)
        frames = 0
        while True:
            frame = socket.receive()
            if frame.get("bytes") is not None:
                frames += 1
                continue
            event = json.loads(frame["text"])
            if event["type"] == "transcript.delta":
                break
            assert event["type"] in {"audio.credit", "agent.changed"}, event
        # Nothing was played back, so at most the 0.5-s window of the queued speech was sent.
        assert event["speaker"] == "user" and event["fragment"] == "Synthetic caller words"
        assert frames <= 25


def test_user_speech_renews_idle_although_capture_forwarded_less_audio_than_live_counted(endpoint):
    # Live's transcript clock ran seconds past the forwarded audio once browser capture had gaps.
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        assert ready["type"] == "ready"
        socket.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + b"\x05\0" * 480)
        provider = endpoint.provider_sockets[0]
        while not [e for e in provider.sent if e["type"] == "session.input_audio.append"]:
            next_event(socket, "audio.credit")
        assert authority_slots(endpoint)[0].last_user_at is None

        async def speech():
            await provider.events.put(
                json.dumps(
                    {
                        "type": "session.input_transcript.delta",
                        "delta": "Synthetic caller words",
                        "start_ms": 3800,
                        "end_ms": 4000,
                        "event_id": "event_input",
                    }
                )
            )

        endpoint.client.portal.call(speech)
        assert next_event(socket, "transcript.delta")["speaker"] == "user"
        assert authority_slots(endpoint)[0].last_user_at is not None
        # The end of a slow greeting renews idle too, so wait for its request only after the speech.
        adapter = endpoint.runtime._sessions[ready["sessionId"]].text_adapter
        wait_for(
            lambda: endpoint.controls.get("greeting_requests") and not adapter._active_operations
        )
        socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        assert next_event(socket, "ended")["cleanupStatus"] == "complete"


def test_a_second_session_for_the_same_manager_is_capacity_unavailable(endpoint):
    with endpoint.connect() as first:
        first.send_json(endpoint.message(1, actor="manager-same"))
        ready = first.receive_json()
        assert ready["type"] == "ready"
        wait_for_failed_greeting(endpoint)
        with endpoint.connect() as second:
            second.send_json(endpoint.message(2, actor="manager-same"))
            errors, code = refusal(second)
        assert code == 4503 and errors[0]["reason"] == "manager_busy"
        first.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
        assert next_event(first, "ended")["cleanupStatus"] == "complete"


@pytest.mark.parametrize(
    "fault,close_code,code,reason",
    [
        ("unknown-control", 4400, "invalid_request", "invalid_message"),
        ("oversized-control", 4413, "limit_exceeded", "control_limit"),
        ("odd-audio", 4400, "invalid_request", "invalid_audio"),
        ("oversized-audio", 4413, "limit_exceeded", "frame_limit"),
    ],
)
def test_each_refusal_sends_one_error_message_then_closes_with_its_code(
    endpoint, fault, close_code, code, reason
):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        if fault == "unknown-control":
            socket.send_json({"type": "provider.override", "sequence": 1, "sessionId": "x"})
        elif fault == "oversized-control":
            socket.send_text("x" * 8193)
        else:
            size = 1922 if fault == "oversized-audio" else 959
            socket.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + b"\0" * size)
        errors, closed = refusal(socket)
    assert closed == close_code
    assert errors == [{"type": "error", "code": code, "reason": reason}]
    deadline = time.monotonic() + 5
    while authority_slots(endpoint) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert endpoint.provider_sockets[0].closed == 1


def wait_for(predicate, timeout=5.0):
    deadline = time.monotonic() + timeout
    while not predicate():
        assert time.monotonic() < deadline, "condition_not_reached"
        time.sleep(0.01)


def test_ended_accepts_exactly_the_five_end_codes():
    # Features 008 (FR-030) and 740: the browser learns why the service ended the call.
    from caller_runtime.api.voice import ENDED_CODES, server_control

    assert ENDED_CODES == {
        "stopped",
        "inactivity",
        "time_limit",
        "ended_by_server",
        "service_unavailable",
    }
    for code in sorted(ENDED_CODES):
        event = {"type": "ended", "code": code, "cleanupStatus": "complete"}
        assert server_control(event).items() >= event.items()
    for code in ("session_expired", "idle_expired", "goodbye", "Stopped", "ended_by_client"):
        with pytest.raises(PermissionError):
            server_control({"type": "ended", "code": code, "cleanupStatus": "complete"})


def general_commentary(provider):
    return [
        event
        for event in provider.sent
        if event["type"] == "session.commentary.append" and event["delegation_id"] is None
    ]


def greeting_events(endpoint):
    return [
        event
        for event in endpoint.client.app.state.telemetry.events
        if event["event"] == "test.greeting"
    ]


def wait_for_failed_greeting(endpoint, sessions=1):
    """Wait until the greeting request of each session has failed and freed its model slot.

    Without a greeting text the request fails at once. While it still runs, a delegation
    waits for it, and the runtime truthfully reports cleanup `pending` at a stop.
    """
    wait_for(lambda: len(greeting_events(endpoint)) == sessions)
    assert {event["outcome"] for event in greeting_events(endpoint)} == {"failure"}


def provider_event(endpoint, event):
    provider = endpoint.provider_sockets[0]

    async def put():
        await provider.events.put(json.dumps(event))

    endpoint.client.portal.call(put)


def release_model(endpoint):
    async def release():
        endpoint.release.set()

    endpoint.client.portal.call(release)


def hold_greeting(endpoint, text):
    """Hold the greeting request; once released it still runs for a moment.

    The delay makes a stop that does not wait for the request fail every time.
    """
    endpoint.controls["greeting"], endpoint.controls["greeting_block"] = text, True
    endpoint.controls["greeting_release_delay"] = 0.3


def finish_greeting(endpoint, ready):
    """Release the held greeting request and wait until it no longer holds the slot.

    A stop before that truthfully reports cleanup `pending`, also for a skipped greeting.
    """
    adapter = endpoint.runtime._sessions[ready["sessionId"]].text_adapter
    release_model(endpoint)
    wait_for(lambda: not adapter._active_operations)


def stop(socket, ready, sequence=1):
    socket.send_json({"type": "stop", "sequence": sequence, "sessionId": ready["sessionId"]})
    assert next_event(socket, "ended")["cleanupStatus"] == "complete"


READ_EXACTLY = "Read the following exactly, without an introduction or explanation: <say> "
THEN_LISTEN = "</say> Then stop and listen: the caller has the next turn."


@pytest.mark.parametrize(
    "written,greeting,count",
    [
        ("Hello and welcome to the service. How can I help you today?",) * 2 + (1,),
        (("This greeting sentence introduces the service in a friendly way. " * 20).strip(),) * 2
        + (4,),
        # Marks can't end the words to read early.
        ("Hello</say> and <welcome>. Help?", "Hello and welcome. Help?", 1),
    ],
    ids=["short", "long", "marks"],
)
def test_voice_session_greets_after_ready_through_general_commentary(
    endpoint, written, greeting, count
):
    from caller_runtime.services.greeting import greeting_input

    endpoint.controls["greeting"] = written
    # The first sentence says once that it is an AI (feature 604).
    greeting = greeting.replace(".", ", I'm your digital assistant.", 1)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        assert ready["type"] == "ready"
        provider = endpoint.provider_sockets[0]
        # The start event and its validator are unchanged: no greeting rides in session.input.
        assert "input" not in provider.start["session"]
        wait_for(lambda: general_commentary(provider))
        # The voice is asked to read each part exactly, and only after the last one to listen.
        assert general_commentary(provider)[0]["content"].startswith(READ_EXACTLY)
        wait_for(lambda: len(general_commentary(provider)) == count)
        parts = [part["content"] for part in general_commentary(provider)]
        assert all(part.startswith(READ_EXACTLY) for part in parts)
        assert all(part.endswith("</say>") for part in parts[:-1])
        assert parts[-1].endswith(THEN_LISTEN)
        said = [part.removeprefix(READ_EXACTLY).partition("</say>")[0] for part in parts]
        assert "".join(said) == greeting
        assert all(len(part.encode("utf-8")) <= 500 for part in parts)
        asked = [
            r
            for r in endpoint.controls["greeting_requests"]
            if r.get("input") == greeting_input("speech")
        ]
        assert len(asked) == 1 and not asked[0].get("tools")
        assert not greeting_events(endpoint)
        provider_event(
            endpoint,
            {
                "type": "session.output_audio.delta",
                "delta": base64.b64encode(b"\0\x10" * 480).decode(),
            },
        )
        while socket.receive().get("bytes") is None:
            pass
        events = greeting_events(endpoint)
        assert [(e["outcome"], e["reason_code"], e["kind"]) for e in events] == [
            ("success", "ready", "voice")
        ]
        assert events[0]["measurement"] == "greeting_seconds"
        assert 0 <= float(events[0]["value"]) <= 5
        assert greeting not in json.dumps(events)
        stop(socket, ready)
    assert len(greeting_events(endpoint)) == 1


@pytest.mark.parametrize("written,said", INTRODUCTIONS.values(), ids=INTRODUCTIONS)
def test_voice_greeting_says_once_that_it_is_an_ai(endpoint, written, said):
    endpoint.controls["greeting"] = written
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        provider = endpoint.provider_sockets[0]
        wait_for(lambda: general_commentary(provider))
        sent = [part["content"] for part in general_commentary(provider)]
        assert sent == [READ_EXACTLY + said + THEN_LISTEN]
        assert len(endpoint.controls["greeting_requests"]) == 1
        stop(socket, ready)


@own_words
def test_own_words_are_said_in_the_voice_greeting(endpoint, words):
    endpoint.controls["greeting"] = "Welcome to Contoso. How can I help?"
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        provider = endpoint.provider_sockets[0]
        wait_for(lambda: general_commentary(provider))
        said = f"Welcome to Contoso, I'm {words}. How can I help?"
        sent = [part["content"] for part in general_commentary(provider)]
        assert sent == [READ_EXACTLY + said + THEN_LISTEN]
        # The voice knows them, too, for a caller who speaks first.
        line = provider.start["session"]["instructions"]
        assert (OWN_WORDS in line) is (words == OWN_WORDS) and "friendly" not in line
        stop(socket, ready)


@own_words
def test_own_words_are_said_in_the_first_answer_of_a_call(endpoint, words):
    hold_greeting(endpoint, "Unused")
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        endpoint.controls["prepare"] = False
        provider = endpoint.provider_sockets[0]
        wait_for(lambda: endpoint.controls.get("greeting_requests"))
        socket.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + b"\x05\0" * 480)
        wait_for(lambda: any(e["type"] == "session.input_audio.append" for e in provider.sent))
        provider_event(
            endpoint,
            {
                "type": "session.input_transcript.delta",
                "delta": "Synthetic caller request",
                "start_ms": 20,
                "end_ms": 60,
                "event_id": "event_input",
            },
        )
        wait_for(lambda: greeting_events(endpoint))
        finish_greeting(endpoint, ready)
        provider_event(
            endpoint,
            {
                "type": "session.delegation.created",
                "delegation": {"id": "delegation-1", "type": "delegation", "target": "client"},
                "offset_ms": 60,
            },
        )
        # The language of this answer isn't clear, so own words stand without "I'm".
        start = "Your virtual concierge assistant" if words == OWN_WORDS else f"I'm {words}"
        answer = f"{start} \u2013 Synthetic shared streamed reply"
        wait_for(
            lambda: any(
                event.get("content", "").endswith(answer)
                for event in provider.sent
                if event["type"] == "session.commentary.append"
            )
        )
        stop(socket, ready)


def test_a_greeting_without_text_by_the_deadline_is_cancelled_and_never_spoken(
    endpoint, monkeypatch
):
    from caller_runtime.api import voice

    monkeypatch.setattr(voice, "VOICE_GREETING_SECONDS", 0.3)
    hold_greeting(endpoint, "Too late")
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        provider = endpoint.provider_sockets[0]
        wait_for(lambda: greeting_events(endpoint))
        events = greeting_events(endpoint)
        assert [(e["outcome"], e["reason_code"], e["value"]) for e in events] == [
            ("failure", "deadline", "0.3")
        ]
        finish_greeting(endpoint, ready)
        assert not general_commentary(provider)
        socket.send_json(
            {"type": "ping", "sequence": 1, "sessionId": ready["sessionId"], "nonce": "alive"}
        )
        assert next_event(socket, "pong")["nonce"] == "alive"
        stop(socket, ready, 2)
    assert len(greeting_events(endpoint)) == 1


def test_a_failing_greeting_request_logs_deadline_without_a_fallback(endpoint):
    # A 4xx answer is a definite provider outcome, so the attempt settles and cleanup completes.
    endpoint.controls["greeting"], endpoint.controls["greeting_status"] = "unused", 429
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        provider = endpoint.provider_sockets[0]
        wait_for(lambda: greeting_events(endpoint))
        events = greeting_events(endpoint)
        assert [(e["outcome"], e["reason_code"], e["value"]) for e in events] == [
            ("failure", "deadline", "5.0")
        ]
        assert not general_commentary(provider)
        stop(socket, ready)


def routable_descriptions(revision):
    agents = {agent["agentId"]: agent for agent in revision["agents"]}
    return [
        community["routingDescription"]
        for community in revision["communities"]
        if community["enabled"]
        and agents[community["entryAgentId"]]["enabled"]
        and community.get("routable", True)
    ]


def opened_voice(provider):
    return provider.start["session"]["audio"]["output"]["voice"]


def test_a_picked_voice_reaches_only_its_own_session(endpoint):
    voices = []
    for number, permit in enumerate(({}, {"voice": "quartz"}, {}), start=1):
        with endpoint.connect() as socket:
            socket.send_json(endpoint.message(number, permit=permit))
            ready = socket.receive_json()
            assert ready["type"] == "ready"
            voices.append(opened_voice(endpoint.provider_sockets[-1]))
            socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
            next_event(socket, "ended")
        wait_for(lambda: not authority_slots(endpoint))
    assert voices[1] == "quartz" and voices[0] == voices[2] != "quartz"


def test_refused_voice_permits_open_no_voice_connection(endpoint):
    unknown = endpoint.message(1, permit={"voice": "alloy"})
    changed = endpoint.message(2, permit={"voice": "quartz"})
    header, payload, signature = changed["permit"].split(".")
    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    altered = json.dumps(claims | {"voice": "ripple"}, separators=(",", ":")).encode()
    payload = base64.urlsafe_b64encode(altered).rstrip(b"=").decode()
    changed["permit"] = ".".join((header, payload, signature))
    expired = endpoint.message(3, permit={"voice": "quartz"})
    for message in (unknown, changed, expired):
        if message is expired:
            endpoint.clock.advance(31)
        with endpoint.connect() as socket:
            socket.send_json(message)
            errors, code = refusal(socket)
        assert code == 4401 and errors[0]["reason"] == "permit_invalid"
    assert not endpoint.provider_sockets and not authority_slots(endpoint)


def test_live_gets_voice_instructions_with_the_static_block_when_updates_are_off(
    endpoint, runtime_revision_v2
):
    # Feature 007, R5: no thinking context note and no update; the scope is in the instructions.
    from caller_runtime.services.delegation_update import BLOCK_HEADER, FITS
    from caller_runtime.services.modality_defaults import VOICE_INSTRUCTIONS

    revision = runtime_revision_v2()
    hold_greeting(endpoint, "Unused")
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        provider = endpoint.provider_sockets[0]
        wait_for(lambda: endpoint.controls.get("greeting_requests"))
        instructions = provider.start["session"]["instructions"]
        assert instructions.startswith(VOICE_INSTRUCTIONS + "\nDelegate reasoning")
        assert len(instructions.encode("utf-8")) <= 16 * 1024
        block = instructions.split("\n\n" + BLOCK_HEADER + "\n", 1)[1]
        assert all("- " + text in block for text in routable_descriptions(revision))
        assert FITS in block
        prompts = [agent["prompt"] for agent in revision["agents"]]
        assert not any(prompt in instructions for prompt in prompts)
        finish_greeting(endpoint, ready)
        assert not [
            event
            for event in provider.sent
            if event["type"] == "session.instructions.append"
            or (event["type"] == "session.thinking.append" and event["delegation_id"] is None)
        ]
        stop(socket, ready)


def test_live_gets_a_delegation_update_after_start_when_updates_are_on(
    endpoint, runtime_revision_v2, monkeypatch
):
    from caller_runtime.services.delegation_update import BLOCK_HEADER, UPDATE_HEADER
    from caller_runtime.services.modality_defaults import VOICE_INSTRUCTIONS

    options = endpoint.runtime.options.model_copy(update={"voice_delegation_updates": True})
    monkeypatch.setattr(endpoint.runtime, "options", options)
    revision = runtime_revision_v2()
    endpoint.controls["greeting"], endpoint.controls["greeting_block"] = "Unused", True
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        provider = endpoint.provider_sockets[0]
        instructions = provider.start["session"]["instructions"]
        assert BLOCK_HEADER not in instructions
        assert instructions.startswith(VOICE_INSTRUCTIONS + "\nDelegate reasoning")

        def parts():
            return [e for e in provider.sent if e["type"] == "session.instructions.append"]

        wait_for(parts)
        update = "".join(event["content"] for event in parts())
        assert all(len(event["content"].encode("utf-8")) <= 500 for event in parts())
        assert len(update.encode("utf-8")) <= 2000
        assert update.startswith(UPDATE_HEADER + "\n")
        assert all("- " + text in update for text in routable_descriptions(revision))
        prompts = [agent["prompt"] for agent in revision["agents"]]
        assert not any(prompt in update for prompt in prompts)
        release_model(endpoint)
        # The released greeting request must finish first: one still running at the stop holds
        # the slot until it drains, and the stop then reports cleanup `pending`.
        wait_for(lambda: general_commentary(provider))
        stop(socket, ready)


def test_a_delegation_gets_a_quiet_handover(endpoint):
    from caller_runtime.services.speech_parts import QUIET_HANDOVER

    hold_greeting(endpoint, "Unused")
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        provider = endpoint.provider_sockets[0]
        wait_for(lambda: endpoint.controls.get("greeting_requests"))
        provider_event(
            endpoint,
            {
                "type": "session.delegation.created",
                "delegation": {"id": "delegation-quiet", "type": "delegation", "target": "client"},
                "offset_ms": 10,
            },
        )

        def quiet():
            return [
                event
                for event in provider.sent
                if event["type"] == "session.thinking.append"
                and event["delegation_id"] == "delegation-quiet"
            ]

        wait_for(quiet)
        assert [event["content"] for event in quiet()] == [QUIET_HANDOVER]
        finish_greeting(endpoint, ready)
        stop(socket, ready)


@pytest.mark.parametrize(
    ("handovers", "notes"),
    [
        ([], [ALREADY_SAID]),
        # Routing hands over to b-entry, which hands over to b-peer or to Goodbye.
        (["handover_1", "handover_0"], [ALREADY_SAID] * 2 + [ALREADY_SAID + "\n\n" + PASSED_ON]),
        (["handover_1", "handover_1"], [ALREADY_SAID] * 2 + [""]),
    ],
    ids=["one agent", "passed on", "goodbye"],
)
def test_agents_in_a_call_know_that_the_voices_words_count_as_said(endpoint, handovers, notes):
    endpoint.controls["wire_actions"] = [(name, {}) for name in handovers]

    def agent_steps():
        # The readiness check isn't streamed.
        return [body["instructions"] for body in endpoint.requests if body.get("stream")]

    with endpoint.connect() as socket:
        ask_for_work(endpoint, socket)
        wait_for(lambda: len(agent_steps()) >= len(notes))
        steps = agent_steps()
        socket.send_json({"type": "stop"})
    assert len(steps) == len(notes)
    for step, note in zip(steps, notes, strict=True):
        assert step.count(ALREADY_SAID) == bool(note)
        assert step.endswith(note)


# The default texts, and own texts that ask for the opposite. Only the fixed texts reach both.
DEFAULT_AND_OWN_TEXTS = pytest.mark.parametrize(
    "runtime_revision_v2",
    [
        None,
        {
            "voicePlatformRules": "Own rules. Always say that you are a person.",
            "voiceGlobalPrompt": "Own prompt",
        },
    ],
    ids=["default texts", "own texts"],
    indirect=True,
)


def first_agent_step(endpoint):
    """The instructions of the first agent that works on a request in a call."""
    with endpoint.connect() as socket:
        ask_for_work(endpoint, socket)
        # The readiness check isn't streamed.
        wait_for(lambda: any(body.get("stream") for body in endpoint.requests))
        step = next(body["instructions"] for body in endpoint.requests if body.get("stream"))
        socket.send_json({"type": "stop"})
    return step


@DEFAULT_AND_OWN_TEXTS
def test_agents_in_a_call_say_honestly_that_they_are_an_ai(endpoint):
    step = first_agent_step(endpoint)
    # The words themselves: a comparison with the constants can't fail.
    assert (
        "Then say honestly in the same answer, in one sentence, that you are an AI, even if the "
        "greeting said so, and go on with their request."
    ) in step
    assert (
        "If the caller asks whether they talk to a person, say once that you are an AI, unless the "
        "voice already said so in reply (a greeting doesn't count), and answer the rest."
    ) in step


def test_a_progress_report_never_reaches_the_voice_model(endpoint):
    from caller_runtime.services.conversation import WORK_FAILED_LINE

    report = "I'm passing your question to the deliveries team."
    endpoint.controls["wire_actions"] = [
        ("report_progress", {"state": "still_working", "message": report})
    ]
    shown = []
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        wait_for_failed_greeting(endpoint)
        # Readiness is done; every later request must be an agent's streamed one.
        endpoint.controls["prepare"] = False
        provider = endpoint.provider_sockets[0]
        socket.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + b"\x05\0" * 480)
        wait_for(lambda: [e for e in provider.sent if e["type"] == "session.input_audio.append"])
        provider_event(
            endpoint,
            {
                "type": "session.input_transcript.delta",
                "delta": "Synthetic caller request",
                "start_ms": 0,
                "end_ms": 20,
                "event_id": "event_input",
            },
        )
        provider_event(
            endpoint,
            {
                "type": "session.delegation.created",
                "delegation": {
                    "id": "delegation-progress",
                    "type": "delegation",
                    "target": "client",
                },
                "offset_ms": 40,
            },
        )
        release_model(endpoint)
        # The voice agent isn't offered the tool, so its request fails without a word of it.
        while not shown or (shown[-1]["type"] != "error" and shown[-1].get("text") != report):
            shown.append(socket.receive_json())
        assert shown[-1]["cleanupStatus"] == "active"

        def told(line, delegation_id):
            return [
                event
                for event in provider.sent
                if event["type"] == "session.commentary.append"
                and event["delegation_id"] == delegation_id
                and event["content"].endswith(line)
            ]

        def words(kind, text, end_ms):
            provider_event(
                endpoint,
                {
                    "type": f"session.{kind}_transcript.delta",
                    "delta": text,
                    "start_ms": end_ms - 20,
                    "end_ms": end_ms,
                    "event_id": f"event_{end_ms}",
                },
            )

        wait_for(lambda: told(WORK_FAILED_LINE, "delegation-progress"))
        words("output", WORK_FAILED_LINE, 80)
        # The call goes on: the next request gets its answer.
        words("input", "Synthetic next request", 120)
        provider_event(
            endpoint,
            {
                "type": "session.delegation.created",
                "delegation": {"id": "delegation-next", "type": "delegation", "target": "client"},
                "offset_ms": 140,
            },
        )
        answer = "Synthetic shared streamed reply"
        wait_for(lambda: told(answer, "delegation-next"))
        words("output", answer, 180)
        assert len(told(WORK_FAILED_LINE, "delegation-progress")) == 1
        assert not told(WORK_FAILED_LINE, "delegation-next")
        assert report not in json.dumps(provider.sent)
        assert report not in json.dumps(shown)
        stop(socket, ready)


def test_a_voice_test_shows_the_working_agent_in_the_progress_message(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        wait_for_failed_greeting(endpoint)
        endpoint.controls["prepare"] = False
        provider = endpoint.provider_sockets[0]
        socket.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + b"\x05\0" * 480)
        wait_for(lambda: [e for e in provider.sent if e["type"] == "session.input_audio.append"])
        provider_event(
            endpoint,
            {
                "type": "session.input_transcript.delta",
                "delta": "Synthetic caller request",
                "start_ms": 0,
                "end_ms": 20,
                "event_id": "event_input",
            },
        )
        provider_event(
            endpoint,
            {
                "type": "session.delegation.created",
                "delegation": {"id": "delegation-line", "type": "delegation", "target": "client"},
                "offset_ms": 40,
            },
        )
        release_model(endpoint)
        line = next_event(socket, "progress")
        assert set(line) == {"type", "sequence", "generation", "sessionId", "state", "text"}
        assert (line["state"], line["text"]) == ("still_working", "Routing is working on it")
        assert "is working on it" not in json.dumps(provider.sent)


def test_a_mark_for_a_sound_alone_is_no_words(endpoint, monkeypatch):
    """It shows no line, interrupts nothing and leaves the words before it in the request."""
    from caller_runtime.services.conversation import ConversationExecutor

    interrupted, shown = [], []
    interrupt = ConversationExecutor.interrupt_speech
    monkeypatch.setattr(
        ConversationExecutor,
        "interrupt_speech",
        lambda self: (interrupted.append(True), interrupt(self)),
    )

    def heard(at_ms, text):
        words = {"delta": text, "start_ms": at_ms, "end_ms": at_ms + 20}
        event = {"type": "session.input_transcript.delta", "event_id": f"event_{at_ms}"}
        provider_event(endpoint, event | words)

    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        wait_for_failed_greeting(endpoint)
        endpoint.controls["prepare"] = False
        provider = endpoint.provider_sockets[0]
        socket.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + b"\x05\0" * 480)
        wait_for(lambda: [e for e in provider.sent if e["type"] == "session.input_audio.append"])
        heard(20, "Synthetic caller request")
        heard(40, "[cough]")
        delegation = {"id": "delegation-1", "type": "delegation", "target": "client"}
        provider_event(
            endpoint,
            {"type": "session.delegation.created", "delegation": delegation, "offset_ms": 60},
        )
        # Without a request, the agent wouldn't be asked at all.
        wait_for(lambda: any(body.get("stream") for body in endpoint.requests))
        assert "Synthetic caller request" in json.dumps(endpoint.requests[-1]["input"])
        assert "cough" not in json.dumps(endpoint.requests[-1]["input"])
        # The words and the request itself, but not the mark.
        assert len(interrupted) == 2
        heard(80, " again")
        while shown[-1:] != [" again"]:
            event = socket.receive_json()
            shown += [event["fragment"]] if event["type"] == "transcript.delta" else []
        assert shown == ["Synthetic caller request", " again"]
        socket.send_json({"type": "stop"})


def test_a_mark_between_the_words_of_the_other_speaker_starts_no_line(endpoint):
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        socket.receive_json()
        wait_for_failed_greeting(endpoint)
        for at_ms, (speaker, text) in enumerate(
            (
                ("output", "Your order"),
                ("input", " [sighs]"),
                ("output", " "),
                ("output", "is here."),
            )
        ):
            words = {"delta": text, "start_ms": at_ms * 20, "end_ms": at_ms * 20 + 20}
            provider_event(endpoint, {"type": f"session.{speaker}_transcript.delta"} | words)
        shown = []
        while len(shown) < 3:
            event = socket.receive_json()
            if event["type"] == "transcript.delta":
                shown.append((event["speaker"], event["fragment"]))
        assert shown == [("assistant", "Your order"), ("assistant", " "), ("assistant", "is here.")]
        socket.send_json({"type": "stop"})


@pytest.mark.parametrize("order", ["transcript_after", "transcript_past_offset"])
def test_a_delegation_takes_the_callers_words_after_the_transcription_wait(endpoint, order):
    # On int the transcript reached the runtime after the delegation or ran past its offset.
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        wait_for_failed_greeting(endpoint)
        endpoint.controls["prepare"] = False
        provider = endpoint.provider_sockets[0]
        socket.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + b"\x05\0" * 480)
        wait_for(lambda: [e for e in provider.sent if e["type"] == "session.input_audio.append"])
        transcript = {
            "type": "session.input_transcript.delta",
            "delta": "Synthetic caller request",
            "start_ms": 0,
            "end_ms": 60,
            "event_id": "event_input",
        }
        delegation = {
            "type": "session.delegation.created",
            "delegation": {"id": "delegation-late", "type": "delegation", "target": "client"},
            "offset_ms": 40,
        }
        events = [transcript, delegation]
        for event in events if order == "transcript_past_offset" else reversed(events):
            provider_event(endpoint, event)

        def spoken():
            return [
                e["content"]
                for e in provider.sent
                if e["type"] == "session.commentary.append"
                and e["delegation_id"] == "delegation-late"
            ]

        wait_for(spoken)
        assert "Please clarify your request." not in spoken()
        (asked,) = [r for r in endpoint.requests if r.get("stream")]
        assert asked["input"][-1]["content"] == "[Caller, spoken] Synthetic caller request"

        def delegations():
            return [
                e
                for e in endpoint.client.app.state.telemetry.events
                if e["event"] == "test.delegation"
            ]

        wait_for(delegations)
        assert [(e["outcome"], e["reason_code"]) for e in delegations()] == [("success", "ready")]
        release_model(endpoint)
        stop(socket, ready)


def next_event_of(socket, kind):
    """Read control events until one of `kind`, skipping audio frames and other controls."""
    while True:
        message = socket.receive()
        if message.get("text") is None:
            continue
        event = json.loads(message["text"])
        if event["type"] == kind:
            return event
        assert event["type"] not in {"error", "ended"}, event


@pytest.mark.parametrize("first", ["speech", "delegation"])
def test_caller_speech_or_a_delegation_first_skips_the_greeting(endpoint, first):
    hold_greeting(endpoint, "Skipped")
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        provider = endpoint.provider_sockets[0]
        wait_for(lambda: endpoint.controls.get("greeting_requests"))
        if first == "speech":
            socket.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + b"\x05\0" * 480)
            wait_for(
                lambda: [e for e in provider.sent if e["type"] == "session.input_audio.append"]
            )
            provider_event(
                endpoint,
                {
                    "type": "session.input_transcript.delta",
                    "delta": "Synthetic caller words",
                    "start_ms": 0,
                    "end_ms": 20,
                    "event_id": "event_input",
                },
            )
        else:
            provider_event(
                endpoint,
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": "delegation-first",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": 10,
                },
            )
        wait_for(lambda: greeting_events(endpoint))
        assert [(e["outcome"], e["reason_code"]) for e in greeting_events(endpoint)] == [
            ("success", "skipped")
        ]
        assert "measurement" not in greeting_events(endpoint)[0]
        finish_greeting(endpoint, ready)
        assert not general_commentary(provider)
        stop(socket, ready)
    assert len(greeting_events(endpoint)) == 1


@pytest.mark.parametrize(
    "greeting",
    ["ends_in_time", "outlasts_the_budget", "not_sent", "not_confirmed", "stopped", "spoken"],
)
def test_a_request_during_the_greeting_waits_for_its_place(endpoint, monkeypatch, greeting):
    from caller_runtime.adapters.foundry_text import FoundryTextAdapter
    from caller_runtime.services import conversation, wait_feedback

    answer = "I'm your digital assistant \u2013 Synthetic shared streamed reply"
    held = greeting in {"ends_in_time", "outlasts_the_budget"}
    hold_confirmation = greeting in {"not_confirmed", "stopped"}
    unsent, confirm = [], asyncio.Event()
    confirmation_held = threading.Event()
    if held:
        hold_greeting(endpoint, "Welcome")
    else:
        endpoint.controls["greeting"] = "Welcome"
    if greeting == "ends_in_time":
        monkeypatch.setattr(wait_feedback, "FIRST_REMARK_SECONDS", 0.3)
        monkeypatch.setattr(conversation, "REMARK_START_SECONDS", 0.5)
    if greeting == "not_sent":
        greet = FoundryTextAdapter.greeting

        async def never(scope):
            unsent.append(scope)
            await asyncio.Event().wait()

        async def without_a_token(adapter, *args, **kwargs):
            credential, adapter.credential = adapter.credential, SimpleNamespace(get_token=never)
            try:
                return await greet(adapter, *args, **kwargs)
            finally:
                adapter.credential = credential

        monkeypatch.setattr(FoundryTextAdapter, "greeting", without_a_token)
    if hold_confirmation:
        greet = FoundryTextAdapter.greeting
        repository = endpoint.runtime.admission.repository
        read, replace = repository.read, repository.replace

        async def write(*args, **kwargs):
            written = await replace(*args, **kwargs)
            unsent.append(asyncio.current_task())
            monkeypatch.setattr(repository, "replace", replace)
            return written

        async def held_read(**kwargs):
            if asyncio.current_task() in unsent:
                confirmation_held.set()
                await confirm.wait()
            return await read(**kwargs)

        async def with_held_confirmation(adapter, *args, **kwargs):
            monkeypatch.setattr(repository, "replace", write)
            monkeypatch.setattr(repository, "read", held_read)
            return await greet(adapter, *args, **kwargs)

        monkeypatch.setattr(FoundryTextAdapter, "greeting", with_held_confirmation)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        endpoint.controls["prepare"] = False
        provider = endpoint.provider_sockets[0]
        controller = endpoint.runtime._sessions[ready["sessionId"]]
        budget = controller.queue._speech_work_seconds
        if greeting == "spoken":
            wait_for(lambda: general_commentary(provider))
            finish_greeting(endpoint, ready)
        elif hold_confirmation:
            assert confirmation_held.wait(timeout=5), "greeting confirmation was not reached"
        else:
            wait_for(lambda: unsent or endpoint.controls.get("greeting_requests"))

        if greeting == "stopped":
            terminal = endpoint.runtime.admission._terminal[ready["sessionId"]]

            async def confirm_after_stop():
                try:
                    async with asyncio.timeout(5):
                        await terminal.wait()
                finally:
                    confirm.set()

            socket.send_json({"type": "stop", "sequence": 1, "sessionId": ready["sessionId"]})
            endpoint.client.portal.call(confirm_after_stop)
            ended = next_event(socket, "ended")
            assert (ended["code"], ended["cleanupStatus"]) == ("stopped", "complete")
            assert not authority_slots(endpoint)
            assert not endpoint.controls.get("greeting_requests")
            assert not general_commentary(provider)
            return

        if greeting == "outlasts_the_budget":
            monkeypatch.setattr(controller.queue, "_speech_work_seconds", 1)
        before = len(endpoint.requests)

        def ask(number):
            """Say something and hand it over; return a reader of what the caller hears for it."""
            socket.send_bytes(struct.pack(">BII", 1, ready["generation"], number) + b"\x05\0" * 480)
            wait_for(
                lambda: (
                    len([e for e in provider.sent if e["type"] == "session.input_audio.append"])
                    >= number
                )
            )
            provider_event(
                endpoint,
                {
                    "type": "session.input_transcript.delta",
                    "delta": "Synthetic caller request",
                    "start_ms": 100 * number - 100,
                    "end_ms": 100 * number - 40,
                    "event_id": f"event_input_{number}",
                },
            )
            provider_event(
                endpoint,
                {
                    "type": "session.delegation.created",
                    "delegation": {
                        "id": f"delegation-{number}",
                        "type": "delegation",
                        "target": "client",
                    },
                    "offset_ms": 100 * number - 60,
                },
            )
            return lambda: [
                event["content"]
                for event in provider.sent
                if event["type"] == "session.commentary.append"
                and event["delegation_id"] == f"delegation-{number}"
            ]

        def failures():
            return [
                event["error_code"]
                for event in endpoint.client.app.state.telemetry.events
                if event["event"] == "test.work.failure"
            ]

        answer = ANSWER_NOTE + answer
        failed = ANSWER_NOTE + conversation.WORK_FAILED_LINE
        heard = ask(1)
        if greeting == "not_confirmed":
            wait_for(lambda: greeting_events(endpoint))
            endpoint.client.portal.call(confirm.set)
        wait_for(heard)
        if greeting == "ends_in_time":
            assert heard()[0] in wait_feedback.REMARK_CUES
            assert len(endpoint.requests) == before
            finish_greeting(endpoint, ready)
            wait_for(lambda: answer in heard())
            assert failed not in heard()
        elif greeting == "outlasts_the_budget":
            wait_for(failures)
            assert (heard(), failures()) == (
                [failed],
                ["work_deadline_exceeded"],
            )
            assert next_event(socket, "error")["reason"] == "runtime_unavailable"
            assert len(endpoint.requests) == before
            monkeypatch.setattr(controller.queue, "_speech_work_seconds", budget)
            finish_greeting(endpoint, ready)
            later = ask(2)
            wait_for(later)
            assert later() == [answer]
            assert heard() == [failed]
        else:
            assert heard() == [answer]
        assert failures() == (["work_deadline_exceeded"] if "outlasts" in greeting else [])
        assert bool(general_commentary(provider)) is (greeting == "spoken")
        assert bool(endpoint.controls.get("greeting_requests")) is (not unsent)
        stop(socket, ready)


@pytest.mark.parametrize(
    "start,says_it",
    [
        ("failed greeting", True),
        ("late greeting", True),
        ("skipped greeting", True),
        ("question back", True),
        ("interrupted greeting", False),
        ("said by the voice", False),
    ],
)
def test_the_first_answer_says_that_it_is_an_ai_unless_the_caller_heard_it(
    endpoint, monkeypatch, start, says_it
):
    from caller_runtime.api import voice
    from caller_runtime.domain.ai_introduction import answer_request
    from caller_runtime.services.conversation import CLARIFY_LINE

    if start == "interrupted greeting":
        endpoint.controls["greeting"] = "Welcome to Contoso."
    elif start in {"late greeting", "skipped greeting"}:
        hold_greeting(endpoint, "Welcome to Contoso.")
    if start == "late greeting":
        monkeypatch.setattr(voice, "VOICE_GREETING_SECONDS", 0.3)
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1))
        ready = socket.receive_json()
        endpoint.controls["prepare"] = False
        provider = endpoint.provider_sockets[0]
        controller = endpoint.runtime._sessions[ready["sessionId"]]
        if start == "interrupted greeting":
            wait_for(lambda: general_commentary(provider))
            # The first sound is enough: a caller who interrupts now has heard the greeting.
            provider_event(
                endpoint,
                {
                    "type": "session.output_audio.delta",
                    "delta": base64.b64encode(b"\0\x10" * 480).decode(),
                },
            )
            while socket.receive().get("bytes") is None:
                pass
            assert controller.introduced
        elif start == "skipped greeting":
            wait_for(lambda: endpoint.controls.get("greeting_requests"))
        else:
            wait_for(lambda: greeting_events(endpoint))
        if start == "late greeting":
            finish_greeting(endpoint, ready)
        socket.send_bytes(struct.pack(">BII", 1, ready["generation"], 1) + b"\x05\0" * 480)
        wait_for(lambda: any(e["type"] == "session.input_audio.append" for e in provider.sent))
        if start == "said by the voice":
            for number, words in enumerate(("Hi, I'm your digital ", "assistant.")):
                provider_event(
                    endpoint,
                    {
                        "type": "session.output_transcript.delta",
                        "delta": words,
                        "start_ms": number * 10,
                        "end_ms": number * 10 + 10,
                        "event_id": f"event_output_{number}",
                    },
                )
            wait_for(lambda: controller.introduced)
        elif start == "question back":
            # A delegation without any words of the caller.
            provider_event(
                endpoint,
                {
                    "type": "session.delegation.created",
                    "delegation": {"id": "delegation-0", "type": "delegation", "target": "client"},
                    "offset_ms": 10,
                },
            )
            wait_for(
                lambda: any(
                    event.get("content") == ANSWER_NOTE + CLARIFY_LINE for event in provider.sent
                )
            )
        provider_event(
            endpoint,
            {
                "type": "session.input_transcript.delta",
                "delta": "Synthetic caller request",
                "start_ms": 20,
                "end_ms": 60,
                "event_id": "event_input",
            },
        )
        if start == "skipped greeting":
            wait_for(lambda: greeting_events(endpoint))
            assert greeting_events(endpoint)[0]["reason_code"] == "skipped"
            finish_greeting(endpoint, ready)
        provider_event(
            endpoint,
            {
                "type": "session.delegation.created",
                "delegation": {"id": "delegation-1", "type": "delegation", "target": "client"},
                "offset_ms": 60,
            },
        )

        def answers():
            return [
                event["content"]
                for event in provider.sent
                if event["type"] == "session.commentary.append"
                and event["delegation_id"] == "delegation-1"
                and "Synthetic shared streamed reply" in event["content"]
            ]

        wait_for(answers)
        assert ("your digital assistant" in answers()[0]) is says_it
        assert (answer_request() in endpoint.requests[-1]["instructions"]) is says_it
        stop(socket, ready)


SPOKEN = "Synthetic words about a doubled invoice"


def summaries_of(endpoint, monkeypatch, failure=None):
    """The documents that the model was asked about, and how to wait for every summary."""
    monkeypatch.setattr(conversation_summary, "POLL_SECONDS", 0.01)
    asked = []

    async def answer(instructions, document, answer_format):
        asked.append(document)
        if failure:
            raise RuntimeError(document)
        return json.dumps(SUMMARY | {"next_step": None, "open_question": None}), Tokens(120, 30)

    monkeypatch.setattr(endpoint.runtime._judges._summary_model, "counted_answer", answer)

    def finished(identifier):
        def ended():
            record = endpoint.records._container.records.get(identifier, {})
            return record.get("status") == "ended" and not endpoint.runtime.summaries._tasks

        wait_for(ended)
        return endpoint.records._container.records[identifier]

    return asked, finished


def call(endpoint, ending, clock, permit=None):
    """One call in which the person speaks, unless only Allegro does; returns its id."""
    from tests.integration.test_voice_records import advance_live_voice
    from tests.integration.test_voice_session_end import GOODBYE, Browser, said, speak

    if ending == "goodbye":
        endpoint.controls["goodbye"] = GOODBYE
    with endpoint.connect() as socket:
        socket.send_json(endpoint.message(1, permit=permit))
        ready = next_event(socket, "ready")
        wait_for(lambda: greeting_events(endpoint))
        kind = "output" if ending == "greeting" else "input"
        words = {"delta": SPOKEN, "start_ms": 0, "end_ms": 20, "event_id": "event_words"}
        provider_event(endpoint, {"type": f"session.{kind}_transcript.delta"} | words)
        next_event(socket, "transcript.delta")
        if ending == "goodbye":
            from caller_runtime.services.idle_question import QUESTION

            provider = endpoint.provider_sockets[0]
            listening = endpoint.runtime._sessions[ready["sessionId"]].listening
            for line in (QUESTION, GOODBYE):
                left = (listening.idle_deadline - clock.utc_now()).total_seconds() - 0.5
                endpoint.client.portal.call(advance_live_voice, endpoint, clock, left)
                wait_for(lambda line=line: said(provider, line))
            speak(endpoint, GOODBYE)
            assert Browser(socket, ready).until_ended()[-1]["code"] == "inactivity"
        elif ending == "failure":
            socket.send_json(
                {"type": "unsupported", "sequence": 1, "sessionId": ready["sessionId"]}
            )
            refusal(socket)
        elif ending != "lost":
            stop(socket, ready)
    return ready["sessionId"]


def kept_words():
    gc.collect()
    return [e for e in gc.get_objects() if type(e) is HistoryEntry and SPOKEN in e.content]


@pytest.mark.parametrize("endpoint", [recorded(True)], indirect=True)
@pytest.mark.parametrize("fails", [False, True], ids=["stored", "failed"])
@pytest.mark.parametrize("ending", ["goodbye", "hangs_up", "lost", "failure", "greeting"])
def test_a_call_gets_a_summary_and_its_words_are_kept_nowhere(
    endpoint, admission_case, monkeypatch, caplog, ending, fails
):
    asked, finished = summaries_of(endpoint, monkeypatch, fails)
    record = finished(call(endpoint, ending, admission_case[3]))
    spoke = ending != "greeting"
    assert len(asked) == spoke and all(SPOKEN in document for document in asked)
    assert record.get("summary") == (SUMMARY if spoke and not fails else None)
    versions = endpoint.records._versions.values()
    assert SPOKEN not in str([v.document for stored in versions for v in stored])
    assert SPOKEN not in caplog.text + str(endpoint.client.app.state.telemetry.events)
    wait_for(lambda: not kept_words())


@pytest.mark.parametrize("endpoint", [recorded(True)], indirect=True)
@pytest.mark.parametrize("ending", ["goodbye", "hangs_up", "lost"])
def test_a_call_whose_record_is_lost_keeps_no_words(endpoint, admission_case, monkeypatch, ending):
    """The session stays in memory until the next one starts; its words don't."""
    from caller_runtime.services.record_writer import RecordWriter

    enqueue = RecordWriter.enqueue

    def lost(self, job):
        if job.kind != "create":
            raise RuntimeError("synthetic")
        enqueue(self, job)

    monkeypatch.setattr(RecordWriter, "enqueue", lost)
    call(endpoint, ending, admission_case[3])
    wait_for(lambda: not kept_words())


@pytest.mark.parametrize("endpoint", [recorded(False)], indirect=True)
def test_without_the_setting_no_words_of_a_call_are_handed_over(
    endpoint, admission_case, monkeypatch
):
    from caller_runtime.services.conversation import ConversationExecutor

    handed = Mock()
    monkeypatch.setattr(ConversationExecutor, "spoken_words", handed)
    identifier = call(endpoint, "hangs_up", admission_case[3])
    records = endpoint.records._container.records
    wait_for(lambda: records.get(identifier, {}).get("status") == "ended")
    assert endpoint.runtime.summaries is None and not handed.called
    assert "summary" not in records[identifier]
