"""Ownership and frozen-state checks for the synthetic slice of the shared Terraform root."""

import hashlib
import json
import math
import re
from collections.abc import Callable
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
from synthetic_evidence import DIGEST, HASH, valid_run_control
from validate_environment import strict_object

type Record = dict[str, Any]

CONTROLLER = "azurerm_container_app.synthetic[0]"
CONTROL_IMAGE = "ghcr.io/perfectthymetech/allegro/synthetic-control@"
JOB = "azurerm_container_app_job.synthetic[0]"
SIZING = "terraform_data.synthetic[0]"
ENVIRONMENT = "module.container_app_environment.azurerm_container_app_environment.this"
ROOT_DATA = frozenset(
    {
        "data.terraform_remote_state.bootstrap",
        "data.azurerm_resources.runtime_identity",
        "data.azurerm_user_assigned_identity.runtime",
    }
)
ALERTS = ("failure", "latency", "dependency", "saturation", "cost", "quarantine", "missing")
APP_ADDRESSES = {
    f"module.{name}_app.azurerm_container_app.this": name for name in ("runtime", "management")
}
DEPENDENCIES = frozenset(
    "environment network routing endpoints dns ingress storage monitoring alerts identities "
    "federation roles assignments inherited_access effective_access consumers".split()
)


def owned_names(names: dict[str, str]) -> dict[str, str | None]:
    """Only unconditional, exact addresses. Generated assignment and check IDs come from state."""
    job = names["job"]
    owned: dict[str, str | None] = {
        CONTROLLER: names["controller"],
        JOB: job,
        SIZING: None,
        "azurerm_cognitive_deployment.synthetic[0]": "gpt-6-luna",
        "azapi_resource.synthetic_storage[0]": names["storage"],
        "azapi_resource.synthetic_container[0]": "admission",
        "module.synthetic_blob_endpoint[0].azurerm_private_endpoint.this": "pe-" + names["storage"],
        "azurerm_federated_identity_credential.synthetic[0]": "evaluation-dispatch",
    }
    for key in ("model", "language"):
        owned[f'azurerm_cognitive_account.synthetic["{key}"]'] = names[key]
        owned[f'module.synthetic_endpoint["{key}"].azurerm_private_endpoint.this'] = (
            "pe-" + names[key]
        )
    for key in ("controller", "job", "dispatch"):
        owned[f'module.synthetic_identity["{key}"].azurerm_user_assigned_identity.this'] = (
            f"id-{job}-{key}"
        )
    for key in ("job", "state", "model", "language"):
        owned[f'azurerm_role_definition.synthetic["{key}"]'] = f"{job}-{key}"
        owned[f'azurerm_role_assignment.synthetic["{key}"]'] = None
    for key in ALERTS:
        owned[f'azurerm_monitor_scheduled_query_rules_alert_v2.synthetic["{key}"]'] = (
            f"alert-{job}-{key}"
        )
    return owned


def _synthetic(address: str) -> bool:
    return address.startswith(("module.synthetic_", "azapi_resource.synthetic_")) or (
        ".synthetic[" in address
    )


def _check_image(address: str, values: Record, app: Record) -> None:
    release = app["synthetic_evaluation"]["release"]
    image = (
        CONTROL_IMAGE + app["synthetic_controller"]["digest"]
        if address == CONTROLLER
        else f"{release['image']}@{release['digest']}"
    )
    templates = values.get("template", [])
    containers = templates[0].get("container", []) if len(templates) == 1 else []
    if len(containers) != 1 or containers[0].get("image") != image:
        raise ValueError("synthetic_plan_image_mismatch")


def check_changes(document: Record, app: Record, status: Record, destroy: bool) -> None:
    """Never use a whole-root destroy to retire. Check both plan and saved-plan JSON."""
    record = app.get("synthetic_evaluation", {"mode": "off"})
    mode = record["mode"]
    retiring = mode == "retire"
    prior = status.get("resources", {})
    allowed = owned_names(status["names"] if retiring else record["names"]) if mode != "off" else {}
    seen: set[str] = set()
    if mode != "off" and (
        destroy or document.get("resource_drift") or document.get("deferred_changes")
    ):
        raise ValueError("synthetic_mixed_plan")
    for item in document.get("resource_changes", []):
        address = item.get("address", "")
        change = item["change"]
        actions = change["actions"]
        if mode == "off":
            if _synthetic(address) or _synthetic(item.get("previous_address", "")):
                raise ValueError("synthetic_retirement_required")
            continue
        if item.get("previous_address") or item.get("deposed") or change.get("importing"):
            raise ValueError("synthetic_unowned_change")
        if item.get("mode") == "data":
            if (
                address not in ROOT_DATA
                or address in seen
                or actions not in (["read"], ["no-op"])
                or not _known(change["after_unknown"])
                or change.get("replace_paths")
            ):
                raise ValueError("synthetic_unowned_change")
            seen.add(address)
            continue
        if actions == ["no-op"]:
            continue
        if address not in allowed or address in seen:
            raise ValueError("synthetic_unowned_change")
        seen.add(address)
        if actions == ["create"] and not retiring:
            if address in prior:
                raise ValueError("synthetic_existing_resource")
        elif actions == (["delete"] if retiring else ["update"]):
            if not prior.get(address) or change["before"]["id"] != prior[address]:
                raise ValueError("synthetic_resource_mismatch")
        else:
            raise ValueError("synthetic_unsafe_change")
        if not retiring:
            after = change["after"]
            if allowed[address] is not None and after.get("name") != allowed[address]:
                raise ValueError("synthetic_name_mismatch")
            if after.get("id") and after["id"] != prior.get(address):
                raise ValueError("synthetic_resource_mismatch")
            if address in (CONTROLLER, JOB):
                _check_image(address, after, app)
    if retiring and (not prior or seen - ROOT_DATA != prior.keys()):
        raise ValueError("synthetic_incomplete_retirement")
    for name, output in document.get("output_changes", {}).items():
        if output["actions"] == ["no-op"]:
            continue
        if mode == "off":
            if name == "evaluation_services":
                raise ValueError("synthetic_retirement_required")
        elif name != "evaluation_services" or output["actions"] not in (
            (["delete"],) if retiring else (["create"], ["update"])
        ):
            raise ValueError("synthetic_unowned_output")


def _resources(module: Record, *, include_data: bool = False) -> dict[str, Record]:
    resources: dict[str, Record] = {}

    def visit(node: Record) -> None:
        for item in node.get("resources", []):
            address = item["address"]
            if item["mode"] not in ("managed", "data") or address in resources:
                raise ValueError("synthetic_inventory_mismatch")
            if include_data or item["mode"] == "managed":
                resources[address] = item["values"]
        for child in node.get("child_modules", []):
            visit(child)

    visit(module)
    return resources


def state_digest(state: Any) -> str:
    return hashlib.sha256(json.dumps(state, sort_keys=True, allow_nan=False).encode()).hexdigest()


def preservation_required(document: Record) -> bool:
    """An enabled plan without a synthetic lifecycle write needs positive proof, even a no-op."""
    return not any(
        item.get("mode") != "data"
        and _synthetic(item["address"])
        and item["change"]["actions"] != ["no-op"]
        for item in document["resource_changes"]
    )


def _known(mask: Any) -> bool:
    if isinstance(mask, dict):
        return all(_known(value) for value in mask.values())
    if isinstance(mask, list):
        return all(_known(value) for value in mask)
    return mask is False


def _check_delta(change: Record, before: Record, after: Record) -> None:
    # Canonical JSON distinguishes false from 0 and true from 1, unlike dict equality.
    old, new = state_digest(before), state_digest(after)
    if (
        change["actions"] != (["no-op"] if old == new else ["update"])
        or "importing" in change
        or change.get("replace_paths")
        or not _known(change["after_unknown"])
        or state_digest(change["before"]) != old
        or state_digest(change["after"]) != new
    ):
        raise ValueError("synthetic_preservation_delta")


def _check_values(
    values: Record, resources: Record, outputs: Record, independent: Record | None = None
) -> Record:
    root = values["root_module"]
    actual = _resources(root, include_data=True)
    managed = _resources(root)
    data = {addr: value for addr, value in actual.items() if addr not in managed}
    projected = {key: item["value"] for key, item in values["outputs"].items()}
    if (
        not data.keys() <= ROOT_DATA
        or state_digest(managed) != state_digest(resources)
        or state_digest(projected) != state_digest(outputs)
    ):
        raise ValueError("synthetic_preservation_state")
    if independent is not None:
        observed = independent.get("root_data")
        if observed is not None and (
            not isinstance(observed, dict) or state_digest(data) != state_digest(observed)
        ):
            raise ValueError("synthetic_preservation_data")
    return data


def _project_image(app: Record, name: str, resource: Record, manifest: Record) -> None:
    image = app["container_apps"][name]["image"]
    (template,) = resource["template"]
    (container,) = template["container"]
    repository = image["repository"]
    if not repository or not resource["id"] or manifest["id"] != resource["id"]:
        raise ValueError("synthetic_preservation_image")
    if image.get("tag") is not None:
        raise ValueError("synthetic_preservation_image")
    old = manifest["image"]
    if (
        container["image"] != repository + "@" + old
        or not DIGEST.fullmatch(old)
        or not DIGEST.fullmatch(image["digest"])
    ):
        raise ValueError("synthetic_preservation_image")
    container["image"] = repository + "@" + image["digest"]
    manifest["image"] = image["digest"]


def _dispatch_revision(controller: Record, release: Record) -> str:
    (template,) = controller["template"]
    (container,) = template["container"]
    (deployed,) = (item["value"] for item in container["env"] if item["name"] == "RELEASE")
    (revision,) = (item["value"] for item in container["env"] if item["name"] == "RUN_CONTROL_SHA")
    if not valid_run_control(revision, release) or state_digest(
        json.loads(deployed)
    ) != state_digest(release):
        raise ValueError("synthetic_dispatch_revision_invalid")
    return revision


def preserving_deployment(app: Record, status: Record) -> bool:
    """A new delivery commit alone is not a promotion of the frozen allocation."""
    if status["resources"] == {}:
        return False
    image = status["controller_image"]
    if (
        CONTROLLER not in status["resources"]
        or not image.startswith(CONTROL_IMAGE)
        or not DIGEST.fullmatch(image.removeprefix(CONTROL_IMAGE))
        or not valid_run_control(status["run_control_sha"], status["release"])
    ):
        raise ValueError("synthetic_preservation_unverified")
    return (
        state_digest(status["release"]) == state_digest(app["synthetic_evaluation"]["release"])
        and image == CONTROL_IMAGE + app["synthetic_controller"]["digest"]
    )


def _rotation_shape(
    resource: Record, release: Record, image: str, fingerprint: str, revision: str | None
) -> str:
    """Mask only verified values, not the surrounding env entries or their secret references."""
    if revision is not None and _dispatch_revision(resource, release) != revision:
        raise ValueError("synthetic_rotation_mismatch")
    shape = deepcopy(resource)
    (template,) = shape["template"]
    (container,) = template["container"]
    if container.pop("image") != image:
        raise ValueError("synthetic_rotation_mismatch")
    env = {item["name"]: item for item in container["env"]}
    if len(env) != len(container["env"]):
        raise ValueError("synthetic_rotation_mismatch")
    deployed = json.loads(env["RELEASE"].pop("value"), object_pairs_hook=strict_object)
    if state_digest(deployed) != state_digest(release):
        raise ValueError("synthetic_rotation_mismatch")
    if revision is None:
        if env["SIZING_FINGERPRINT"].pop("value") != fingerprint:
            raise ValueError("synthetic_rotation_mismatch")
    else:
        env["RUN_CONTROL_SHA"].pop("value")
        if "JOB_SETTINGS" in env:
            settings = json.loads(env["JOB_SETTINGS"]["value"], object_pairs_hook=strict_object)
            nested = json.loads(settings.pop("RELEASE"), object_pairs_hook=strict_object)
            if (
                state_digest(nested) != state_digest(release)
                or settings.pop("SIZING_FINGERPRINT") != fingerprint
            ):
                raise ValueError("synthetic_rotation_mismatch")
            env["JOB_SETTINGS"]["value"] = settings
    return state_digest(shape)


def verify_rotation(document: Record, app: Record, status: Record, revision: str) -> None:
    """Rotation cannot authorize another write merely because the allocation owns it."""
    old, new = status["release"], app["synthetic_evaluation"]["release"]
    prior_hash = status["sizing_fingerprint"]
    approved_hash = app["synthetic_evaluation"]["sizing"]["fingerprint"]
    expected = {
        CONTROLLER: (
            status["controller_image"],
            CONTROL_IMAGE + app["synthetic_controller"]["digest"],
        )
    }
    if state_digest(old) != state_digest(new):
        expected[JOB] = (old["image"] + "@" + old["digest"], new["image"] + "@" + new["digest"])
        expected[SIZING] = (prior_hash, approved_hash)
    if (
        not HASH.fullmatch(prior_hash)
        or document.get("errored") is not False
        or document.get("complete") is not True
        or document.get("action_invocations")
        or not _known(document.get("proposed_unknown", {}))
        or any(item["actions"] != ["no-op"] for item in document["output_changes"].values())
    ):
        raise ValueError("synthetic_rotation_mismatch")
    for row in document["resource_changes"]:
        address, change = row["address"], row["change"]
        if row.get("mode") == "data" or change["actions"] == ["no-op"]:
            continue
        if (
            address not in expected
            or change["actions"] != ["update"]
            or change.get("replace_paths")
        ):
            raise ValueError("synthetic_rotation_mismatch")
        before, after = expected.pop(address)
        if address == SIZING:
            # The marker mirrors the release-bound hash. Only its computed output can be unknown.
            prior, planned = change["before"].copy(), change["after"].copy()
            unknown = change["after_unknown"].copy()
            output_unknown = unknown.pop("output", False)
            if (
                prior.pop("input") != before
                or prior.pop("output") != before
                or planned.pop("input") != after
                or planned.pop("output", None) != (None if output_unknown is True else after)
                or not _known(unknown)
                or state_digest(prior) != state_digest(planned)
            ):
                raise ValueError("synthetic_rotation_mismatch")
            continue
        control = address == CONTROLLER
        if not _known(change["after_unknown"]) or _rotation_shape(
            change["before"],
            old,
            before,
            prior_hash,
            status["run_control_sha"] if control else None,
        ) != _rotation_shape(
            change["after"], new, after, approved_hash, revision if control else None
        ):
            raise ValueError("synthetic_rotation_mismatch")
    if expected:
        raise ValueError("synthetic_rotation_mismatch")


def preservation_revision(
    app: Record, status: Record, proof: Record, configuration: str, now: float
) -> str:
    """Authenticate the frozen snapshot before selecting a Terraform input."""
    record = app["synthetic_evaluation"]
    names = record["names"]
    baseline = proof["reviewed"]
    dependencies = baseline["dependencies"]
    resources = baseline["resources"]
    outputs = baseline["outputs"]
    inventory = status["resources"]
    owned = owned_names(names)
    boundary = state_digest(baseline)
    if (
        record["mode"] != "enabled"
        or status["frozen"] is not True
        or status["idle"] is not True
        or status["names"] != names
        or proof.keys()
        != {"configuration_sha256", "observed_at", "valid_until", "reviewed", "observed"}
        or proof["configuration_sha256"] != configuration
        or type(proof["observed_at"]) not in (int, float)
        or type(proof["valid_until"]) not in (int, float)
        or not 0 < proof["observed_at"] <= now < proof["valid_until"]
        or not math.isfinite(proof["valid_until"])
        or not baseline.keys()
        <= {
            "lineage",
            "serial",
            "resources",
            "outputs",
            "dependencies",
            "release",
            "controller_digest",
            "sizing_fingerprint",
            "root_data",
        }
        or not {
            "lineage",
            "serial",
            "resources",
            "outputs",
            "dependencies",
            "release",
            "controller_digest",
            "sizing_fingerprint",
        }
        <= baseline.keys()
        or ("root_data" in baseline and not isinstance(baseline["root_data"], dict))
        or not isinstance(baseline["lineage"], str)
        or not baseline["lineage"].strip()
        or type(baseline["serial"]) is not int
        or baseline["serial"] < 0
        or dependencies.keys() != DEPENDENCIES
        or not all(HASH.fullmatch(value) for value in dependencies.values())
        or state_digest(proof["observed"]) != boundary
        or state_digest(baseline["release"]) != state_digest(record["release"])
        or state_digest(status["release"]) != state_digest(record["release"])
        or baseline["controller_digest"] != app["synthetic_controller"]["digest"]
        or baseline["sizing_fingerprint"] != record["sizing"]["fingerprint"]
        or status["sizing_fingerprint"] != record["sizing"]["fingerprint"]
        or inventory.keys() != owned.keys()
        or len(set(inventory.values())) != len(owned)
        or {addr for addr in resources if _synthetic(addr)} != owned.keys()
        or not APP_ADDRESSES.keys() <= resources.keys()
    ):
        raise ValueError("synthetic_preservation_unverified")
    for address, expected in owned.items():
        value = resources[address]
        if (
            not isinstance(inventory[address], str)
            or not inventory[address]
            or value["id"] != inventory[address]
            or (expected is not None and value["name"] != expected)
        ):
            raise ValueError("synthetic_inventory_mismatch")
        if address in (JOB, CONTROLLER):
            _check_image(address, value, app)
    services = {
        "model_account_id": inventory['azurerm_cognitive_account.synthetic["model"]'],
        "language_account_id": inventory['azurerm_cognitive_account.synthetic["language"]'],
        "model_endpoint": f"https://{names['model']}.openai.azure.com",
        "language_endpoint": f"https://{names['language']}.cognitiveservices.azure.com",
        "deployment": owned["azurerm_cognitive_deployment.synthetic[0]"],
        "model_version": record["release"]["model_version"],
    }
    if outputs["evaluation_services"] != services:
        raise ValueError("synthetic_preservation_services")
    revision = _dispatch_revision(resources[CONTROLLER], record["release"])
    if revision != status["run_control_sha"]:
        raise ValueError("synthetic_preservation_revision")
    return revision


def preservation_digest(
    document: Record, app: Record, baseline: Record, observed: Record | None = None
) -> str:
    """Derive the only permitted after-state from the verified baseline."""
    if (
        document["complete"] is not True
        or document["errored"] is not False
        or document.get("resource_drift")
        or document.get("deferred_changes")
        or document.get("action_invocations")
        or not _known(document.get("proposed_unknown", {}))
    ):
        raise ValueError("synthetic_preservation_unverified")
    resources, outputs = baseline["resources"], baseline["outputs"]
    prior_data = _check_values(
        document["prior_state"]["values"], resources, outputs, observed or baseline
    )
    planned = deepcopy(resources)
    result = deepcopy(outputs)
    seen: set[str] = set()
    for item in document["resource_changes"]:
        address = item["address"]
        if address in seen or "previous_address" in item or "deposed" in item:
            raise ValueError("synthetic_preservation_inventory")
        seen.add(address)
        if item["mode"] == "data":
            # Only the root's known, fully resolved reads can be outside the
            # managed inventory. Bind their values to both sides of the plan.
            change = item["change"]
            if not prior_data.get(address) or change["actions"] not in (["no-op"], ["read"]):
                raise ValueError("synthetic_preservation_data")
            _check_delta({**change, "actions": ["no-op"]}, prior_data[address], prior_data[address])
            continue
        if item["mode"] != "managed" or address not in resources:
            raise ValueError("synthetic_preservation_inventory")
        if address in APP_ADDRESSES:
            name = APP_ADDRESSES[address]
            entry = result["environment_manifest"]["container_apps"][name]
            _project_image(app, name, planned[address], entry)
        _check_delta(item["change"], resources[address], planned[address])
    if not resources.keys() <= seen or document["output_changes"].keys() != outputs.keys():
        raise ValueError("synthetic_preservation_incomplete")
    for key, change in document["output_changes"].items():
        _check_delta(change, outputs[key], result[key])
    planned_data = _check_values(document["planned_values"], planned, result)
    if state_digest(prior_data) != state_digest(planned_data):
        raise ValueError("synthetic_preservation_data")
    # Also reject a different, internally consistent set of reads at apply.
    return state_digest({"reviewed": baseline, "data": prior_data} if prior_data else baseline)


def verify_routes(
    resources: Record, group_id: str, limits: Record, command: Callable[..., str]
) -> None:
    group = resources["module.monitoring.azurerm_monitor_action_group.this"]
    required = {limits["recipient"].casefold(), limits["escalation"].casefold()}
    if (
        len(required) != 2
        or group["id"] != group_id
        or group["enabled"] is not True
        or not required <= {item["email_address"].casefold() for item in group["email_receiver"]}
    ):
        raise ValueError("synthetic_alert_group_mismatch")
    for key in ALERTS:
        alert = resources[f'azurerm_monitor_scheduled_query_rules_alert_v2.synthetic["{key}"]']
        if (
            alert["enabled"] is not True
            or len(alert["action"]) != 1
            or alert["action"][0]["action_groups"] != [group_id]
        ):
            raise ValueError("synthetic_alert_route_mismatch")
    live = json.loads(
        command(
            [
                "az",
                "monitor",
                "action-group",
                "show",
                "--ids",
                group_id,
                "--output",
                "json",
                "--only-show-errors",
            ]
        )
    )
    if (
        live["id"].casefold() != group_id.casefold()
        or live["enabled"] is not True
        or not required
        <= {
            item["emailAddress"].casefold()
            for item in live["emailReceivers"]
            if item["status"] == "Enabled"
        }
    ):
        raise ValueError("synthetic_alert_delivery_unconfirmed")


def _protocol() -> ModuleType:
    # Delivery runs as a script; the shared protocol lives in the parent directory.
    source = Path(__file__).resolve().parents[1] / "synthetic_protocol.py"
    spec = spec_from_file_location("synthetic_protocol", source)
    if spec is None or spec.loader is None:
        raise ValueError("synthetic_protocol_unavailable")
    protocol = module_from_spec(spec)
    spec.loader.exec_module(protocol)
    return protocol


def require_activation_ready() -> None:
    _protocol().require_activation_ready()


def _maintenance_status(client: httpx.Client, request: httpx.Request) -> Record:
    protocol = _protocol()
    response, body = protocol.bounded_response(client, request, 16384)
    if response.status_code != 200:
        raise ValueError("synthetic_maintenance_denied")
    status: Record = protocol.decoded(body)
    return status


def freeze(
    variables: Record,
    command: Callable[..., str],
    binary: str,
    *,
    applied_state: str | None = None,
    run_control_sha: str | None = None,
) -> Record:
    """Use the existing backend, never a proposed controller URL or candidate-supplied inventory."""
    document = json.loads(command([binary, "show", "-json"]))
    enabling = applied_state is not None
    if enabling and state_digest(document) != applied_state:
        raise ValueError("synthetic_applied_state_changed")
    state = document["values"]
    resources = _resources(state["root_module"])
    app = variables["app_environment"]
    record = app["synthetic_evaluation"]
    env = resources[ENVIRONMENT]
    manifest = state["outputs"]["environment_manifest"]["value"]
    if (
        manifest["environment"] != "int"
        or env["id"] != manifest["services"]["container_environment"]
        or env["name"] != app["container_apps"]["environment_name"]
        or env["public_network_access"] != "Enabled"
    ):
        raise ValueError("synthetic_foundation_required")
    inventory = {addr: res["id"] for addr, res in resources.items() if _synthetic(addr)}
    if not inventory:
        if enabling or record["mode"] != "enabled" or "evaluation_services" in state["outputs"]:
            raise ValueError("synthetic_missing_state")
        return {"frozen": True, "idle": True, "resources": {}}

    controller = resources[CONTROLLER]
    job = resources[JOB]
    names = {
        "controller": controller["name"],
        "job": job["name"],
        "storage": resources["azapi_resource.synthetic_storage[0]"]["name"],
        **{
            key: resources[f'azurerm_cognitive_account.synthetic["{key}"]']["name"]
            for key in ("model", "language")
        },
    }
    owned = owned_names(names)
    if (
        inventory.keys() != owned.keys()
        or record.get("names", names) != names
        or any(name and resources[addr]["name"] != name for addr, name in owned.items())
    ):
        raise ValueError("synthetic_inventory_mismatch")
    if record["mode"] == "retire":
        scopes = tuple(
            inventory[f'azurerm_cognitive_account.synthetic["{key}"]'].lower() + "/"
            for key in ("model", "language")
        )
        if any(
            (str(value.get("scope", "")).lower() + "/").startswith(scopes)
            for address, value in resources.items()
            if address not in inventory
        ):
            raise ValueError("synthetic_dependent_consumer")
    container = controller["template"][0]["container"][0]
    settings = {item["name"]: item["value"] for item in container["env"]}
    release = json.loads(settings["RELEASE"])
    audience = app["synthetic_controller"]["api_client_id"]
    host = f"{controller['name']}.{env['default_domain']}"
    if (
        not re.fullmatch(r"[a-z0-9-]+\.[a-z0-9-]+\.swedencentral\.azurecontainerapps\.io", host)
        or controller["ingress"][0]["fqdn"] != host
        or controller["container_app_environment_id"] != env["id"]
        or settings["CONTROL_AUDIENCE"] != audience
        or settings["JOB_ID"] != job["id"]
        or job["template"][0]["container"][0]["image"] != f"{release['image']}@{release['digest']}"
    ):
        raise ValueError("synthetic_control_mismatch")
    if enabling:
        sizing = record["sizing"]
        limits = {
            key: sizing["cost_controls"][key]
            for key in (
                "cpu",
                "memory_gib",
                "replicas",
                "timeout_seconds",
                "planned_run",
                "residual_per_hour",
                "alert_threshold",
                "period_hours",
                "currency",
            )
        }
        if (
            record["mode"] != "enabled"
            or not run_control_sha
            or settings["RUN_CONTROL_SHA"] != run_control_sha
            or release != record["release"]
            or container["image"]
            != "ghcr.io/perfectthymetech/allegro/synthetic-control@"
            + app["synthetic_controller"]["digest"]
            or json.loads(settings["COST_CONTROLS"]) != limits
            or json.loads(settings["JOB_SETTINGS"])["SIZING_FINGERPRINT"] != sizing["fingerprint"]
        ):
            raise ValueError("synthetic_applied_configuration_mismatch")
        verify_routes(
            resources, manifest["services"]["action_group_id"], sizing["cost_controls"], command
        )
    access = command(
        [
            "az",
            "account",
            "get-access-token",
            "--scope",
            f"api://{audience}/.default",
            "--query",
            "accessToken",
            "--output",
            "tsv",
            "--only-show-errors",
        ]
    ).strip()
    if not access:
        raise ValueError("synthetic_maintenance_denied")
    with httpx.Client(timeout=30, trust_env=False, follow_redirects=False) as client:
        request = client.build_request(
            "POST",
            f"https://{host}/v1/maintenance",
            headers={"Authorization": "Bearer " + access},
            json={"operation": "unfreeze" if enabling else "freeze", "release": release},
        )
        status = _maintenance_status(client, request)
    if (
        status.keys()
        - {
            "release",
            "job_id",
            "frozen",
            "idle",
            "consumers",
            "sizing_fingerprint",
            "alerts_verified",
        }
        or status["release"] != release
        or status["job_id"] != job["id"]
        or (
            enabling
            and (
                status["frozen"] is not False
                or status["idle"] is not True
                or status["alerts_verified"] is not True
                or status["sizing_fingerprint"] != record["sizing"]["fingerprint"]
            )
        )
    ):
        raise ValueError("synthetic_maintenance_mismatch")
    if record["mode"] == "enabled" and not enabling:
        status.update(
            controller_image=container["image"],
            run_control_sha=_dispatch_revision(controller, release),
        )
    return {**status, "resources": inventory, "names": names}
