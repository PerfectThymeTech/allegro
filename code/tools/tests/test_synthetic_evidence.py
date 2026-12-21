"""Offline checks of the record required before planning and again before applying."""

from datetime import timedelta
from pathlib import Path

import pytest
from synthetic_fixtures import REFUSED, fixed_clock, substituted_release, synthetic_environment

TODAY = fixed_clock().date()
SUBSCRIPTION = "00000000-0000-4000-8000-000000000002"
NESTED_SENTINEL = "synthetic-nested-value-never-printed"
SECOND_NESTED_SENTINEL = "synthetic-second-nested-value-never-printed"
SUITE = ("suite", "profile", "missing")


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


@pytest.mark.parametrize(
    "ci_chars,application_chars,planned_run",
    [
        (1000, 200, 0.44),
        (1001, 200, 0.54),
        (200, 1001, 0.50),
        (1001, 1001, 0.60),
    ],
)
def test_language_billing_counts_started_records_per_document(
    evidence, ci_chars, application_chars, planned_run
):
    record = synthetic_environment()
    sizing = record["sizing"]
    sizing["workloads"]["ci"]["maxima"]["document_chars"] = ci_chars
    sizing["workloads"]["application"]["maxima"]["document_chars"] = application_chars
    language = next(item for item in record["evidence"] if item["category"] == "language")
    language["value_or_ref"]["document_chars"] = max(ci_chars, application_chars)
    sizing["prices"]["per_language_transaction"] = 0.01
    sizing["prices"]["per_thousand_tokens"] = 0.01
    sizing["cost_controls"]["planned_run"] = planned_run
    assert not check(evidence, record)

    sizing["cost_controls"]["planned_run"] = planned_run - 0.000001
    assert check(evidence, record) == {("sizing.cost_controls.planned_run", "insufficient")}


def test_backlog_uses_its_own_token_and_language_maxima(evidence):
    record = synthetic_environment()
    sizing = record["sizing"]
    sizing["prices"].update(per_thousand_tokens=0.03, per_language_transaction=0.02)
    sizing["schedule"]["backlog_cases"] = 2
    # CI: 2 * (0.03 + 5 * 0.02); application: 2 * (0.06 + 2 * 0.02); fixed: 0.20.
    sizing["cost_controls"]["planned_run"] = 0.66
    assert not check(evidence, record)
    sizing["cost_controls"]["planned_run"] = 0.659999
    assert check(evidence, record) == {("sizing.cost_controls.planned_run", "insufficient")}
    sizing["cost_controls"]["planned_run"] = 0.66
    sizing["schedule"]["backlog_cases"] = 3
    assert check(evidence, record) == {("sizing.cost_controls.planned_run", "insufficient")}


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


def test_rebinding_does_not_move_evidence_to_another_subscription_or_tier(evidence):
    record = synthetic_environment()
    other = "00000000-0000-4000-8000-000000000003"
    record["language_tier"] = "S"
    record["sizing"]["fingerprint"] = evidence.sizing_fingerprint(record, other)
    assert evidence.evidence_errors(record, other, today=TODAY) >= {
        ("evidence.model.value_or_ref.subscription_id", "mismatch"),
        ("evidence.language.value_or_ref.tier", "mismatch"),
    }


def test_shorter_windows_and_owner_reserve_cannot_hide_behind_minute_rates(evidence):
    record = synthetic_environment()
    record["sizing"]["workloads"]["ci"]["maxima"]["burst_per_second"] = 2
    assert check(evidence, record) >= {
        (f"evidence.{category}.value_or_ref.{metric}_per_second", "insufficient")
        for category, metric in (
            ("model", "requests"),
            ("model", "tokens"),
            ("language", "pii"),
            ("language", "detection"),
        )
    }


def test_schedule_strictly_inside_deadline_and_no_refund_for_abandoned_calls(evidence):
    record = synthetic_environment()
    sizing = record["sizing"]
    sizing["schedule"]["queue_seconds"] = 1259
    assert not check(evidence, record)
    sizing["schedule"]["model_calls"] = 3
    assert ("sizing.cost_controls.planned_run", "insufficient") in check(evidence, record)


def test_catalogue_is_not_subscription_evidence(evidence):
    record = synthetic_environment()
    record["evidence"][0]["value_or_ref"]["eligibility"] = "catalogue"
    assert ("evidence.model.value_or_ref.eligibility", "invalid_format") in check(evidence, record)


def test_missing_category_does_not_hide_other_stale_or_insufficient_inputs(evidence):
    record = synthetic_environment()
    record["evidence"].pop()
    record["evidence"][0]["observed"] = "2026-09-01"
    record["evidence"][1]["value_or_ref"]["pii_rpm"] = 1
    assert check(evidence, record) >= {
        ("evidence.sizing", "missing"),
        ("evidence.model.observed", "not_current"),
        ("evidence.language.value_or_ref.pii_rpm", "insufficient"),
    }


def test_unknown_nested_members_retain_only_the_closed_parent_error(evidence):
    record = synthetic_environment()
    record["sizing"]["workloads"]["ci"]["nested"] = {
        "password": NESTED_SENTINEL,
        "children": [{"api_key": SECOND_NESTED_SENTINEL}],
    }
    errors = evidence.structure_errors(record)
    assert ("sizing.workloads.ci", "unknown_key") in errors
    assert NESTED_SENTINEL not in repr(errors)
    assert SECOND_NESTED_SENTINEL not in repr(errors)


@pytest.mark.parametrize("mode", ["off", "retire"])
def test_only_an_enabled_record_can_satisfy_provisioning_inputs(evidence, mode):
    record = {"mode": mode}
    if mode == "retire":
        record["release"] = synthetic_environment()["release"]
    assert evidence.evidence_errors(record, SUBSCRIPTION, today=TODAY) == {("mode", "not_enabled")}


@pytest.mark.parametrize("fault", REFUSED)
def test_configuration_admits_only_the_reviewed_smoke_profile(evidence, fault):
    record = synthetic_environment()
    record["release"] = substituted_release(fault)
    refused = {REFUSED[fault]}
    assert {field for field, _ in evidence.structure_errors(record)} == refused
    assert refused <= {field for field, _ in check(evidence, record)}
    # Retirement still refuses any suite, but a later fixture change must not block cleanup.
    retired = evidence.structure_errors({"mode": "retire", "release": record["release"]})
    assert {field for field, _ in retired} == (refused if fault in SUITE else set())
    # Publication and delivery also call the helper on proofs, so it refuses any non-smoke alone.
    if fault != "missing":
        assert {f for f, _ in evidence.release_profile_errors(record["release"])} == refused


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
