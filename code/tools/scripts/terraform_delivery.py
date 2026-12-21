"""Protected Terraform delivery: plan, review and apply for any stage, using OIDC only.

The stage name and state key come from the backend and variable files, and the protected
deployment environment comes from the workflow input, so no stage list exists here. A plan is saved
privately and bound to the exact source, workflow run and inputs for one day; apply refuses a
tampered, expired or cross-run plan. Only reviewed root destroy, text deployment replacement or
isolated retirement can delete resources. Plan bytes are never published.
"""

import argparse
import hashlib
import importlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from collections.abc import Callable
from contextlib import AbstractContextManager, ExitStack
from copy import deepcopy
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Never
from uuid import UUID

import httpx
from ci import ROOT
from synthetic_evidence import (
    HASH,
    controller_errors,
    evidence_errors,
    positive_int,
    profile_errors,
    structure_errors,
    valid_run_control,
)
from synthetic_plan import (
    check_changes,
    preservation_digest,
    preservation_required,
    preservation_revision,
    preserving_deployment,
    require_activation_ready,
    state_digest,
    verify_rotation,
)
from synthetic_plan import freeze as evaluation_freeze
from validate_environment import validate as validate_environment_files
from verify_terraform import require_toolchain

BASE = ROOT / "code/infra/terraform"
ENVIRONMENTS = ROOT / "code/infra/environments"
ROOTS = {
    "state": BASE / "state",
    "bootstrap": BASE / "bootstrap",
    "app_environment": BASE / "app_environment",
}
SIGNIN_SECRET_VARIABLE = "TF_VAR_management_signin_secret"  # pragma: allowlist secret
# The repository's ID survives a rename; its `owner/name` builds the GitHub API URLs (feature 008).
REPOSITORY_ID = "1430241032"
REPOSITORY = re.compile(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+")
# Terraform cannot plan a root whose azurerm backend is uninitialized, so creation uses local state.
LOCAL_BACKEND_OVERRIDE = "state_create_override.tf"
# A model change renames the text deployment, which Azure can only replace (FR-003, FR-010).
REPLACEABLE = frozenset({"module.model_access.azurerm_cognitive_deployment.text"})


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_delivery_property")
        result[key] = value
    return result


def read_json(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("delivery_file_unavailable")
    with path.open("rb") as source:
        content = source.read(131073)
    if len(content) > 131072:
        raise ValueError("delivery_file_too_large")
    document = json.loads(content, object_pairs_hook=unique_object)
    if not isinstance(document, dict):
        raise ValueError("delivery_object_required")
    return document


@dataclass(frozen=True, repr=False)
class DeliveryInputs:
    environment: str
    stack: str
    root: Path
    backend_path: Path
    variable_path: Path
    backend: dict[str, Any]
    variables: dict[str, Any]
    plan_container: str

    @property
    def fingerprint(self) -> str:
        value = {
            "environment": self.environment,
            "stack": self.stack,
            "backend": self.backend,
            "variables": self.variables,
            "plan_container": self.plan_container,
        }
        sources = {self.backend_path, self.variable_path, self.root / ".terraform.lock.hcl"}
        sources.update(self.root.rglob("*.tf"))
        sources.update((BASE / "modules").rglob("*.tf"))
        value["sources"] = {
            str(path.relative_to(BASE)) if path.is_relative_to(BASE) else path.name: hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
            for path in sorted(sources)
            if ".terraform" not in path.parts and path.is_file()
        }
        return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def valid_state_key(key: Any) -> bool:
    """The state key is plain data from the backend file; only its shape is checked."""
    return (
        isinstance(key, str)
        and re.fullmatch(r"[A-Za-z0-9._-]{1,64}(/[A-Za-z0-9._-]{1,64}){0,3}\.tfstate", key)
        is not None
        and ".." not in key
    )


def load_inputs(
    environment: str, stack: str, plan_container: str, *, directory: Path = ENVIRONMENTS
) -> DeliveryInputs:
    """Load reviewed nonsecret per-environment JSON; construction performs no cloud I/O.

    `directory` holds one folder per environment. The variable file is sliced so that a root only
    receives the `environment` object and its own object (the app environment root also receives the
    state coordinates it needs to read the bootstrap outputs).
    """
    try:
        if (
            re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,30}", environment) is None
            or stack not in ROOTS
            or re.fullmatch(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", plan_container) is None
            or "--" in plan_container
        ):
            raise ValueError("invalid_selector")
        folder = directory / environment
        backend_path = folder / f"{stack}.azurerm.tfbackend.json"
        variable_path = folder / f"{environment}.tfvars.json"
        if validate_environment_files(environment, base=directory).errors:
            # Generic validator paths may include user-supplied keys. Only report closed fields.
            app = read_json(variable_path).get("app_environment")
            if isinstance(app, dict) and "synthetic_evaluation" in app:
                errors = structure_errors(app["synthetic_evaluation"])
                if errors:
                    raise EvidenceError(errors)
            raise ValueError("environment_files_invalid")
        backend, document = read_json(backend_path), read_json(variable_path)
        variables: dict[str, Any] = {"environment": document["environment"], stack: document[stack]}
        if stack == "app_environment":
            variables["state"] = {
                key: document["state"][key]
                for key in ("resource_group_name", "storage_account_name")
            }
        required = {
            "resource_group_name",
            "storage_account_name",
            "container_name",
            "key",
            "use_azuread_auth",
            "use_oidc",
            "use_cli",
        }
        if (
            not required <= backend.keys()
            or not backend.keys() <= required | {"subscription_id", "tenant_id", "client_id"}
            or backend["use_azuread_auth"] is not True
            or backend["use_oidc"] is not True
            or backend["use_cli"] is not False
            or not valid_state_key(backend["key"])
            or re.fullmatch(r"[a-z0-9]{3,24}", backend["storage_account_name"]) is None
            or re.fullmatch(r"[A-Za-z0-9._()-]{1,90}", backend["resource_group_name"]) is None
            or re.fullmatch(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", backend["container_name"]) is None
            or plan_container == backend["container_name"]
        ):
            raise ValueError("invalid_backend_binding")
        identity = variables["environment"]
        for key in ("subscription_id", "tenant_id", "client_id"):
            value = identity[key]
            if not isinstance(value, str) or str(UUID(value)).lower() != value.lower():
                raise ValueError("invalid_identity")
            if key in backend:
                backend_value = backend[key]
                if (
                    not isinstance(backend_value, str)
                    or str(UUID(backend_value)).lower() != backend_value.lower()
                    or (key != "subscription_id" and backend_value != value)
                ):
                    raise ValueError("backend_identity_mismatch")

        def contains_credentials(value: Any) -> bool:
            if isinstance(value, dict):
                forbidden = {
                    "password",
                    "client_secret",
                    "access_key",
                    "sas_token",
                    "connection_string",
                    "api_key",
                    "secret_value",
                }
                return any(
                    key.lower() in forbidden or contains_credentials(item)
                    for key, item in value.items()
                )
            return isinstance(value, list) and any(contains_credentials(item) for item in value)

        if contains_credentials(variables):
            raise ValueError("credentials_in_variables")
        return DeliveryInputs(
            environment,
            stack,
            ROOTS[stack],
            backend_path,
            variable_path,
            backend,
            variables,
            plan_container,
        )
    except EvidenceError:
        raise
    except OSError, ValueError, TypeError, KeyError, AttributeError:
        raise ValueError("terraform_delivery_inputs_invalid") from None


def repository(values: dict[str, str]) -> str:
    """The running repository's `owner/name` from `GITHUB_REPOSITORY`, checked before any URL."""
    value = values.get("GITHUB_REPOSITORY", "")
    if REPOSITORY.fullmatch(value) is None or value.split("/")[1] in {".", ".."}:
        raise ValueError("invalid_repository")
    return value


def require_context(
    inputs: DeliveryInputs, operation: str, values: dict[str, str] | None = None
) -> dict[str, str]:
    """Require trusted manual GitHub/main/OIDC context before any deployment I/O."""
    values = dict(os.environ) if values is None else values
    try:
        repository(values)
        if (
            operation not in {"plan", "apply", "unfreeze"}
            or values.get("GITHUB_ACTIONS") != "true"
            or values.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
            or values.get("GITHUB_REPOSITORY_ID") != REPOSITORY_ID
            or values.get("GITHUB_REF") != "refs/heads/main"
            or values.get("TF_DEPLOYMENT_ENVIRONMENT") != inputs.environment
            or not values.get("ACTIONS_ID_TOKEN_REQUEST_URL")
            or not values.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
            or not values.get("GITHUB_TOKEN")
            or re.fullmatch(r"[a-f0-9]{40}", values.get("GITHUB_SHA", "")) is None
            or any(
                re.fullmatch(r"[1-9][0-9]{0,19}", values.get(key, "")) is None
                for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")
            )
            or any(
                values.get("ARM_" + key.upper()) != inputs.variables["environment"][key]
                for key in ("subscription_id", "tenant_id", "client_id")
            )
        ):
            raise ValueError("untrusted_context")
        return {
            "source_sha": values["GITHUB_SHA"],
            "run_id": values["GITHUB_RUN_ID"],
            "run_attempt": values["GITHUB_RUN_ATTEMPT"],
        }
    except ValueError, KeyError, TypeError:
        raise ValueError("terraform_delivery_context_invalid") from None


def plan_manifest(
    inputs: DeliveryInputs,
    binding: dict[str, str],
    digest: str,
    *,
    now: float | None = None,
    destroy: bool = False,
    boundary: str | None = None,
) -> dict[str, Any]:
    """Bind private plan bytes to exact source, workflow run, inputs and a one-day review window."""
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "environment": inputs.environment,
        "stack": inputs.stack,
        "configuration_sha256": inputs.fingerprint,
        "plan_sha256": digest,
        "destroy": destroy,
        "created_at": time.time() if now is None else now,
        **binding,
    }
    if boundary is not None:
        if destroy or inputs.stack != "app_environment" or not HASH.fullmatch(boundary):
            raise ValueError("terraform_plan_binding_invalid")
        manifest.update({"schema_version": 2, "class": "preserve", "boundary_sha256": boundary})
    return manifest


def verify_plan(
    inputs: DeliveryInputs,
    binding: dict[str, str],
    manifest: dict[str, Any],
    content: bytes,
    expected_digest: str,
    *,
    now: float | None = None,
) -> str | None:
    """Reject tampered, cross-run, changed-config or expired plans before apply."""
    try:
        current = time.time() if now is None else now
        created = manifest["created_at"]
        boundary = manifest.get("boundary_sha256")
        expected = plan_manifest(
            inputs,
            binding,
            expected_digest,
            now=created,
            destroy=manifest["destroy"] is True,
            boundary=boundary,
        )
        if (
            type(created) not in (int, float)
            or not 0 <= current - created <= 86400
            or re.fullmatch(r"[a-f0-9]{64}", expected_digest) is None
            or not 0 < len(content) <= 64 * 1024 * 1024
            or hashlib.sha256(content).hexdigest() != expected_digest
            or state_digest(manifest) != state_digest(expected)
        ):
            raise ValueError("invalid_plan")
        return boundary
    except ValueError, TypeError, KeyError:
        raise ValueError("terraform_plan_binding_invalid") from None


def plan_changes(document: dict[str, Any], *, allow_delete: bool = False) -> int:
    """Count resource/output changes; deletion is allowed only for a reviewed destroy plan.

    The one exception is replacing a resource in `REPLACEABLE`.
    """
    changes = document.get("resource_changes", [])
    if not isinstance(changes, list):
        raise ValueError("terraform_plan_invalid")
    count = 0
    for item in changes:
        actions = item.get("change", {}).get("actions")
        if not isinstance(actions, list) or not actions:
            raise ValueError("terraform_plan_invalid")
        if actions in (["delete", "create"], ["create", "delete"]) and (
            item.get("address") in REPLACEABLE
        ):
            count += 1
            continue
        if "delete" in actions and not allow_delete:
            raise ValueError("terraform_destructive_plan_blocked")
        if allow_delete and actions == ["delete"]:
            count += 1
            continue
        if actions not in (["no-op"], ["read"], ["create"], ["update"]):
            raise ValueError("terraform_plan_invalid")
        count += actions in (["create"], ["update"])
    outputs = document.get("output_changes", {})
    if not isinstance(outputs, dict):
        raise ValueError("terraform_plan_invalid")
    for output in outputs.values():
        actions = output.get("actions") if isinstance(output, dict) else None
        if actions not in (["no-op"], ["create"], ["update"], ["delete"]):
            raise ValueError("terraform_plan_invalid")
        count += actions != ["no-op"]
    return count


Runner = Callable[..., subprocess.CompletedProcess[str]]


def run_command(
    command: list[str], *, directory: Path, values: dict[str, str], timeout: int
) -> subprocess.CompletedProcess[str]:
    """Capture potentially sensitive tool output; callers emit only fixed metadata."""
    # subprocess cannot start az.cmd on Windows by its bare name, so resolve it on PATH first.
    executable = shutil.which(command[0], path=values.get("PATH")) or command[0]
    result = subprocess.run(
        [executable, *command[1:]],
        cwd=directory,
        env=values,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    if len(result.stdout) + len(result.stderr) > 64 * 1024 * 1024:
        raise ValueError("terraform_delivery_output_limit")
    return result


def verify_environment_protection(
    inputs: DeliveryInputs, operation: str, values: dict[str, str]
) -> None:
    """Require existing protected deployment environments; never create or weaken them."""
    # The protected environment name comes from the workflow input, not from a name format.
    name = values.get("TF_DEPLOYMENT_ENVIRONMENT", "")
    try:
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,90}", name) is None:
            raise ValueError("invalid_protected_environment")
        api = "https://api.github.com/repos/" + repository(values)
        with httpx.Client(
            timeout=30, verify=True, trust_env=False, follow_redirects=False
        ) as client:
            branch = client.get(
                api + "/branches/main",
                headers={
                    "Authorization": "Bearer " + values["GITHUB_TOKEN"],
                    "Accept": "application/vnd.github+json",
                },
            )
            branch.raise_for_status()
            if len(branch.content) > 65536 or branch.json().get("protected") is not True:
                raise ValueError("unprotected_main_branch")
            response = client.get(
                api + "/environments/" + name,
                headers={
                    "Authorization": "Bearer " + values["GITHUB_TOKEN"],
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28",
                },
            )
            response.raise_for_status()
            if len(response.content) > 65536:
                raise ValueError("environment_response_limit")
            document = response.json()
        if document.get("deployment_branch_policy", {}).get("protected_branches") is not True:
            raise ValueError("unprotected_branch_policy")
        app = inputs.variables.get("app_environment", {})
        if app.get("synthetic_evaluation", {}).get("mode", "off") != "off":
            owners = app["synthetic_controller"]["reviewers"]
            rules = [
                entry
                for entry in document["protection_rules"]
                if entry["type"] == "required_reviewers"
            ]
            if (
                document.get("can_admins_bypass") is not False
                or len(rules) != 1
                or rules[0].get("prevent_self_review") is not True
                or not rules[0]["reviewers"]
                or not all(
                    reviewer["type"] == "User" and reviewer["reviewer"]["id"] in owners
                    for reviewer in rules[0]["reviewers"]
                )
            ):
                raise ValueError("synthetic_owner_protection_required")
        if operation in ("apply", "unfreeze") and not any(
            rule.get("type") == "required_reviewers"
            and rule.get("reviewers")
            and rule.get("prevent_self_review") is True
            for rule in document.get("protection_rules", [])
        ):
            raise ValueError("review_required")
    except Exception:
        raise ValueError("terraform_environment_unprotected") from None


class EvidenceError(ValueError):
    """Only the closed schema's field names and fixed problem codes are reportable."""

    def __init__(self, errors: set[tuple[str, str]]):
        super().__init__("synthetic_evidence_invalid")
        self.findings = [{"field": field, "problem": code} for field, code in sorted(errors)]


def utc_today() -> date:
    return datetime.now(UTC).date()


def evaluation_reviews(values: dict[str, str]) -> list[dict[str, Any]]:
    """Only GitHub's authenticated environment review history, never PR text or input flags."""
    api = "https://api.github.com/repos/" + repository(values)
    with httpx.Client(timeout=30, trust_env=False, follow_redirects=False) as client:
        response = client.get(
            f"{api}/actions/runs/{values['GITHUB_RUN_ID']}/approvals",
            headers={
                "Authorization": "Bearer " + values["GITHUB_TOKEN"],
                "Accept": "application/vnd.github+json",
            },
        )
        response.raise_for_status()
        if len(response.content) > 65536 or "next" in response.links:
            raise ValueError("synthetic_review_incomplete")
        history: list[dict[str, Any]] = response.json()
        return history


def evaluation_publication(inputs: DeliveryInputs, values: dict[str, str]) -> dict[str, Any]:
    """Use only the trusted checkout's shared publication verifier, never candidate metadata."""
    path = Path(__file__).with_name("synthetic_publication.py")
    if not path.is_file() or path.is_symlink():
        raise ValueError("synthetic_publication_unavailable")
    publication = importlib.import_module("synthetic_publication")
    if not publication.__file__ or not path.samefile(publication.__file__):
        raise ValueError("synthetic_publication_untrusted")
    proof: dict[str, Any] = publication.verify_delivery(
        inputs.variables, inputs.fingerprint, values["GITHUB_SHA"], values["GITHUB_TOKEN"]
    )
    return proof


def verify_apply_job(values: dict[str, str]) -> None:
    """The protected apply job includes the environment check after Terraform exits."""
    from synthetic_publication import github

    run = values["GITHUB_RUN_ID"]
    with httpx.Client(timeout=30, trust_env=False, follow_redirects=False) as client:
        jobs = github(client, values["GITHUB_TOKEN"])(
            f"actions/runs/{run}/attempts/1/jobs?per_page=100"
        )
    matches = [job for job in jobs["jobs"] if job["name"] == "deploy / apply"]
    if (
        jobs["total_count"] != len(jobs["jobs"])
        or len(matches) != 1
        or matches[0]["run_id"] != int(run)
        or matches[0]["run_attempt"] != 1
        or matches[0]["head_sha"] != values["GITHUB_SHA"]
        or matches[0]["status"] != "completed"
        or matches[0]["conclusion"] != "success"
    ):
        raise ValueError("synthetic_apply_unconfirmed")


def verify_evaluation_evidence(inputs: DeliveryInputs) -> None:
    record = inputs.variables["app_environment"]["synthetic_evaluation"]
    if errors := evidence_errors(
        record, inputs.variables["environment"]["subscription_id"], today=utc_today()
    ):
        raise EvidenceError(errors)


def evaluation_guard(
    inputs: DeliveryInputs,
    values: dict[str, str],
    operation: str,
    digest: str,
    command: Callable[..., str],
    binary: str,
    destroy: bool,
) -> dict[str, Any]:
    """Repeat the same guard before planning and immediately before consuming the saved plan."""
    app = inputs.variables["app_environment"]
    record = app["synthetic_evaluation"]
    control = app.get("synthetic_controller")
    if (
        destroy
        or inputs.environment != "int"
        or inputs.stack != "app_environment"
        or repository(values) != "PerfectThymeTech/allegro"
        or values["RUNNER_ENVIRONMENT"] != "github-hosted"
        or values["GITHUB_WORKFLOW_REF"]
        != (
            "PerfectThymeTech/allegro/.github/workflows/terraform-app-environment.yml@refs/heads/main"
        )
        or values["GITHUB_RUN_ATTEMPT"] != "1"
        or controller_errors(control, inputs.variables)
        or control["owner_id"] != values["GITHUB_REPOSITORY_OWNER_ID"]
    ):
        raise ValueError("synthetic_configuration_invalid")
    retiring = record["mode"] == "retire"
    if retiring:
        if errors := structure_errors(record):
            raise EvidenceError(errors)
    else:
        verify_evaluation_evidence(inputs)
    configuration = inputs.fingerprint
    revision = ""
    if not retiring:
        if not valid_run_control(values["GITHUB_SHA"], record["release"]):
            raise ValueError("synthetic_promotion_invalid")
        revision = f" run-control {values['GITHUB_SHA']}"
    comment = f"synthetic-{operation} {configuration}{revision} {digest}".strip()
    history = [
        review
        for review in evaluation_reviews(values)
        if any(env["name"] == inputs.environment for env in review["environments"])
    ]
    approvals = [review for review in history if review["comment"] == comment]
    if (
        len(approvals) != 1
        or any(review["state"] != "approved" for review in history)
        or approvals[0]["user"]["type"] != "User"
        or not positive_int(approvals[0]["user"]["id"])
        or approvals[0]["user"]["id"] not in control["reviewers"]
        or str(approvals[0]["user"]["id"]) == values["GITHUB_ACTOR_ID"]
    ):
        raise ValueError("synthetic_owner_confirmation_required")
    if not retiring:
        proof = evaluation_publication(inputs, values)
        if (
            not proof
            or proof["release"] != record["release"]
            or proof.get("run_control_sha") != values["GITHUB_SHA"]
            or proof["controller_digest"] != control["digest"]
            or proof["controller_sha"] != control["source_sha"]
            or proof["reviewed_configuration"] != configuration
            or not positive_int(proof["controller_author"])
            or not positive_int(proof["controller_reviewer"])
            or proof["controller_reviewer"] not in control["reviewers"]
            or proof["controller_reviewer"] == proof["controller_author"]
            or proof["reviewed_permissions"] is not True
            or proof["reviewed_exposure"] is not True
        ):
            raise ValueError("synthetic_promotion_invalid")
        if errors := profile_errors(proof["release"], record["sizing"]):
            raise EvidenceError(errors)
    status = evaluation_freeze(inputs.variables, command, binary)
    if status["frozen"] is not True or status["idle"] is not True:
        raise ValueError("synthetic_cleanup_unconfirmed")
    if operation == "unfreeze":
        # A saved-plan approval is never an activation approval.
        if (
            retiring
            or not status.get("resources")
            or status["release"] != record["release"]
            or status["sizing_fingerprint"] != record["sizing"]["fingerprint"]
            or status["alerts_verified"] is not True
            or re.fullmatch(r"[a-f0-9]{64}", digest) is None
        ):
            raise ValueError("synthetic_cost_review_required")
    if retiring and (
        status["release"] != record["release"]
        or type(status["consumers"]) is not int
        or status["consumers"] != 0
    ):
        raise ValueError("synthetic_retirement_blocked")
    return status


def delivery_environment(values: dict[str, str], stack: str = "") -> dict[str, str]:
    allowed_arm = {"ARM_CLIENT_ID", "ARM_TENANT_ID", "ARM_SUBSCRIPTION_ID"}
    # The sign-in secret reaches only the app environment root, as a sensitive environment variable.
    allowed_secret = {SIGNIN_SECRET_VARIABLE} if stack == "app_environment" else set()
    cleaned = {
        key: value
        for key, value in values.items()
        if not key.startswith(("TF_VAR_", "TF_CLI_ARGS", "TF_TOKEN_", "ARM_", "AZURE_STORAGE_"))
        or key in allowed_arm
        or key in allowed_secret
    }
    cleaned.update(
        ARM_USE_OIDC="true",
        ARM_USE_AZUREAD="true",
        ARM_USE_CLI="false",
        AZURE_STORAGE_AUTH_MODE="login",
        TF_INPUT="0",
        TF_IN_AUTOMATION="1",
        TF_WORKSPACE="default",
        CHECKPOINT_DISABLE="1",
    )
    return cleaned


def preservation_evidence(
    inputs: DeliveryInputs, operation: str
) -> AbstractContextManager[dict[str, Any]]:
    """Only offline tests supply trusted observations and an exclusive freeze lease (#251)."""
    raise ValueError("synthetic_preservation_unavailable")


def deliver(
    inputs: DeliveryInputs,
    operation: str,
    *,
    expected_digest: str = "",
    destroy: bool = False,
    expect_no_changes: bool = False,
    values: dict[str, str] | None = None,
    runner: Runner = run_command,
    protection_checker: Callable[..., None] = verify_environment_protection,
) -> dict[str, Any]:
    """Plan or apply an exact private artifact only from protected manual GitHub/main runs."""
    if destroy and inputs.stack not in {"bootstrap", "app_environment"}:
        raise ValueError("terraform_destroy_forbidden")
    if destroy and expect_no_changes:
        raise ValueError("terraform_delivery_arguments_invalid")
    original = dict(os.environ) if values is None else dict(values)
    binding = require_context(inputs, operation, original)
    protection_checker(inputs, operation, original)
    environment = delivery_environment(original, inputs.stack)
    fingerprint = inputs.fingerprint
    binary = str(require_toolchain())
    evaluation = inputs.variables.get("app_environment", {}).get(
        "synthetic_evaluation", {"mode": "off"}
    )
    if operation == "unfreeze":
        if evaluation["mode"] != "enabled" or destroy or expect_no_changes:
            raise ValueError("synthetic_enablement_denied")
        require_activation_ready()

    def command(arguments: list[str], *, timeout: int = 300, codes: tuple[int, ...] = (0,)) -> str:
        result = runner(arguments, directory=inputs.root, values=environment, timeout=timeout)
        if result.returncode not in codes:
            raise ValueError("terraform_delivery_command_failed")
        return result.stdout

    def guard(destructive: bool) -> dict[str, Any]:
        if evaluation["mode"] == "off":
            return {}
        try:
            return evaluation_guard(
                inputs, original, operation, expected_digest, command, binary, destructive
            )
        except EvidenceError:
            raise
        except Exception:
            # Provider and API exceptions may contain private state or response bodies.
            raise ValueError("synthetic_delivery_denied") from None

    def prepare_binding(
        status: dict[str, Any], lease: ExitStack
    ) -> tuple[str, dict[str, Any] | None]:
        if evaluation["mode"] != "enabled":
            return binding["source_sha"], None
        app = inputs.variables["app_environment"]
        try:
            if not preserving_deployment(app, status):
                # Only initial deployment or a separately reviewed release/image rotation.
                return binding["source_sha"], None
            if runner is run_command:
                raise ValueError("synthetic_preservation_unavailable")
            started = time.time()
            proof = deepcopy(lease.enter_context(preservation_evidence(inputs, operation)))
            if proof["observed_at"] < started:
                raise ValueError("stale_observation")
            revision = preservation_revision(app, status, proof, fingerprint, time.time())
            return revision, proof
        except AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError:
            raise ValueError("synthetic_preservation_denied") from None

    def inspect_plan(
        path: Path, status: dict[str, Any], destructive: bool, proof: dict[str, Any] | None
    ) -> tuple[int, str | None, float | None]:
        document = json.loads(
            command([binary, "show", "-json", str(path)]), object_pairs_hook=unique_object
        )
        boundary = expires = None
        if inputs.stack == "app_environment":
            app = inputs.variables["app_environment"]
            if proof is not None:
                try:
                    boundary = preservation_digest(
                        document, app, proof["reviewed"], proof["observed"]
                    )
                    expires = proof["valid_until"]
                except AttributeError, IndexError, KeyError, TypeError, ValueError, OverflowError:
                    raise ValueError("synthetic_preservation_denied") from None
            else:
                check_changes(document, app, status, destructive)
                if evaluation["mode"] == "enabled":
                    if preservation_required(document):
                        raise ValueError("synthetic_preservation_unavailable")
                    if status["resources"]:
                        try:
                            if preserving_deployment(app, status):
                                raise ValueError("synthetic_promotion_required")
                            verify_rotation(document, app, status, binding["source_sha"])
                        except AttributeError, IndexError, KeyError, TypeError, ValueError:
                            raise ValueError("synthetic_rotation_denied") from None
        changes = plan_changes(document, allow_delete=destructive or evaluation["mode"] == "retire")
        return changes, boundary, expires

    if command(["git", "rev-parse", "HEAD"]).strip() != binding["source_sha"]:
        raise ValueError("terraform_source_mismatch")
    if operation != "plan" and re.fullmatch(r"[a-f0-9]{64}", expected_digest) is None:
        raise ValueError("terraform_plan_binding_invalid")
    account = json.loads(
        command(
            [
                "az",
                "storage",
                "account",
                "show",
                "--name",
                inputs.backend["storage_account_name"],
                "--resource-group",
                inputs.backend["resource_group_name"],
                "--subscription",
                inputs.backend.get(
                    "subscription_id", inputs.variables["environment"]["subscription_id"]
                ),
                "--only-show-errors",
                "--output",
                "json",
            ]
        )
    )
    # The state storage keeps a public endpoint so GitHub-hosted runners can reach it. Access is by
    # identity only, with shared keys and anonymous access off (FR-031).
    if (
        account.get("publicNetworkAccess") not in {"Enabled", None}
        or account.get("allowSharedKeyAccess") is not False
        or account.get("allowBlobPublicAccess") is not False
        or account.get("enableHttpsTrafficOnly") is not True
        or account.get("minimumTlsVersion") not in {"TLS1_2", "TLS1_3"}
        or account.get("encryption", {}).get("services", {}).get("blob", {}).get("enabled")
        is not True
    ):
        raise ValueError("terraform_storage_policy_invalid")
    for container in (inputs.backend["container_name"], inputs.plan_container):
        policy = json.loads(
            command(
                [
                    "az",
                    "storage",
                    "container",
                    "show",
                    "--account-name",
                    inputs.backend["storage_account_name"],
                    "--name",
                    container,
                    "--auth-mode",
                    "login",
                    "--only-show-errors",
                    "--output",
                    "json",
                ]
            )
        )
        if "properties" not in policy or policy["properties"].get("publicAccess") not in {
            None,
            "None",
            "off",
        }:
            raise ValueError("terraform_storage_policy_invalid")
    prefix = (
        f"{inputs.environment}/{inputs.stack}/{binding['source_sha']}/"
        f"{binding['run_id']}-{binding['run_attempt']}"
    )
    storage = [
        "--account-name",
        inputs.backend["storage_account_name"],
        "--container-name",
        inputs.plan_container,
        "--auth-mode",
        "login",
        "--only-show-errors",
        "--output",
        "none",
    ]

    def blob(action: str, path: Path) -> None:
        arguments = [
            "az",
            "storage",
            "blob",
            action,
            *storage,
            "--name",
            prefix + "/" + path.name,
            "--file",
            str(path),
            "--no-progress",
            "--timeout",
            "60",
        ]
        if action == "upload":
            arguments.extend(["--overwrite", "false", "--type", "block", "--if-none-match", "*"])
        command(arguments, timeout=120)

    previous_umask = os.umask(0o077)
    try:
        with (
            tempfile.TemporaryDirectory(prefix="caller-tf-delivery-") as temporary,
            ExitStack() as lease,
        ):
            directory = Path(temporary)
            variable_file = directory / "variables.tfvars.json"
            plan, manifest_path, review = (
                directory / name for name in ("plan.tfplan", "manifest.json", "review.txt")
            )
            initialization = [
                binary,
                "init",
                "-input=false",
                "-lockfile=readonly",
                "-reconfigure",
                "-no-color",
            ]
            initialization.extend(
                "-backend-config="
                + key
                + "="
                + (str(value).lower() if type(value) is bool else str(value))
                for key, value in sorted(inputs.backend.items())
            )
            if operation == "plan":
                if destroy and evaluation["mode"] == "enabled":
                    raise ValueError("terraform_destroy_forbidden")
                command(initialization)
                command([binary, "validate", "-no-color"])
                status = guard(destroy)
                revision, proof = prepare_binding(status, lease)
                variables = inputs.variables
                if evaluation["mode"] == "enabled":
                    # Inject only after independent approval, outside the commit it names.
                    app = variables["app_environment"]
                    controller = {
                        **app["synthetic_controller"],
                        "run_control_sha": revision,
                    }
                    variables = {
                        **variables,
                        "app_environment": {**app, "synthetic_controller": controller},
                    }
                variable_file.write_text(json.dumps(variables), encoding="utf-8")
                command(
                    [
                        binary,
                        "plan",
                        "-input=false",
                        "-no-color",
                        "-lock-timeout=300s",
                        "-detailed-exitcode",
                        "-var-file=" + str(variable_file),
                        *(["-destroy"] if destroy else []),
                        "-out=" + str(plan),
                    ],
                    timeout=2700,
                    codes=(0, 2),
                )
                if not plan.is_file() or not 0 < plan.stat().st_size <= 64 * 1024 * 1024:
                    raise ValueError("terraform_plan_invalid")
                changes, boundary, expires = inspect_plan(plan, status, destroy, proof)
                if expect_no_changes and changes:
                    raise ValueError("terraform_unexpected_changes")
                text = command([binary, "show", "-no-color", str(plan)])
                if boundary is not None:
                    text = f"class: preserve\nboundary_sha256: {boundary}\n\n{text}"
                review.write_text(text, encoding="utf-8")
                digest = hashlib.sha256(plan.read_bytes()).hexdigest()
                if inputs.fingerprint != fingerprint:
                    raise ValueError("terraform_configuration_changed")
                manifest_path.write_text(
                    json.dumps(
                        plan_manifest(inputs, binding, digest, destroy=destroy, boundary=boundary),
                        sort_keys=True,
                    ),
                    encoding="utf-8",
                )
                for artifact in (plan, review, manifest_path):
                    if expires is not None and time.time() >= expires:
                        raise ValueError("synthetic_preservation_expired")
                    artifact.chmod(0o600)
                    blob("upload", artifact)
                return {
                    "result": "terraform_plan_stored",
                    "changes": changes,
                    "plan_sha256": digest,
                    "configuration_sha256": fingerprint,
                }
            for artifact in (plan, manifest_path):
                blob("download", artifact)
                artifact.chmod(0o600)
            if not plan.is_file() or plan.stat().st_size > 64 * 1024 * 1024:
                raise ValueError("terraform_plan_invalid")
            manifest = read_json(manifest_path)
            saved_boundary = verify_plan(
                inputs, binding, manifest, plan.read_bytes(), expected_digest
            )
            if saved_boundary is not None and (
                operation != "apply" or evaluation["mode"] != "enabled"
            ):
                raise ValueError("synthetic_preservation_denied")
            command(initialization)
            destructive = manifest["destroy"] is True
            applied = directory / "applied.json"
            if operation == "unfreeze":
                try:
                    blob("download", applied)
                    receipt = read_json(applied)
                    if (
                        set(receipt) != {"manifest", "state_sha256"}
                        or receipt["manifest"] != manifest
                        or not re.fullmatch("[a-f0-9]{64}", receipt["state_sha256"])
                    ):
                        raise ValueError("synthetic_apply_unconfirmed")
                    guard(destructive)
                    verify_apply_job(original)
                    verify_plan(inputs, binding, manifest, plan.read_bytes(), expected_digest)
                    # Consume this approval before the POST, including if its reply is lost.
                    consumed = directory / "activation.json"
                    consumed.write_bytes(applied.read_bytes())
                    blob("upload", consumed)
                    evaluation_freeze(
                        inputs.variables,
                        command,
                        binary,
                        applied_state=receipt["state_sha256"],
                        run_control_sha=binding["source_sha"],
                    )
                except Exception:
                    raise ValueError("synthetic_enablement_denied") from None
                return {"result": "synthetic_admission_enabled"}
            status = guard(destructive)
            proof = None
            if saved_boundary is not None:
                _, proof = prepare_binding(status, lease)
                if proof is None:
                    raise ValueError("synthetic_preservation_changed")
            changes, boundary, expires = inspect_plan(plan, status, destructive, proof)
            if boundary != saved_boundary:
                raise ValueError("synthetic_preservation_changed")
            if inputs.fingerprint != fingerprint:
                raise ValueError("terraform_configuration_changed")
            if evaluation["mode"] != "off":
                verify_plan(inputs, binding, manifest, plan.read_bytes(), expected_digest)
            if evaluation["mode"] == "enabled":
                verify_evaluation_evidence(inputs)
            if expires is not None and time.time() >= expires:
                raise ValueError("synthetic_preservation_expired")
            preserved_noop = boundary is not None and not changes
            if not preserved_noop:
                command(
                    [binary, "apply", "-input=false", "-no-color", "-lock-timeout=300s", str(plan)],
                    timeout=5400,
                )
            target = original.get("ENVIRONMENT_MANIFEST_PATH", "")
            if target and inputs.stack == "app_environment" and manifest["destroy"] is not True:
                # The manifest names resources and settings only; it holds no secret value.
                description = command([binary, "output", "-json", "environment_manifest"])
                json.loads(description)
                Path(target).write_text(description, encoding="utf-8")
            if evaluation["mode"] == "enabled" and boundary is None:
                state = json.loads(
                    command([binary, "show", "-json"]), object_pairs_hook=unique_object
                )
                if any(
                    review["comment"].startswith("synthetic-unfreeze ")
                    for review in evaluation_reviews(original)
                ):
                    raise ValueError("synthetic_premature_enablement")
                applied.write_text(
                    json.dumps({"manifest": manifest, "state_sha256": state_digest(state)}),
                    encoding="utf-8",
                )
                blob("upload", applied)
            return {
                "result": "terraform_no_changes" if preserved_noop else "terraform_plan_applied",
                "plan_sha256": expected_digest,
                "configuration_sha256": fingerprint,
            }
    finally:
        os.umask(previous_umask)


def state_create(
    inputs: DeliveryInputs,
    *,
    confirm_apply: bool = False,
    values: dict[str, str] | None = None,
    runner: Runner = run_command,
    sleep: Callable[[float], None] = time.sleep,
    attempts: int = 6,
) -> dict[str, Any]:
    """Create the state storage with local state, then migrate the state into it.

    Run locally by an engineer who is signed in with the Azure CLI. This is the only operation that
    may use local state (FR-006, FR-007). Without `confirm_apply` it only plans. The local state is
    removed only after the remote blob exists.
    """
    if inputs.stack != "state":
        raise ValueError("terraform_state_create_forbidden")
    original = dict(os.environ) if values is None else dict(values)
    environment = delivery_environment(original, inputs.stack)
    environment.update(ARM_USE_OIDC="false", ARM_USE_CLI="true")
    local_backend = {**inputs.backend, "use_oidc": False, "use_cli": True}
    binary = str(require_toolchain())
    storage = [
        "--account-name",
        inputs.backend["storage_account_name"],
        "--container-name",
        inputs.backend["container_name"],
        "--name",
        inputs.backend["key"],
        "--auth-mode",
        "login",
        "--only-show-errors",
        "--output",
        "json",
    ]

    def blob_exists() -> bool:
        result = runner(
            ["az", "storage", "blob", "exists", *storage],
            directory=inputs.root,
            values=environment,
            timeout=120,
        )
        return result.returncode == 0 and json.loads(result.stdout or "{}").get("exists") is True

    def command(arguments: list[str], *, timeout: int = 600, codes: tuple[int, ...] = (0,)) -> str:
        result = runner(arguments, directory=inputs.root, values=environment, timeout=timeout)
        if result.returncode not in codes:
            raise ValueError("terraform_delivery_command_failed")
        return result.stdout

    if blob_exists():
        raise ValueError("terraform_state_exists")
    previous_umask = os.umask(0o077)
    try:
        with tempfile.TemporaryDirectory(prefix="caller-tf-state-") as temporary:
            directory = Path(temporary)
            variable_file = directory / "variables.tfvars.json"
            variable_file.write_text(json.dumps(inputs.variables), encoding="utf-8")
            plan = directory / "state.tfplan"
            override = inputs.root / LOCAL_BACKEND_OVERRIDE
            try:
                override.write_text('terraform {\n  backend "local" {}\n}\n', encoding="utf-8")
                command([binary, "init", "-reconfigure", "-input=false", "-no-color"])
                command(
                    [
                        binary,
                        "plan",
                        "-input=false",
                        "-no-color",
                        "-detailed-exitcode",
                        "-var-file=" + str(variable_file),
                        "-out=" + str(plan),
                    ],
                    timeout=1800,
                    codes=(0, 2),
                )
                changes = plan_changes(json.loads(command([binary, "show", "-json", str(plan)])))
                if not confirm_apply:
                    return {"result": "terraform_state_planned", "changes": changes}
                command([binary, "apply", "-input=false", "-no-color", str(plan)], timeout=3600)
            finally:
                override.unlink(missing_ok=True)
            migration = [
                binary,
                "init",
                "-migrate-state",
                "-force-copy",
                "-input=false",
                "-no-color",
                *(
                    "-backend-config="
                    + key
                    + "="
                    + (str(value).lower() if type(value) is bool else str(value))
                    for key, value in sorted(local_backend.items())
                ),
            ]
            for attempt in range(attempts):
                result = runner(migration, directory=inputs.root, values=environment, timeout=600)
                if result.returncode == 0:
                    break
                if attempt + 1 == attempts:
                    raise ValueError("terraform_state_migration_failed")
                sleep(30)  # role assignments need time to propagate (research R-08)
            if not blob_exists():
                raise ValueError("terraform_state_migration_failed")
            for leftover in ("terraform.tfstate", "terraform.tfstate.backup"):
                (inputs.root / leftover).unlink(missing_ok=True)
            return {"result": "terraform_state_created", "changes": changes}
    finally:
        os.umask(previous_umask)


class SafeParser(argparse.ArgumentParser):
    def error(self, message: str) -> Never:
        raise ValueError("terraform_delivery_arguments_invalid")


def main(argv: list[str] | None = None) -> int:
    try:
        parser = SafeParser(add_help=False)
        parser.add_argument(
            "--operation",
            choices=("check", "guard", "plan", "apply", "unfreeze", "state-create"),
            default="check",
        )
        parser.add_argument("--environment", required=True)
        parser.add_argument("--root", choices=tuple(ROOTS), required=True)
        parser.add_argument("--plan-container", required=True)
        parser.add_argument("--expected-plan-sha256", default="")
        parser.add_argument("--expect-no-changes", action="store_true")
        parser.add_argument("--destroy", action="store_true")
        parser.add_argument("--confirm-apply", action="store_true")
        arguments = parser.parse_args(argv)
        inputs = load_inputs(arguments.environment, arguments.root, arguments.plan_container)
        if arguments.operation == "check":
            report = {
                "result": "terraform_delivery_inputs_valid",
                "configuration_sha256": inputs.fingerprint,
            }
        elif arguments.operation == "guard":
            operation = os.environ.get("TF_DELIVERY_OPERATION", "")
            require_context(inputs, operation)
            verify_environment_protection(inputs, operation, dict(os.environ))
            report = {"result": "terraform_delivery_environment_protected"}
        elif arguments.operation == "state-create":
            report = state_create(inputs, confirm_apply=arguments.confirm_apply)
        else:
            report = deliver(
                inputs,
                arguments.operation,
                expected_digest=arguments.expected_plan_sha256,
                destroy=arguments.destroy,
                expect_no_changes=arguments.expect_no_changes,
            )
        print(json.dumps(report, sort_keys=True))
        output = os.environ.get("GITHUB_OUTPUT")
        if output:
            with Path(output).open("a", encoding="utf-8") as target:
                for key in ("plan_sha256", "configuration_sha256", "changes"):
                    if key in report:
                        target.write(f"{key}={report[key]}\n")
        return 0
    except Exception as error:
        # Only the script's own fixed codes are named; tool output and other messages stay hidden.
        code = str(error) if isinstance(error, ValueError) else ""
        reason = code if re.fullmatch(r"[a-z][a-z0-9_]{2,63}", code) else "unclassified"
        print(
            json.dumps(
                {
                    "result": "terraform_delivery_failed",
                    "reason": reason,
                    **({"findings": error.findings} if isinstance(error, EvidenceError) else {}),
                    "raw_output_suppressed": True,
                }
            )
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
