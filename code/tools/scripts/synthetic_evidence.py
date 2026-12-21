"""Offline validation of synthetic evaluation inputs. No approval or provider lookups."""

import hashlib
import json
import math
import re
from collections.abc import Iterator
from datetime import UTC, date, datetime
from fractions import Fraction
from pathlib import Path
from typing import Any

type Errors = set[tuple[str, str]]
type Record = dict[str, Any]
type Location = tuple[str | int, ...]

REGION = "swedencentral"
MODEL = "gpt-6-luna"
VERSION = "2026-09-22"
REFERENCE = re.compile(
    r"(?!(?:catalog(?:ue)?(?:[-_].*)?|unknown|none|pending|tbd)$)[a-z0-9][a-z0-9_-]{0,38}",
    re.I | re.ASCII,
)
SUBSCRIPTION = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
LANGUAGE_TIER = re.compile("S|S0")
ACCOUNT = re.compile(r"[a-z0-9][a-z0-9-]{0,61}[a-z0-9]")
APP = re.compile(r"[a-z](?!.*--)[a-z0-9-]{0,30}[a-z0-9]")
EMAIL = re.compile(r"[A-Za-z0-9._+-]{1,39}@[A-Za-z0-9-]{1,39}(?:\.[A-Za-z0-9-]{1,39})+")
HASH = re.compile(r"[0-9a-f]{64}")
COMMIT = re.compile(r"(?!0{40})[0-9a-f]{40}")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}")


def positive_int(value: Any) -> bool:
    return type(value) is int and value > 0


def positive_number(value: Any) -> bool:
    return positive_int(value) or (type(value) is float and math.isfinite(value) and value > 0)


def calendar_date(value: Any) -> bool:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def counts(*names: str) -> Record:
    return dict.fromkeys(names, positive_int)


EVIDENCE = {
    "model": {
        "subscription_id": SUBSCRIPTION,
        "eligibility": REFERENCE,
        "deployment": MODEL,
        "version": VERSION,
        "sku": "GlobalStandard",
        **counts("rpm", "tpm", "rpm_per_unit", "tpm_per_unit"),
        **counts("requests_per_second", "tokens_per_second"),
        **counts("input_tokens", "output_tokens", "context_tokens"),
    },
    "language": {
        "availability": REFERENCE,
        "tier": LANGUAGE_TIER,
        "language": "en",
        **counts("detection_rpm", "pii_rpm", "detection_per_second", "pii_per_second"),
        **counts("documents", "document_chars", "request_bytes"),
    },
    "network_identity": {
        "model_private_endpoint": REFERENCE,
        "language_private_endpoint": REFERENCE,
        "private_dns": REFERENCE,
        "managed_identities": REFERENCE,
    },
    "handling": {
        "data_use": REFERENCE,
        "provider_access": REFERENCE,
        "monitoring": REFERENCE,
        "retention": REFERENCE,
        "deletion": REFERENCE,
        "regional_processing_and_storage": REGION,
        "global_processing": "inference-only",
    },
    "sizing": REFERENCE,
}

WORKLOAD = {
    **counts("r", "k", "d", "p", "concurrency", "time_budget"),
    "maxima": {
        **counts("input_tokens", "output_tokens", "context_tokens"),
        **counts("documents", "document_chars", "request_bytes", "burst_per_second"),
        **counts("seconds_per_case", "detection_per_case", "pii_per_case"),
    },
    "sources": [{"observed": calendar_date, "ref": REFERENCE}],
}
CURRENCY = re.compile(r"[A-Z]{3}")
SIZING = {
    "workloads": {"ci": WORKLOAD, "application": WORKLOAD},
    "reserve": {
        **counts("rpm", "tpm", "detection_rpm", "pii_rpm"),
        **counts("requests_per_second", "tokens_per_second"),
        **counts("detection_per_second", "pii_per_second"),
    },
    "schedule": {
        **counts("model_calls", "approval_seconds", "queue_seconds", "startup_seconds"),
        **counts("evaluation_seconds", "verification_seconds", "cancellation_margin_seconds"),
        **counts("backlog_cases", "backlog_drain_seconds"),
    },
    "prices": {
        "observed": calendar_date,
        "currency": CURRENCY,
        "per_thousand_tokens": positive_number,
        "per_language_transaction": positive_number,
        "per_cpu_second": positive_number,
        "per_gib_second": positive_number,
        "control_per_run": positive_number,
        "telemetry_per_run": positive_number,
        "standing_per_hour": positive_number,
    },
    "cost_controls": {
        "cpu": positive_number,
        "memory_gib": positive_number,
        **counts("replicas", "timeout_seconds", "period_hours"),
        "planned_run": positive_number,
        "residual_per_hour": positive_number,
        "alert_threshold": positive_number,
        "currency": CURRENCY,
        "recipient": EMAIL,
        "escalation": EMAIL,
    },
    "fingerprint": HASH,
}
RELEASE = {
    "repository_id": 1430241032,
    "attempt": 1,
    **counts("pr", "review_id", "run_id", "artifact_id"),
    "source_sha": COMMIT,
    "control_sha": COMMIT,
    "digest": DIGEST,
    "checksum": DIGEST,
    "profile": re.compile("smoke|suite"),
    "fixture_hash": HASH,
    "expected_counts": counts("cases", "checks"),
    "expected_calls": counts("model", "detection", "pii"),
    "workflow": ".github/workflows/synthetic-evaluation.yml",
    "image": "ghcr.io/perfectthymetech/allegro/synthetic-evaluation",
    "scan": "passed",
    "model_version": VERSION,
}
NAMES = {
    "model": ACCOUNT,
    "language": ACCOUNT,
    "controller": APP,
    "job": APP,
    "storage": re.compile("[a-z0-9]{3,24}"),
}
ENABLED = {
    "mode": "enabled",
    "region": REGION,
    "names": NAMES,
    "language_tier": LANGUAGE_TIER,
    "capacity": positive_int,
    "release": RELEASE,
    "sizing": SIZING,
    "evidence": list,
}
CONTROLLER = {
    "digest": DIGEST,
    "source_sha": COMMIT,
    "api_client_id": SUBSCRIPTION,
    "owner_id": re.compile("[1-9][0-9]{0,19}"),
    "reviewers": [positive_int],
}


def _walk_unknown(value: Any, path: str) -> None:
    """Walk unknown containers for separate secret scanning; do not disclose or diagnose leaves."""
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}" if path else key
            _walk_unknown(child, child_path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _walk_unknown(child, f"{path}[{index}]")


def _check(value: Any, schema: Any, path: str, errors: Errors) -> None:
    """Visit declared keys only: neither input values nor unexpected keys enter diagnostics."""
    if isinstance(schema, dict) and isinstance(value, dict):
        for key in value.keys() - schema.keys():
            child = f"{path}.{key}" if path else key
            errors.add((path, "unknown_key"))
            _walk_unknown(value[key], child)
        for key, rule in schema.items():
            child = f"{path}.{key}" if path else key
            if key not in value:
                errors.add((child, "missing"))
            else:
                _check(value[key], rule, child, errors)
        return
    if isinstance(schema, list) and isinstance(value, list) and value:
        for item in value:
            _check(item, schema[0], path, errors)
        return
    if not _valid(value, schema):
        errors.add((path, "invalid_format"))


def _valid(value: Any, schema: Any) -> bool:
    if isinstance(schema, re.Pattern):
        return isinstance(value, str) and schema.fullmatch(value) is not None
    if schema is list:
        return isinstance(value, list)
    if callable(schema):
        return schema(value)
    return type(value) is type(schema) and value == schema


def _evidence_fields(category: str, item: Record) -> Record:
    fields = {
        "category": category,
        "owner": REFERENCE,
        "observed": calendar_date,
        "value_or_ref": EVIDENCE[category],
    }
    if "expiry" in item:
        fields["expiry"] = calendar_date
    return fields


def _items(record: Record, errors: Errors) -> Iterator[tuple[str, Record]]:
    items = record.get("evidence")
    if not isinstance(items, list):
        return
    for item in items:
        category = item.get("category") if isinstance(item, dict) else None
        if isinstance(category, str) and category in EVIDENCE:
            yield category, item
        else:
            errors.add(("evidence", "invalid_category"))


def _declared(value: Any, schema: Any, location: Location, found: set[Location]) -> None:
    if isinstance(schema, dict):
        if isinstance(value, dict):
            for key in value.keys() & schema.keys():
                _declared(value[key], schema[key], (*location, key), found)
    elif isinstance(schema, list):
        if isinstance(value, list):
            for index, item in enumerate(value):
                _declared(item, schema[0], (*location, index), found)
    elif isinstance(value, str) and _valid(value, schema):
        found.add(location)


def declared_values(record: Any, control: Any = None) -> tuple[set[Location], set[Location]]:
    """Locate string values that pass their own validator at a declared schema location.

    Keys and list indexes form each location, so a dotted or lookalike key never aliases a
    declared one. The secret scan may exempt only these values; nothing here is disclosed.
    """
    found: set[Location] = set()
    if isinstance(record, dict):
        mode = record.get("mode")
        if mode == "off":
            _declared(record, {"mode": "off"}, (), found)
        elif mode == "retire":
            _declared(record, {"mode": "retire", "release": RELEASE}, (), found)
        elif mode == "enabled":
            _declared(record, ENABLED, (), found)
            items = record.get("evidence")
            for index, item in enumerate(items if isinstance(items, list) else []):
                category = item.get("category") if isinstance(item, dict) else None
                if isinstance(category, str) and category in EVIDENCE:
                    fields = _evidence_fields(category, item)
                    _declared(item, fields, ("evidence", index), found)
    controller: set[Location] = set()
    _declared(control, CONTROLLER, (), controller)
    return found, controller


def valid_run_control(revision: object, release: Record) -> bool:
    return (
        isinstance(revision, str)
        and COMMIT.fullmatch(revision) is not None
        and revision != release["control_sha"]
    )


def controller_errors(control: Any, variables: Record) -> Errors:
    """Check the separate main promotion without treating it as review evidence."""
    errors: Errors = set()
    _check(control, CONTROLLER, "", errors)
    if errors:
        return errors
    app = variables["app_environment"]
    record = app.get("synthetic_evaluation")
    if not isinstance(record, dict) or record.get("mode") not in ("enabled", "retire"):
        errors.add(("", "unexpected_controller"))
    elif (
        isinstance(release := record.get("release"), dict)
        and release.get("digest") == control["digest"]
    ):
        errors.add(("digest", "must_differ"))
    identity = app.get("identity")
    if isinstance(identity, dict) and control["api_client_id"].lower() in {
        str(value).lower()
        for value in (
            identity.get("management_app_client_id"),
            identity.get("runtime_app_client_id"),
            variables["environment"].get("client_id"),
        )
    }:
        errors.add(("api_client_id", "must_differ"))
    return errors


def structure_errors(record: Any) -> Errors:
    """Validate the closed file format without consulting the clock or authorizing delivery."""
    errors: Errors = set()
    if not isinstance(record, dict):
        return {("", "invalid_format")}
    mode = record.get("mode")
    if mode == "off":
        _check(record, {"mode": "off"}, "", errors)
    elif mode == "retire":
        _check(record, {"mode": "retire", "release": RELEASE}, "", errors)
    elif mode == "enabled":
        _check(record, ENABLED, "", errors)
        names = record.get("names")
        if isinstance(names, dict):
            for key in NAMES:
                if isinstance(names.get(key), str) and list(names.values()).count(names[key]) > 1:
                    errors.add((f"names.{key}", "must_differ"))
        seen = set()
        for category, item in _items(record, errors):
            path = f"evidence.{category}"
            if category in seen:
                errors.add((path, "duplicate"))
            seen.add(category)
            _check(item, _evidence_fields(category, item), path, errors)
        for category in EVIDENCE.keys() - seen:
            errors.add((f"evidence.{category}", "missing"))
    else:
        errors.add(("mode", "invalid_format"))
    release = record.get("release")
    if mode in ("enabled", "retire") and isinstance(release, dict):
        if "checksum" in release and release["checksum"] == release.get("digest"):
            errors.add(("release.checksum", "must_differ"))
    return errors


def sizing_fingerprint(record: Record, subscription_id: str) -> str:
    """Bind the calculation to all its inputs; delivery separately verifies review and bytes."""
    sizing = record["sizing"].copy()
    sizing.pop("fingerprint", None)
    inputs = {"subscription_id": subscription_id, "record": {**record, "sizing": sizing}}
    encoded = json.dumps(inputs, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def _freshness(path: str, item: Record, today: date, errors: Errors) -> None:
    if not calendar_date(item.get("observed")):
        return
    observed = date.fromisoformat(item["observed"])
    if not 0 <= (today - observed).days <= 30:
        errors.add((f"{path}.observed", "not_current"))
    if calendar_date(item.get("expiry")) and date.fromisoformat(item["expiry"]) < max(
        today, observed
    ):
        errors.add((f"{path}.expiry", "expired"))


def _capacity(record: Record, model: Record, language: Record, errors: Errors) -> None:
    sizing = record["sizing"]
    demand = sizing["reserve"].copy()
    for name, workload in sizing["workloads"].items():
        prefix = f"sizing.workloads.{name}"
        maxima = workload["maxima"]
        burst = maxima["burst_per_second"]
        r, k = workload["r"], workload["k"]
        if maxima["input_tokens"] + maxima["output_tokens"] > maxima["context_tokens"]:
            errors.add((f"{prefix}.maxima.context_tokens", "insufficient"))
        if k < maxima["input_tokens"] + maxima["output_tokens"]:
            errors.add((f"{prefix}.k", "insufficient"))
        for rate, operation in (("d", "detection"), ("p", "pii")):
            if workload[rate] < r * maxima[f"{operation}_per_case"]:
                errors.add((f"{prefix}.{rate}", "insufficient"))
            demand[f"{operation}_rpm"] += workload[rate]
            demand[f"{operation}_per_second"] += burst
        if burst * 60 < max(r, workload["d"], workload["p"]):
            errors.add((f"{prefix}.maxima.burst_per_second", "insufficient"))
        demand["rpm"] += r
        demand["tpm"] += r * k
        demand["requests_per_second"] += burst
        demand["tokens_per_second"] += burst * k
        for field in ("input_tokens", "output_tokens", "context_tokens"):
            if field in model and maxima[field] > model[field]:
                errors.add((f"evidence.model.value_or_ref.{field}", "insufficient"))
        for field in ("documents", "document_chars", "request_bytes"):
            if field in language and maxima[field] > language[field]:
                errors.add((f"evidence.language.value_or_ref.{field}", "insufficient"))

    for field, required in demand.items():
        category, limits = ("model", model) if field in model else ("language", language)
        if field in limits and limits[field] < required:
            errors.add((f"evidence.{category}.value_or_ref.{field}", "insufficient"))
    for field in ("rpm", "tpm"):
        units = model.get(f"{field}_per_unit")
        if units and record["capacity"] * units < demand[field]:
            errors.add((f"evidence.model.value_or_ref.{field}_per_unit", "insufficient"))


def _schedule(sizing: Record, errors: Errors) -> None:
    schedule = sizing["schedule"]
    controls = sizing["cost_controls"]
    ci = sizing["workloads"]["ci"]
    if ci["concurrency"] != 1:
        errors.add(("sizing.workloads.ci.concurrency", "invalid_limit"))
    if schedule["model_calls"] > 500:
        errors.add(("sizing.schedule.model_calls", "invalid_limit"))
    duration = sum(
        seconds
        for key, seconds in schedule.items()
        if key.endswith("_seconds") and key != "backlog_drain_seconds"
    )
    if duration >= 1800:
        errors.add(("sizing.schedule", "deadline"))
    if not schedule["evaluation_seconds"] <= controls["timeout_seconds"] <= 1800:
        errors.add(("sizing.cost_controls.timeout_seconds", "invalid_limit"))

    # Capacity checks reserve each workload's full peak alongside the other one.
    # The application can drain at most its reserved rate, even with spare quota.
    for name, count, budget in (
        ("ci", "model_calls", "evaluation_seconds"),
        ("application", "backlog_cases", "backlog_drain_seconds"),
    ):
        workload = sizing["workloads"][name]
        maxima = workload["maxima"]
        cases = schedule[count]
        seconds = schedule[budget]
        batches = (cases + workload["concurrency"] - 1) // workload["concurrency"]
        if (
            seconds > workload["time_budget"]
            or batches * maxima["seconds_per_case"] > seconds
            or cases * 60 > workload["r"] * seconds
            or cases * maxima["detection_per_case"] * 60 > workload["d"] * seconds
            or cases * maxima["pii_per_case"] * 60 > workload["p"] * seconds
        ):
            errors.add((f"sizing.schedule.{budget}", "infeasible"))


def _cost(sizing: Record, errors: Errors) -> None:
    prices = sizing["prices"]
    controls = sizing["cost_controls"]
    schedule = sizing["schedule"]
    if controls["currency"] != prices["currency"]:
        errors.add(("sizing.cost_controls.currency", "mismatch"))
    if controls["replicas"] != 1:
        errors.add(("sizing.cost_controls.replicas", "invalid_limit"))

    # Compare decimal rates exactly, charging every permitted call even if abandoned.
    def amount(value: int | float) -> Fraction:
        return Fraction(str(value))

    compute = controls["replicas"] * (
        amount(controls["cpu"]) * amount(prices["per_cpu_second"])
        + amount(controls["memory_gib"]) * amount(prices["per_gib_second"])
    )
    provider_cost = Fraction()
    for name, count in (("ci", "model_calls"), ("application", "backlog_cases")):
        workload = sizing["workloads"][name]
        maxima = workload["maxima"]
        records = (maxima["document_chars"] + 999) // 1000
        detection_records = maxima["detection_per_case"] * maxima["documents"] * records
        pii_records = maxima["pii_per_case"] * maxima["documents"] * records
        provider_cost += schedule[count] * (
            workload["k"] * amount(prices["per_thousand_tokens"]) / 1000
            + (detection_records + pii_records) * amount(prices["per_language_transaction"])
        )
    planned = (
        provider_cost
        + schedule["evaluation_seconds"] * compute
        + amount(prices["control_per_run"])
        + amount(prices["telemetry_per_run"])
    )
    residual = 3600 * compute + amount(prices["standing_per_hour"])
    if amount(controls["planned_run"]) < planned:
        errors.add(("sizing.cost_controls.planned_run", "insufficient"))
    if amount(controls["residual_per_hour"]) < residual:
        errors.add(("sizing.cost_controls.residual_per_hour", "insufficient"))


def release_profile_errors(release: Record) -> Errors:
    """Check profile invariants that do not depend on a deployment budget."""
    errors: Errors = set()
    fixture = Path(__file__).resolve().parents[1] / "synthetic_evaluation/fixture.json"
    smoke_hash = hashlib.sha256(fixture.read_bytes()).hexdigest()
    calls = release["expected_calls"]
    if release["profile"] == "suite":
        if release["fixture_hash"] == smoke_hash:
            errors.add(("release.fixture_hash", "profile_mismatch"))
        expected = release["expected_counts"]
        if expected["cases"] > calls["model"] or expected["checks"] < expected["cases"]:
            errors.add(("release.expected_counts", "mismatch"))
        return errors
    if release["profile"] != "smoke":
        return errors | {("release.profile", "invalid_format")}
    if release["fixture_hash"] != smoke_hash:
        errors.add(("release.fixture_hash", "unsupported_fixture"))
    if release["expected_counts"] != {"cases": 1, "checks": 3}:
        errors.add(("release.expected_counts", "mismatch"))
    if calls != {"model": 1, "detection": 1, "pii": 1}:
        errors.add(("release.expected_calls", "mismatch"))
    return errors


def profile_errors(release: Record, sizing: Record) -> Errors:
    """Compare a verified release to its reviewed call budget without running candidate code."""
    errors = release_profile_errors(release)
    calls = release["expected_calls"]
    scheduled = sizing["schedule"]["model_calls"]
    ci = sizing["workloads"]["ci"]
    if scheduled != calls["model"]:
        errors.add(("sizing.schedule.model_calls", "mismatch"))
    if release["profile"] == "suite":
        for kind in ("detection", "pii"):
            if calls[kind] > scheduled * ci["maxima"][kind + "_per_case"]:
                errors.add((f"release.expected_calls.{kind}", "insufficient_budget"))
        return errors
    # Match the worker's serialized model request plus framing, and its largest Language body.
    minimum = {
        "input_tokens": 142 + 64,
        "output_tokens": 64,
        "context_tokens": 142 + 64 + 64,
        "documents": 1,
        "document_chars": 62,
        "request_bytes": 198,
    }
    if ci["k"] < minimum["context_tokens"]:
        errors.add(("sizing.workloads.ci.k", "insufficient"))
    for field, required in minimum.items():
        if ci["maxima"][field] < required:
            errors.add((f"sizing.workloads.ci.maxima.{field}", "insufficient"))
    return errors


def evidence_errors(record: Record, subscription_id: str, *, today: date | None = None) -> Errors:
    """Recalculate an enabled record on each invocation, never granting deployment authority."""
    errors = structure_errors(record)
    if not isinstance(record, dict) or record.get("mode") != "enabled":
        return errors or {("mode", "not_enabled")}
    today = today or datetime.now(UTC).date()
    # Missing evidence must not mask other findings. Only calculate with validated numbers.
    malformed = {field for field, _ in errors}
    evidence: dict[str, Record] = {}
    observations: dict[str, str] = {}
    for category, item in _items(record, errors):
        path = f"evidence.{category}"
        _freshness(path, item, today, errors)
        if calendar_date(item.get("observed")):
            observations[category] = item["observed"]
        value = item.get("value_or_ref")
        fields = EVIDENCE[category]
        if isinstance(fields, dict) and isinstance(value, dict):
            evidence[category] = {
                key: value[key]
                for key in fields
                if key in value and f"{path}.value_or_ref.{key}" not in malformed
            }
    model, language = evidence.get("model", {}), evidence.get("language", {})
    if "subscription_id" in model and model["subscription_id"] != subscription_id:
        errors.add(("evidence.model.value_or_ref.subscription_id", "mismatch"))
    if "tier" in language and language["tier"] != record.get("language_tier"):
        errors.add(("evidence.language.value_or_ref.tier", "mismatch"))
    if any(field == "sizing" or field.startswith("sizing.") for field in malformed):
        return errors
    sizing = record["sizing"]
    if not malformed and sizing["fingerprint"] != sizing_fingerprint(record, subscription_id):
        errors.add(("sizing.fingerprint", "mismatch"))
    _freshness("sizing.prices", sizing["prices"], today, errors)
    latest = max([sizing["prices"]["observed"], *observations.values()])
    for name, workload in sizing["workloads"].items():
        for source in workload["sources"]:
            _freshness(f"sizing.workloads.{name}.sources", source, today, errors)
            latest = max(latest, source["observed"])
    if "sizing" in observations and observations["sizing"] < latest:
        errors.add(("evidence.sizing.observed", "predates_inputs"))
    if "capacity" not in malformed:
        _capacity(record, model, language, errors)
    _schedule(sizing, errors)
    _cost(sizing, errors)
    return errors
