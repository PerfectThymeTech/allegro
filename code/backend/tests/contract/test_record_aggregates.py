"""Management aggregates across the entire committed range, not a list page."""

import asyncio
from datetime import datetime, timedelta

import pytest

from caller_runtime.domain.latency import Latency
from tests.contract.test_record_reads import check_error
from tests.contract.test_record_reads import endpoint as endpoint
from tests.contract.test_record_schema import BASE, START, response_validator
from tests.contract.test_record_schema import contract as contract
from tests.contract.test_status_endpoint import AUTH
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.integration.test_record_queries import call, move, seed, start
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import signed_test_permit as signed_test_permit

PATH = BASE + "/aggregates"
QUERY = {"from": START, "to": "2026-12-01T00:05:00Z", "bucket": "5m"}
EMPTY = {
    "total": 0,
    "byChannel": {},
    "switches": 0,
    "byOutcome": {},
    "byFirstCommunity": {},
    "interrupts": 0,
}
FIRST = EMPTY | {
    "total": 1,
    "byChannel": {"voice": 1},
    "byFirstCommunity": {"billing": 1},
    "byOutcome": {"unresolved": 1},
}


def read(client, *, headers=AUTH, **changes):
    response = client.get(PATH, headers=headers, params=QUERY | changes)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    return response.json()


@pytest.mark.parametrize(
    "bucket,days,count", [("5m", 1, 289), ("hour", 31, 745), ("day", 366, 367)]
)
def test_maximum_unaligned_span_and_overflow(endpoint, bucket, days, count):
    client, _, _ = endpoint
    lower = datetime.fromisoformat(START) + timedelta(seconds=1)
    upper = lower + timedelta(days=days)
    params = {
        "from": lower.isoformat().replace("+00:00", "Z"),
        "to": upper.isoformat().replace("+00:00", "Z"),
        "bucket": bucket,
    }
    result = read(client, **params)
    assert len(result["buckets"]) == count
    assert all(row["counts"] == EMPTY for row in result["buckets"])
    params["to"] = (upper + timedelta(seconds=1)).isoformat().replace("+00:00", "Z")
    check_error(client.get(PATH, params=params, headers=AUTH), 400, "invalid_request")


def test_utc_edges_empty_buckets_all_pages_and_effective_outcomes(endpoint, contract):
    client, store, _ = endpoint
    asyncio.run(
        seed(
            store,
            start(store, "outside", offset=-2),
            start(store, "lower", offset=-1, channel="text", origin="production"),
            *(start(store, f"late{i}", offset=600) for i in range(101)),
            start(store, "upper", offset=601),
        )
    )
    result = read(client, **{"from": "2026-11-30T23:59:59Z", "to": "2026-12-01T00:10:01Z"})
    response_validator(contract, "/aggregates").validate(result)
    assert result["bucket"] == "5m" and result["potentiallyIncomplete"] is False
    assert [datetime.fromisoformat(row["start"]) for row in result["buckets"]] == [
        datetime.fromisoformat(START) + timedelta(minutes=i) for i in (-5, 0, 5, 10)
    ]
    assert [row["counts"] for row in result["buckets"]] == [
        EMPTY | {"total": 1, "byChannel": {"text": 1}},
        FIRST,
        EMPTY,
        EMPTY | {"total": 101, "byChannel": {"voice": 101}},
    ]
    assert result["totals"] == FIRST | {"total": 103, "byChannel": {"text": 1, "voice": 102}}
    store.clock.advance(30)
    assert read(client, **{"from": "2026-11-30T23:59:59Z"}, outcome="error")["totals"] == EMPTY | {
        "total": 1,
        "byChannel": {"text": 1},
        "byOutcome": {"error": 1},
    }
    store.clock.advance(2_592_000)
    assert read(client, to="2026-12-01T00:10:01Z")["totals"] == EMPTY


def test_intersect_filters_and_warn_only_for_possible_omissions(endpoint):
    client, store, _ = endpoint
    row = start(store, "truncated", origin="production")
    for _ in range(257):
        row = row.add_interrupt(0)
    asyncio.run(seed(store, row.add_tool(call("lost")).add_handover(move("other", "sales"))))
    filters = {
        "recordId": "c1",
        "channel": "voice",
        "origin": "console_test",
        "outcome": "unresolved",
        "agentId": "desk",
        "communityId": "billing",
        "revisionId": "r1",
        "toolId": "lookup",
    }
    assert read(client, **filters)["totals"] == FIRST
    for key in filters:
        other = {"channel": "text", "origin": "production", "outcome": "advisor"}.get(key, "no")
        result = read(client, **(filters | {key: other}))
        assert result["totals"] == EMPTY and not result["potentiallyIncomplete"]
    result = read(client, toolId="lost")
    assert result["totals"] == EMPTY and result["potentiallyIncomplete"] is True
    assert read(client, toolId="lookup")["potentiallyIncomplete"] is True
    assert not read(client, toolId="lost", outcome="unresolved")["potentiallyIncomplete"]
    result = read(client)
    assert result["potentiallyIncomplete"] is False
    assert (
        result["totals"]
        == result["buckets"][0]["counts"]
        == FIRST
        | {
            "total": 2,
            "byChannel": {"voice": 2},
            "byFirstCommunity": {"billing": 1, "sales": 1},
            "interrupts": 257,
        }
    )


def test_latency_is_added_to_every_bucket_and_the_totals_on_request(endpoint, contract):
    client, store, _ = endpoint
    row = start(store, "timed", offset=300)
    for wait_ms in (800, 900, 5000):
        row = row.add_latency(Latency.of("audible", wait_ms, estimated=False))
    asyncio.run(seed(store, row))
    period = {"to": "2026-12-01T00:10:00Z"}
    plain = read(client, **period)
    result = read(client, headers=AUTH | {"Prefer": "turn-latency"}, **period)
    response_validator(contract, "/aggregates").validate(result)
    none = {"audible": None, "reply": None}
    older, timed = (bucket["counts"].pop("latency") for bucket in result["buckets"])
    assert older == none and timed == result["totals"].pop("latency")
    assert timed["reply"] is None and timed["audible"]["turns"] == 3
    assert timed["audible"].keys() == {"turns", "estimated", "p50Ms", "p95Ms", "p99Ms"}
    # Everything else stays as it is without the header.
    assert result == plain


def test_aggregate_authorization_and_query_validation_precede_storage(endpoint):
    client, _, factory = endpoint
    for headers in ({}, {"Authorization": "Bearer " + "other-role"}):
        check_error(client.get(PATH, headers=headers), 401, "unauthorized")
    check_error(client.get("http://runtime.fixture.example" + PATH, headers=AUTH), 403, "forbidden")
    for params in (
        {"from": START, "to": QUERY["to"]},
        QUERY | {"bucket": "minute"},
        QUERY | {"pageSize": "1"},
        QUERY | {"continuationToken": "token"},
        QUERY | {"to": START},
        QUERY | {"agentId": "."},
        [*QUERY.items(), ("bucket", "hour")],
    ):
        check_error(client.get(PATH, headers=AUTH, params=params), 400, "invalid_request")
    factory.assert_not_awaited()


def test_late_store_failure_does_not_release_partial_totals(endpoint, monkeypatch):
    client, _, factory = endpoint
    replica = factory.return_value
    query = replica.query_items

    async def fail_after_rows(*args, **kwargs):
        async for row in query(*args, **kwargs):
            yield row
        raise RuntimeError("private")

    monkeypatch.setattr(replica, "query_items", fail_after_rows)
    check_error(client.get(PATH, headers=AUTH, params=QUERY), 503, "records_unavailable")
