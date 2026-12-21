"""In-memory examples only. Never load environment settings, evidence or live API responses."""

import hashlib
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import httpx

RUN_CONTROL_SHA = "9" * 40
FIXTURE = Path(__file__).resolve().parents[1] / "synthetic_evaluation/fixture.json"
# Each substitution, and a missing profile, must be refused at every #192 gate.
SUBSTITUTIONS = {
    "suite": {
        "profile": "suite",
        "fixture_hash": "e" * 64,
        "expected_counts": {"cases": 2, "checks": 7},
        "expected_calls": {"model": 2, "detection": 3, "pii": 2},
    },
    "profile": {"profile": "suite"},
    "fixture": {"fixture_hash": "e" * 64},
    "counts": {"expected_counts": {"cases": 2, "checks": 7}},
    "calls": {"expected_calls": {"model": 1, "detection": 3, "pii": 1}},
    "source_sha": {"source_sha": "f" * 40},
    "digest": {"digest": "sha256:" + "f" * 64},
}
# Configuration refuses these alone; well-formed SHA and digest substitutions need a proof.
REFUSED = {
    "suite": "release.profile",
    "profile": "release.profile",
    "missing": "release.profile",
    "fixture": "release.fixture_hash",
    "counts": "release.expected_counts",
    "calls": "release.expected_calls",
}


def protected_promotion(variables, manifest_bytes):
    """A snapshot from protected deployment, separate from the dispatch transport."""
    app = variables["app_environment"]
    control = app["synthetic_controller"]
    record = app["synthetic_evaluation"]
    release = record["release"]
    return {
        "repository_id": release["repository_id"],
        "owner_id": control["owner_id"],
        "environment": "int",
        "subscription_id": variables["environment"]["subscription_id"],
        "tenant_id": variables["environment"]["tenant_id"],
        "resource_group": app["resource_group_name"],
        "deployment": app["container_apps"]["environment_name"],
        "version": 7,
        "controller": record["names"]["controller"],
        "api_client_id": control["api_client_id"],
        "controller_digest": control["digest"],
        "dispatch_client": "dispatch-client",
        "workflow": release["workflow"],
        "release_digest": release["digest"],
        "fingerprint": record["sizing"]["fingerprint"],
        "run_control_sha": RUN_CONTROL_SHA,
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
    }


def portable_timer(supervisor, monkeypatch):
    handlers = {}
    double = Mock(SIGALRM=14, SIGTERM=15, ITIMER_REAL=0)
    double.signal.side_effect = handlers.__setitem__
    double.raise_signal.side_effect = lambda sig: handlers[sig](sig, None)
    monkeypatch.setattr(supervisor, "signal", double)
    return double


class OversizedResponse(httpx.SyncByteStream):
    """Record how far a client reads, even when its caller catches all failures."""

    def __init__(self, limit: int):
        self.limit = limit
        self.events = []

    def __iter__(self):
        self.events.append("limit")
        yield b" " * self.limit
        self.events.append("overflow")
        yield b"sentinel"
        self.events.append("overread")
        yield b"{}"

    def close(self):
        self.events.append("closed")


def fixed_clock(seconds: int = 0) -> datetime:
    """UTC relative to the original dispatch, not the start of a replica."""
    return datetime(2026, 10, 15, 12, tzinfo=UTC) + timedelta(seconds=seconds)


def reviewed_release() -> dict[str, Any]:
    """The only admissible #192 profile: the reviewed smoke fixture and its exact totals."""
    return {
        "repository_id": 1430241032,
        "source_sha": "a" * 40,
        "digest": "sha256:" + "b" * 64,
        "pr": 101,
        "review_id": 102,
        "workflow": ".github/workflows/synthetic-evaluation.yml",
        "control_sha": "c" * 40,
        "run_id": 103,
        "attempt": 1,
        "artifact_id": 104,
        "checksum": "sha256:" + "d" * 64,
        "profile": "smoke",
        "fixture_hash": hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
        "expected_counts": {"cases": 1, "checks": 3},
        "expected_calls": {"model": 1, "detection": 1, "pii": 1},
        "image": "ghcr.io/perfectthymetech/allegro/synthetic-evaluation",
        "scan": "passed",
        "model_version": "2026-09-22",
    }


def substitute(release: dict[str, Any], fault: str) -> dict[str, Any]:
    release = deepcopy(release)
    if fault == "missing":
        del release["profile"]
    else:
        release.update(deepcopy(SUBSTITUTIONS[fault]))
    return release


def substituted_release(fault: str) -> dict[str, Any]:
    return substitute(reviewed_release(), fault)


def suite_release() -> dict[str, Any]:
    """A shared-protocol receipt binding for isolated doubles; never a #192 configuration."""
    return substituted_release("suite")


def combined_sizing() -> dict[str, Any]:
    """Invented rates: before reserve, 5 RPM, 8,000 TPM, 7 detection and 9 PII RPM."""
    observed = fixed_clock(-86400).date().isoformat()

    def workload(name: str, r: int, k: int, d: int, p: int) -> dict[str, Any]:
        return {
            "r": r,
            "k": k,
            "d": d,
            "p": p,
            "maxima": {
                "input_tokens": k // 2,
                "output_tokens": k // 2,
                "context_tokens": k,
                "documents": 1,
                "document_chars": 200,
                "request_bytes": 1000,
                "burst_per_second": 1,
                "seconds_per_case": 20,
                "detection_per_case": d // r,
                "pii_per_case": p // r,
            },
            "concurrency": 1,
            "time_budget": 120,
            "sources": [{"observed": observed, "ref": f"fixture-{name}"}],
        }

    return {
        "workloads": {
            "ci": workload("ci", r=2, k=1000, d=4, p=6),
            "application": workload("application", r=3, k=2000, d=3, p=3),
        },
        "reserve": {
            "rpm": 1,
            "tpm": 1000,
            "detection_rpm": 1,
            "pii_rpm": 1,
            "requests_per_second": 1,
            "tokens_per_second": 1000,
            "detection_per_second": 1,
            "pii_per_second": 1,
        },
        "schedule": {
            "model_calls": 2,
            "approval_seconds": 300,
            "queue_seconds": 60,
            "startup_seconds": 60,
            "evaluation_seconds": 120,
            "verification_seconds": 30,
            "cancellation_margin_seconds": 30,
            "backlog_cases": 3,
            "backlog_drain_seconds": 60,
        },
        "prices": {
            "observed": observed,
            "currency": "USD",
            "per_thousand_tokens": 0.01,
            "per_language_transaction": 0.01,
            "per_cpu_second": 0.001,
            "per_gib_second": 0.001,
            "control_per_run": 0.01,
            "telemetry_per_run": 0.01,
            "standing_per_hour": 0.5,
        },
        "cost_controls": {
            "cpu": 0.5,
            "memory_gib": 1,
            "replicas": 1,
            "timeout_seconds": 1800,
            "planned_run": 0.44,
            "residual_per_hour": 5.9,
            "alert_threshold": 10,
            "period_hours": 24,
            "currency": "USD",
            "recipient": "owner@example.invalid",
            "escalation": "escalation@example.invalid",
        },
        "fingerprint": "f" * 64,
    }


def synthetic_environment() -> dict[str, Any]:
    """Structurally complete, but deliberately not fingerprinted for any subscription."""
    values = {
        "model": {
            "subscription_id": "00000000-0000-4000-8000-000000000002",
            "eligibility": "fixture-subscription",
            "deployment": "gpt-6-luna",
            "version": "2026-09-22",
            "sku": "GlobalStandard",
            "rpm": 6,
            "tpm": 9000,
            "rpm_per_unit": 3,
            "tpm_per_unit": 5000,
            "requests_per_second": 3,
            "tokens_per_second": 4000,
            "input_tokens": 1000,
            "output_tokens": 1000,
            "context_tokens": 2000,
        },
        "language": {
            "availability": "fixture-language",
            "tier": "S0",
            "language": "en",
            "detection_rpm": 8,
            "pii_rpm": 10,
            "detection_per_second": 3,
            "pii_per_second": 3,
            "documents": 1,
            "document_chars": 200,
            "request_bytes": 1000,
        },
        "network_identity": {
            "model_private_endpoint": "fixture-model",
            "language_private_endpoint": "fixture-language",
            "private_dns": "fixture-dns",
            "managed_identities": "fixture-roles",
        },
        "handling": {
            "data_use": "fixture-terms",
            "provider_access": "fixture-access",
            "monitoring": "fixture-monitor",
            "retention": "fixture-retain",
            "deletion": "fixture-delete",
            "regional_processing_and_storage": "swedencentral",
            "global_processing": "inference-only",
        },
        "sizing": "fixture-calculation",
    }
    return {
        "mode": "enabled",
        "region": "swedencentral",
        "names": {
            "model": "fixture-model",
            "language": "fixture-language",
            "controller": "fixture-control",
            "job": "fixture-job",
            "storage": "fixturestorage",
        },
        "language_tier": "S0",
        "capacity": 2,
        "release": reviewed_release(),
        "sizing": combined_sizing(),
        "evidence": [
            {
                "category": category,
                "owner": "fixture-platform",
                "observed": fixed_clock().date().isoformat(),
                "value_or_ref": value,
            }
            for category, value in values.items()
        ],
    }


def redaction_sentinels() -> dict[str, str]:
    return {
        field: f"SYNTHETIC_MUST_NOT_REPORT_{field.upper()}"
        for field in ("sample", "prompt", "output", "language", "exception", "azure_log")
    }


def github_responses() -> dict[str, Any]:
    """REST response bodies for an approved PR, its build and a distinct run dispatch."""
    release = reviewed_release()
    author = {"id": 11, "login": "fixture-author", "type": "User"}
    reviewer = {"id": 12, "login": "fixture-reviewer", "type": "User"}
    repo = {"id": release["repository_id"], "full_name": "PerfectThymeTech/allegro"}
    return {
        "pull": {
            "number": release["pr"],
            "user": author,
            "head": {"sha": release["source_sha"], "repo": repo},
            "base": {"ref": "main", "repo": repo.copy()},
        },
        "commit": {"sha": release["source_sha"], "author": author.copy()},
        "reviews": [
            {
                "id": release["review_id"],
                "user": reviewer,
                "state": "APPROVED",
                "commit_id": release["source_sha"],
                "submitted_at": fixed_clock(-3600).isoformat(),
            }
        ],
        "permission": {"permission": "write", "user": reviewer.copy()},
        "artifact": {
            "id": release["artifact_id"],
            "digest": release["checksum"],
            "expired": False,
            "workflow_run": {"id": release["run_id"], "head_sha": release["control_sha"]},
        },
        "dispatch": {
            "id": 105,
            "run_attempt": 1,
            "event": "workflow_dispatch",
            "head_branch": "main",
            "head_sha": RUN_CONTROL_SHA,
            "path": release["workflow"],
            "repository": repo.copy(),
            "created_at": fixed_clock().isoformat(),
        },
    }


def successful_exit(control):
    control.clock[0] = fixed_clock(560).timestamp()
    props = control.responses["execution"]["properties"]
    props["status"] = "Succeeded"
    props["endTime"] = fixed_clock(540).isoformat()
    return props


def arm_responses() -> dict[str, Any]:
    """Container Apps 2026-07-01 Start and named execution GET bodies, not a verdict."""
    release = reviewed_release()
    name = "fixture-job-abcdefg"
    execution = {
        "name": name,
        "id": (
            "/subscriptions/00000000-0000-4000-8000-000000000002/resourceGroups/rg-test-apps"
            f"/providers/Microsoft.App/jobs/fixture-job/executions/{name}"
        ),
    }
    container = {
        "name": "evaluator",
        "image": f"{release['image']}@{release['digest']}",
        "resources": {"cpu": 0.5, "memory": "1Gi"},
    }
    replica = {
        "name": f"{name}-0",
        "containers": [{"name": container["name"], "status": "Succeeded", "code": 0}],
    }
    return {
        "start": execution,
        "execution": {
            **execution,
            "properties": {
                "startTime": fixed_clock(420).isoformat(),
                "endTime": fixed_clock(540).isoformat(),
                "status": "Succeeded",
                "template": {"containers": [container], "initContainers": []},
                "detailedStatus": {"replicas": [replica]},
            },
        },
    }
