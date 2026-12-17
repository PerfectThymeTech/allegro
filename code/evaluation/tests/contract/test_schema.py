"""Validate the independent evaluation contract without starting a service."""

import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, ValidationError, validators

from tests.samples import TEXT

pytestmark = pytest.mark.quick
CONTRACT = Path(__file__).resolve().parents[3] / "contracts/evaluation.openapi.json"


@pytest.fixture(scope="module")
def api():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))


def utf8_limit(validator, limit, value, schema):
    if isinstance(value, list):
        value = "".join(
            turn["text"]
            for turn in value
            if isinstance(turn, dict) and isinstance(turn.get("text"), str)
        )
    if isinstance(value, str) and len(value.encode("utf-8")) > limit:
        yield ValidationError("UTF-8 byte limit exceeded")


Validator = validators.extend(Draft202012Validator, {"x-maxUtf8Bytes": utf8_limit})


def schema(api, name):
    return Validator({"components": api["components"], "$ref": f"#/components/schemas/{name}"})


def walk(value):
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from walk(item)
    elif isinstance(value, list):
        for item in value:
            yield from walk(item)


def test_contract_and_local_references(api):
    assert api["openapi"] == "3.1.0"
    assert api["info"]["version"] == "1.0.0"
    assert api["servers"][0]["url"].endswith("/v1")
    assert api["security"] == [{"HumanAssertion": []}]
    for node in walk(api):
        if "$ref" in node:
            assert node["$ref"].startswith("#/components/")
            target = api
            for key in node["$ref"][2:].split("/"):
                target = target[key]
        if "schema" in node:
            Draft202012Validator.check_schema(node["schema"])
            for example in node["schema"].get("examples", []):
                Validator({"components": api["components"], **node["schema"]}).validate(example)
    for name, definition in api["components"]["schemas"].items():
        Draft202012Validator.check_schema(definition)
        for example in definition.get("examples", []):
            schema(api, name).validate(example)


def test_operations(api):
    seen = set()
    for path, item in api["paths"].items():
        for method, op in item.items():
            if method == "parameters":
                continue
            assert op["operationId"] not in seen
            seen.add(op["operationId"])
            assert "security" not in op
            params = item.get("parameters", []) + op.get("parameters", [])
            names = {p["$ref"].split("/")[-1] for p in params if "$ref" in p}
            assert "CorrelationId" in names
            for response in op["responses"].values():
                if "$ref" in response:
                    response = api["components"]["responses"][response["$ref"].split("/")[-1]]
                assert {"X-Correlation-ID", "Cache-Control"} <= response["headers"].keys()
            assert set(re.findall(r"{(\w+)}", path)) == {
                api["components"]["parameters"][key]["name"]
                for key in names
                if api["components"]["parameters"][key]["in"] == "path"
            }
            if method != "get" and "405" not in op["responses"]:
                assert "IdempotencyKey" in names
                if "{draftId}" in path or ("{id}" in path and method != "delete"):
                    assert "IfMatch" in names
                    assert "409" in op["responses"]
            if method == "get" and path.endswith(
                ("/{kind}", "/versions", "/cases", "/drafts", "/ratings")
            ):
                assert {"Limit", "Cursor"} <= names
    allocation = api["paths"]["/drafts/{draftId}/cases"]["post"]
    assert "201" in allocation["responses"]
    for method in ("put", "patch"):
        assert "405" in api["paths"]["/{kind}/{id}/versions/{v}"][method]["responses"]


def test_origin_and_rating_are_closed_unions(api):
    origins = api["components"]["schemas"]["Origin"]["examples"]
    assert {o["kind"] for o in origins} == {
        "fresh_upload",
        "pinned_case_copy",
        "trusted_source_reference",
    }
    for origin in origins:
        assert not schema(api, "Origin").is_valid({**origin, "firstStoredAt": "yesterday"})
    assert not schema(api, "Origin").is_valid({"kind": "fresh_upload", "sourceId": "x"})
    rating = api["components"]["schemas"]["RatingInput"]["examples"][0]
    for extra in ({"score": 1}, {"rater": "other"}, {"time": "now"}):
        assert not schema(api, "RatingInput").is_valid({**rating, **extra})


@pytest.mark.parametrize(
    "field,limit",
    [("name", 256), ("expectedResult", 4096), ("turns", 65536), ("transcript", 65536)],
)
def test_case_bytes_are_independent(api, field, limit):
    draft = schema(api, "CaseChanges")
    for size in (limit - 1, limit, limit + 1):
        text = "é" * (size // 2) + "x" * (size % 2)
        value = text
        if field in ("turns", "transcript"):
            value = [
                {"speaker": "caller", "text": text[:1]},
                {"speaker": "agent", "text": text[1:]},
            ]
        assert draft.is_valid({field: value}) == (size <= limit)


def test_complete_case(api):
    case = api["components"]["schemas"]["CaseInput"]["examples"][0]
    assert schema(api, "CaseInput").is_valid(
        {
            **case,
            "name": "é" * 128,
            "expectedResult": "é" * 2048,
            "turns": [{"speaker": "caller", "text": "é" * 32768}],
        }
    )
    assert not schema(api, "CaseInput").is_valid({**case, "expectedResult": "é" * 2049})
    assert not schema(api, "CaseInput").is_valid({**case, "transcript": case["turns"]})
    pinned = api["components"]["schemas"]["Origin"]["examples"][1]
    assert schema(api, "CaseInput").is_valid({"origin": pinned})
    assert not schema(api, "CaseInput").is_valid({**case, "origin": pinned})


def test_asset_constraints_and_draft_kind(api):
    definitions = api["components"]["schemas"]
    asset = schema(api, "AssetInput")
    for name in ("Caller", "Judge", "Dataset"):
        example = definitions[name]["examples"][0]
        assert asset.is_valid(example)
        assert not asset.is_valid({**example, "reviewState": "ready"})
    judge = definitions["Judge"]["examples"][0]
    assert not asset.is_valid({**judge, "type": "llm"})
    pin = {"deployment": "synthetic-judge", "version": "v1.2"}
    assert schema(api, "JudgeChanges").is_valid({"model": pin})
    assert not asset.is_valid({**judge, "model": pin})
    for kind in ("llm", "audio_judge"):
        model_judge = {**judge, "type": kind, "model": pin}
        assert asset.is_valid(model_judge)
        for alias in ("Latest", "default", "AUTO", "*", "../private"):
            assert not asset.is_valid({**model_judge, "model": {**pin, "version": alias}})
    for threshold in (79, 80, 100, 101):
        assert asset.is_valid({**judge, "gateThreshold": threshold}) == (80 <= threshold <= 100)
    dataset = definitions["Dataset"]["examples"][0]
    assert not asset.is_valid({**dataset, "source": "recorded_calls"})
    draft = schema(api, "DraftInput")
    assert draft.is_valid({"kind": "datasets", "changes": {"name": "partial"}})
    assert not draft.is_valid({"kind": "datasets", "changes": {"rubric": "wrong kind"}})


def test_expired_members_prevent_pinning(api):
    availability = schema(api, "Availability")
    expired = {
        "nextExpiryAt": None,
        "expiredCases": [{"id": "case-1", "expiresAt": "2026-01-01T00:00:00Z"}],
        "pinnable": False,
        "reasonCode": "dataset_case_expired",
    }
    assert availability.is_valid(expired)
    assert not availability.is_valid({**expired, "pinnable": True, "reasonCode": None})
    restricted = {**expired, "expiredCases": [], "reasonCode": "real_data_disabled"}
    assert availability.is_valid(restricted)
    assert not availability.is_valid({**restricted, "pinnable": True})


def test_no_original_content_after_expiry_or_rejection(api):
    for name, extra in (("ExpiredCase", {"name": "original"}), ("Error", {"value": "rejected"})):
        example = api["components"]["schemas"][name]["examples"][0]
        assert not schema(api, name).is_valid({**example, **extra})


def test_no_generated_fields_or_check_statuses(api):
    definitions = api["components"]["schemas"]
    expired = definitions["ExpiredCase"]["examples"][0]
    active = {
        **TEXT,
        "status": "active",
        "id": "case",
        "expiresAt": None,
        "firstStoredAt": expired["expiresAt"],
    }
    for name, case in (("ActiveCase", active), ("ExpiredCase", expired)):
        validate = schema(api, name)
        assert validate.is_valid(case)
        for extra in (
            {"checked": {"summary": "generated"}},
            {"checked": {k: {"status": "pending"} for k in ("name", "expectedResult", "summary")}},
            {"summary": "generated"},
            {"status": "passed"},
            {"textRef": "private"},
        ):
            assert not validate.is_valid({**case, **extra})
    assert not {"Checked", "CheckedField"}.intersection(definitions)
