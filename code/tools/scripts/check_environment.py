"""Verifies a deployed environment against its description (FR-028, FR-029, FR-037, FR-042).

Reads the `environment_manifest` output (a JSON file) and the reviewed environment files, asks
Azure Resource Manager and Microsoft Graph for read-only state through the Azure CLI sign-in of the
caller, and reports one result per check. Output holds names, identifiers, public image references
and fixed reason codes; never secrets or setting values. Exit code 0 only when nothing failed.
"""

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal, Protocol
from urllib.parse import unquote_plus, urlsplit

import httpx
from ci import ROOT
from validate_environment import (
    APP_NAME,
    DIGEST,
    SHELL_LABELS,
    TAG,
    valid_management_shell,
    valid_shell_binding,
)
from websockets.sync.client import connect as websocket_connect

ENVIRONMENTS = ROOT / "code/infra/environments"
ALLOWED_SKIP = "public_access_disabled"
GRAPH = "https://graph.microsoft.com/v1.0"
ARM = "https://management.azure.com"
# The identity script creates a new sign-in secret only within this time before the end.
SIGNIN_SECRET_DAYS = 14
REVISION_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
READY_REVISION_STATES = ("Running", "RunningAtMaxScale", "Processing")
SUPPORTED_RUNNING_STATES = (
    *READY_REVISION_STATES,
    "Stopped",
    "Failed",
    "Degraded",
    "Activating",
    "ActivationFailed",
)
MAX_REVISION_PAGES = 100
IMAGE_REPOSITORY = r"[A-Za-z0-9][A-Za-z0-9.-]*(?::[0-9]+)?(?:/[A-Za-z0-9][A-Za-z0-9._-]*)+"
IMAGE_REFERENCE = re.compile(
    rf"{IMAGE_REPOSITORY}(?::[A-Za-z0-9_][A-Za-z0-9_.-]{{0,127}})?(?:@{DIGEST.pattern})?"
)
# On Windows the Azure CLI is `az.cmd`, which a bare `az` does not start.
AZ = shutil.which("az") or "az"
API_VERSIONS = {
    # 2025-07-01 is the first stable version that returns publicNetworkAccess.
    "microsoft.app/managedenvironments": "2025-07-01",
    "microsoft.app/containerapps": "2024-03-01",
    "microsoft.documentdb/databaseaccounts": "2024-05-15",
    "microsoft.keyvault/vaults": "2023-07-01",
    "microsoft.operationalinsights/workspaces": "2023-09-01",
    "microsoft.insights/actiongroups": "2023-01-01",
    "microsoft.cognitiveservices/accounts": "2024-10-01",
    "microsoft.network/privateendpoints": "2024-05-01",
    "microsoft.network/networksecuritygroups": "2024-05-01",
    "microsoft.network/routetables": "2024-05-01",
    "microsoft.storage/storageaccounts": "2023-05-01",
}
RUNTIME_SETTINGS = (
    "CALLER_MODE AZURE_CLIENT_ID CALLER_REVIEW_REFERENCE CALLER_COSMOS_ENDPOINT "
    "CALLER_COSMOS_DATABASE CALLER_TEXT_HISTORY_TTL_SECONDS CALLER_MANAGEMENT_ENDPOINT "
    "CALLER_RECORDS_ENABLED CALLER_RECORD_PRODUCTION_TTL_SECONDS CALLER_RECORD_TEST_TTL_SECONDS "
    "CALLER_MANAGEMENT_AUDIENCE CALLER_TEXT_ENDPOINT CALLER_TEXT_DEPLOYMENT CALLER_LIVE_ENDPOINT "
    "CALLER_LIVE_REGION CALLER_LIVE_VOICE CALLER_APPROVED_HOSTS CALLER_MAX_INPUT_TOKENS "
    "CALLER_MAX_OUTPUT_TOKENS CALLER_AVAILABLE_LIVE_SESSIONS CALLER_MANAGER_ISSUER "
    "CALLER_MANAGER_AUDIENCE CALLER_PERMIT_VERIFICATION_KEYS CALLER_MAX_CLOCK_SKEW_SECONDS "
    "CALLER_TENANT_ID CALLER_WORKLOAD_AUDIENCE CALLER_WORKLOAD_ROLE CALLER_WORKLOAD_PRINCIPAL_ID"
).split()
MANAGEMENT_SETTINGS = (
    "CALLER_MODE AZURE_CLIENT_ID CALLER_REVIEW_REFERENCE CALLER_REVIEWED_FINGERPRINT "
    "CALLER_COSMOS_ENDPOINT CALLER_COSMOS_DATABASE CALLER_AUDIT_RETENTION_SECONDS "
    "CALLER_TENANT_ID CALLER_ENTRA_CLIENT_ID CALLER_ENTRA_CLIENT_SECRET CALLER_API_AUDIENCE "
    "CALLER_MANAGER_ROLE CALLER_MANAGER_SCOPE CALLER_TEST_ROLE CALLER_RUNTIME_ROLE "
    "CALLER_MANAGEMENT_ORIGIN CALLER_RUNTIME_ENDPOINT CALLER_RUNTIME_AUDIENCE "
    "CALLER_RUNTIME_CLIENT_ID "
    "CALLER_PERMIT_ISSUER CALLER_PERMIT_AUDIENCE CALLER_SIGNING_KEY_ID CALLER_SIGNING_KEY_PEM "
    "CALLER_PUBLIC_ORIGIN"
).split()
SECRET_SETTINGS = {"CALLER_ENTRA_CLIENT_SECRET", "CALLER_SIGNING_KEY_PEM"}
APP_SETTINGS = {"runtime": RUNTIME_SETTINGS, "management": MANAGEMENT_SETTINGS}


class Access(Protocol):
    """Read-only access to Resource Manager and Graph; the real one wraps the Azure CLI."""

    def arm(self, path: str, api_version: str) -> dict[str, Any]: ...

    def arm_post(self, path: str, api_version: str, body: dict[str, Any]) -> int: ...

    def graph(self, path: str) -> dict[str, Any]: ...

    def token(self, resource: str) -> str: ...


class CliAccess:
    def _rest(self, method: str, url: str, body: dict[str, Any] | None = None) -> str:
        command = [AZ, "rest", "--method", method, "--url", url, "--only-show-errors"]
        if body is not None:
            command += ["--body", json.dumps(body), "--headers", "Content-Type=application/json"]
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            check=False,
        )
        if result.returncode != 0:
            raise LookupError("request_failed")
        return result.stdout

    def arm(self, path: str, api_version: str) -> dict[str, Any]:
        separator = "&" if "?" in path else "?"
        output = self._rest("get", f"{ARM}{path}{separator}api-version={api_version}")
        return json.loads(output or "{}")

    def arm_post(self, path: str, api_version: str, body: dict[str, Any]) -> int:
        self._rest("post", f"{ARM}{path}?api-version={api_version}", body)
        return 202

    def graph(self, path: str) -> dict[str, Any]:
        return json.loads(self._rest("get", f"{GRAPH}{path}") or "{}")

    def token(self, resource: str) -> str:
        """An access token of the signed-in identity for the resource; never printed."""
        result = subprocess.run(
            [
                AZ,
                "account",
                "get-access-token",
                "--resource",
                resource,
                "--query",
                "accessToken",
                "--output",
                "tsv",
                "--only-show-errors",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        value = result.stdout.strip()
        if result.returncode != 0 or not value:
            raise LookupError("token_unavailable")
        return value


@dataclass
class Check:
    id: str
    service: str
    status: str
    detail: str


@dataclass
class LatestHealth:
    healthy: bool = False
    reason: str = "no revision"


@dataclass(frozen=True)
class RecipientEvidence:
    image: str | None
    weight: int
    active: bool | None
    healthy: bool | None
    reasons: tuple[str, ...]


@dataclass
class ImageEvidence:
    template_matches: bool | None = None
    # None until the selector has validated the entire collection.
    zero_weight_count: int | None = None
    recipients: list[RecipientEvidence] = field(default_factory=list)
    latest_diagnostic: LatestHealth | None = None


@dataclass
class RolloutCapture:
    """Opt-in evidence for offline replay, separate from delivery check output."""

    latest: dict[str, LatestHealth] = field(default_factory=dict)
    images: dict[str, ImageEvidence] = field(default_factory=dict)


@dataclass
class Context:
    environment: str
    manifest: dict[str, Any]
    files: dict[str, Any]
    access: Access
    http: httpx.Client | None = None
    sleep: Callable[[float], None] = time.sleep
    clock: Callable[[], float] = time.monotonic
    wait_seconds: int = 300
    functional: bool = False
    test_alert: bool = False
    tester_token: str | None = field(default=None, repr=False)
    connect: Callable[..., Any] = websocket_connect
    results: list[Check] = field(default_factory=list)
    rollout_deadline: float | None = field(default=None, init=False)
    capture: RolloutCapture | None = field(default=None, repr=False)


def api_version(resource_id: str) -> str:
    match = re.search(r"/providers/([^/]+/[^/]+)/", resource_id, re.IGNORECASE)
    if match is None or match.group(1).lower() not in API_VERSIONS:
        raise ValueError("unknown_resource_type")
    return API_VERSIONS[match.group(1).lower()]


def fetch(context: Context, resource_id: str) -> dict[str, Any] | None:
    try:
        return context.access.arm(resource_id, api_version(resource_id))
    except LookupError, OSError, ValueError, subprocess.TimeoutExpired:
        return None


def apps(context: Context) -> dict[str, dict[str, Any]]:
    return context.manifest["container_apps"]


def passed(check_id: str, service: str, detail: str) -> Check:
    return Check(check_id, service, "pass", detail)


def failed(check_id: str, service: str, detail: str) -> Check:
    return Check(check_id, service, "fail", detail)


def services_provisioned(context: Context) -> Check:
    names = {
        "container_environment": context.manifest["services"]["container_environment"],
        "data_store": context.manifest["services"]["data_store_id"],
        "secret_store": context.manifest["services"]["secret_store_id"],
        "workspace": context.manifest["services"]["workspace_id"],
        "action_group": context.manifest["services"]["action_group_id"],
        "model_account": context.manifest["services"]["model_account_id"],
        **{f"app_{name}": app["id"] for name, app in apps(context).items()},
    }
    problems = []
    for name, resource_id in names.items():
        resource = fetch(context, resource_id)
        properties = (resource or {}).get("properties", {})
        if resource is None:
            problems.append(f"{name}: missing")
        elif properties.get("provisioningState") not in {"Succeeded", None}:
            problems.append(f"{name}: provisioning state {properties.get('provisioningState')}")
        elif name in {"data_store", "secret_store"} and (
            properties.get("publicNetworkAccess") != "Disabled"
        ):
            problems.append(f"{name}: public access is not disabled")
    if problems:
        return failed("services-provisioned", "all", "; ".join(problems))
    return passed("services-provisioned", "all", f"{len(names)} services present")


def settings_complete(context: Context) -> Check:
    problems = []
    environment = context.files.get("app_environment", {})
    binding = environment.get("recordings")
    application = environment.get("application", {})
    enabled = application.get("records_enabled")
    enabled = False if enabled is None else enabled
    storage = environment.get("data_store", {}).get("records_storage_enabled")
    storage = False if storage is None else storage
    production_ttl = application.get("record_production_ttl", 7776000)
    test_ttl = application.get("record_test_ttl", 2592000)
    if (
        any(type(value) is not bool for value in (enabled, storage))
        or (enabled and not storage)
        or (storage and context.environment != "int")
        or any(
            type(ttl) is not int or not 1 <= ttl <= longest
            for ttl, longest in ((production_ttl, 7776000), (test_ttl, 2592000))
        )
    ):
        return failed("settings-complete", "runtime", "invalid conversation record settings")
    metadata = {
        "CALLER_RECORDS_ENABLED": str(enabled).lower(),
        "CALLER_RECORD_PRODUCTION_TTL_SECONDS": str(production_ttl),
        "CALLER_RECORD_TEST_TTL_SECONDS": str(test_ttl),
    }
    if not valid_management_shell(application, context.environment):
        return failed("settings-complete", "management", "invalid management shell selection")
    shell_keys = {
        "CALLER_" + key.upper() for key in SHELL_LABELS | {"environment_code", "management_shell"}
    }
    shell = {}
    if "shell_v2" in application:
        labels = application["shell_v2"]
        if not valid_shell_binding(labels):
            return failed("settings-complete", "management", "invalid shell display settings")
        shell = {"CALLER_" + key.upper(): value for key, value in labels.items()}
        shell["CALLER_ENVIRONMENT_CODE"] = context.environment.upper()
    if application.get("management_shell") == "v2":
        shell["CALLER_MANAGEMENT_SHELL"] = "v2"
    for name, app in apps(context).items():
        resource = fetch(context, app["id"])
        if resource is None:
            problems.append(f"{name}: missing")
            continue
        containers = resource["properties"]["template"]["containers"]
        settings = containers[0].get("env", [])
        env = {item["name"]: item for item in settings}
        record_settings = [item for item in settings if item["name"] in metadata]
        expected_records = metadata if name == "runtime" else {}
        if len(record_settings) != len(expected_records) or any(
            item.get("secretRef") or item.get("value") != expected_records[item["name"]]
            for item in record_settings
        ):
            problems.append(f"{name}: conversation record settings do not match")
        actual = {key: env[key].get("value") for key in shell_keys & env.keys()}
        if actual != (shell if name == "management" else {}):
            problems.append(f"{name}: shell settings do not match")
        recording_keys = {
            "CALLER_RECORDING_ACCOUNT",
            "CALLER_RECORDING_ENVIRONMENT",
            "CALLER_TEST_RECORDING_ENABLED",
        }
        expected = {}
        if binding is not None:
            expected["CALLER_RECORDING_ACCOUNT"] = binding["account_name"]
            expected["CALLER_RECORDING_ENVIRONMENT"] = context.environment
            if name == "runtime":
                expected["CALLER_TEST_RECORDING_ENABLED"] = str(
                    binding.get("enabled", False)
                ).lower()
        if {key: env[key].get("value") for key in recording_keys & env.keys()} != expected:
            problems.append(f"{name}: recording settings do not match")
        audio = audio_deployment(context) if name == "runtime" else None
        speech = {"CALLER_AUDIO_DEPLOYMENT": audio} if audio is not None else {}
        if {
            key: env[key].get("value") for key in {"CALLER_AUDIO_DEPLOYMENT"} & env.keys()
        } != speech:
            problems.append(f"{name}: speech model setting does not match")
        fast = fast_deployment(context) if name == "runtime" else None
        fast_setting = {"CALLER_TEXT_FAST_DEPLOYMENT": fast} if fast is not None else {}
        if {
            key: env[key].get("value") for key in {"CALLER_TEXT_FAST_DEPLOYMENT"} & env.keys()
        } != fast_setting:
            problems.append(f"{name}: fast text model setting does not match")
        voice = voice_settings(context) if name == "runtime" else {}
        voice_keys = {"CALLER_LIVE_DEPLOYMENT", "CALLER_LIVE_MODEL"}
        if {key: env[key].get("value") for key in voice_keys & env.keys()} != voice:
            problems.append(f"{name}: voice model settings do not match")
        gate = {"CALLER_QUALITY_GATE": "required"}
        required = name == "management" and quality_gate_required(context)
        if {key: env[key].get("value") for key in gate.keys() & env.keys()} != (
            gate if required else {}
        ):
            problems.append(f"{name}: release gate setting does not match")
        missing = sorted(set(APP_SETTINGS[name]) - set(env))
        if missing:
            problems.append(f"{name}: missing settings {', '.join(missing)}")
        plain = sorted(
            key
            for key in SECRET_SETTINGS & set(env)
            if env[key].get("value") or not env[key].get("secretRef")
        )
        if plain:
            problems.append(f"{name}: secret settings not by reference {', '.join(plain)}")
        secrets = resource["properties"].get("configuration", {}).get("secrets") or []
        if any(secret.get("value") for secret in secrets):
            problems.append(f"{name}: a secret is stored as a plain value")
    if problems:
        return failed("settings-complete", "container-apps", "; ".join(problems))
    return passed(
        "settings-complete", "container-apps", "all settings present, secrets by reference"
    )


def object_at(data: object, *path: str) -> dict[str, Any]:
    for key in path:
        if not isinstance(data, dict):
            return {}
        data = data.get(key)
    return data if isinstance(data, dict) else {}


def app_properties(context: Context, app_id: str) -> dict[str, Any]:
    return object_at(fetch(context, app_id), "properties")


def revision_reason(state: dict[str, Any]) -> str | None:
    detail = state.get("runningStateDetails")
    if isinstance(detail, str) and detail in (
        "ImagePullBackOff",
        "ErrImagePull",
        "CrashLoopBackOff",
        "start_reason_settings_missing",
    ):
        return detail
    return None


def revision_health(state: dict[str, Any]) -> tuple[bool, str]:
    health, running = state.get("healthState"), state.get("runningState")
    healthy = health == "Healthy" and running in (None, *READY_REVISION_STATES)
    if detail := revision_reason(state):
        return healthy, detail
    reasons = []
    if health in ("Healthy", "Unhealthy", "None", "Unknown"):
        reasons.append(health)
    if running in SUPPORTED_RUNNING_STATES:
        reasons.append(running)
    return healthy, "/".join(reasons) or "unknown"


def revision_state(
    context: Context,
    app: dict[str, Any],
    properties: dict[str, Any] | None = None,
    *,
    listed_failure: str | None = None,
    listed_state_fallback: str | None = None,
    evidence: LatestHealth | None = None,
) -> tuple[bool, str]:
    if properties is None:
        properties = app_properties(context, app["id"])
    latest = properties.get("latestRevisionName")
    if not isinstance(latest, str) or not REVISION_NAME.fullmatch(latest):
        return False, "no revision"
    revision = fetch_revision(context, app["id"], latest)
    state = object_at(revision, "properties")
    if listed_failure is not None:
        healthy, reason = False, revision_reason(state) or listed_failure
    else:
        healthy, reason = revision_health(state)
        if not healthy and listed_state_fallback is not None:
            reason = revision_reason(state) or listed_state_fallback
    if evidence is not None:
        evidence.healthy, evidence.reason = healthy, reason
    return healthy, f"{latest}: {reason}"


def fetch_revision(context: Context, app_id: str, revision: str) -> dict[str, Any] | None:
    try:
        return context.access.arm(
            f"{app_id}/revisions/{revision}", API_VERSIONS["microsoft.app/containerapps"]
        )
    except LookupError, OSError, ValueError, subprocess.TimeoutExpired:
        return None


def wait_for_rollout(context: Context, deadline: float | None) -> bool:
    if deadline is None:
        return False
    remaining = deadline - context.clock()
    if remaining <= 0:
        return False
    context.sleep(min(10, remaining))
    return True


def revisions_healthy(context: Context) -> Check:
    context.rollout_deadline = None
    deadline = context.clock() + context.wait_seconds
    pending = dict(apps(context))
    detail = {}
    while pending:
        for name, app in list(pending.items()):
            latest = None
            if context.capture is not None:
                latest = context.capture.latest[name] = LatestHealth()
            healthy, detail[name] = revision_state(context, app, evidence=latest)
            if healthy:
                del pending[name]
        if not pending or not wait_for_rollout(context, deadline):
            break
    if pending:
        reasons = "; ".join(f"{name}: {detail[name]}" for name in pending)
        return failed("revisions-healthy", "container-apps", reasons)
    context.rollout_deadline = deadline
    return passed("revisions-healthy", "container-apps", "latest revisions healthy")


def expected_image(context: Context, key: str) -> str | None:
    pin = object_at(context.files, "app_environment", "container_apps", key, "image")
    repository = pin.get("repository")
    if not isinstance(repository, str) or not re.fullmatch(IMAGE_REPOSITORY, repository):
        return None
    tag, digest = pin.get("tag"), pin.get("digest")
    if digest is None and isinstance(tag, str) and TAG.fullmatch(tag):
        return f"{repository}:{tag}"
    if tag is None and isinstance(digest, str) and DIGEST.fullmatch(digest):
        return f"{repository}@{digest}"
    return None


def template_image(properties: dict[str, Any]) -> str | None:
    containers = object_at(properties, "template").get("containers")
    if not isinstance(containers, list) or len(containers) != 1:
        return None
    image = object_at(containers[0]).get("image")
    return image if isinstance(image, str) and IMAGE_REFERENCE.fullmatch(image) else None


def image_matches(expected: str, actual: str) -> bool:
    registry, _, image = expected.partition("/")
    actual_registry, _, actual_image = actual.partition("/")
    return registry.lower() == actual_registry.lower() and image == actual_image


def revision_continuation(link: str, collection: str, version: str) -> str | None:
    if not isinstance(link, str) or re.search(r"[\x00-\x20#]|%(?![0-9A-Fa-f]{2})", link):
        return None
    url = urlsplit(link)
    if f"{url.scheme}://{url.netloc.lower()}" != ARM or url.path.lower() != collection.lower():
        return None
    # Keep opaque continuation tokens intact. CliAccess supplies the API version itself.
    query = []
    has_version = False
    for part in url.query.split("&"):
        key, _, value = part.partition("=")
        if not key or not value:
            return None
        if unquote_plus(key).lower() == "api-version":
            if has_version or unquote_plus(value) != version:
                return None
            has_version = True
        else:
            query.append(part)
    return f"{collection}?{'&'.join(query)}" if query else None


def image_omitted(state: dict[str, Any]) -> bool:
    template = state.get("template", {})
    if not isinstance(template, dict):
        return False
    if "containers" not in template:
        return True
    containers = template["containers"]
    return (
        isinstance(containers, list)
        and len(containers) == 1
        and isinstance(containers[0], dict)
        and "image" not in containers[0]
    )


def serving_detail(
    context: Context, app_id: str, name: str, state: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    missing_image = image_omitted(state)
    has_failure = state.get("active") is False or not revision_health(state)[0]
    listed_reason = revision_reason(state)
    missing_diagnostics = has_failure and ("runningState" not in state or listed_reason is None)
    if not (missing_image or missing_diagnostics) and "active" in state and "healthState" in state:
        return state, {}
    detail = object_at(fetch_revision(context, app_id, name))
    if detail.get("name", name) != name:
        return state, {}
    fields = object_at(detail, "properties")
    merged = {**fields, **state}
    if missing_image and "template" in fields:
        merged["template"] = fields["template"]
    # Fill gaps without letting a passing state from either read mask a failure.
    if state.get("active") is True and "active" in fields:
        merged["active"] = fields["active"]
    if state.get("healthState") == "Healthy" and "healthState" in fields:
        merged["healthState"] = fields["healthState"]
    if state.get("runningState") in (None, *READY_REVISION_STATES) and "runningState" in fields:
        merged["runningState"] = fields["runningState"]
    if not has_failure or listed_reason is None:
        merged["runningStateDetails"] = revision_reason(fields) or listed_reason
    return merged, fields


@dataclass
class RevisionSnapshot:
    serving: dict[str, dict[str, Any]]
    latest_failure: str | None
    latest_state_fallback: str | None
    zero_weight_count: int


def serving_revisions(context: Context, app_id: str, latest: object) -> RevisionSnapshot | None:
    collection = f"{app_id}/revisions"
    version = API_VERSIONS["microsoft.app/containerapps"]
    path: str | None = collection
    pages: set[str] = set()
    names = set()
    serving = {}
    latest_failure = None
    latest_state_fallback = None
    total_weight = 0
    while path:
        if path in pages or len(pages) >= MAX_REVISION_PAGES:
            return None
        pages.add(path)
        try:
            page = object_at(context.access.arm(path, version))
            rows = page.get("value")
            if not isinstance(rows, list):
                return None
            link = page.get("nextLink")
            if link is not None:
                path = revision_continuation(link, collection, version)
                if not path:
                    return None
            else:
                path = None
        except LookupError, OSError, ValueError, subprocess.TimeoutExpired:
            return None
        for row in rows:
            name = object_at(row).get("name")
            state = object_at(row, "properties")
            weight = state.get("trafficWeight")
            if not isinstance(name, str) or not REVISION_NAME.fullmatch(name) or name in names:
                return None
            names.add(name)
            if type(weight) is not int or not 0 <= weight <= 100:
                return None
            total_weight += weight
            if weight:
                serving[name] = state
            elif name == latest:
                healthy, reason = revision_health(state)
                if not healthy:
                    latest_failure = revision_reason(state)
                    if latest_failure is None and reason != "unknown":
                        latest_state_fallback = reason

    if total_weight not in (0, 100):
        return None
    return RevisionSnapshot(
        dict(sorted(serving.items())),
        latest_failure,
        latest_state_fallback,
        len(names) - len(serving),
    )


@dataclass
class ImageObservation:
    status: Literal["pass", "fail", "stale"]
    detail: str


def observe_recipient(
    revision: str,
    state: dict[str, Any],
    expected: str,
    named: dict[str, Any],
    configured: str,
    evidence: ImageEvidence | None = None,
) -> ImageObservation:
    actual = template_image(state)
    named_image = template_image(named)
    malformed = named_image is None and not image_omitted(named)
    conflict = (
        actual is not None and named_image is not None and not image_matches(actual, named_image)
    )
    active = state.get("active")
    healthy, reason = revision_health(state)
    unreadable = (
        not actual
        or malformed
        or conflict
        or not isinstance(active, bool)
        or not isinstance(state.get("healthState"), str)
        or not isinstance(state.get("runningState"), str | None)
    )
    causes = []
    if unreadable:
        causes.append("revisions_unreadable")
    if active is False:
        causes.append("inactive")
    if not healthy:
        causes.append("unhealthy")
    if active is False or not healthy:
        causes.append(reason)
    observed = actual or named_image
    mismatch = conflict or (observed is not None and not image_matches(expected, observed))
    if mismatch:
        causes.append("image_mismatch")
    if evidence is not None:
        evidence.recipients.append(
            RecipientEvidence(
                image=None if conflict else actual,
                weight=state["trafficWeight"],
                active=active if isinstance(active, bool) else None,
                healthy=healthy if isinstance(state.get("healthState"), str) else None,
                reasons=tuple(causes),
            )
        )
    if not causes:
        return ImageObservation("pass", f"{revision} {actual}")
    if conflict:
        reference = f"list image {actual}, named image {named_image}"
    elif malformed and actual:
        reference = f"list image {actual}"
    elif actual is None and named_image is not None:
        reference = f"named image {named_image}"
    else:
        reference = f"served {actual}" if actual else f"configured {configured}"
    return ImageObservation(
        "stale" if mismatch and not unreadable else "fail",
        f"{revision} {reference}, {', '.join(causes)}",
    )


def observe_image(context: Context, key: str) -> ImageObservation:
    evidence = None
    if context.capture is not None:
        # Replace even on early failure: never carry recipients across attempts.
        evidence = context.capture.images[key] = ImageEvidence()
    app = object_at(context.manifest, "container_apps", key)
    name, app_id = app.get("name"), app.get("id")
    expected = expected_image(context, key)
    if not isinstance(name, str) or not APP_NAME.fullmatch(name):
        return ImageObservation(
            "fail", f"{key}: expected {expected or 'unknown'}, invalid_app_name"
        )
    if expected is None:
        return ImageObservation("fail", f"{name}: invalid_image_pin")
    prefix = f"{name}: expected {expected}, "
    if not isinstance(app_id, str) or not re.fullmatch(
        rf"/subscriptions/[^/?#]+/resourceGroups/[^/?#]+/providers/Microsoft\.App/containerApps/{name}",
        app_id,
        re.IGNORECASE,
    ):
        return ImageObservation("fail", prefix + "invalid_app_id")
    properties = app_properties(context, app_id)
    if not properties:
        return ImageObservation("fail", prefix + "app_unreadable")

    image = template_image(properties)
    latest = properties.get("latestRevisionName")
    problems = []
    references = []
    snapshot = None
    serving = {}
    terminal = True
    matches = image_matches(expected, image) if image is not None else None
    if evidence is not None:
        evidence.template_matches = matches
    if image is None or not matches:
        problems.append(
            f"configured {image}, template_mismatch" if image else "template_unreadable"
        )
    else:
        snapshot = serving_revisions(context, app_id, latest)
        if snapshot is not None:
            serving = snapshot.serving
            if evidence is not None:
                evidence.zero_weight_count = snapshot.zero_weight_count
                latest_reason = snapshot.latest_failure or snapshot.latest_state_fallback
                if latest_reason:
                    evidence.latest_diagnostic = LatestHealth(False, latest_reason)
        if not serving:
            reason = "revisions_unreadable" if snapshot is None else "no_serving_revision"
            problems.append(f"configured {image}, {reason}")

        terminal = not serving
        for revision, state in serving.items():
            completed, named = serving_detail(context, app_id, revision, state)
            recipient = observe_recipient(revision, completed, expected, named, image, evidence)
            if recipient.status == "pass":
                references.append(f"{name} {recipient.detail}")
            else:
                problems.append(recipient.detail)
                terminal |= recipient.status == "fail"

    if not problems:
        return ImageObservation("pass", "; ".join(references))
    if not isinstance(latest, str) or latest not in serving:
        diagnostic = None
        if evidence is not None:
            diagnostic = evidence.latest_diagnostic = LatestHealth()
        healthy, reason = revision_state(
            context,
            app,
            properties,
            listed_failure=snapshot.latest_failure if snapshot else None,
            listed_state_fallback=snapshot.latest_state_fallback if snapshot else None,
            evidence=diagnostic,
        )
        if not healthy:
            problems.append(reason)
    return ImageObservation("fail" if terminal else "stale", prefix + "; ".join(problems))


def images_running(context: Context) -> Check:
    observations = {key: observe_image(context, key) for key in ("runtime", "management")}
    pending = [key for key, item in observations.items() if item.status == "stale"]
    while pending and wait_for_rollout(context, context.rollout_deadline):
        for key in pending:
            observations[key] = observe_image(context, key)
        pending = [key for key in pending if observations[key].status == "stale"]
    problems = [item.detail for item in observations.values() if item.status != "pass"]
    if problems:
        return failed("images-running", "container-apps", "; ".join(problems))
    return passed(
        "images-running", "container-apps", "; ".join(item.detail for item in observations.values())
    )


def public_access_matches(context: Context) -> Check:
    access = context.manifest["public_access"]
    enabled = access["enabled"]
    problems = []
    environment = fetch(context, context.manifest["services"]["container_environment"]) or {}
    state = environment.get("properties", {}).get("publicNetworkAccess")
    if state != ("Enabled" if enabled else "Disabled"):
        problems.append("environment public network access does not match")
    for name, app in apps(context).items():
        resource = fetch(context, app["id"])
        if resource is None:
            problems.append(f"{name}: app_unreadable")
            continue
        ingress = resource.get("properties", {}).get("configuration", {}).get("ingress") or {}
        if bool(ingress.get("external")) != enabled:
            problems.append(f"{name}: external ingress does not match")
        rules = {rule.get("ipAddressRange") for rule in ingress.get("ipSecurityRestrictions") or []}
        if enabled and rules != set(access["allowed_cidrs"]):
            problems.append(f"{name}: allow-list rules do not match")
    if problems:
        return failed("public-access-matches", "network", "; ".join(problems))
    if not enabled:
        return passed("public-access-matches", "network", "public access is off")
    if "0.0.0.0/0" in access["allowed_cidrs"]:
        return passed("public-access-matches", "network", "no source restriction applies")
    if context.http is None:
        return failed("public-access-matches", "network", "no HTTP client for the refusal probe")
    try:
        response = context.http.get(f"https://{apps(context)['runtime']['host']}/healthz")
    except httpx.HTTPError:
        return passed("public-access-matches", "network", "request from the runner refused")
    if response.status_code == 403:
        return passed("public-access-matches", "network", "request from the runner refused")
    return failed("public-access-matches", "network", "a request outside the ranges was served")


def no_custom_outbound(context: Context) -> Check:
    network = context.manifest["network"]
    problems = []
    group = fetch(context, network["network_security_group_id"])
    if group is None:
        problems.append("the network security group cannot be read")
    elif group.get("properties", {}).get("securityRules"):
        problems.append("custom security rules exist")
    table = fetch(context, network["route_table_id"])
    if table is None:
        problems.append("the route table cannot be read")
    elif table.get("properties", {}).get("routes"):
        problems.append("custom routes exist")
    match = re.match(r"(/subscriptions/[^/]+/resourceGroups/[^/]+)/", network["route_table_id"])
    if match:
        try:
            listing = context.access.arm(f"{match.group(1)}/resources", "2021-04-01")
        except LookupError:
            listing = {}
            problems.append("the resource list cannot be read")
        kinds = {item.get("type", "").lower() for item in listing.get("value", [])}
        for kind in ("microsoft.network/natgateways", "microsoft.network/azurefirewalls"):
            if kind in kinds:
                problems.append(f"{kind.split('/')[1]} exists")
    if problems:
        return failed("no-custom-outbound", "network", "; ".join(problems))
    return passed("no-custom-outbound", "network", "default rules only")


def recording_storage(context: Context) -> Check:
    problem = failed("recording-storage", "recordings", "recording storage does not match")
    app = context.files.get("app_environment", {})
    binding, deployed = app.get("recordings"), context.manifest.get("recordings")
    if binding is None:
        return (
            problem
            if deployed is not None
            else passed("recording-storage", "recordings", "unbound")
        )
    environment = context.files["environment"]
    name, enabled = binding["account_name"], binding.get("enabled", False)
    if not re.fullmatch("[a-z0-9]{3,24}", name) or (enabled and context.environment != "int"):
        return problem
    group = (
        f"/subscriptions/{environment['subscription_id']}"
        f"/resourceGroups/{app['resource_group_name']}/providers"
    )
    account_id = f"{group}/Microsoft.Storage/storageAccounts/{name}"
    endpoint_id = f"{group}/Microsoft.Network/privateEndpoints/pe-{name}"
    if (
        not deployed
        or deployed["account_name"] != name
        or deployed["enabled"] is not enabled
        or deployed["id"].lower() != account_id.lower()
        or deployed["endpoint_id"].lower() != endpoint_id.lower()
        or deployed["endpoint_id"] not in context.manifest["private_endpoints"]
    ):
        return problem
    endpoint = fetch(context, endpoint_id) or {}
    connections = endpoint.get("properties", {}).get("privateLinkServiceConnections", [])
    if len(connections) != 1:
        return problem
    link = connections[0]["properties"]
    if link["privateLinkServiceId"].lower() != account_id.lower() or link["groupIds"] != ["blob"]:
        return problem
    account = fetch(context, account_id) or {}
    properties = account.get("properties", {})
    if (
        account.get("kind") != "StorageV2"
        or account.get("location") != environment["location"]
        or account.get("sku", {}).get("name") != "Standard_LRS"
        or properties.get("provisioningState", "Succeeded") != "Succeeded"
        or properties.get("publicNetworkAccess") != "Disabled"
        or properties.get("accessTier") != "Hot"
        or properties.get("minimumTlsVersion") != "TLS1_2"
        or properties.get("supportsHttpsTrafficOnly") is not True
        or properties.get("allowSharedKeyAccess") is not False
        or properties.get("allowBlobPublicAccess") is not False
        or properties.get("allowCrossTenantReplication") is not False
        or properties["encryption"]["services"]["blob"]["enabled"] is not True
    ):
        return problem
    blobs = account_id + "/blobServices/default"
    service = (fetch(context, blobs) or {}).get("properties", {})
    container = fetch(context, blobs + "/containers/recordings") or {}
    policy = fetch(context, account_id + "/managementPolicies/default") or {}
    if (
        service.get("isVersioningEnabled") is not False
        or any(
            service[key]["enabled"] is not False
            for key in (
                "deleteRetentionPolicy",
                "containerDeleteRetentionPolicy",
                "changeFeed",
                "restorePolicy",
            )
        )
        or container["properties"]["publicAccess"] != "None"
    ):
        return problem
    rules = policy["properties"]["policy"]["rules"]
    if len(rules) != 1 or rules[0]["enabled"] is not True or rules[0]["type"] != "Lifecycle":
        return problem
    definition = rules[0]["definition"]
    if definition["filters"] != {"blobTypes": ["appendBlob"]} or definition["actions"] != {
        "baseBlob": {"delete": {"daysAfterCreationGreaterThan": 30}}
    }:
        return problem
    return passed("recording-storage", "recordings", "private regional storage and retention match")


def private_endpoints_approved(context: Context) -> Check:
    problems = []
    for resource_id in context.manifest["private_endpoints"]:
        endpoint = fetch(context, resource_id) or {}
        properties = endpoint.get("properties", {})
        connections = [
            *properties.get("privateLinkServiceConnections", []),
            *properties.get("manualPrivateLinkServiceConnections", []),
        ]
        statuses = {
            item.get("properties", {}).get("privateLinkServiceConnectionState", {}).get("status")
            for item in connections
        }
        name = resource_id.rsplit("/", 1)[-1]
        if not connections or statuses != {"Approved"}:
            state = ", ".join(sorted(str(status) for status in statuses)) or "none"
            problems.append(f"{name}: {state}")
    if problems:
        return failed("private-endpoints-approved", "network", "; ".join(problems))
    return passed("private-endpoints-approved", "network", "all connections approved")


def audio_deployment(context: Context) -> str | None:
    """The name of the speech model's deployment in the reviewed file, if it has one."""
    return object_at(context.files, "app_environment", "model", "audio").get("deployment")


def fast_deployment(context: Context) -> str | None:
    """The name of the fast text model's deployment in the reviewed file, if it has one."""
    return object_at(context.files, "app_environment", "model", "text_fast").get("deployment")


def voice_deployments(context: Context) -> list[dict[str, Any]]:
    """The one or two voice deployments in the reviewed file."""
    model = object_at(context.files, "app_environment", "model")
    return [place for name in ("live", "live_alternate") if (place := object_at(model, name))]


def voice_settings(context: Context) -> dict[str, Any]:
    """The runtime's settings for the voice in use. `gpt-live-1` needs none."""
    model = object_at(context.files, "app_environment", "model")
    in_use = model.get("live_in_use") or object_at(model, "live").get("deployment")
    for place in voice_deployments(context):
        names = (place.get("deployment"), place.get("model"))
        if names[0] == in_use and names != ("gpt-live-1", "gpt-live-1"):
            return dict(zip(("CALLER_LIVE_DEPLOYMENT", "CALLER_LIVE_MODEL"), names, strict=True))
    return {}


def quality_gate_required(context: Context) -> bool:
    """Whether the reviewed file lets only a draft that passed its quality run be published."""
    application = object_at(context.files, "app_environment", "application")
    return application.get("quality_gate_required") is True


def model_access(context: Context) -> Check:
    account_id = context.manifest["services"]["model_account_id"]
    try:
        deployments = context.access.arm(
            f"{account_id}/deployments", API_VERSIONS["microsoft.cognitiveservices/accounts"]
        ).get("value", [])
        assignments = context.access.arm(
            f"{account_id}/providers/Microsoft.Authorization/roleAssignments", "2022-04-01"
        ).get("value", [])
    except LookupError:
        return failed("model-access", "model", "the model account cannot be read")
    principal = context.manifest["identity"]["runtime_principal_id"].lower()
    holds = any(
        item.get("properties", {}).get("principalId", "").lower() == principal
        for item in assignments
    )
    if len(deployments) < 2:
        return failed("model-access", "model", "fewer than two deployments")
    present = [item.get("name") for item in deployments]
    if any(place.get("deployment") not in present for place in voice_deployments(context)):
        return failed("model-access", "model", "no voice deployment with a name in the file")
    audio = audio_deployment(context)
    if audio is not None and audio not in present:
        return failed("model-access", "model", "no speech deployment with the name in the file")
    fast = fast_deployment(context)
    if fast is not None and fast not in present:
        return failed("model-access", "model", "no fast text deployment with the name in the file")
    if not holds:
        return failed("model-access", "model", "the runtime identity holds no role on the account")
    return passed("model-access", "model", "deployments present and role held")


def service_principal(
    context: Context, key: str = "management_app_client_id"
) -> dict[str, Any] | None:
    client_id = context.manifest["identity"][key]
    try:
        found = context.access.graph(
            f"/servicePrincipals?$filter=appId eq '{client_id}'&$select=id,appRoles"
        ).get("value", [])
    except LookupError:
        return None
    return found[0] if found else None


def registration_and_roles_exist(context: Context) -> Check:
    principal = service_principal(context)
    if principal is None:
        return failed(
            "registration-and-roles-exist",
            "identity",
            "identity.management_app_client_id: no sign-in registration found",
        )
    values = {role.get("value") for role in principal.get("appRoles", [])}
    roles = context.manifest["identity"]["roles"]
    missing = sorted(
        f"identity.roles.{key}"
        for key in ("editor", "tester", "runtime", "approver")
        # The approver role is optional; without it the manifest holds null.
        if (key != "approver" or roles.get(key) is not None) and roles[key] not in values
    )
    runtime = service_principal(context, "runtime_app_client_id")
    if runtime is None:
        missing.append("identity.runtime_app_client_id")
    elif roles["management"] not in {role.get("value") for role in runtime.get("appRoles", [])}:
        missing.append("identity.roles.management")
    if missing:
        return failed("registration-and-roles-exist", "identity", "missing: " + ", ".join(missing))
    return passed("registration-and-roles-exist", "identity", "registration and roles exist")


def runtime_role_assigned(context: Context) -> Check:
    principal = service_principal(context)
    if principal is None:
        return failed("runtime-role-assigned", "identity", "no sign-in registration found")
    role = next(
        (
            item
            for item in principal.get("appRoles", [])
            if item.get("value") == context.manifest["identity"]["roles"]["runtime"]
        ),
        None,
    )
    if role is None:
        return failed("runtime-role-assigned", "identity", "the runtime role is not defined")
    try:
        assigned = context.access.graph(f"/servicePrincipals/{principal['id']}/appRoleAssignedTo")
    except LookupError:
        return failed("runtime-role-assigned", "identity", "assignments cannot be read")
    runtime = context.manifest["identity"]["runtime_principal_id"].lower()
    for item in assigned.get("value", []):
        if item.get("principalId", "").lower() == runtime and item.get("appRoleId") == role["id"]:
            return passed("runtime-role-assigned", "identity", "runtime role assigned")
    return failed("runtime-role-assigned", "identity", "the runtime identity lacks the role")


def management_role_assigned(context: Context) -> Check:
    runtime = service_principal(context, "runtime_app_client_id")
    if runtime is None:
        return failed("management-role-assigned", "identity", "no runtime registration found")
    role = next(
        (
            item
            for item in runtime.get("appRoles", [])
            if item.get("value") == context.manifest["identity"]["roles"]["management"]
        ),
        None,
    )
    if role is None:
        return failed("management-role-assigned", "identity", "the management role is not defined")
    try:
        assigned = context.access.graph(f"/servicePrincipals/{runtime['id']}/appRoleAssignedTo")
    except LookupError:
        return failed("management-role-assigned", "identity", "assignments cannot be read")
    principal = context.manifest["identity"]["management_principal_id"].lower()
    for item in assigned.get("value", []):
        if item.get("principalId", "").lower() == principal and item.get("appRoleId") == role["id"]:
            return passed("management-role-assigned", "identity", "management role assigned")
    return failed("management-role-assigned", "identity", "the management identity lacks the role")


def signin_secret_problem(context: Context) -> str:
    """The vault has no end date for the sign-in secret, so ask Entra; the latest end counts."""
    client_id = context.manifest["identity"]["management_app_client_id"]
    try:
        registered = context.access.graph(
            f"/applications?$filter=appId eq '{client_id}'&$select=passwordCredentials"
        )["value"]
        end = max(
            datetime.fromisoformat(secret["endDateTime"])
            for secret in registered[0]["passwordCredentials"]
        )
        if end - datetime.now(UTC) > timedelta(days=SIGNIN_SECRET_DAYS):
            return ""
    except LookupError, TypeError, ValueError, subprocess.TimeoutExpired:
        return "sign-in secret: no end date can be read from the app registration"
    return f"sign-in secret: ends at {end:%Y-%m-%d %H:%M} UTC, renew it"


def secrets_present(context: Context) -> Check:
    vault = context.manifest["services"]["secret_store_id"]
    problems = []
    for name in context.manifest["vault_secret_names"]:
        try:
            secret = context.access.arm(
                f"{vault}/secrets/{name}", API_VERSIONS["microsoft.keyvault/vaults"]
            )
        except LookupError:
            problems.append(f"{name}: missing")
            continue
        attributes = secret.get("properties", {}).get("attributes", {})
        expires = attributes.get("exp")
        if attributes.get("enabled") is False:
            problems.append(f"{name}: disabled")
        elif isinstance(expires, int) and expires < time.time():
            problems.append(f"{name}: expired")
    if problem := signin_secret_problem(context):
        problems.append(problem)
    if problems:
        return failed("secrets-present", "secret-store", "; ".join(problems))
    return passed("secrets-present", "secret-store", "secret names present")


def signin_redirect_matches(context: Context) -> Check:
    management = apps(context)["management"]
    resource = fetch(context, management["id"]) or {}
    fqdn = resource.get("properties", {}).get("configuration", {}).get("ingress", {}).get("fqdn")
    expected = f"https://{fqdn}/auth/callback" if fqdn else ""
    client_id = context.manifest["identity"]["management_app_client_id"]
    try:
        registered = context.access.graph(
            f"/applications?$filter=appId eq '{client_id}'&$select=web"
        ).get("value", [])
    except LookupError:
        return failed("signin-redirect-matches", "identity", "the registration cannot be read")
    uris = registered[0].get("web", {}).get("redirectUris", []) if registered else []
    if not expected or expected != context.manifest["redirect_uri"] or expected not in uris:
        return failed(
            "signin-redirect-matches",
            "identity",
            "the registered redirect address does not match the management app address",
        )
    return passed("signin-redirect-matches", "identity", "redirect address registered")


JOURNEY_SECONDS = 15
# The runtime's 5-second greeting deadline plus a margin.
LISTEN_SECONDS = 6
CONSOLE_PROTOCOL = "caller.console.v1"
JOURNEY_PROMPT = "Reply with one short greeting."


class JourneyFailure(Exception):
    """A journey step failed; carries the step and one fixed reason, never a value."""

    def __init__(self, step: str, reason: str) -> None:
        super().__init__(step)
        self.step, self.reason = step, reason


def journey_request(
    context: Context, step: str, method: str, url: str, **options: Any
) -> httpx.Response:
    assert context.http is not None
    # The management app refuses a bearer token sent with a cookie, such as the sign-in flow's.
    context.http.cookies.clear()
    try:
        return context.http.request(method, url, follow_redirects=False, **options)
    except httpx.HTTPError:
        raise JourneyFailure(step, "unreachable") from None


def journey_probes(context: Context, step: str, name: str, mode: str = "live") -> None:
    host = apps(context)[name]["host"]
    for route in ("/healthz", "/readyz"):
        response = journey_request(context, step, "GET", f"https://{host}{route}")
        try:
            body = response.json()
        except ValueError:
            body = {}
        if response.status_code != 200 or body.get("mode") != mode:
            raise JourneyFailure(step, f"probe_{route[1:]}_failed")


def journey_redirect(context: Context) -> None:
    step = "sign-in-redirect"
    host = apps(context)["management"]["host"]
    login = journey_request(context, step, "GET", f"https://{host}/auth/login")
    tenant = context.manifest["identity"]["tenant_id"]
    target = login.headers.get("location", "")
    if login.status_code not in {302, 303, 307} or not target.startswith(
        f"https://login.microsoftonline.com/{tenant}/"
    ):
        raise JourneyFailure(step, "no_redirect_to_sign_in")
    anonymous = journey_request(context, step, "GET", f"https://{host}/v2/configuration")
    if anonymous.status_code != 401:
        raise JourneyFailure(step, "anonymous_read_not_refused")


def journey_read(context: Context, token: str) -> None:
    step = "configuration-read"
    host = apps(context)["management"]["host"]
    response = journey_request(
        context,
        step,
        "GET",
        f"https://{host}/v2/configuration",
        headers={"Authorization": f"Bearer {token}"},
    )
    try:
        document = response.json()
        agents, communities = document.get("agents"), document.get("communities")
    except ValueError, AttributeError:
        agents = communities = None
    if response.status_code != 200 or not isinstance(agents, list) or not agents:
        raise JourneyFailure(step, "read_refused")
    # The runtime admits no test session until a published configuration enables a community.
    if not isinstance(communities, list) or not any(
        isinstance(community, dict) and community.get("enabled") is True
        for community in communities
    ):
        raise JourneyFailure(step, "no_enabled_community")


def journey_receive(socket: Any, step: str, deadline: float, clock: Callable[[], float]) -> Any:
    """The next control message of the console socket; audio frames are skipped."""
    while True:
        remaining = deadline - clock()
        if remaining <= 0:
            raise JourneyFailure(step, "timeout")
        try:
            raw = socket.recv(timeout=remaining)
        except TimeoutError:
            raise JourneyFailure(step, "timeout") from None
        except Exception:
            raise JourneyFailure(step, "connection_closed") from None
        if isinstance(raw, bytes):
            continue
        try:
            message = json.loads(raw)
        except ValueError:
            raise JourneyFailure(step, "invalid_message") from None
        if isinstance(message, dict):
            return message
        raise JourneyFailure(step, "invalid_message")


def journey_session(context: Context, token: str, mode: str, step: str, steps: Any) -> None:
    """Request a ticket as the application, open the console socket and run the steps."""
    host = apps(context)["management"]["host"]
    headers = {"Authorization": f"Bearer {token}"}
    request_id = f"check-{mode}-{int(context.clock() * 1000) % 10**9}"
    ticket = journey_request(
        context,
        step,
        "POST",
        f"https://{host}/v1/console/tickets",
        headers=headers,
        json={"mode": mode, "requestId": request_id},
    )
    try:
        body = ticket.json()
        permit, path = body["permit"], body["socketPath"]
    except ValueError, KeyError, TypeError:
        permit = path = None
    if ticket.status_code != 200 or not isinstance(permit, str) or not isinstance(path, str):
        raise JourneyFailure(step, "ticket_refused")
    try:
        socket = context.connect(
            f"wss://{host}{path}",
            additional_headers=headers,
            subprotocols=[CONSOLE_PROTOCOL],
            open_timeout=10,
            max_size=2**17,
        )
    except Exception:
        raise JourneyFailure(step, "socket_refused") from None
    deadline = context.clock() + JOURNEY_SECONDS
    try:
        socket.send(json.dumps({"type": "authenticate", "permit": permit, "requestId": request_id}))
        ready = journey_receive(socket, step, deadline, context.clock)
        if ready.get("type") != "ready" or ready.get("mode") != mode:
            raise JourneyFailure(step, "session_not_started")
        steps(socket, ready, deadline)
    finally:
        try:
            socket.close()
        except Exception:
            pass


def journey_stop(
    context: Context, socket: Any, step: str, session: str, sequence: int, deadline: float
) -> None:
    socket.send(json.dumps({"type": "stop", "sessionId": session, "sequence": sequence}))
    while True:
        message = journey_receive(socket, step, deadline, context.clock)
        if message.get("type") == "ended":
            if message.get("cleanupStatus") != "complete":
                raise JourneyFailure(step, "stop_not_confirmed")
            return


def journey_text(context: Context, token: str) -> None:
    step = "text-conversation"

    def steps(socket: Any, ready: dict[str, Any], deadline: float) -> None:
        session = str(ready.get("sessionId"))
        submit = {
            "type": "text.submit",
            "sessionId": session,
            "sequence": 1,
            "text": JOURNEY_PROMPT,
        }
        socket.send(json.dumps(submit))
        # The reply streams in `text.delta`; `text.completed` is an empty end marker.
        reply: list[str] = []
        while True:
            message = journey_receive(socket, step, deadline, context.clock)
            if message.get("type") == "error":
                raise JourneyFailure(step, "model_error")
            if message.get("type") == "text.delta" and isinstance(message.get("text"), str):
                reply.append(message["text"])
            if message.get("type") == "text.completed":
                if not "".join(reply).strip():
                    raise JourneyFailure(step, "empty_reply")
                break
        journey_stop(context, socket, step, session, 2, deadline)

    journey_session(context, token, "text", step, steps)


AUDIO_SAMPLES = 960


def silence(generation: int, sequence: int, samples: int) -> bytes:
    """One capture frame of silent 16-bit PCM, as an open microphone in a quiet room sends."""
    return struct.pack(">BII", 1, generation, sequence) + bytes(2 * samples)


def journey_listen(
    socket: Any, step: str, session: str, deadline: float, clock: Callable[[], float]
) -> int:
    """Act as the Test page's open microphone and speaker; return the next control sequence.

    Sends silence on every capture credit and acknowledges every output frame as played, for
    `LISTEN_SECONDS` from the first frame. GPT-Live speaks only while caller audio arrives (R15
    in the feature 007 research), and its output may start before the Welcome greeting is
    written; a stop while that request still runs is answered `pending`.
    """
    frames, sequence, until = 0, 1, deadline
    while (remaining := until - clock()) > 0:
        try:
            raw = socket.recv(timeout=remaining)
        except TimeoutError:
            break
        except Exception:
            raise JourneyFailure(step, "connection_closed") from None
        if isinstance(raw, bytes):
            if len(raw) < 9:
                raise JourneyFailure(step, "invalid_message")
            _protocol, generation, played = struct.unpack(">BII", raw[:9])
            socket.send(
                json.dumps(
                    {
                        "type": "audio.played",
                        "sessionId": session,
                        "sequence": sequence,
                        "generation": generation,
                        "audioSequence": played,
                    }
                )
            )
            sequence += 1
            continue
        try:
            message = json.loads(raw)
        except ValueError:
            raise JourneyFailure(step, "invalid_message") from None
        if not isinstance(message, dict):
            raise JourneyFailure(step, "invalid_message")
        kind, samples = message.get("type"), message.get("availableSamples")
        if kind == "error":
            raise JourneyFailure(step, "session_error")
        if kind == "audio.credit" and type(samples) is int and samples > 0:
            generation = message.get("generation")
            if type(generation) is not int:
                raise JourneyFailure(step, "invalid_message")
            frames += 1
            socket.send(silence(generation, frames, min(samples, AUDIO_SAMPLES)))
            if frames == 1:
                until = min(deadline, clock() + LISTEN_SECONDS)
    if not frames:
        raise JourneyFailure(step, "timeout")
    return sequence


def journey_speech(context: Context, token: str) -> None:
    step = "speech-session"

    def steps(socket: Any, ready: dict[str, Any], deadline: float) -> None:
        session = str(ready.get("sessionId"))
        sequence = journey_listen(socket, step, session, deadline, context.clock)
        journey_stop(context, socket, step, session, sequence, deadline)

    journey_session(context, token, "speech", step, steps)


def functional_journey(context: Context) -> Check:
    """The journey of FR-048 from the runner, as an application holding the tester role."""
    if not context.functional:
        return Check("functional-journey", "application", "skipped", "not requested")
    if not context.manifest["public_access"]["enabled"]:
        return Check("functional-journey", "application", "skipped", ALLOWED_SKIP)
    if context.http is None:
        return failed("functional-journey", "application", "no HTTP client")
    try:
        token = context.tester_token
        if not token:
            try:
                token = context.access.token(
                    f"api://{context.manifest['identity']['management_app_client_id']}"
                )
            except LookupError:
                raise JourneyFailure("tester-token", "token_unavailable") from None
        journey_probes(context, "runtime-probes", "runtime")
        journey_probes(context, "management-probes", "management")
        journey_redirect(context)
        journey_read(context, token)
        journey_text(context, token)
        journey_speech(context, token)
    except JourneyFailure as error:
        return failed("functional-journey", "application", f"{error.step}: {error.reason}")
    return passed(
        "functional-journey",
        "application",
        "probes, sign-in redirect, configuration read, text reply and speech session with "
        "caller audio confirmed",
    )


def state_isolated(context: Context) -> Check:
    folder = ENVIRONMENTS / context.environment
    keys = []
    for stack in ("state", "bootstrap", "app_environment"):
        try:
            keys.append(json.loads((folder / f"{stack}.azurerm.tfbackend.json").read_text())["key"])
        except OSError, ValueError, KeyError:
            return failed("state-isolated", "state", f"{stack}: backend file unreadable")
    if len(set(keys)) != len(keys):
        return failed("state-isolated", "state", "state keys are not distinct")
    state = context.files["state"]
    account_id = (
        f"/subscriptions/{context.files['environment']['subscription_id']}"
        f"/resourceGroups/{state['resource_group_name']}/providers/Microsoft.Storage"
        f"/storageAccounts/{state['storage_account_name']}"
    )
    account = fetch(context, account_id) or {}
    if account.get("properties", {}).get("allowSharedKeyAccess") is not False:
        return failed(
            "state-isolated", "state", "shared keys are not disabled on the state account"
        )
    return passed("state-isolated", "state", "distinct keys, shared keys disabled")


def alert_test(context: Context) -> Check:
    if not context.test_alert:
        return Check("alert-test", "monitoring", "skipped", "not requested")
    action_group = context.manifest["services"]["action_group_id"]
    try:
        code = context.access.arm_post(
            f"{action_group}/createNotifications",
            "2021-09-01",
            {"alertType": "servicehealth"},
        )
    except LookupError:
        return failed("alert-test", "monitoring", "the test notification was rejected")
    if code in {200, 202}:
        return passed("alert-test", "monitoring", "test notification accepted")
    return failed("alert-test", "monitoring", "the test notification was rejected")


CHECKS: tuple[Callable[[Context], Check], ...] = (
    services_provisioned,
    settings_complete,
    recording_storage,
    revisions_healthy,
    images_running,
    public_access_matches,
    no_custom_outbound,
    private_endpoints_approved,
    model_access,
    runtime_role_assigned,
    management_role_assigned,
    registration_and_roles_exist,
    secrets_present,
    signin_redirect_matches,
    state_isolated,
    alert_test,
    functional_journey,
)


def run_checks(
    context: Context, extra: tuple[Callable[[Context], Check], ...] = ()
) -> dict[str, Any]:
    results = []
    for check in (*CHECKS, *extra):
        try:
            outcome = check(context)
        except KeyError, TypeError, ValueError, IndexError, AttributeError:
            outcome = failed(check.__name__.replace("_", "-"), "unknown", "the check could not run")
        results.append(outcome)
    # A skipped check fails the run unless it is the only allowed skip or an unrequested option.
    bad = [
        item
        for item in results
        if item.status == "fail"
        or (item.status == "skipped" and item.detail not in {ALLOWED_SKIP, "not requested"})
    ]
    return {
        "environment": context.environment,
        "result": "fail" if bad else "pass",
        "checks": [item.__dict__ for item in results],
    }


def load_files(environment: str, base: Path = ENVIRONMENTS) -> dict[str, Any]:
    return json.loads((base / environment / f"{environment}.tfvars.json").read_text())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--environment", required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--test-alert", action="store_true")
    parser.add_argument("--functional", action="store_true")
    parser.add_argument(
        "--tester-token-env",
        default="CALLER_TESTER_TOKEN",
        help="environment variable that holds an operator's tester token (never printed)",
    )
    parser.add_argument("--json", type=Path)
    arguments = parser.parse_args(argv)
    try:
        context = Context(
            environment=arguments.environment,
            manifest=json.loads(arguments.manifest.read_text()),
            files=load_files(arguments.environment),
            access=CliAccess(),
            http=httpx.Client(timeout=30, follow_redirects=False),
            functional=arguments.functional,
            test_alert=arguments.test_alert,
            tester_token=os.environ.get(arguments.tester_token_env) or None,
        )
    except OSError, ValueError:
        print(json.dumps({"result": "fail", "reason": "inputs_unreadable"}))
        return 2
    extra: tuple[Callable[[Context], Check], ...] = ()
    report = run_checks(context, extra)
    text = json.dumps(report, indent=2)
    print(text)
    if arguments.json:
        arguments.json.write_text(text, encoding="utf-8")
    return 0 if report["result"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
