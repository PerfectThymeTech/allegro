"""Ownership and frozen-state checks for the synthetic slice of the shared Terraform root."""

import hashlib
import json
import re
from collections.abc import Callable
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx

type Record = dict[str, Any]

CONTROLLER = "azurerm_container_app.synthetic[0]"
JOB = "azurerm_container_app_job.synthetic[0]"
ENVIRONMENT = "module.container_app_environment.azurerm_container_app_environment.this"
ALERTS = ("failure", "latency", "dependency", "saturation", "cost", "quarantine", "missing")


def owned_names(names: dict[str, str]) -> dict[str, str | None]:
    """Only unconditional, exact addresses. Generated assignment and check IDs come from state."""
    job = names["job"]
    owned: dict[str, str | None] = {
        CONTROLLER: names["controller"],
        JOB: job,
        "terraform_data.synthetic[0]": None,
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
        if actions == ["no-op"] or (actions == ["read"] and item.get("mode") == "data"):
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
                image = (
                    "ghcr.io/perfectthymetech/allegro/synthetic-control@"
                    + app["synthetic_controller"]["digest"]
                    if address == CONTROLLER
                    else f"{record['release']['image']}@{record['release']['digest']}"
                )
                containers = after.get("template", [{}])[0].get("container", [])
                if len(containers) != 1 or containers[0].get("image") != image:
                    raise ValueError("synthetic_plan_image_mismatch")
    if retiring and (not seen or seen != prior.keys()):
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


def _resources(module: Record) -> dict[str, Record]:
    resources = {
        item["address"]: item["values"]
        for item in module.get("resources", [])
        if item["mode"] == "managed"
    }
    for child in module.get("child_modules", []):
        resources.update(_resources(child))
    return resources


def state_digest(state: Record) -> str:
    return hashlib.sha256(json.dumps(state, sort_keys=True, allow_nan=False).encode()).hexdigest()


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
    variables: Record, command: Callable[..., str], binary: str, *, applied_state: str | None = None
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
    return {**status, "resources": inventory, "names": names}
