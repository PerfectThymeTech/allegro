"""The published record reads must match the approved, metadata-only OpenAPI source."""

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[4]
NAME = "conversation-records.openapi.json"
SOURCE = ROOT / "specs/736-conversation-summary/contracts" / NAME
PUBLISHED = ROOT / "code/contracts" / NAME
BASE = "/v1/conversation-records"


def check_references(node, components):
    if isinstance(node, list):
        for child in node:
            check_references(child, components)
    elif isinstance(node, dict):
        if "$ref" in node:
            root, section, group, name = node["$ref"].split("/")
            assert (root, section) == ("#", "components")
            assert name in components[group]
        for child in node.values():
            check_references(child, components)


@pytest.fixture(scope="module")
def contract():
    document = json.loads(SOURCE.read_bytes())
    check_references(document, document["components"])
    for schema in document["components"]["schemas"].values():
        Draft202012Validator.check_schema(schema)
    return document


def test_published_contract_matches_approved_source():
    assert PUBLISHED.read_bytes() == SOURCE.read_bytes()


def test_versioned_workload_reads_are_not_an_audit_trail(contract):
    assert contract["openapi"] == "3.1.0"
    assert contract["info"]["version"] == "1.6.0"
    assert "never an audit trail" in contract["info"]["description"]
    assert contract["security"] == [{"managementWorkload": []}]
    assert contract["components"]["securitySchemes"]["managementWorkload"]["scheme"] == "bearer"
    assert set(contract["paths"]) == {BASE, BASE + "/{id}", BASE + "/aggregates", BASE + "/live"}
    for operations in contract["paths"].values():
        assert set(operations) == {"get"}
        assert operations["get"].get("security", contract["security"]) == contract["security"]
        assert {"200", "400", "401", "403", "503"} <= operations["get"]["responses"].keys()


def test_503_tells_a_missing_store_from_one_that_cannot_be_read(contract):
    for operations in contract["paths"].values():
        assert operations["get"]["responses"]["503"] == {
            "$ref": "#/components/responses/Unavailable"
        }
    schema = contract["components"]["responses"]["Unavailable"]["content"]["application/json"]
    validator = Draft202012Validator({**schema["schema"], "components": contract["components"]})
    codes = contract["components"]["schemas"]["Error"]["properties"]["error"]["properties"]
    allowed = [
        code for code in codes["code"]["enum"] if validator.is_valid({"error": {"code": code}})
    ]
    assert allowed == ["records_unavailable", "records_off"]


def response_validator(contract, suffix):
    response = contract["paths"][BASE + suffix]["get"]["responses"]["200"]
    schema = response["content"]["application/json"]["schema"]
    return Draft202012Validator({**schema, "components": contract["components"]})


START = "2026-12-01T00:00:00Z"
POSITION = {
    "id": "c1",
    "startedAt": START,
    "channels": ["voice"],
    "currentAgentId": "welcome",
    "currentCommunityId": None,
}
REVISION = {"id": "r1", "number": 1}
TOOL = {
    "toolId": "billing",
    "actionName": "lookup",
    "offsetMs": 10,
    "durationMs": 5,
    "outcome": "ok",
}
VOICE = {
    **POSITION,
    "schemaVersion": "1.0.0",
    "status": "ended",
    "origin": "console_test",
    "entryAgentId": "welcome",
    "firstCommunityId": None,
    "revision": REVISION,
    "revisionsUsed": [REVISION],
    "lastCheckpointAt": START,
    "handovers": [],
    "toolCalls": [TOOL],
    "interruptOffsetsMs": [],
    "switches": [],
    "handoverCount": 0,
    "toolCallCount": 1,
    "interruptCount": 0,
    "switchCount": 0,
    "truncated": False,
    "endedAt": "2026-12-01T00:00:01Z",
    "lengthSeconds": 1,
    "endReason": "stopped",
    "outcome": "caller_left",
}


def test_record_rejects_content_identity_and_audit_fields(contract):
    detail = response_validator(contract, "/{id}")
    detail.validate(VOICE)
    for field in ("transcript", "audio", "prompt", "actorId", "permit", "ttl", "audit"):
        assert not detail.is_valid({**VOICE, field: "forbidden"})
    for field in ("arguments", "result", "confirmation", "actorId"):
        assert not detail.is_valid({**VOICE, "toolCalls": [{**TOOL, field: "forbidden"}]})
    refusal = {
        "fromAgentId": "welcome",
        "toAgentId": "billing",
        "communityId": "accounts",
        "path": "direct",
        "result": "refused_graph",
        "offsetMs": 20,
    }
    refused = {**VOICE, "handovers": [refusal], "handoverCount": 1}
    detail.validate(refused)
    assert not detail.is_valid({**refused, "handovers": [{**refusal, "prompt": "forbidden"}]})
    assert not detail.is_valid({**VOICE, "revision": {**REVISION, "createdBy": "forbidden"}})
    assert not detail.is_valid({**VOICE, "runId": "run-1"})
    assert not detail.is_valid({**VOICE, "status": "active"})
    assert not detail.is_valid({**VOICE, "failedTurns": []})


def test_latency_is_optional_and_a_kind_without_turns_is_null(contract):
    turns = {"turns": 2, "estimated": 1, "p50Ms": 1314, "p95Ms": 2676}
    detail = response_validator(contract, "/{id}")
    detail.validate({**VOICE, "latency": {"audible": turns, "reply": None}})
    for broken in (
        {"audible": turns},
        {"audible": {**turns, "turns": 0}, "reply": None},
        {"audible": {**turns, "p99Ms": 5449}, "reply": None},
        {"audible": {**turns, "p95Ms": 60001}, "reply": None},
        {"audible": turns, "reply": None, "steps": 1},
    ):
        assert not detail.is_valid({**VOICE, "latency": broken})


def test_the_voice_is_optional_and_only_an_id(contract):
    detail = response_validator(contract, "/{id}")
    detail.validate({**VOICE, "voice": "nuri"})
    for broken in (None, "", "Nuri", "x" * 65):
        assert not detail.is_valid({**VOICE, "voice": broken})


def test_the_summary_is_optional_closed_and_only_in_ended_records(contract):
    summary = {"reason": "Invoice … charged twice", "result": "Sent again.", "mood": "not_clear"}
    full = summary | {"nextStep": "A refund follows.", "openQuestion": "When does it arrive?"}
    detail = response_validator(contract, "/{id}")
    for valid in (summary, full, summary | {"reason": "x" * 60, "result": "x" * 160}):
        detail.validate({**VOICE, "summary": valid})
    for broken in (
        {"reason": "one two three four five six"},
        {"reason": "x" * 61},
        {"reason": "Invoice 12"},
        {"result": "x" * 161},
        {"result": "two\nlines"},
        {"nextStep": None},
        {"openQuestion": ""},
        {"mood": "angry"},
        {"name": "forbidden"},
    ):
        assert not detail.is_valid({**VOICE, "summary": full | broken})
    for missing in summary:
        rest = {key: value for key, value in summary.items() if key != missing}
        assert not detail.is_valid({**VOICE, "summary": rest})
    ended = ("endedAt", "lengthSeconds", "endReason", "outcome")
    active = {k: v for k, v in VOICE.items() if k not in ended} | {"status": "active"}
    detail.validate(active)
    assert not detail.is_valid({**active, "summary": summary})


def test_text_and_live_projections_are_closed(contract):
    text = {
        k: v
        for k, v in VOICE.items()
        if k not in ("endedAt", "lengthSeconds", "endReason", "outcome")
    }
    text.update(
        status="active",
        channels=["text"],
        lastReplyAt=None,
        failedTurns=[],
        failedTurnCount=0,
        reopenOffsetsMs=[],
        reopenCount=0,
    )
    detail = response_validator(contract, "/{id}")
    detail.validate(text)
    failure = {"offsetMs": 20, "code": "lost_client"}
    failed = {**text, "failedTurns": [failure], "failedTurnCount": 1}
    detail.validate(failed)
    assert not detail.is_valid({**failed, "failedTurns": [{**failure, "message": "forbidden"}]})
    assert not detail.is_valid({**text, "outcome": "resolved"})
    assert not detail.is_valid({**text, "voice": "nuri"})
    assert not detail.is_valid({**text, "channels": ["text", "voice"]})
    ended = text | {key: VOICE[key] for key in ("endedAt", "lengthSeconds", "outcome")}
    ended["status"] = "ended"
    for reason in ("idle", "goodbye", "runtime_restart", "service_unavailable"):
        detail.validate(ended | {"endReason": reason})
    assert not detail.is_valid(ended | {"endReason": "time_limit"})
    live = response_validator(contract, "/live")
    summary = {**POSITION, "elapsedSeconds": 1}
    live.validate([summary])
    assert not live.is_valid([{**summary, "toolCalls": [TOOL]}])


def test_pages_and_aggregates_require_a_boolean_completeness_flag(contract):
    counts = {
        "total": 1,
        "byChannel": {"voice": 1},
        "switches": 0,
        "byOutcome": {"caller_left": 1},
        "byFirstCommunity": {},
        "interrupts": 0,
    }
    page = {"items": [VOICE], "continuationToken": None}
    aggregate = {
        "bucket": "hour",
        "buckets": [{"start": START, "counts": counts}],
        "totals": counts,
    }
    for suffix, body in (("", page), ("/aggregates", aggregate)):
        validator = response_validator(contract, suffix)
        validator.validate({**body, "potentiallyIncomplete": False})
        assert not validator.is_valid(body)
        assert not validator.is_valid({**body, "potentiallyIncomplete": 1})
        assert not validator.is_valid({**body, "potentiallyIncomplete": True, "history": []})
