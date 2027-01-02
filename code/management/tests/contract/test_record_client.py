"""The management process reads only the published, content-free runtime contract."""

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest
from jsonschema import Draft202012Validator

from management_app.adapters import record_client
from tests.contract.test_status_api import Credential

AUDIENCE = "11111111-2222-4333-8444-555555555555"
ENDPOINT = "https://runtime.fixture.example"
PATH = "/v1/conversation-records"
QUERY = {"from": "2026-12-01T00:00:00Z", "to": "2026-12-02T00:00:00Z"}
REVISION = {"id": "r1", "number": 1}
RECORD = {
    "schemaVersion": "1.0.0",
    "id": "c1",
    "channels": ["voice"],
    "status": "ended",
    "startedAt": QUERY["from"],
    "endedAt": QUERY["to"],
    "lastCheckpointAt": QUERY["from"],
    "origin": "production",
    "revision": REVISION,
    "revisionsUsed": [REVISION],
    "entryAgentId": "welcome",
    "currentAgentId": "desk",
    "currentCommunityId": "billing",
    "firstCommunityId": "billing",
    "handovers": [],
    "toolCalls": [],
    "interruptOffsetsMs": [],
    "switches": [],
    "handoverCount": 0,
    "toolCallCount": 0,
    "interruptCount": 0,
    "switchCount": 0,
    "truncated": False,
    "lengthSeconds": 86400,
    "endReason": "time_limit",
    "outcome": "unresolved",
}
ENDED = {"endedAt", "lengthSeconds", "endReason", "outcome"}
PAGE = {"items": [RECORD], "continuationToken": None, "potentiallyIncomplete": True}
LIVE = {
    "id": "c1",
    "startedAt": QUERY["from"],
    "channels": ["voice"],
    "currentAgentId": "desk",
    "currentCommunityId": "billing",
    "elapsedSeconds": 2.125,
}
AGGREGATE_QUERY = QUERY | {"bucket": "day", "agentId": "desk"}
COUNTS = {
    "total": 2,
    "byChannel": {"voice": 1, "text": 1},
    "switches": 0,
    "byOutcome": {"unresolved": 1},
    "byFirstCommunity": {"billing": 1},
    "interrupts": 3,
}
BUCKET = {"start": QUERY["from"], "counts": COUNTS}
AGGREGATES = {
    "bucket": "day",
    "buckets": [BUCKET],
    "totals": COUNTS,
    "potentiallyIncomplete": True,
}


def client(handler, endpoint=ENDPOINT, credential=None):
    return record_client.RecordClient(
        endpoint=endpoint,
        approved_hosts=frozenset({"runtime.fixture.example"}),
        audience=AUDIENCE,
        credential=credential or Credential(),
        transport=httpx.MockTransport(handler),
    )


def test_bearer_only_reads_match_published_schema():
    seen = []
    credential = Credential()

    def respond(request):
        seen.append(request)
        if request.url.path == PATH + "/aggregates":
            return httpx.Response(200, json=AGGREGATES)
        return httpx.Response(200, json=PAGE if request.url.path == PATH else RECORD)

    reader = client(respond, credential=credential)
    contract = json.loads(
        (
            Path(__file__).resolve().parents[3] / "contracts/conversation-records.openapi.json"
        ).read_bytes()
    )
    for name, result, expected in [
        ("Page", asyncio.run(reader.list_records(QUERY)), PAGE),
        ("Record", asyncio.run(reader.detail("c1")), RECORD),
        ("Aggregates", asyncio.run(reader.aggregates(AGGREGATE_QUERY)), AGGREGATES),
    ]:
        assert result == expected
        Draft202012Validator(
            {
                "$ref": f"#/components/schemas/{name}",
                "components": contract["components"],
            }
        ).validate(result)
    assert credential.scopes == [(f"api://{AUDIENCE}/.default",)] * 3
    assert str(seen[0].url) == str(httpx.URL(ENDPOINT + PATH, params=QUERY))
    assert str(seen[1].url) == ENDPOINT + PATH + "/c1"
    assert seen[2].url == httpx.URL(ENDPOINT + PATH + "/aggregates", params=AGGREGATE_QUERY)
    for request in seen:
        assert request.method == "GET" and not request.content
        assert request.headers["authorization"].split() == ["Bearer", "workload-token"]
        assert "cookie" not in request.headers and "x-test-permit" not in request.headers
        assert request.headers["prefer"] == "turn-latency, call-voice, linked-record"


# The records and totals above have no latency, as from a runtime before 1.1.0.
TURNS = {"turns": 12, "estimated": 1, "p50Ms": 1314, "p95Ms": 2676}
TIMED = RECORD | {"latency": {"audible": TURNS, "reply": None}}
TOTALS = COUNTS | {"latency": {"audible": None, "reply": TURNS | {"p99Ms": 5449}}}


def test_latency_of_records_lists_and_totals_is_returned_unchanged():
    page = PAGE | {"items": [TIMED, RECORD]}
    totals = AGGREGATES | {"buckets": [BUCKET | {"counts": TOTALS}], "totals": TOTALS}
    bodies = {PATH: page, PATH + "/c1": TIMED, PATH + "/aggregates": totals}
    reader = client(lambda request: httpx.Response(200, json=bodies[request.url.path]))
    assert asyncio.run(reader.list_records(QUERY)) == page
    assert asyncio.run(reader.detail("c1")) == TIMED
    assert asyncio.run(reader.aggregates(AGGREGATE_QUERY)) == totals


@pytest.mark.parametrize(
    "latency",
    [
        None,
        {"audible": TURNS},
        {"audible": TURNS, "reply": None, "steps": 1},
        {"audible": TURNS | {"turns": 0, "estimated": 0}, "reply": None},
        {"audible": TURNS | {"estimated": 13}, "reply": None},
        {"audible": TURNS | {"p95Ms": 60_001}, "reply": None},
        {"audible": TURNS | {"p50Ms": 1314.5}, "reply": None},
        {"audible": TURNS | {"p99Ms": 5449}, "reply": None},
    ],
)
def test_latency_that_breaks_the_contract_fails_the_read(latency):
    reader = client(lambda _: httpx.Response(200, json=RECORD | {"latency": latency}))
    with pytest.raises(ValueError, match=r"^invalid_record_response$"):
        asyncio.run(reader.detail("c1"))
    # Totals need p99.
    totals = COUNTS | {"latency": {"audible": TURNS, "reply": None}}
    reader = client(lambda _: httpx.Response(200, json=AGGREGATES | {"totals": totals}))
    with pytest.raises(ValueError, match=r"^invalid_record_response$"):
        asyncio.run(reader.aggregates(AGGREGATE_QUERY))


def test_the_voice_of_a_call_is_returned_and_checked():
    def detail(**changes):
        reader = client(lambda _: httpx.Response(200, json=RECORD | changes))
        return asyncio.run(reader.detail("c1"))

    assert detail(voice="nuri") == RECORD | {"voice": "nuri"}
    no_model = {"endReason": "service_unavailable"}
    assert detail(**no_model) == RECORD | no_model
    text = {
        "channels": ["text"],
        "endReason": "idle",
        "lastReplyAt": None,
        "failedTurns": [],
        "failedTurnCount": 0,
        "reopenOffsetsMs": [],
        "reopenCount": 0,
    }
    assert detail(**text) == RECORD | text
    assert detail(**text | no_model) == RECORD | text | no_model
    for broken in ({"voice": None}, {"voice": "Nuri"}, text | {"voice": "nuri"}):
        with pytest.raises(ValueError, match=r"^invalid_record_response$"):
            detail(**broken)


SUMMARY = {
    "reason": "Invoice charged twice",
    "result": "The second charge is refunded.",
    "nextStep": "The refund arrives in … days.",
    "openQuestion": "Why was it charged twice?",
    "mood": "not_clear",
}


def test_summaries_are_requested_only_on_demand_and_checked():
    asked = []

    def reader(answer):
        def respond(request):
            asked.append(request.headers["prefer"])
            return httpx.Response(200, json=answer)

        return client(respond)

    short = {key: SUMMARY[key] for key in ("reason", "result", "mood")}
    for summary in (SUMMARY, short):
        record = RECORD | {"summary": summary}
        assert asyncio.run(reader(record).detail("c1", summaries=True)) == record
        page = PAGE | {"items": [record]}
        assert asyncio.run(reader(page).list_records(QUERY, summaries=True)) == page
    assert set(asked) == {"turn-latency, call-voice, linked-record, conversation-summary"}
    asked.clear()
    asyncio.run(reader(RECORD).detail("c1"))
    asyncio.run(reader(PAGE).list_records(QUERY))
    asyncio.run(reader(AGGREGATES).aggregates(AGGREGATE_QUERY))
    assert set(asked) == {"turn-latency, call-voice, linked-record"}

    running = {key: RECORD[key] for key in RECORD if key not in ENDED} | {"status": "active"}
    assert asyncio.run(reader(running).detail("c1")) == running
    for broken in (
        RECORD | {"summary": None},
        running | {"summary": SUMMARY},
        RECORD | {"summary": SUMMARY | {"reason": "More words than the five allowed"}},
        RECORD | {"summary": SUMMARY | {"reason": "x" * 61}},
        RECORD | {"summary": SUMMARY | {"result": "Order 7 is late."}},
        RECORD | {"summary": SUMMARY | {"result": "x" * 161}},
        RECORD | {"summary": SUMMARY | {"nextStep": None}},
        RECORD | {"summary": SUMMARY | {"openQuestion": ""}},
        RECORD | {"summary": SUMMARY | {"mood": "angry"}},
        RECORD | {"summary": SUMMARY | {"transcript": "private"}},
        RECORD | {"summary": {"reason": "Invoice charged twice"}},
    ):
        with pytest.raises(ValueError, match=r"^invalid_record_response$"):
            asyncio.run(reader(broken).detail("c1", summaries=True))


def test_the_other_entry_of_a_switch_is_returned_and_checked():
    def detail(**changes):
        reader = client(lambda _: httpx.Response(200, json=RECORD | changes))
        return asyncio.run(reader.detail("c1"))

    assert detail(linkedId="c2") == RECORD | {"linkedId": "c2"}
    assert "linkedId" not in detail()
    for broken in (None, "", "c/2", 2):
        with pytest.raises(ValueError, match=r"^invalid_record_response$"):
            detail(linkedId=broken)


@pytest.mark.parametrize("count", [0, 105])
def test_live_returns_every_position_without_a_range_or_cursor(count):
    seen = []
    credential = Credential()
    rows = [
        LIVE
        | {"id": f"c{i}"}
        | ({"channels": ["text"], "currentCommunityId": None, "elapsedSeconds": 0} if i % 2 else {})
        for i in range(count)
    ]
    reader = client(
        lambda request: seen.append(request) or httpx.Response(200, json=rows),
        credential=credential,
    )
    result = asyncio.run(reader.live())
    assert result == rows
    [request] = seen
    assert request.method == "GET" and str(request.url) == ENDPOINT + PATH + "/live"
    assert request.headers["authorization"].split() == ["Bearer", "workload-token"]
    assert credential.scopes == [(f"api://{AUDIENCE}/.default",)]
    contract = json.loads(
        (
            Path(__file__).resolve().parents[3] / "contracts/conversation-records.openapi.json"
        ).read_bytes()
    )
    response = contract["paths"][PATH + "/live"]["get"]["responses"]["200"]
    schema = response["content"]["application/json"]["schema"]
    Draft202012Validator({**schema, "components": contract["components"]}).validate(result)


@pytest.mark.parametrize(
    "body",
    [
        None,
        PAGE,
        LIVE,
        [LIVE, None],
        [RECORD],
        *[[{k: v for k, v in LIVE.items() if k != omitted}] for omitted in LIVE],
        *[
            [LIVE, LIVE | change]
            for change in (
                {"id": "../other"},
                {"currentAgentId": ""},
                {"currentCommunityId": "invalid.id"},
                {"channels": []},
                {"channels": ["text", "voice"]},
                {"channels": ["phone"]},
                {"startedAt": "not-a-timeZ"},
                {"elapsedSeconds": True},
                {"elapsedSeconds": -1},
                {"elapsedSeconds": "2"},
                {"transcript": "sentinel-private"},
            )
        ],
    ],
)
def test_live_rejects_the_entire_invalid_response(body):
    with pytest.raises(ValueError, match="invalid_record_response"):
        asyncio.run(
            client(
                lambda _: httpx.Response(
                    200, content=json.dumps(body), headers={"Content-Type": "application/json"}
                )
            ).live()
        )


@pytest.mark.parametrize(
    "status,code",
    [
        (400, "invalid_request"),
        (401, "unauthorized"),
        (403, "forbidden"),
        (404, "record_not_found"),
        (503, "records_unavailable"),
        (503, "records_off"),
    ],
)
def test_live_errors_are_fixed_and_never_mean_a_missing_conversation(status, code):
    reader = client(lambda _: httpx.Response(status, json={"error": {"code": code}}))
    with pytest.raises(record_client.RecordReadError) as failure:
        asyncio.run(reader.live())
    assert failure.value.args == ("records_unavailable" if status == 404 else code,)


def test_active_text_fields_are_required_and_nullable_reply_is_preserved():
    text = {
        k: v
        for k, v in RECORD.items()
        if k not in {"endedAt", "lengthSeconds", "endReason", "outcome"}
    }
    text.update(
        status="active",
        channels=["text"],
        failedTurns=[],
        reopenOffsetsMs=[],
        failedTurnCount=0,
        reopenCount=0,
        lastReplyAt=None,
    )
    reader = client(lambda _: httpx.Response(200, json=text))
    assert asyncio.run(reader.detail("c1")) == text
    del text["lastReplyAt"]
    with pytest.raises(ValueError, match="invalid_record_response"):
        asyncio.run(reader.detail("c1"))


def test_only_list_parameters_can_be_forwarded():
    credential = Credential()
    with pytest.raises(ValueError):
        asyncio.run(client(None, credential=credential).list_records(QUERY | {"prompt": "private"}))
    assert not credential.scopes


@pytest.mark.parametrize(
    "params",
    [QUERY, AGGREGATE_QUERY | {"pageSize": "10"}, AGGREGATE_QUERY | {"continuationToken": "abc"}],
)
def test_aggregates_require_a_bucket_and_do_not_forward_paging(params):
    credential = Credential()
    with pytest.raises(ValueError, match="invalid_record_query"):
        asyncio.run(client(None, credential=credential).aggregates(params))
    assert not credential.scopes


@pytest.mark.parametrize(
    "body",
    [
        {k: v for k, v in AGGREGATES.items() if k != "potentiallyIncomplete"},
        AGGREGATES | {"potentiallyIncomplete": 1},
        AGGREGATES | {"bucket": "hour"},
        AGGREGATES | {"buckets": [BUCKET] * 746},
        AGGREGATES | {"buckets": [BUCKET | {"start": "not-a-timeZ"}]},
        AGGREGATES | {"buckets": [BUCKET | {"counts": COUNTS | {"total": False}}]},
        AGGREGATES | {"totals": COUNTS | {"interrupts": -1}},
        AGGREGATES | {"totals": COUNTS | {"byOutcome": {"unknown": 1}}},
        AGGREGATES | {"totals": COUNTS | {"byChannel": {"sms": 1}}},
        AGGREGATES | {"totals": COUNTS | {"byFirstCommunity": {"bad.id": 1}}},
        AGGREGATES | {"totals": COUNTS | {"byOutcome": {"resolved": "1"}}},
        AGGREGATES | {"totals": COUNTS | {"p95": 100}},
        AGGREGATES | {"items": [RECORD]},
    ],
)
def test_aggregate_responses_are_closed_and_match_the_requested_bucket(body):
    with pytest.raises(ValueError, match="invalid_record_response"):
        asyncio.run(client(lambda _: httpx.Response(200, json=body)).aggregates(AGGREGATE_QUERY))


@pytest.mark.parametrize(
    "status,code",
    [
        (400, "invalid_request"),
        (401, "unauthorized"),
        (403, "forbidden"),
        (503, "records_unavailable"),
        (503, "records_off"),
    ],
)
def test_aggregate_errors_are_fixed(status, code):
    reader = client(lambda _: httpx.Response(status, json={"error": {"code": code}}))
    with pytest.raises(record_client.RecordReadError) as failure:
        asyncio.run(reader.aggregates(AGGREGATE_QUERY))
    assert failure.value.args == (code,)


def test_missing_aggregate_route_is_not_a_missing_conversation():
    response = httpx.Response(404, json={"error": {"code": "record_not_found"}})
    with pytest.raises(record_client.RecordReadError, match="records_unavailable"):
        asyncio.run(client(lambda _: response).aggregates(AGGREGATE_QUERY))


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://runtime.fixture.example",
        "https://elsewhere.example",
        ENDPOINT + "/other",
        ENDPOINT + ":444",
        ENDPOINT + "?q=1",
        "https://name@runtime.fixture.example",
    ],
)
def test_only_the_configured_https_origin_is_trusted(endpoint):
    with pytest.raises(ValueError):
        client(None, endpoint)


@pytest.mark.parametrize("identifier", ["../status", "a?b", "model:text", "", "live", "aggregates"])
def test_detail_cannot_change_the_destination(identifier):
    credential = Credential()
    with pytest.raises(ValueError):
        asyncio.run(client(None, credential=credential).detail(identifier))
    assert not credential.scopes


@pytest.mark.parametrize(
    "body",
    [
        {"items": [], "continuationToken": None},
        PAGE | {"potentiallyIncomplete": 1},
        PAGE | {"continuationToken": "../"},
        PAGE | {"items": [RECORD] * 101},
        PAGE | {"items": [RECORD | {"outcome": "other"}]},
    ],
)
def test_page_is_closed_and_requires_a_real_boolean(body):
    with pytest.raises(ValueError):
        asyncio.run(client(lambda _: httpx.Response(200, json=body)).list_records(QUERY))


@pytest.mark.parametrize(
    "change",
    [
        {"transcript": "private"},
        {"outcome": "success"},
        {"status": "active"},
        {"id": "other"},
        {"startedAt": "not-a-timeZ"},
        {"switchCount": False},
        {"revision": REVISION | {"prompt": "private"}},
        {"toolCalls": [{"inputs": {}}]},
        {"failedTurns": []},
        {"runId": "run"},
    ],
)
def test_detail_rejects_extra_fields_wrong_identity_and_invalid_values(change):
    with pytest.raises(ValueError, match="invalid_record_response"):
        asyncio.run(client(lambda _: httpx.Response(200, json=RECORD | change)).detail("c1"))


@pytest.mark.parametrize(
    "status,code",
    [
        (400, "invalid_request"),
        (401, "unauthorized"),
        (403, "forbidden"),
        (404, "record_not_found"),
        (503, "records_unavailable"),
        (503, "records_off"),
    ],
)
def test_fixed_error_codes(status, code):
    response = httpx.Response(status, json={"error": {"code": code}})
    with pytest.raises(record_client.RecordReadError) as failure:
        asyncio.run(client(lambda _: response).detail("c1"))
    assert failure.value.args == (code,)


@pytest.mark.parametrize("status", [403, 404, 500])
def test_records_off_is_only_accepted_with_503(status):
    response = httpx.Response(status, json={"error": {"code": "records_off"}})
    with pytest.raises(record_client.RecordReadError) as failure:
        asyncio.run(client(lambda _: response).detail("c1"))
    assert failure.value.args == ("records_unavailable",)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(302, headers={"Location": "https://elsewhere.example"}),
        httpx.Response(503, json={"error": {"code": "private"}}),
        httpx.Response(
            200,
            content=b" " * (4 * 1024 * 1024) + json.dumps(RECORD).encode(),
            headers={"Content-Type": "application/json"},
        ),
        httpx.Response(
            200,
            content=b'{"id":"other",' + json.dumps(RECORD).encode()[1:],
            headers={"Content-Type": "application/json"},
        ),
    ],
)
def test_redirects_unknown_errors_oversize_and_duplicate_keys_fail_closed(response):
    seen = []
    with pytest.raises((ValueError, record_client.RecordReadError)) as failure:
        asyncio.run(client(lambda request: seen.append(request) or response).detail("c1"))
    assert "private" not in str(failure.value) and len(seen) == 1


@pytest.mark.parametrize("slow", ["credential", "transport"])
def test_one_deadline_covers_token_and_transport(monkeypatch, slow):
    monkeypatch.setattr(record_client, "READ_SECONDS", 0.02)
    credential = Credential()

    async def wait(*args):
        await asyncio.sleep(0.2)
        pytest.fail("deadline not enforced")

    if slow == "credential":
        credential.get_token = AsyncMock(side_effect=wait)
    with pytest.raises(record_client.RecordReadError, match="records_unavailable"):
        asyncio.run(client(wait, credential=credential).detail("c1"))
