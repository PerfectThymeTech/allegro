"""Offline provider contracts and synthetic privacy controls; no live inference."""

import asyncio
import json
from datetime import timedelta
from pathlib import Path

import pytest

from tests.samples import TEXT

pytestmark = pytest.mark.quick
CASES = json.loads((Path(__file__).parents[1] / "evaluation" / "v1.json").read_text())["cases"]
SAFE = {
    "name": "Weekend opening",
    "expectedResult": "Explain Sunday hours.",
    "summary": "The shop was closed on Sunday.",
}
SAMPLE = {k: TEXT[k] for k in ("name", "expectedResult", "turns")}


class Providers:
    def __init__(self):
        self.calls = []
        self.result = json.dumps(SAFE)
        self.fail = False
        self.foreign = ""
        self.pii = ""

    async def __call__(self, service, body):
        self.calls.append((service, body))
        if service == "model":
            if self.fail:
                raise TimeoutError("throttled")
            return {"choices": [{"finish_reason": "stop", "message": {"content": self.result}}]}
        doc = body["analysisInput"]["documents"][0]
        content = doc["text"]
        if body["kind"] == "LanguageDetection":
            lang = "de" if self.foreign and self.foreign in content else "en"
            result = {"primaryLanguage": {"iso6391Name": lang, "confidenceScore": 0.99}}
        else:
            result = {"entities": [{"category": "Person"}] if content == self.pii else []}
        return {
            "results": {"documents": [{"id": doc["id"], "warnings": [], **result}], "errors": []}
        }


def transform(clock, providers, case=SAMPLE, remaining=86400, count=len):
    from evaluation.deidentification import Deidentifier

    processor = Deidentifier("test-luna", providers, clock.now, count, timedelta(minutes=10))
    return asyncio.run(processor(case, clock.now() + timedelta(seconds=remaining)))


def test_versioned_privacy_controls(clock):
    categories = set()
    for case in CASES:
        assert set(case["expected"]) == set(case["required"]) == set(SAFE)
        assert case["forbidden"]
        for category, value in case["identifiers"].items():
            categories.add(category)
            assert value in json.dumps(
                {
                    k: v
                    for k, v in case.items()
                    if k in ("name", "expectedResult", "turns", "transcript")
                }
            )
            provider = Providers()
            provider.result = json.dumps({**SAFE, "summary": f"Contact {value}."})
            assert transform(clock, provider)["summary"] == {"status": "failed"}
    assert categories == {
        "person",
        "phone",
        "email",
        "address",
        "birth",
        "account",
        "customer",
        "contract",
        "card",
        "iban",
        "national",
    }


@pytest.mark.parametrize("field", ["turns", "transcript"])
def test_maximum_serialized_budget_and_stateless_request(clock, field):
    fixture = CASES[-1]
    expand = fixture["expand"]
    assert field in expand["fields"]

    def pad(key, size):
        seed = fixture[key]
        repeat = expand["padding"]
        count, left = divmod(size - len(seed.encode()), len(repeat.encode()))
        return seed + repeat * count + " " * left

    name, result, body = [
        pad(k, n)
        for k, n in zip(("name", "expectedResult", "text"), expand["utf8Bytes"], strict=True)
    ]
    sample = {"name": name, "expectedResult": result, field: [{"speaker": "caller", "text": body}]}
    assert sum(len(s.encode()) for s in [name, result, body]) == 69888
    provider = Providers()
    measured = []

    def measure(raw):
        measured.append(raw)
        return 922000

    fields = transform(clock, provider, sample, count=measure)
    assert {k: v["value"] for k, v in fields.items()} == SAFE
    requests = [body for service, body in provider.calls if service == "model"]
    assert len(requests) == 1 and len(measured) == 1
    request = requests[0]
    assert json.loads(measured[0]) == request
    assert request["model"] == "test-luna" and request["store"] is False
    assert request["max_completion_tokens"] <= 128000 and "tools" not in request
    assert [m["role"] for m in request["messages"]] == ["system", "user"]
    assert json.loads(request["messages"][1]["content"]) == sample
    for service, payload in provider.calls:
        if service == "model":
            continue
        assert payload["parameters"]["loggingOptOut"] is True
        assert len(json.dumps(payload).encode()) <= 1_000_000
        assert len(payload["analysisInput"]["documents"][0]["text"]) <= 5120


@pytest.mark.parametrize(
    "reason", ["timeout", "tokens", "mixed", "expired", "extra", "duplicate", "bad"]
)
def test_failure_never_falls_back(clock, reason):
    provider = Providers()
    provider.fail = reason == "timeout"
    provider.foreign = "Wann"
    provider.result = {
        "extra": json.dumps({**SAFE, "tools": []}),
        "duplicate": '{"name":"a","name":"b"}',
        "bad": "not JSON",
    }.get(reason, provider.result)
    turns = SAMPLE["turns"].copy()
    if reason == "mixed":
        turns.append({"speaker": "caller", "text": "Wann öffnen Sie?"})
    result = transform(
        clock,
        provider,
        {**SAMPLE, "turns": turns},
        remaining=60 if reason == "expired" else 86400,
        count=lambda _: 922001 if reason == "tokens" else 100,
    )
    assert result == {k: {"status": "unverified"} for k in SAFE}
    assert sum(s == "model" for s, _ in provider.calls) == int(
        reason not in {"expired", "tokens", "mixed"}
    )
    if reason == "expired":
        assert not provider.calls


def test_independent_field_decisions(clock):
    provider = Providers()
    provider.pii = SAFE["name"]
    provider.result = json.dumps({"name": SAFE["name"], "summary": SAFE["summary"]})
    assert transform(clock, provider) == {
        "name": {"status": "failed"},
        "expectedResult": {"status": "missing"},
        "summary": {"status": "passed", "value": SAFE["summary"]},
    }
    provider.result = json.dumps({**SAFE, "summary": "x" * 501, "expectedResult": "x" * 5121})
    fields = transform(clock, provider)
    assert all("value" not in field for field in fields.values())
    assert not any("x" * 500 in str(call) for call in provider.calls)


def test_recheck_remaining_lifetime_and_reject_uncertain_language(clock):
    class Uncertain(Providers):
        async def __call__(self, service, body):
            result = await super().__call__(service, body)
            result["results"]["documents"][0]["primaryLanguage"]["confidenceScore"] = 0.5
            return result

    class Slow(Providers):
        async def __call__(self, service, body):
            result = await super().__call__(service, body)
            clock.advance(timedelta(hours=24))
            return result

    for provider in (Uncertain(), Slow()):
        assert transform(clock, provider) == {key: {"status": "unverified"} for key in SAFE}
        assert len(provider.calls) == 1


def test_provider_configuration_requires_explicit_luna_pin_and_private_resource_names():
    from evaluation.deidentification import AzureProviders

    for model, version, sku, resource in [
        ("gpt-6-luna", "latest", "GlobalStandard", "synthetic"),
        ("gpt-6.2-sol", "2026-11-17", "GlobalStandard", "synthetic"),
        ("gpt-6-luna", "2026-09-22", "Standard", "synthetic"),
        ("gpt-6-luna", "2026-09-22", "GlobalStandard", "other.invalid/path"),
    ]:
        with pytest.raises(ValueError):
            AzureProviders(resource, "language", None, model, version, sku)


def test_independent_language_and_pii_failures_are_not_clean(clock):
    class Partial(Providers):
        async def __call__(self, service, body):
            response = await super().__call__(service, body)
            if body.get("kind") == "PiiEntityRecognition":
                value = body["analysisInput"]["documents"][0]["text"]
                if value == SAFE["name"]:
                    raise TimeoutError
                if value == SAFE["expectedResult"]:
                    response["results"]["documents"][0]["warnings"] = [{"code": "partial"}]
            return response

    result = transform(clock, Partial())
    assert result["summary"]["value"] == SAFE["summary"]
    assert result["name"] == result["expectedResult"] == {"status": "unverified"}
