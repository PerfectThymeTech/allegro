"""Management reads through the composed runtime, without starting a conversation."""

import asyncio
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from caller_runtime.adapters.record_repository import RecordRepository
from caller_runtime.domain.records import Facts, Handover, Record, Revision, ToolCall
from tests.contract.test_record_schema import BASE, START, response_validator
from tests.contract.test_record_schema import contract as contract
from tests.contract.test_route_inventory import runtime
from tests.contract.test_status_endpoint import AUTH, Workload
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.record_doubles import RecordStore
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import signed_test_permit as signed_test_permit

RANGE = {"from": START, "to": "2027-01-01T00:00:00Z"}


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


@pytest.mark.parametrize("path", [BASE, BASE + "/invalid.id"])
def test_auth_precedes_parsing_and_store_access(endpoint, path):
    client, _, factory = endpoint
    for headers in ({}, {"Authorization": "******"}):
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


@pytest.mark.parametrize("path,params", [(BASE, RANGE), (BASE + "/c1", {})])
def test_store_failure_does_not_leak_or_return_partial_data(endpoint, path, params):
    client, _, factory = endpoint
    factory.side_effect = RuntimeError("private")
    check_error(client.get(path, params=params, headers=AUTH), 503, "records_unavailable")
