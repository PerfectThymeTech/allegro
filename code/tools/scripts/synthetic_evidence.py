"""Offline validation of synthetic evaluation inputs. No approval or provider lookups."""

import math
import re
from datetime import date
from typing import Any

type Errors = set[tuple[str, str]]
type Record = dict[str, Any]

REGION = "swedencentral"
MODEL = "gpt-6-luna"
VERSION = "2026-09-22"
REFERENCE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,38}")
ACCOUNT = re.compile(r"[a-z0-9][a-z0-9-]{0,62}[a-z0-9]")
APP = re.compile(r"[a-z](?!.*--)[a-z0-9-]{0,30}[a-z0-9]")
EMAIL = re.compile(r"[A-Za-z0-9._+-]{1,39}@[A-Za-z0-9-]{1,39}(?:\.[A-Za-z0-9-]{1,39})+")
HASH = re.compile(r"[0-9a-f]{64}")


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
    "reserve": counts("rpm", "tpm", "detection_rpm", "pii_rpm"),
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
    **counts("repository_id", "pr", "review_id", "run_id", "attempt", "artifact_id"),
    "source_sha": re.compile("[0-9a-f]{40}"),
    "control_sha": re.compile("[0-9a-f]{40}"),
    "digest": re.compile("sha256:[0-9a-f]{64}"),
    "checksum": re.compile("sha256:[0-9a-f]{64}"),
    "fixture_hash": HASH,
    "expected_counts": counts("cases", "checks"),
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
    "language_tier": re.compile("S|S0"),
    "capacity": positive_int,
    "release": RELEASE,
    "sizing": SIZING,
    "evidence": list,
}


def _check(value: Any, schema: Any, path: str, errors: Errors) -> None:
    """Visit declared keys only: neither input values nor unexpected keys enter diagnostics."""
    if isinstance(schema, dict) and isinstance(value, dict):
        if value.keys() - schema.keys():
            errors.add((path, "unknown_key"))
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
    if isinstance(schema, re.Pattern):
        valid = isinstance(value, str) and schema.fullmatch(value) is not None
    elif schema is list:
        valid = isinstance(value, list)
    elif callable(schema):
        valid = schema(value)
    else:
        valid = isinstance(schema, str) and value == schema
    if not valid:
        errors.add((path, "invalid_format"))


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
        items = record.get("evidence")
        for item in items if isinstance(items, list) else []:
            category = item.get("category") if isinstance(item, dict) else None
            if not isinstance(category, str) or category not in EVIDENCE:
                errors.add(("evidence", "invalid_category"))
                continue
            path = f"evidence.{category}"
            if category in seen:
                errors.add((path, "duplicate"))
            seen.add(category)
            fields = {
                "category": category,
                "owner": REFERENCE,
                "observed": calendar_date,
                "value_or_ref": EVIDENCE[category],
            }
            if "expiry" in item:
                fields["expiry"] = calendar_date
            _check(item, fields, path, errors)
        for category in EVIDENCE.keys() - seen:
            errors.add((f"evidence.{category}", "missing"))
    else:
        errors.add(("mode", "invalid_format"))
    return errors
