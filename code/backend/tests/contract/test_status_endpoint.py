"""`GET /v1/status`: workload-only, reuses probes for 60 s, never names a secret."""

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
from azure.core.credentials import AccessToken
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from starlette.requests import HTTPConnection

from caller_runtime.adapters import status_probe
from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.adapters.status_probe import StatusProbe
from caller_runtime.api import status
from caller_runtime.api.status import StatusBindings, create_router
from caller_runtime.domain.voices import CATALOG
from caller_runtime.observability import Telemetry
from caller_runtime.services.record_writer import RecordWriter
from tests.record_doubles import RecordStore

BASE = "https://runtime.fixture.example"
BINDINGS = StatusBindings(
    text_host="caller-int-foundry.openai.azure.com",
    text_deployment="gpt-6-1-sol",
    live_host="caller-int-live.openai.azure.com",
    live_region="swedencentral",
    max_output_tokens=1024,
    voice="quartz",
)


class Workload:
    async def require_runtime(self, request: HTTPConnection) -> str:
        if request.headers.get("authorization") != "Bearer workload":
            raise HTTPException(401)
        return "management-principal"


class Credential:
    def __init__(self) -> None:
        self.scopes: list[tuple[str, ...]] = []

    async def get_token(self, *scopes: str) -> AccessToken:
        self.scopes.append(scopes)
        return AccessToken("secret-token-value", 4_000_000_000)


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def build(
    connect,
    *,
    clock: Clock | None = None,
    telemetry: Telemetry | None = None,
    utc_now=lambda: datetime(2026, 11, 11, 10, tzinfo=UTC),
    bindings=BINDINGS,
):
    credential = Credential()
    probe = StatusProbe(
        credential=lambda: credential,
        hosts={"text": BINDINGS.text_host, "voice": BINDINGS.live_host},
        telemetry=lambda: telemetry,
        utc_now=utc_now,
        monotonic=clock or Clock(),
        connect=connect,
    )
    application = FastAPI()
    application.include_router(
        create_router(workload_identity=Workload(), probe=lambda: probe, bindings=bindings)
    )
    return TestClient(application, base_url=BASE), probe, credential


def counting():
    hosts: list[str] = []

    async def connect(host: str) -> None:
        hosts.append(host)

    return connect, hosts


AUTH = {"Authorization": "Bearer workload"}


@pytest.mark.parametrize("available", [True, False])
def test_only_the_workload_can_read_bound_recording_availability(available):
    connect, hosts = counting()
    client, _, _ = build(connect, bindings=replace(BINDINGS, test_recording_available=available))
    assert client.get("/v1/status").status_code == 401 and not hosts
    response = client.get("/v1/status", headers=AUTH)
    voice = response.json()["voice"]
    assert voice["testRecordingAvailable"] is available
    # Missing, not false: an older console refuses a field that it doesn't know.
    assert voice.get("simulatedRecordingAvailable") is (True if available else None)
    assert response.headers["cache-control"] == "no-store"


def test_the_status_names_a_speech_model_only_when_there_is_one() -> None:
    for name, expected in ((None, None), ("gpt-audio-1.5", {"deployment": "gpt-audio-1.5"})):
        client, _, _ = build(counting()[0], bindings=replace(BINDINGS, audio_deployment=name))
        assert client.get("/v1/status", headers=AUTH).json().get("audio") == expected


def test_the_status_names_a_fast_text_model_only_when_there_is_one() -> None:
    today = build(counting()[0])[0].get("/v1/status", headers=AUTH).json()
    assert "fastText" not in today
    bindings = replace(BINDINGS, text_fast_deployment="gpt-6-luna")
    body = build(counting()[0], bindings=bindings)[0].get("/v1/status", headers=AUTH).json()
    assert body.pop("fastText") == {"deployment": "gpt-6-luna"}
    assert body == today


@pytest.mark.parametrize("deployment", [None, "gpt-live-1.1", "voice-next"])
def test_the_status_names_the_voice_deployment_in_use(deployment) -> None:
    today = build(counting()[0])[0].get("/v1/status", headers=AUTH).json()
    assert today["voice"]["model"] == "gpt-live-1"
    changes = {} if deployment is None else {"live_deployment": deployment}
    client, _, _ = build(counting()[0], bindings=replace(BINDINGS, **changes))
    body = client.get("/v1/status", headers=AUTH).json()
    # No field is added, so an older console still accepts the body.
    assert body["voice"] == today["voice"] | {"model": deployment or "gpt-live-1"}


def test_status_requires_the_workload_token() -> None:
    connect, hosts = counting()
    client, _probe, _credential = build(connect)
    response = client.get("/v1/status")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    assert client.get("/v1/status", headers={"Authorization": "Bearer other"}).status_code == 401
    assert hosts == []


def test_status_refuses_plain_http() -> None:
    connect, _hosts = counting()
    _client, probe, _credential = build(connect)
    application = FastAPI()
    application.include_router(
        create_router(workload_identity=Workload(), probe=lambda: probe, bindings=BINDINGS)
    )
    response = TestClient(application, base_url="http://runtime.fixture.example").get(
        "/v1/status", headers=AUTH
    )
    assert response.status_code == 403


def test_status_body_matches_the_contract_and_names_no_secret() -> None:
    connect, hosts = counting()
    client, probe, credential = build(connect)
    probe.record_call("text", True)
    response = client.get("/v1/status", headers=AUTH)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert set(body) == {"text", "voice", "supportedVoices", "defaults", "limits"}
    assert body["text"] == {
        "endpointHost": "caller-int-foundry.openai.azure.com",
        "deployment": "gpt-6-1-sol",
        "reachable": True,
        "checkedAt": "2026-11-11T10:00:00Z",
        "lastCallOutcome": "success",
        "lastCallAt": "2026-11-11T10:00:00Z",
    }
    assert body["voice"] == {
        "endpointHost": "caller-int-live.openai.azure.com",
        "region": "swedencentral",
        "model": "gpt-live-1",
        "reachable": True,
        "checkedAt": "2026-11-11T10:00:00Z",
        "lastCallOutcome": None,
        "lastCallAt": None,
    }
    assert [voice["id"] for voice in body["supportedVoices"]] == [voice.id for voice in CATALOG]
    assert set(body["supportedVoices"][0]) == {"id", "name", "language", "accent", "presentation"}
    # The environment voice (CALLER_LIVE_VOICE), not the catalog's own default.
    assert body["defaults"] == {
        "voice": "quartz",
        "maxOutputTokens": 1024,
        "idleTimeoutSeconds": 120,
    }
    assert body["limits"] == {
        "maxOutputTokens": 1024,
        "idleTimeoutSeconds": {"min": 30, "max": 120},
    }
    text = json.dumps(body).lower()
    for secret in ("secret-token-value", 'token"', "key", "https://", "password"):
        assert secret not in text
    assert sorted(hosts) == sorted([BINDINGS.text_host, BINDINGS.live_host])
    assert credential.scopes == [("https://ai.azure.com/.default",)] * 2


def replica(store, name, connect=None):
    client, probe, _ = build(connect or counting()[0], utc_now=store.clock.utc_now)
    container = store.replica(name)
    repo = RecordRepository(container=container, utc_now=store.clock.utc_now)
    probe.writer = RecordWriter(repo, utc_now=store.clock.utc_now)
    return client, probe, container


async def pairs(client):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=client.app), base_url=BASE
    ) as reader:
        response = await reader.get("/v1/status", headers=AUTH)
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    body = response.json()
    assert set(body) == {"text", "voice", "supportedVoices", "defaults", "limits"}
    assert all(body[m]["reachable"] for m in ("text", "voice"))
    return [(body[m]["lastCallOutcome"], body[m]["lastCallAt"]) for m in ("text", "voice")]


@pytest.mark.parametrize("restart_early", [False, True])
def test_restart_recovers_only_committed_pairs_and_not_the_probe_cache(monkeypatch, restart_early):
    from tests.load.test_record_capacity import advance, running

    async def scenario():
        store = RecordStore()
        loop = asyncio.get_running_loop()
        epoch = loop.time()
        monkeypatch.setattr(loop, "time", lambda: epoch + store.clock.monotonic())
        client, probe, _ = replica(store, "a")
        other, _, _ = replica(store, "b")
        first = ("success", "2026-12-01T00:00:00Z")
        second = ("failure", "2026-12-01T00:00:20Z")
        empty = (None, None)
        async with running(store, probe.writer):
            assert await pairs(client) == [empty, empty] and not store.attempts
            probe.record_call("text", True)
            await advance(store, 20)
            probe.record_call("text", False)
            probe.record_call("voice", False)
            await advance(store, 1)
            assert await pairs(client) == [second, second]
            assert await pairs(other) == [first, second]
            if not restart_early:
                await advance(store, 40)
                assert await pairs(other) == [second, second]
        await advance(store, 90)
        fresh, _, _ = replica(store, "fresh")
        assert await pairs(fresh) == [first if restart_early else second, second]
        assert len(store.attempts) == (2 if restart_early else 3)

    asyncio.run(scenario())


def test_stale_replica_and_same_instant_tie_cannot_reverse_committed_pair():
    async def scenario():
        store = RecordStore()
        client, probe, _ = replica(store, "older")
        _, newest, _ = replica(store, "newer")
        async with newest.writer:
            probe.record_call("text", True)
            probe.record_call("voice", False)
            newest.record_call("voice", True)
            await newest.writer.flush()
            store.clock.advance(3)
            newest.record_call("text", False)
            await newest.writer.flush()
            async with probe.writer:
                await probe.writer.flush()
            assert len(store.attempts) == 2
            expected = [("failure", "2026-12-01T00:00:03Z"), ("success", "2026-12-01T00:00:00Z")]
            assert await pairs(client) == expected
            assert await pairs(replica(store, "cold")[0]) == expected

    asyncio.run(scenario())


def test_slow_durable_read_runs_with_probes_and_falls_back_only_for_that_model(monkeypatch):
    assert status.CALL_READ_SECONDS == 1
    monkeypatch.setattr(status, "CALL_READ_SECONDS", 0.05)

    async def scenario():
        store = RecordStore()
        _, remote, _ = replica(store, "a")
        async with remote.writer:
            remote.record_call("voice", True)
            await remote.writer.flush()
        reading, cancelled = asyncio.Event(), asyncio.Event()

        async def connect(host):
            await asyncio.wait_for(reading.wait(), 0.5)

        client, local, container = replica(store, "b", connect)
        read = container.read_item

        async def slow(item, partition_key):
            if item == "model:text":
                reading.set()
                try:
                    await asyncio.sleep(1)
                    pytest.fail("status did not cancel the slow read")
                finally:
                    cancelled.set()
            return await read(item, partition_key)

        container.read_item = slow
        store.clock.advance(2)
        local.record_call("text", False)
        assert await asyncio.wait_for(pairs(client), 0.5) == [
            ("failure", "2026-12-01T00:00:02Z"),
            ("success", "2026-12-01T00:00:00Z"),
        ]
        assert cancelled.is_set()

    asyncio.run(scenario())


def test_probe_results_are_reused_for_sixty_seconds() -> None:
    connect, hosts = counting()
    clock = Clock()
    client, _probe, _credential = build(connect, clock=clock)
    for _ in range(3):
        assert client.get("/v1/status", headers=AUTH).status_code == 200
    assert len(hosts) == 2
    clock.now += 59
    client.get("/v1/status", headers=AUTH)
    assert len(hosts) == 2
    clock.now += 2
    client.get("/v1/status", headers=AUTH)
    assert len(hosts) == 4


def test_a_probe_that_exceeds_two_seconds_is_unreachable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert status_probe.PROBE_SECONDS == 2
    monkeypatch.setattr(status_probe, "PROBE_SECONDS", 0.05)

    async def hang(host: str) -> None:
        await asyncio.sleep(10)

    client, _probe, _credential = build(hang)
    body = client.get("/v1/status", headers=AUTH).json()
    assert body["text"]["reachable"] is False
    assert body["voice"]["reachable"] is False


def test_a_failed_token_or_connection_is_unreachable() -> None:
    async def refuse(host: str) -> None:
        raise OSError("refused")

    client, probe, _credential = build(refuse)
    probe.record_call("voice", False)
    body = client.get("/v1/status", headers=AUTH).json()
    assert body["text"]["reachable"] is False
    assert body["voice"]["lastCallOutcome"] == "failure"

    missing = StatusProbe(
        credential=lambda: None,
        hosts={"text": "a", "voice": "b"},
        telemetry=lambda: None,
        connect=refuse,
    )
    assert asyncio.run(missing.check("text"))[0] is False


def test_one_probe_per_model_runs_at_a_time() -> None:
    started: list[str] = []

    async def slow(host: str) -> None:
        started.append(host)
        await asyncio.sleep(0.05)

    probe = StatusProbe(
        credential=Credential,
        hosts={"text": "text-host", "voice": "voice-host"},
        telemetry=lambda: None,
        connect=slow,
    )

    async def many() -> list[tuple[bool, str | None]]:
        return await asyncio.gather(*(probe.check("text") for _ in range(5)))

    results = asyncio.run(many())
    assert started == ["text-host"]
    assert all(reachable for reachable, _ in results)


def test_each_probe_emits_a_status_probe_event() -> None:
    connect, _hosts = counting()
    telemetry = Telemetry("caller-runtime", "local")
    client, _probe, _credential = build(connect, telemetry=telemetry)
    client.get("/v1/status", headers=AUTH)
    events = [event for event in telemetry.events if event["event"] == "status.probe"]
    assert {event["measurement"] for event in events} == {
        "text_probe_seconds",
        "voice_probe_seconds",
    }
    assert all(event["outcome"] == "success" for event in events)
    assert "caller-int" not in json.dumps(events)


def test_an_unreadable_probe_state_is_503() -> None:
    async def broken(probe, bindings):
        raise RuntimeError("probe state")

    application = FastAPI()
    application.include_router(
        create_router(
            workload_identity=Workload(),
            probe=lambda: SimpleNamespace(),
            bindings=BINDINGS,
            body=broken,
        )
    )
    response = TestClient(application, base_url=BASE).get("/v1/status", headers=AUTH)
    assert response.status_code == 503
    assert response.json() == {"error": {"code": "status_unavailable"}}
