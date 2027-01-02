"""Management reads through the composed runtime, without starting a conversation."""

import asyncio
from datetime import timedelta
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.api import records
from caller_runtime.domain.latency import Latency
from caller_runtime.domain.records import Facts, Handover, Record, Revision, ToolCall
from caller_runtime.domain.summary import Summary
from caller_runtime.observability import Telemetry
from tests.contract.test_record_schema import BASE, START, response_validator
from tests.contract.test_record_schema import contract as contract
from tests.contract.test_route_inventory import runtime
from tests.contract.test_status_endpoint import AUTH, Workload
from tests.contract.test_text_endpoint import WORKLOAD
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_record_queries import seed, start
from tests.record_doubles import RecordStore
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import signed_test_permit as signed_test_permit

RANGE = {"from": START, "to": "2027-01-01T00:00:00Z"}
SUMMARY = Summary(reason="Late invoice", result="Sent again.", mood="good")


def read_latency(endpoint, key):
    """The waits of the only conversation, the same in its record and in the list."""
    client, headers = endpoint.client, WORKLOAD | {"Prefer": "turn-latency"}
    client.portal.call(endpoint.runtime.records.flush)
    url = "https://runtime.fixture.example" + BASE
    record = client.get(f"{url}/{key}", headers=headers)
    day = endpoint.clock.utc_now().replace(hour=0, minute=0, second=0, microsecond=0)
    times = {"from": day, "to": day + timedelta(days=1)}
    params = {k: v.isoformat().replace("+00:00", "Z") for k, v in times.items()}
    listed = client.get(url, params=params, headers=headers)
    assert (record.status_code, listed.status_code) == (200, 200)
    [row] = listed.json()["items"]
    assert (row["id"], row["latency"]) == (key, record.json()["latency"])
    return row["latency"]


@pytest.fixture
def endpoint(reviewed_runtime_options, signed_test_permit):
    store = RecordStore(deletion_delay=60)
    replica = store.replica("reader")
    now = store.clock.utc_now
    record = (
        Record.start(
            id="c1",
            channel="voice",
            at=now(),
            revision=Revision(id="r1", number=1),
            entry_agent_id="welcome",
        )
        .add_handover(
            Handover(
                fromAgentId="welcome",
                toAgentId="desk",
                communityId="billing",
                path="routing",
                result="applied",
                offsetMs=0,
            )
        )
        .add_tool(
            ToolCall(
                toolId="lookup",
                actionName="check",
                offsetMs=0,
                durationMs=0,
                outcome="ok",
            )
        )
        .finish(now(), "time_limit", Facts(community_answer=True))
    )
    repository = RecordRepository(container=replica, utc_now=now)
    asyncio.run(repository.save(record, mutation_id="a" * 32))
    composed = runtime(reviewed_runtime_options | {"records_enabled": True}, signed_test_permit[0])
    composed._workload_identity = Workload()
    composed._utc_now = now
    composed._container_factory = AsyncMock(return_value=replica)
    app = FastAPI()
    app.include_router(composed.router())
    with TestClient(app, base_url="https://runtime.fixture.example") as client:
        yield client, store, composed._container_factory


def check_error(response, status, code):
    assert response.status_code == status
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"error": {"code": code}}


def test_disabled_reads_preserve_auth_without_store_or_record_telemetry(
    reviewed_runtime_options, signed_test_permit
):
    composed = runtime(reviewed_runtime_options, signed_test_permit[0])
    composed._workload_identity = Workload()
    app = FastAPI()
    app.include_router(composed.router())
    metrics = Mock()
    telemetry = app.state.telemetry = Telemetry("caller-runtime", "local", metrics=metrics)
    try:
        with TestClient(app, base_url="https://runtime.fixture.example") as client:
            check_error(client.get(BASE), 401, "unauthorized")
            check_error(client.get(BASE, headers=AUTH), 400, "invalid_request")
            for path, params in (
                (BASE, RANGE),
                (BASE + "/aggregates", RANGE | {"bucket": "hour"}),
                (BASE + "/live", {}),
                (BASE + "/c1", {}),
            ):
                for headers in (AUTH, AUTH | {"Prefer": "turn-latency"}):
                    check_error(
                        client.get(path, params=params, headers=headers), 503, "records_off"
                    )
        composed._container_factory.assert_not_awaited()
        assert not telemetry.events and not telemetry.spans
        metrics.record_duration.assert_not_called()
        metrics.dependency_failure.assert_not_called()
    finally:
        telemetry.close()


@pytest.mark.parametrize("on", [None, False, True])
def test_the_application_sends_a_stored_summary_only_while_switched_on(
    reviewed_runtime_options, signed_test_permit, on
):
    store = RecordStore(deletion_delay=60)
    replica, now = store.replica("reader"), store.clock.utc_now
    ended = Record.start(
        id="c1", channel="text", at=now(), revision=Revision(id="r1", number=1), entry_agent_id="a"
    ).finish(now(), "goodbye", Facts())
    repository = RecordRepository(container=replica, utc_now=now)
    asyncio.run(
        repository.save(ended.model_copy(update={"summary": SUMMARY}), mutation_id="a" * 32)
    )
    options = {"records_enabled": True} | ({} if on is None else {"summaries_enabled": on})
    composed = runtime(reviewed_runtime_options | options, signed_test_permit[0])
    composed._workload_identity = Workload()
    composed._utc_now = now
    composed._container_factory = AsyncMock(return_value=replica)
    app = FastAPI()
    app.include_router(composed.router())
    with TestClient(app, base_url="https://runtime.fixture.example") as client:
        answer = client.get(BASE + "/c1", headers=AUTH | {"Prefer": "conversation-summary"})
    assert answer.status_code == 200
    assert ("summary" in answer.json()) is bool(on) and ("Late invoice" in answer.text) is bool(on)


@pytest.mark.parametrize("path", [BASE, BASE + "/invalid.id"])
def test_auth_precedes_parsing_and_store_access(endpoint, path):
    client, _, factory = endpoint
    for headers in ({}, {"Authorization": "Bearer " + "other-role"}):
        check_error(client.get(path, headers=headers), 401, "unauthorized")
    check_error(client.get("http://runtime.fixture.example" + path, headers=AUTH), 403, "forbidden")
    check_error(client.get(path, headers=AUTH), 400, "invalid_request")
    factory.assert_not_awaited()


@pytest.mark.parametrize(
    "change",
    [
        {"to": START},
        {"to": "2027-01-01T00:00:00.000001Z"},
        {"from": "2026-12-01"},
        {"from": "2026-12-01T00:00:00+00:00"},
        {"pageSize": "101"},
        {"pageSize": "0"},
        {"pageSize": "1.5"},
        {"channel": "sms"},
        {"origin": "test"},
        {"outcome": "ok"},
        {"agentId": "a b"},
        {"recordId": "model:text"},
        {"toolId": "a" * 129},
        {"revisionId": ""},
        {"communityId": "."},
        {"bucket": "day"},
        {"continuationToken": "e30"},
        {"continuationToken": "a" * 1025},
    ],
)
def test_invalid_query_never_reaches_cosmos(endpoint, change):
    client, _, factory = endpoint
    check_error(client.get(BASE, params=RANGE | change, headers=AUTH), 400, "invalid_request")
    factory.assert_not_awaited()


def test_duplicate_and_unexpected_parameters(endpoint):
    client, _, factory = endpoint
    query = [*RANGE.items(), ("channel", "voice"), ("channel", "text")]
    check_error(client.get(BASE, params=query, headers=AUTH), 400, "invalid_request")
    check_error(client.get(BASE + "/c1", params=RANGE, headers=AUTH), 400, "invalid_request")
    factory.assert_not_awaited()


def test_list_all_filters_and_detail_match_contract(endpoint, contract):
    client, store, factory = endpoint
    query = RANGE | {
        "origin": "console_test",
        "channel": "voice",
        "recordId": "c1",
        "agentId": "desk",
        "communityId": "billing",
        "revisionId": "r1",
        "toolId": "lookup",
        "outcome": "unresolved",
    }
    page = client.get(BASE, params=query, headers=AUTH)
    detail = client.get(BASE + "/c1", headers=AUTH)
    for response, suffix in [(page, ""), (detail, "/{id}")]:
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        response_validator(contract, suffix).validate(response.json())
    assert page.json() == {
        "items": [detail.json()],
        "continuationToken": None,
        "potentiallyIncomplete": False,
    }
    assert detail.json()["outcome"] == "unresolved"
    factory.assert_awaited_with("conversation-records")
    check_error(client.get(BASE + "/unknown", headers=AUTH), 404, "record_not_found")
    store.clock.advance(2_592_000)
    check_error(client.get(BASE + "/c1", headers=AUTH), 404, "record_not_found")
    assert client.get(BASE, params=RANGE, headers=AUTH).json()["items"] == []


@pytest.mark.parametrize(
    "prefer", ["turn-latency", "Turn-Latency", "respond-async, turn-latency ,wait=5"]
)
def test_latency_is_returned_only_when_asked_for(endpoint, contract, prefer):
    client, store, _ = endpoint
    timed = start(store, "timed")
    for wait_ms in (800, 900, 70_000):
        timed = timed.add_latency(Latency.of("audible", wait_ms, estimated=wait_ms == 900))
    asyncio.run(seed(store, timed))

    def read(path, params, **headers):
        response = client.get(path, params=params, headers=AUTH | headers)
        assert response.status_code == 200
        return response.json()

    reads = [("", RANGE), ("/timed", {}), ("/c1", {}), ("/live", {})]
    plain = [read(BASE + suffix, params) for suffix, params in reads]
    assert "latency" not in str(plain)
    others = [read(BASE + suffix, params, Prefer="respond-async") for suffix, params in reads]
    assert others == plain
    page, detail, older, live = [
        read(BASE + suffix, params, Prefer=prefer) for suffix, params in reads
    ]
    for suffix, result in (("", page), ("/{id}", detail), ("/{id}", older)):
        response_validator(contract, suffix).validate(result)
    assert live == plain[-1]
    assert {row["id"]: row for row in page["items"]} == {"timed": detail, "c1": older}
    # A record without timed turns has no zeros.
    assert older == plain[2] | {"latency": {"audible": None, "reply": None}}
    waits = detail["latency"]["audible"]
    assert detail == plain[1] | {"latency": {"audible": waits, "reply": None}}
    assert (waits["turns"], waits["estimated"], waits["p95Ms"]) == (3, 1, 60_000)
    assert waits["p50Ms"] == pytest.approx(900, rel=0.1)


def test_the_voice_is_returned_only_when_asked_for(endpoint, contract):
    client, store, _ = endpoint
    spoken = start(store, "spoken").model_copy(update={"voice": "nuri"})
    asyncio.run(seed(store, spoken))
    reads = [("", RANGE), ("/{id}", {}), ("/live", {}), ("/aggregates", RANGE | {"bucket": "day"})]

    def read(prefer):
        headers = AUTH | ({"Prefer": prefer} if prefer else {})
        answers = []
        for suffix, params in reads:
            path = BASE + suffix.format(id="spoken")
            response = client.get(path, params=params, headers=headers)
            assert response.status_code == 200
            response_validator(contract, suffix).validate(response.json())
            answers.append(response.json())
        return answers

    plain = read(None)
    assert "voice" not in plain[1] and read("respond-async") == plain
    page, detail, live, totals = read("Call-Voice")
    assert detail == plain[1] | {"voice": "nuri"}
    # An older record has no voice, and neither the live list nor the totals have one.
    older = next(row for row in plain[0]["items"] if row["id"] == "c1")
    assert {row["id"]: row for row in page["items"]} == {"spoken": detail, "c1": older}
    assert [live, totals] == plain[2:]
    timed = read("turn-latency")
    _, both, _, _ = read("turn-latency, call-voice")
    assert "voice" not in timed[1] and both == timed[1] | {"voice": "nuri"}


@pytest.mark.parametrize("on", [True, False])
def test_a_summary_is_returned_only_when_asked_for_and_switched_on(contract, on):
    store = RecordStore()
    now = store.clock.utc_now
    for key, summary in (("summed", SUMMARY), ("plain", None)):
        ended = start(store, key).finish(now(), "stopped", Facts())
        asyncio.run(seed(store, ended.model_copy(update={"summary": summary})))
    repository = RecordRepository(container=store.replica("reader"), utc_now=now)
    app = FastAPI()
    app.include_router(
        records.create_router(
            workload_identity=Workload(),
            repository=AsyncMock(return_value=repository),
            utc_now=now,
            summaries=on,
        )
    )
    client = TestClient(app, base_url="https://runtime.fixture.example")
    reads = [
        ("", RANGE),
        ("/summed", {}),
        ("/plain", {}),
        ("/live", {}),
        ("/aggregates", RANGE | {"bucket": "day"}),
    ]

    def read(prefer):
        headers = AUTH | ({"Prefer": prefer} if prefer else {})
        answers = []
        for suffix, params in reads:
            response = client.get(BASE + suffix, params=params, headers=headers)
            assert response.status_code == 200
            path = "/{id}" if suffix in ("/summed", "/plain") else suffix
            response_validator(contract, path).validate(response.json())
            answers.append(response.json())
        return answers

    unasked = read(None)
    assert "summary" not in str(unasked) and "Late invoice" not in str(unasked)
    assert "summary" not in str(read("turn-latency, call-voice"))
    asked = read("Conversation-Summary, call-voice")
    if not on:
        assert asked == unasked
        return
    page, summed, plain, live, totals = asked
    expected = {"reason": "Late invoice", "result": "Sent again.", "mood": "good"}
    assert summed == unasked[1] | {"summary": expected}
    assert {row["id"]: row for row in page["items"]} == {"summed": summed, "plain": plain}
    assert [plain, live, totals] == unasked[2:]


def test_the_other_entry_is_named_only_in_the_detail_and_only_when_asked_for(endpoint, contract):
    client, store, _ = endpoint
    asyncio.run(seed(store, start(store, "spoken").model_copy(update={"linked_id": "text-1"})))

    def read(path, prefer=None, **params):
        headers = AUTH | ({"Prefer": prefer} if prefer else {})
        response = client.get(BASE + path, params=params, headers=headers)
        assert response.status_code == 200
        response_validator(contract, "/{id}" if path else "").validate(response.json())
        return response.json()

    plain = read("/spoken")
    assert "linkedId" not in plain and read("/spoken", "call-voice") == plain
    assert read("/spoken", "Linked-Record") == plain | {"linkedId": "text-1"}
    assert read("/c1", "linked-record") == read("/c1")
    assert read("", "linked-record", **RANGE) == read("", **RANGE)


@pytest.mark.parametrize("path,params", [(BASE, RANGE), (BASE + "/c1", {})])
def test_store_failure_does_not_leak_or_return_partial_data(endpoint, path, params):
    client, _, factory = endpoint
    factory.side_effect = RuntimeError("private")
    check_error(client.get(path, params=params, headers=AUTH), 503, "records_unavailable")


@pytest.mark.parametrize("stage", ["auth", "store"])
def test_shared_read_deadline_cancels_pending_work(endpoint, monkeypatch, stage):
    client, _, factory = endpoint
    monkeypatch.setattr(records, "READ_SECONDS", 0.02)
    cancelled = []

    async def slow(*args):
        try:
            await asyncio.sleep(0.5)
            pytest.fail("read exceeded its budget")
        finally:
            cancelled.append(stage)

    if stage == "auth":
        monkeypatch.setattr(Workload, "require_runtime", slow)
    else:
        factory.side_effect = slow
    check_error(client.get(BASE, params=RANGE, headers=AUTH), 503, "records_unavailable")
    assert cancelled == [stage]


def test_four_shared_read_slots_and_disconnect_cleanup(endpoint):
    client, _, factory = endpoint

    async def exercise():
        occupied = asyncio.Event()
        release = asyncio.Event()
        disconnected = asyncio.Event()

        async def hold(name):
            if factory.await_count == 4:
                occupied.set()
            await release.wait()
            return factory.return_value

        factory.side_effect = hold
        transport = httpx.ASGITransport(app=client.app)
        async with httpx.AsyncClient(
            transport=transport, base_url=str(client.base_url), headers=AUTH
        ) as reader:
            reads = [asyncio.create_task(reader.get(BASE, params=RANGE)) for _ in range(4)]
            await asyncio.wait_for(occupied.wait(), 1)
            check_error(await reader.get(BASE + "/c1"), 503, "records_unavailable")
            assert factory.await_count == 4
            release.set()
            assert all(result.status_code == 200 for result in await asyncio.gather(*reads))

            async def pending(name):
                disconnected.set()
                await asyncio.Event().wait()

            async def receive():
                await disconnected.wait()
                return {"type": "http.disconnect"}

            factory.side_effect = pending
            scope = {
                "type": "http",
                "method": "GET",
                "scheme": "https",
                "server": ("runtime.fixture.example", 443),
                "path": BASE + "/c1",
                "query_string": b"",
                "headers": [(b"authorization", AUTH["Authorization"].encode())],
            }
            await asyncio.wait_for(client.app(scope, receive, AsyncMock()), 1)
            assert disconnected.is_set()
            factory.side_effect = None
            assert (await reader.get(BASE + "/c1")).status_code == 200

    client.portal.call(exercise)
