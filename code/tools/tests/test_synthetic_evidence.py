"""Offline checks of the record required before planning and again before applying."""

from datetime import timedelta
from pathlib import Path

import pytest
from synthetic_fixtures import fixed_clock, synthetic_environment

TODAY = fixed_clock().date()
SUBSCRIPTION = "00000000-0000-4000-8000-000000000002"


@pytest.fixture
def evidence(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import synthetic_evidence

    return synthetic_evidence


def bind(evidence, record):
    record["sizing"]["fingerprint"] = evidence.sizing_fingerprint(record, SUBSCRIPTION)


def check(evidence, record):
    bind(evidence, record)
    return evidence.evidence_errors(record, SUBSCRIPTION, today=TODAY)


def test_joint_demand_and_cost_at_exact_limits(evidence):
    record = synthetic_environment()
    assert not check(evidence, record)
    assert not evidence.evidence_errors(record, SUBSCRIPTION, today=TODAY)


@pytest.mark.parametrize("age,valid", [(-1, False), (0, True), (30, True), (31, False)])
def test_age_is_inclusive_only_through_day_30(evidence, age, valid):
    record = synthetic_environment()
    record["evidence"][0]["observed"] = (TODAY - timedelta(days=age)).isoformat()
    errors = check(evidence, record)
    assert (not errors) is valid
    if not valid:
        assert ("evidence.model.observed", "not_current") in errors


def test_earlier_expiry_is_rechecked_at_apply(evidence):
    record = synthetic_environment()
    record["evidence"][1]["expiry"] = TODAY.isoformat()
    assert not check(evidence, record)
    errors = evidence.evidence_errors(record, SUBSCRIPTION, today=TODAY + timedelta(days=1))
    assert ("evidence.language.expiry", "expired") in errors


def test_missing_duplicate_and_catalogue_only_evidence_is_itemized(evidence):
    record = synthetic_environment()
    items = record["evidence"]
    items[0]["value_or_ref"] = "catalogue"
    items[1].pop("observed")
    items[2]["owner"] = ""
    items[3]["value_or_ref"].pop("retention")
    items[-1] = items[1].copy()
    assert check(evidence, record) >= {
        ("evidence.model.value_or_ref", "invalid_format"),
        ("evidence.language.observed", "missing"),
        ("evidence.language", "duplicate"),
        ("evidence.network_identity.owner", "invalid_format"),
        ("evidence.handling.value_or_ref.retention", "missing"),
        ("evidence.sizing", "missing"),
    }


@pytest.mark.parametrize(
    "path,value",
    [
        ("capacity", 3),
        ("evidence.3.value_or_ref.retention", "different-terms"),
        ("sizing.workloads.application.time_budget", 180),
        ("sizing.prices.per_cpu_second", 0.0001),
        ("release.digest", "sha256:" + "1" * 64),
    ],
)
def test_changed_inputs_require_a_new_binding(evidence, path, value):
    record = synthetic_environment()
    bind(evidence, record)
    original = record["sizing"]["fingerprint"]
    assert evidence.sizing_fingerprint(record, SUBSCRIPTION) == original
    assert evidence.sizing_fingerprint(record, "00000000-0000-4000-8000-000000000003") != original
    replace(record, path, value)
    assert ("sizing.fingerprint", "mismatch") in evidence.evidence_errors(
        record, SUBSCRIPTION, today=TODAY
    )


def replace(record, path, value):
    *parts, field = path.split(".")
    for part in parts:
        record = record[int(part)] if isinstance(record, list) else record[part]
    if value is KeyError:
        del record[field]
    else:
        record[field] = value


@pytest.mark.parametrize(
    "category,limit,value",
    [
        ("model", "rpm", 5),
        ("model", "tpm", 8999),
        ("model", "rpm_per_unit", 2),
        ("model", "tpm_per_unit", 4499),
        ("model", "requests_per_second", 2),
        ("model", "tokens_per_second", 3999),
        ("model", "input_tokens", 999),
        ("model", "output_tokens", 999),
        ("model", "context_tokens", 1999),
        ("language", "detection_rpm", 7),
        ("language", "pii_rpm", 9),
        ("language", "detection_per_second", 2),
        ("language", "pii_per_second", 2),
        ("language", "document_chars", 199),
        ("language", "request_bytes", 999),
    ],
)
def test_each_limit_includes_both_workloads_and_reserve(evidence, category, limit, value):
    record = synthetic_environment()
    item = next(item for item in record["evidence"] if item["category"] == category)
    item["value_or_ref"][limit] = value
    assert (f"evidence.{category}.value_or_ref.{limit}", "insufficient") in check(evidence, record)


@pytest.mark.parametrize(
    "path,value",
    [
        ("workloads.application.maxima.documents", 2),
        ("workloads.application.maxima.seconds_per_case", 21),
        ("workloads.application.sources.0.observed", "2026-09-01"),
        ("workloads.ci.k", 999),
        ("workloads.ci.d", 3),
        ("workloads.ci.p", 5),
        ("workloads.ci.concurrency", 2),
        ("workloads.ci.r", 0),
        ("reserve.rpm", -1),
        ("schedule.model_calls", 501),
        ("schedule.model_calls", 5),
        ("schedule.queue_seconds", 1260),
        ("schedule.verification_seconds", 1230),
        ("schedule.cancellation_margin_seconds", 0),
        ("schedule.backlog_drain_seconds", 59),
        ("prices.observed", "2026-10-32"),
        ("prices.per_thousand_tokens", KeyError),
        ("prices.per_language_transaction", 0),
        ("prices.standing_per_hour", KeyError),
        ("cost_controls.planned_run", 0.31),
        ("cost_controls.residual_per_hour", 5.89),
        ("cost_controls.cpu", float("inf")),
        ("cost_controls.memory_gib", float("nan")),
        ("cost_controls.replicas", 2),
        ("cost_controls.timeout_seconds", 1801),
        ("cost_controls.alert_threshold", 0),
        ("cost_controls.period_hours", False),
        ("cost_controls.currency", "EUR"),
        ("cost_controls.recipient", ""),
        ("cost_controls.escalation", KeyError),
    ],
)
def test_invalid_sizing_fails_even_with_new_fingerprint(evidence, path, value):
    record = synthetic_environment()
    replace(record["sizing"], path, value)
    if isinstance(value, float) and not (0 < value < float("inf")):
        errors = evidence.evidence_errors(record, SUBSCRIPTION, today=TODAY)
    else:
        errors = check(evidence, record)
    assert any(field != "sizing.fingerprint" for field, _ in errors)
