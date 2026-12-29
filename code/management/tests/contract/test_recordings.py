"""Recording access is checked before invoking an operation or disclosing media details."""

import asyncio
import hashlib
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import FastAPI, Request, Response
from fastapi.testclient import TestClient

from management_app.security import Principal
from tests.unit.test_recording_playback import VECTOR, WINDOW, media, paired
from tests.unit.test_security import ACTOR, ORIGIN, TENANT, signed
from tests.unit.test_security import security as security
from tests.unit.test_security import signing_key as signing_key

NOW = datetime(2026, 12, 15, tzinfo=UTC)
TESTER, EDITOR = "Voice.Tester", "Configuration.Manager"
OWNER = hashlib.sha256(f"{TENANT}\0{ACTOR}".encode()).hexdigest()
RUN = "a" * 32
LAB = "t_" + "1" * 32
MEMBER = f"r_{RUN}_" + "2" * 32
MISSING = "t_" + "3" * 32
AUDIO = f"/v1/recordings/{LAB}/audio"
PEAKS = f"/v1/recordings/{LAB}/peaks"
INTERVAL = "?track=caller&fromMs=0&toMs=50"


def browser(identity, actor=ACTOR, roles=(TESTER,)):
    ticket = identity.sessions.issue(Principal(actor, TENANT, int(time.time()) + 120, roles))
    return {
        "Cookie": f"{identity.cookie_name}={ticket.cookie}",
        "Origin": ORIGIN,
        "X-CSRF-Token": ticket.csrf,
    }


@pytest.fixture
def access(security):
    from management_app.api.recordings import RecordingAccess
    from management_app.services.recordings import Recordings

    identity, _ = security
    store, audit, telemetry = AsyncMock(), AsyncMock(), Mock()
    audit.run.return_value = None
    item = SimpleNamespace(
        id=LAB, owner_key=OWNER, environment="int", source="test_lab", run_id=None, started_at=NOW
    )
    store.locate.return_value = store.first.return_value = item
    store.open.return_value = SimpleNamespace(state="complete")
    clock = Mock(return_value=NOW)
    gate = RecordingAccess(identity, TESTER, Recordings(store, audit, "int", clock), telemetry)
    operation = AsyncMock(return_value=Response(status_code=204))
    app = FastAPI()

    @app.api_route("/{action}/{target}", methods=["GET", "DELETE"])
    async def exercise(request: Request, action: str, target: str):
        return await gate.dispatch(request, action, target, operation)

    with TestClient(app, base_url=ORIGIN) as client:
        yield SimpleNamespace(
            client=client,
            identity=identity,
            item=item,
            store=store,
            clock=clock,
            operation=operation,
            audit=audit,
            telemetry=telemetry,
            gate=gate,
        )


def invoke(access, action, target, headers):
    return access.client.request(
        "DELETE" if action.startswith("delete") else "GET",
        f"/{action}/{target}?actor={ACTOR}&role={TESTER}",
        headers=headers,
    )


def missing(response):
    assert response.status_code == 404 and response.json() == {"code": "not_found"}
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["cross-origin-resource-policy"] == "same-origin"
    assert response.headers["x-content-type-options"] == "nosniff"
    return response.content, dict(response.headers)


@pytest.mark.parametrize("action", ["play", "peaks", "delete", "delete_run"])
@pytest.mark.parametrize("source", ["test_lab", "quality_run", "simulated_caller"])
@pytest.mark.parametrize(
    "actor,roles",
    [(ACTOR, (TESTER,)), ("other", (TESTER,)), ("editor", (EDITOR,)), ("outsider", ())],
)
def test_only_the_authorized_actor_reaches_the_operation(access, action, source, actor, roles):
    synthetic = source != "test_lab"
    item = access.item
    item.id, item.source, item.run_id = (MEMBER, source, RUN) if synthetic else (LAB, source, None)
    target = RUN if action == "delete_run" else item.id
    headers = browser(access.identity, actor, roles)
    result = invoke(access, action, target, headers)
    allowed = actor == ACTOR and (action != "delete_run" or synthetic)
    if synthetic and action in ("play", "peaks"):
        allowed = bool(roles)
    if allowed:
        assert result.status_code == 204
        access.operation.assert_awaited_once()
    else:
        missing(result)
        access.operation.assert_not_awaited()


@pytest.mark.parametrize("goes_on", [False, True])
def test_only_the_starter_learns_whether_the_run_goes_on(access, goes_on):
    access.item.id, access.item.source, access.item.run_id = MEMBER, "simulated_caller", RUN
    access.gate.service.goes_on = AsyncMock(return_value=goes_on)
    others = [
        browser(access.identity, "editor", (EDITOR,)),
        browser(access.identity, "other", (TESTER,)),
    ]
    for headers in others:
        missing(invoke(access, "delete_run", RUN, headers))
    # The same person's ID in another tenant is somebody else.
    access.item.owner_key = hashlib.sha256(f"another-tenant\0{ACTOR}".encode()).hexdigest()
    missing(invoke(access, "delete_run", RUN, browser(access.identity, roles=(EDITOR,))))
    access.item.owner_key = OWNER
    access.gate.service.goes_on.assert_not_awaited()
    access.operation.assert_not_awaited()
    result = invoke(access, "delete_run", RUN, browser(access.identity, roles=(EDITOR,)))
    assert result.status_code == (409 if goes_on else 204)
    assert access.operation.await_count == (not goes_on)
    access.gate.service.goes_on.assert_awaited_once_with(RUN, NOW - timedelta(seconds=60))


@pytest.mark.parametrize("action", ["play", "peaks", "delete"])
def test_foreign_open_expired_and_invalid_targets_are_identical_to_missing(access, action):
    headers = browser(access.identity) | {"Range": "bytes=invalid"}
    access.store.locate.return_value = None
    expected = missing(invoke(access, action, MISSING, headers))
    access.store.locate.return_value = access.item
    for target in ("invalid-private-path", LAB.upper(), MISSING):
        assert missing(invoke(access, action, target, headers)) == expected
    for name, value in (
        ("environment", "dev"),
        ("owner_key", "b" * 64),
        ("run_id", RUN),
        ("source", "quality_run"),
        ("started_at", NOW - timedelta(days=30)),
    ):
        before = getattr(access.item, name)
        setattr(access.item, name, value)
        assert missing(invoke(access, action, LAB, headers)) == expected
        setattr(access.item, name, before)
    access.store.open.assert_not_awaited()
    access.store.open.return_value.state = "open"
    assert missing(invoke(access, action, LAB, headers)) == expected
    access.operation.assert_not_awaited()


def test_each_range_rechecks_expiry_and_browser_session(access):
    headers = browser(access.identity) | {"Range": "bytes=44-45"}
    access.clock.return_value = NOW + timedelta(days=30, microseconds=-1)
    assert invoke(access, "play", LAB, headers).status_code == 204
    access.clock.return_value += timedelta(microseconds=1)
    missing(invoke(access, "play", LAB, headers))
    access.clock.return_value = NOW
    access.identity.sessions.revoke(headers["Cookie"].partition("=")[2])
    missing(invoke(access, "play", LAB, headers))
    access.operation.assert_awaited_once()


def test_browser_origin_csrf_and_application_identity(access, signing_key):
    headers = browser(access.identity)
    token = signed(signing_key, roles=[TESTER], idtyp="app", scp=None)
    application = {"Authorization": "Bearer " + token}
    for refused in (
        {},
        headers | application,
        headers | {"Origin": "https://foreign.invalid"},
        headers | {"Sec-Fetch-Site": "cross-site"},
        headers | {"X-CSRF-Token": ""},
        {k: v for k, v in headers.items() if k != "Origin"},
        {"Authorization": "Bearer " + signed(signing_key, roles=[TESTER])},
    ):
        missing(invoke(access, "delete", LAB, refused))
    missing(invoke(access, "play", LAB, headers | application))
    missing(invoke(access, "play", LAB, headers | {"Sec-Fetch-Site": "cross-site"}))
    access.store.locate.assert_not_awaited()
    assert invoke(access, "play", LAB, application).status_code == 204
    access.item.owner_key = "b" * 64
    missing(invoke(access, "play", LAB, application))
    access.operation.assert_awaited_once()


@pytest.fixture
def audio(access):
    from management_app.adapters.recording_audit import RecordingAudit
    from management_app.api.recordings import create_router
    from tests.integration.test_recording_audit import Container

    access.container = Container()
    access.gate.service.audit = RecordingAudit(access.container, "int", access.clock)
    access.store.open.return_value = media()
    access.store.read_window.return_value = VECTOR["_WINDOW"]
    access.store.read_header.return_value = VECTOR["_HEADER"]
    access.headers = browser(access.identity)
    access.client.app.include_router(create_router(access.gate))
    try:
        yield access
    finally:
        access.gate.service.playback.close()


def private(response):
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["cross-origin-resource-policy"] == "same-origin"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert not {"location", "etag", "content-encoding", "x-caller-instance"} & set(response.headers)
    assert "blob.core" not in str(response.headers) and not response.history
    assert not any(k.startswith("x-ms-") for k in response.headers)


@pytest.mark.parametrize("track,start,first,last,expected", VECTOR["SLICES"])
def test_http_ranges_apply_to_selected_representation(audio, track, start, first, last, expected):
    result = audio.client.get(
        AUDIO,
        params={"track": track, "startMs": start},
        headers=audio.headers | {"Range": f"bytes={first}-{last}"},
    )
    private(result)
    assert result.status_code == 206 and result.content == expected
    assert result.headers["content-type"] == "audio/wav"
    assert result.headers["content-disposition"] == "inline"
    assert result.headers["accept-ranges"] == "bytes"
    assert result.headers["content-length"] == str(len(expected))
    assert result.headers["content-range"] == f"bytes {first}-{last}/{2444 - 48 * start}"
    assert result.headers["x-recording-state"] == "complete"
    assert result.headers["x-recording-incomplete"] == "false"
    (item,) = audio.container.documents.values()
    assert item["action"] == "play" and item["outcome"] == "success"
    if last < 44:
        audio.store.read_window.assert_not_awaited()


def test_a_second_tester_plays_a_call_and_nobody_asks_whether_new_ones_can_be_recorded(audio):
    # The routes have the storage and nothing that knows whether recording is on right now.
    audio.item.id, audio.item.source, audio.item.run_id = MEMBER, "simulated_caller", RUN
    path = AUDIO.replace(LAB, MEMBER)
    for actor in (ACTOR, "second-tester"):
        heard = audio.client.get(path, headers=browser(audio.identity, actor))
        assert heard.status_code == 200 and heard.content[:4] == b"RIFF"
    missing(audio.client.get(path, headers=browser(audio.identity, "outsider", ())))


@pytest.mark.parametrize("state", ["incomplete", "failed"])
def test_partial_prefix_supports_full_suffix_and_open_ranges(audio, state):
    audio.store.open.return_value = media(state)
    full = audio.client.get(AUDIO, headers=audio.headers)
    private(full)
    assert full.status_code == 200 and full.content.startswith(b"RIFF")
    assert len(full.content) == int(full.headers["content-length"]) == 2444
    assert full.content[524:526] == b"\xff\x7f"
    assert full.headers["x-recording-incomplete"] == "true"
    assert full.headers["x-recording-state"] == state
    assert "content-range" not in full.headers
    for span in ("-3", "2441-", "2441-9999"):
        result = audio.client.get(AUDIO, headers=audio.headers | {"Range": f"bytes={span}"})
        assert result.status_code == 206 and result.content == full.content[-3:]
        assert result.headers["content-range"] == "bytes 2441-2443/2444"
    assert len(audio.container.documents) == 4


def test_empty_failed_recording_and_expiry_on_seek(audio):
    audio.store.open.return_value = replace(media("failed"), samples=0, windows=())
    result = audio.client.get(AUDIO, headers=audio.headers)
    private(result)
    assert result.status_code == 204 and not result.content
    assert result.headers["x-recording-incomplete"] == "true"
    audio.clock.return_value += timedelta(days=30)
    missing(audio.client.get(AUDIO, headers=audio.headers | {"Range": "bytes=0-"}))
    audio.store.read_window.assert_not_awaited()
    assert [d["reason"] for d in audio.container.documents.values()] == ["play", "not_found"]


@pytest.mark.parametrize(
    "query",
    [
        "track=mixed",
        "track=caller&track=both",
        "startMs=1&startMs=2",
        "startMs=-1",
        "startMs=1.0",
        "startMs=",
        "download=1",
        "owner=other",
    ],
)
def test_invalid_query_only_after_authorization(audio, query):
    path = AUDIO + "?" + query
    result = audio.client.get(path, headers=audio.headers)
    assert result.status_code == 400 and result.json() == {"code": "invalid_request"}
    private(result)
    denied = audio.client.get(path, headers=browser(audio.identity, "other"))
    assert missing(denied) == missing(
        audio.client.get(AUDIO.replace(LAB, "bad"), headers=audio.headers)
    )
    assert [d["reason"] for d in audio.container.documents.values()] == [
        "invalid_request",
        "not_found",
        "not_found",
    ]
    audio.store.read_window.assert_not_awaited()


@pytest.mark.parametrize(
    "span",
    [
        "bytes=2444-",
        "bytes=3-2",
        "bytes=-0",
        "bytes=-",
        "bytes=1-2,4-5",
        "items=0-3",
        "bytes=+1-2",
        "bytes=x-2",
        "bytes=1- 2",
        "",
    ],
)
def test_unsatisfiable_ranges_and_out_of_time_offsets(audio, span):
    headers = audio.headers | {"Range": span}
    for query, length in (("", 2444), ("?startMs=50", 0)):
        result = audio.client.get(AUDIO + query, headers=headers)
        assert result.status_code == 416 and result.headers["content-range"] == f"bytes */{length}"
        private(result)
    missing(audio.client.get(AUDIO, headers=browser(audio.identity, "other") | {"Range": span}))
    audio.store.read_window.assert_not_awaited()
    assert [d["reason"] for d in audio.container.documents.values()] == [
        "invalid_range",
        "invalid_range",
        "not_found",
    ]


def test_repeated_range_fields_and_large_offsets(audio):
    headers = [*audio.headers.items(), ("Range", "bytes=0-1"), ("Range", "bytes=2-3")]
    assert audio.client.get(AUDIO, headers=headers).status_code == 416
    result = audio.client.get(AUDIO + "?startMs=" + "9" * 5000, headers=audio.headers)
    assert result.status_code == 416 and result.headers["content-range"] == "bytes */0"
    audio.store.read_window.assert_not_awaited()


def test_no_audio_or_provider_detail_on_audit_outage_stale_or_corrupt_first_read(audio):
    from management_app.adapters.recording_store import StoreUnavailable

    audio.container.offline = True
    assert audio.client.get(AUDIO, headers=audio.headers).status_code == 503
    audio.store.read_window.assert_not_awaited()
    audio.container.offline = False
    audio.store.read_window.side_effect = [StoreUnavailable("private-provider"), b"private-media"]
    for _ in range(2):
        result = audio.client.get(AUDIO, headers=audio.headers)
        private(result)
        assert result.status_code == 503 and result.json() == {"code": "storage_unavailable"}
    assert [d["reason"] for d in audio.container.documents.values()] == [
        "storage_unavailable",
        "corrupt",
    ]


@pytest.mark.parametrize(
    "track,start,stop,values",
    [
        ("caller", 0, 600000, [24000, 0, 32768]),
        ("assistant", 19, 40, [16000, 16000]),
        ("caller", 21, 41, [0, 32768]),
        ("assistant", 49, 65, [0]),
        ("caller", 50, 51, []),
        ("caller", 600001, 600005, []),
    ],
)
def test_private_peaks_report_track_duration_and_intersecting_bins(
    audio, track, start, stop, values
):
    result = audio.client.get(
        PEAKS, params={"track": track, "fromMs": start, "toMs": stop}, headers=audio.headers
    )
    private(result)
    assert result.status_code == 200 and result.headers["content-type"] == "application/json"
    assert result.json() == {
        "track": track,
        "state": "complete",
        "durationMs": 50,
        "stepMs": 20,
        "firstBin": start // 20,
        "peaks": values,
    }
    audio.store.read_window.assert_not_awaited()
    assert audio.store.read_header.await_count == int(bool(values))
    (audit,) = audio.container.documents.values()
    assert audit["action"] == audit["reason"] == "peaks" and audit["outcome"] == "success"
    assert audit["recordingId"] == LAB and audit["actor"] == OWNER
    assert "peaks" not in audit
    assert audio.telemetry.event.call_args.kwargs["fields"] == {"recording_id": LAB}


def test_peaks_round_up_incomplete_duration_and_accept_empty_failed_recordings(audio):
    block, left, right = paired(0, bytes(962), bytes(962))
    audio.store.open.return_value = replace(
        media("incomplete"),
        samples=481,
        caller_bytes=left,
        assistant_bytes=right,
        windows=((0, len(block)),),
    )
    audio.store.read_header.return_value = block[4 : -left - right]
    result = audio.client.get(PEAKS + INTERVAL, headers=audio.headers).json()
    assert result["state"] == "incomplete" and result["durationMs"] == 21
    assert result["peaks"] == [0, 0]
    audio.store.open.return_value = replace(media("failed"), samples=0, windows=())
    empty = audio.client.get(PEAKS + INTERVAL, headers=audio.headers).json()
    assert empty["state"] == "failed" and empty["durationMs"] == 0 and empty["peaks"] == []
    assert audio.store.read_header.await_count == 1


@pytest.mark.parametrize(
    "query",
    [
        "",
        "fromMs=0&toMs=5",
        "track=caller&toMs=50",
        "track=caller&fromMs=0",
        "track=both&fromMs=0&toMs=50",
        "track=caller&fromMs=-1&toMs=50",
        "track=caller&fromMs=20&toMs=20",
        "track=assistant&fromMs=21&toMs=20",
        "track=caller&fromMs=0&toMs=600001",
        "track=caller&fromMs=1.5&toMs=50",
        "track=assistant&fromMs=0&toMs=1e2",
        "track=caller&fromMs=0&toMs=",
        "track=caller&fromMs=0&toMs=50&fromMs=1",
        "track=caller&fromMs=0&toMs=50&actor=other",
    ],
)
def test_peak_query_validated_only_after_access(audio, query):
    path = PEAKS + "?" + query
    result = audio.client.get(path, headers=audio.headers)
    private(result)
    assert result.status_code == 400 and result.json() == {"code": "invalid_request"}
    assert missing(audio.client.get(path, headers=browser(audio.identity, "other"))) == missing(
        audio.client.get(PEAKS.replace(LAB, "bad"), headers=audio.headers)
    )
    assert [d["reason"] for d in audio.container.documents.values()] == [
        "invalid_request",
        "not_found",
        "not_found",
    ]
    audio.store.read_header.assert_not_awaited()


@pytest.mark.parametrize("source", ["test_lab", "quality_run", "simulated_caller"])
def test_peaks_reauthorize_every_interval_and_audit_each_attempt(audio, source):
    synthetic = source != "test_lab"
    if synthetic:
        audio.item.id, audio.item.source, audio.item.run_id = MEMBER, source, RUN
    path = PEAKS.replace(LAB, audio.item.id) + INTERVAL
    expected = []
    for actor, roles in [
        (ACTOR, (TESTER,)),
        ("tester", (TESTER,)),
        ("editor", (EDITOR,)),
        ("other", ()),
    ]:
        response = audio.client.get(path, headers=browser(audio.identity, actor, roles))
        if actor == ACTOR or (synthetic and roles):
            assert response.status_code == 200
            expected.append("peaks")
        else:
            missing(response)
            expected.append("not_found")
    audio.clock.return_value += timedelta(days=30)
    missing(audio.client.get(path, headers=audio.headers))
    assert audio.store.read_header.await_count == expected.count("peaks")
    assert [d["reason"] for d in audio.container.documents.values()] == [*expected, "not_found"]
    assert all(d["action"] == "peaks" for d in audio.container.documents.values())


def test_peaks_fail_closed_on_audit_outage_corruption_and_overload(audio):
    def request(status):
        result = audio.client.get(PEAKS + INTERVAL, headers=audio.headers)
        private(result)
        assert result.status_code == status
        assert result.json() == {"code": "overload" if status == 429 else "storage_unavailable"}

    audio.container.offline = True
    request(503)
    audio.container.offline = False
    pool = audio.gate.service.playback
    assert all(pool.acquire() for _ in range(5))
    request(429)
    audio.store.read_header.assert_not_awaited()
    pool.release()
    audio.store.read_header.side_effect = [b"invalid", VECTOR["_HEADER"]]
    request(503)
    audio.container.reject_replace = True
    request(503)
    assert [d["reason"] for d in audio.container.documents.values()] == [
        "overload",
        "corrupt",
        "pending",
    ]
    assert pool.acquire()


def stream_request(audio, send, receive, headers=None):
    return audio.client.app(
        {
            "type": "http",
            "method": "GET",
            "path": AUDIO,
            "scheme": "https",
            "query_string": b"",
            "http_version": "1.1",
            "headers": [
                (k.lower().encode(), v.encode()) for k, v in (headers or audio.headers).items()
            ],
        },
        receive,
        send,
    )


@pytest.mark.parametrize("audit_fails", [False, True])
def test_saturated_playback_confirms_audit_before_sending_overload(audio, audit_fails):
    pool = audio.gate.service.playback
    assert all(pool.acquire() for _ in range(5))
    audio.container.reject_replace = audit_fails
    audio.container.replace_item = AsyncMock(wraps=audio.container.replace_item)
    try:
        result = audio.client.get(AUDIO, headers=audio.headers | {"Range": "bytes=44-45"})
        assert not pool.acquire()
    finally:
        for _ in range(5):
            pool.release()

    private(result)
    assert result.status_code == (503 if audit_fails else 429)
    assert result.json() == {"code": "storage_unavailable" if audit_fails else "overload"}
    assert "content-range" not in result.headers
    audio.store.read_window.assert_not_awaited()
    audio.container.replace_item.assert_awaited_once()
    (item,) = audio.container.documents.values()
    assert item["outcome"] == ("pending" if audit_fails else "failure")
    assert item["reason"] == ("pending" if audit_fails else "overload")
    audio.telemetry.event.assert_called_once_with(
        "recording.played",
        "failure",
        reason="audit_unavailable" if audit_fails else "overload",
        fields={"recording_id": LAB},
        correlation_id=item["correlationId"],
    )


def test_five_slow_streams_refuse_only_authorized_overload_and_release_on_disconnect(audio):
    async def run():
        full, disconnect = asyncio.Event(), asyncio.Event()
        pending = []

        async def receive():
            await disconnect.wait()
            return {"type": "http.disconnect"}

        async def stalled(message):
            if message["type"] == "http.response.body":
                pending.append(message)
                if len(pending) == 5:
                    full.set()
                await asyncio.Event().wait()

        async with asyncio.timeout(5):
            tasks = [asyncio.create_task(stream_request(audio, stalled, receive)) for _ in range(5)]
            await full.wait()
            assert all(d["outcome"] == "pending" for d in audio.container.documents.values())
            for headers, status in ((audio.headers, 429), (browser(audio.identity, "other"), 404)):
                send = AsyncMock()
                await stream_request(audio, send, receive, headers)
                assert send.await_args_list[0].args[0]["status"] == status
            disconnect.set()
            await asyncio.gather(*tasks)
        assert [d["reason"] for d in audio.container.documents.values()] == [
            *(["interrupted"] * 5),
            "overload",
            "not_found",
        ]

    asyncio.run(run())
    assert audio.client.get(AUDIO, headers=audio.headers).status_code == 200


@pytest.mark.parametrize("failure", ["stale", "missing", "timeout", "disconnect", "cancel"])
def test_stream_cleanup_after_first_window_never_substitutes_content(audio, monkeypatch, failure):
    from management_app.adapters.recording_store import BlobMissing, StoreUnavailable
    from management_app.api import recordings

    block, left, right = paired(0, bytes(2 * WINDOW), bytes(2 * WINDOW))
    audio.store.open.return_value = replace(
        media(),
        samples=2 * WINDOW,
        windows=((0, len(block)), (0, len(block))),
        caller_bytes=left * 2,
        assistant_bytes=right * 2,
    )
    if failure == "timeout":
        assert recordings.WRITE_TIMEOUT == 10
        monkeypatch.setattr(recordings, "WRITE_TIMEOUT", 0.05)
    messages = []
    audio.gate.service.metrics = Mock()

    async def run():
        reading, cancelled = asyncio.Event(), asyncio.Event()

        async def read(_, number):
            if number == 0:
                return block
            if failure == "stale":
                raise StoreUnavailable("private-provider")
            if failure == "missing":
                raise BlobMissing
            reading.set()
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()

        async def send(message):
            messages.append(message)
            if failure == "timeout" and message["type"] == "http.response.body":
                await asyncio.Event().wait()

        async def receive():
            if failure == "disconnect":
                await reading.wait()
                return {"type": "http.disconnect"}
            await asyncio.Event().wait()

        audio.store.read_window.side_effect = read
        async with asyncio.timeout(3):
            task = asyncio.create_task(stream_request(audio, send, receive))
            if failure == "cancel":
                await reading.wait()
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
            elif failure == "disconnect":
                await task
            else:
                with pytest.raises(RuntimeError, match="^recording_stream_interrupted$"):
                    await task
        assert cancelled.is_set() == (failure in {"disconnect", "cancel"})

    asyncio.run(run())
    assert len(messages) == 2 and messages[0]["status"] == 200
    assert messages[1]["more_body"] and len(messages[1]["body"]) == 44 + 2 * WINDOW
    (item,) = audio.container.documents.values()
    expected = {
        "stale": "storage_unavailable",
        "missing": "storage_unavailable",
        "timeout": "timeout",
    }.get(failure, "interrupted")
    assert item["outcome"] == "failure" and item["reason"] == expected
    metrics = audio.gate.service.metrics
    assert metrics.saturation.call_args.args == ("recording_streams", 0)
    operations = [call.args[0] for call in metrics.recording_latency.call_args_list]
    assert operations.count("first_byte") == int(failure != "timeout")


def test_stream_completion_outage_leaves_reserved_audit_and_reports_failure(audio):
    messages = []

    async def send(message):
        messages.append(message)
        if message["type"] == "http.response.body":
            audio.container.offline = True

    async def receive():
        await asyncio.Event().wait()

    asyncio.run(stream_request(audio, send, receive))
    start, body = messages
    assert start["status"] == 200 and body["body"].startswith(b"RIFF") and not body["more_body"]
    (item,) = audio.container.documents.values()
    assert item["outcome"] == "pending"
    audio.telemetry.event.assert_called_once()
    assert audio.telemetry.event.call_args.kwargs["reason"] == "audit_unavailable"
