"""Contracts for the environment check, using fake Azure and Graph responses."""

import copy
import json
import struct
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
SUB = "/subscriptions/00000000-0000-4000-8000-000000000001/resourceGroups/rg-app"
RUNTIME_ID = f"{SUB}/providers/Microsoft.App/containerApps/ca-runtime"
MANAGEMENT_ID = f"{SUB}/providers/Microsoft.App/containerApps/ca-management"
RUNTIME_REVISIONS = f"{RUNTIME_ID}/revisions"
MANAGEMENT_REVISIONS = f"{MANAGEMENT_ID}/revisions"
APP_API = "2024-03-01"
ENV_ID = f"{SUB}/providers/Microsoft.App/managedEnvironments/cae"
COSMOS_ID = f"{SUB}/providers/Microsoft.DocumentDB/databaseAccounts/cosmos"
VAULT_ID = f"{SUB}/providers/Microsoft.KeyVault/vaults/kv"
WORKSPACE_ID = f"{SUB}/providers/Microsoft.OperationalInsights/workspaces/log"
ACTION_ID = f"{SUB}/providers/microsoft.insights/actionGroups/ag"
MODEL_ID = f"{SUB}/providers/Microsoft.CognitiveServices/accounts/model"
ENDPOINT_IDS = [f"{SUB}/providers/Microsoft.Network/privateEndpoints/pe-{n}" for n in "abc"]
NSG_ID = f"{SUB}/providers/Microsoft.Network/networkSecurityGroups/nsg"
ROUTE_ID = f"{SUB}/providers/Microsoft.Network/routeTables/rt"
RUNTIME_PRINCIPAL = "00000000-0000-4000-8000-0000000000aa"
STATE_ACCOUNT_ID = (
    "/subscriptions/00000000-0000-4000-8000-000000000001/resourceGroups/rg-state"
    "/providers/Microsoft.Storage/storageAccounts/statestore"
)
CLIENT_ID = "00000000-0000-4000-8000-000000000005"
RUNTIME_CLIENT_ID = "00000000-0000-4000-8000-000000000008"
MANAGEMENT_PRINCIPAL = "00000000-0000-4000-8000-0000000000bb"
SENTINEL = "synthetic-secret-value-never-printed"


def manifest(public=False, cidrs=None):
    return {
        "environment": "int",
        "resource_group_name": "rg-app",
        "container_apps": {
            "runtime": {
                "name": "ca-runtime",
                "host": "runtime.example.test",
                "image": "sha-" + "a" * 40,
                "id": RUNTIME_ID,
            },
            "management": {
                "name": "ca-management",
                "host": "management.example.test",
                "image": "sha-" + "a" * 40,
                "id": MANAGEMENT_ID,
            },
        },
        "public_access": {"enabled": public, "allowed_cidrs": cidrs or []},
        "services": {
            "data_store_id": COSMOS_ID,
            "secret_store_id": VAULT_ID,
            "workspace_id": WORKSPACE_ID,
            "action_group_id": ACTION_ID,
            "model_account_id": MODEL_ID,
            "container_environment": ENV_ID,
        },
        "private_endpoints": ENDPOINT_IDS,
        "identity": {
            "tenant_id": "t",
            "management_app_client_id": CLIENT_ID,
            "runtime_app_client_id": RUNTIME_CLIENT_ID,
            "management_principal_id": MANAGEMENT_PRINCIPAL,
            "runtime_identity_name": "id-runtime",
            "runtime_principal_id": RUNTIME_PRINCIPAL,
            "roles": {
                "editor": "Editor",
                "tester": "Tester",
                "runtime": "Runtime",
                "management": "Management",
            },
        },
        "redirect_uri": "https://management.example.test/auth/callback",
        "vault_secret_names": ["management-signin-secret", "permit-private-key"],
        "network": {"network_security_group_id": NSG_ID, "route_table_id": ROUTE_ID},
    }


def app(name, image, settings, secrets=("CALLER_ENTRA_CLIENT_SECRET", "CALLER_SIGNING_KEY_PEM")):
    env = [
        {"name": item, "secretRef": "s"} if item in secrets else {"name": item, "value": "x"}
        for item in settings
    ]
    return {
        "properties": {
            "provisioningState": "Succeeded",
            "latestRevisionName": f"{name}--1",
            "template": {"containers": [{"image": f"ghcr.io/x/{name}:{image}", "env": env}]},
            "configuration": {
                "ingress": {"external": False, "fqdn": "management.example.test"},
                "secrets": [{"name": "s", "keyVaultUrl": "https://kv.test/secrets/x"}],
            },
        }
    }


class Fake:
    def __init__(self, world, graph):
        self.world, self.graph_world, self.posts = world, graph, []
        self.tokens, self.token_failure = [], False
        self.requests = []
        self.traffic = {}
        self.now = 0
        self.sleeps = []

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds

    def token(self, resource):
        if self.token_failure:
            raise LookupError("token_unavailable")
        self.tokens.append(resource)
        return "synthetic-tester-token"

    def arm(self, path, api_version):
        self.requests.append((path, api_version))
        if path not in self.world:
            raise LookupError("missing")
        if path in self.traffic:
            for name, weight in next(self.traffic[path], {}).items():
                self.world[f"{path}/{name}"]["properties"]["trafficWeight"] = weight
        return copy.deepcopy(self.world[path])

    def arm_post(self, path, api_version, body):
        self.posts.append(path)
        return 202

    def graph(self, path):
        for prefix, value in self.graph_world.items():
            if path.startswith(prefix):
                return copy.deepcopy(value)
        raise LookupError("missing")


@pytest.fixture
def module(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import check_environment

    return check_environment


def good_world(module):
    image = "sha-" + "a" * 40
    world = {
        ENV_ID: {
            "properties": {"provisioningState": "Succeeded", "publicNetworkAccess": "Disabled"}
        },
        COSMOS_ID: {
            "properties": {"provisioningState": "Succeeded", "publicNetworkAccess": "Disabled"}
        },
        VAULT_ID: {
            "properties": {"provisioningState": "Succeeded", "publicNetworkAccess": "Disabled"}
        },
        WORKSPACE_ID: {"properties": {"provisioningState": "Succeeded"}},
        ACTION_ID: {"properties": {}},
        MODEL_ID: {"properties": {"provisioningState": "Succeeded"}},
        RUNTIME_ID: app("runtime", image, module.RUNTIME_SETTINGS),
        MANAGEMENT_ID: app("management", image, module.MANAGEMENT_SETTINGS),
        NSG_ID: {"properties": {"securityRules": []}},
        ROUTE_ID: {"properties": {"routes": []}},
        SUB: {},
        f"{SUB}/resources": {"value": [{"type": "Microsoft.Network/virtualNetworks"}]},
        f"{MODEL_ID}/deployments": {"value": [{"name": "text"}, {"name": "live"}]},
        f"{MODEL_ID}/providers/Microsoft.Authorization/roleAssignments": {
            "value": [{"properties": {"principalId": RUNTIME_PRINCIPAL}}]
        },
        f"{VAULT_ID}/secrets/management-signin-secret": {
            "properties": {"attributes": {"enabled": True}}
        },
        f"{VAULT_ID}/secrets/permit-private-key": {"properties": {"attributes": {"enabled": True}}},
        STATE_ACCOUNT_ID: {"properties": {"allowSharedKeyAccess": False}},
    }
    defaults = {
        "CALLER_RECORDS_ENABLED": "false",
        "CALLER_RECORD_PRODUCTION_TTL_SECONDS": "7776000",
        "CALLER_RECORD_TEST_TTL_SECONDS": "2592000",
    }
    for setting in world[RUNTIME_ID]["properties"]["template"]["containers"][0]["env"]:
        if setting["name"] in defaults:
            setting["value"] = defaults[setting["name"]]
    # Synthetic Single-mode weights, not observations from a deployed app.
    for key, app_id in (("runtime", RUNTIME_ID), ("management", MANAGEMENT_ID)):
        path = f"{app_id}/revisions"
        revisions = []
        for number, weight in ((1, 100), (0, 0)):
            name = f"{key}--{number}"
            revision = {
                "name": name,
                "properties": {
                    "active": True,
                    "healthState": "Healthy",
                    "runningState": "Running",
                    "trafficWeight": weight,
                    "template": copy.deepcopy(world[app_id]["properties"]["template"]),
                },
            }
            world[f"{path}/{name}"] = revision
            revisions.append(revision)
        world[path] = {"value": revisions, "nextLink": None}
    for endpoint in ENDPOINT_IDS:
        world[endpoint] = {
            "properties": {
                "privateLinkServiceConnections": [
                    {"properties": {"privateLinkServiceConnectionState": {"status": "Approved"}}}
                ]
            }
        }
    graph = {
        f"/servicePrincipals?$filter=appId eq '{CLIENT_ID}'": {
            "value": [
                {
                    "id": "sp-id",
                    "appRoles": [
                        {"id": "r1", "value": "Editor"},
                        {"id": "r2", "value": "Tester"},
                        {"id": "r3", "value": "Runtime"},
                    ],
                }
            ]
        },
        f"/servicePrincipals?$filter=appId eq '{RUNTIME_CLIENT_ID}'": {
            "value": [{"id": "runtime-sp-id", "appRoles": [{"id": "m1", "value": "Management"}]}]
        },
        "/servicePrincipals/sp-id/appRoleAssignedTo": {
            "value": [{"principalId": RUNTIME_PRINCIPAL, "appRoleId": "r3"}]
        },
        "/servicePrincipals/runtime-sp-id/appRoleAssignedTo": {
            "value": [{"principalId": MANAGEMENT_PRINCIPAL, "appRoleId": "m1"}]
        },
        "/applications?": {
            "value": [
                {
                    "web": {"redirectUris": ["https://management.example.test/auth/callback"]},
                    "passwordCredentials": [{"endDateTime": "2126-01-01T00:00:00Z"}],
                }
            ]
        },
    }
    return world, graph


@pytest.fixture
def case(module):
    world, graph = good_world(module)
    files = {
        "environment": {"subscription_id": "00000000-0000-4000-8000-000000000001"},
        "state": {"resource_group_name": "rg-state", "storage_account_name": "statestore"},
        "app_environment": {
            "container_apps": {
                key: {"image": {"repository": f"ghcr.io/x/{key}", "tag": app["image"]}}
                for key, app in manifest()["container_apps"].items()
            }
        },
    }

    def build(**keywords):
        access = Fake(world, graph)
        keywords.setdefault("manifest", manifest())
        keywords.setdefault("clock", access.clock)
        keywords.setdefault("sleep", access.sleep)
        return module.Context(
            environment="int",
            files=files,
            access=access,
            **keywords,
        )

    return module, world, graph, build


def status(report, check_id):
    return next(item for item in report["checks"] if item["id"] == check_id)["status"]


def test_the_result_has_the_documented_format_and_exits_zero_only_when_nothing_failed(case):
    module, _world, _graph, build = case
    report = module.run_checks(build())
    assert set(report) == {"environment", "result", "checks"}
    assert all(set(item) == {"id", "service", "status", "detail"} for item in report["checks"])
    assert report["environment"] == "int"
    failing = [item for item in report["checks"] if item["status"] == "fail"]
    assert failing == [] or report["result"] == "fail"
    assert report["result"] == "pass", failing


def test_a_failed_check_fails_the_run(case):
    module, world, _graph, build = case
    del world[NSG_ID]
    report = module.run_checks(build())
    assert report["result"] == "fail"


def test_display_settings_match_only_the_bound_management_app(case):
    module, world, _, build = case
    context = build()
    management = world[MANAGEMENT_ID]["properties"]["template"]["containers"][0]["env"]
    runtime = world[RUNTIME_ID]["properties"]["template"]["containers"][0]["env"]
    labels = {
        "environment_name": "Fixture environment",
        "environment_description": "Isolated · test only",
        "tenant_display_name": "Fixture organization",
    }
    context.files["app_environment"]["application"] = {"shell_v2": labels}
    assert module.settings_complete(context).status == "fail"
    for key, value in {"environment_code": "INT", **labels}.items():
        management.append({"name": "CALLER_" + key.upper(), "value": value})
    assert module.settings_complete(context).status == "pass"
    application = context.files["app_environment"]["application"]
    application["management_shell"] = "v2"
    assert module.settings_complete(context).status == "fail"
    selector = {"name": "CALLER_MANAGEMENT_SHELL", "value": "v2"}
    management.append(selector)
    assert module.settings_complete(context).status == "pass"
    runtime.append(selector)
    assert module.settings_complete(context).status == "fail"
    runtime.pop()
    selector["value"] = SENTINEL
    check = module.settings_complete(context)
    assert check.status == "fail" and SENTINEL not in check.detail
    selector["value"] = "v2"
    application["management_shell"] = "legacy"
    assert module.settings_complete(context).status == "fail"
    management.pop()
    assert module.settings_complete(context).status == "pass"
    for item in management[-4:]:
        value = item["value"]
        item["value"] = SENTINEL
        check = module.settings_complete(context)
        assert check.status == "fail" and SENTINEL not in check.detail
        item["value"] = value
        runtime.append(item)
        assert module.settings_complete(context).status == "fail"
        runtime.pop()
    del context.files["app_environment"]["application"]["shell_v2"]
    assert module.settings_complete(context).status == "fail"
    del management[-4:]
    assert module.settings_complete(context).status == "pass"
    for invalid in ("v2", "V2", SENTINEL):
        application["management_shell"] = invalid
        check = module.settings_complete(context)
        assert check.status == "fail" and SENTINEL not in check.detail


def test_metadata_settings_match_only_the_reviewed_runtime_values(case):
    module, world, _, build = case
    context = build()
    runtime = world[RUNTIME_ID]["properties"]["template"]["containers"][0]["env"]
    management = world[MANAGEMENT_ID]["properties"]["template"]["containers"][0]["env"]
    metadata = [item for item in runtime if item["name"].startswith("CALLER_RECORD")]
    assert len(metadata) == 3 and module.settings_complete(context).status == "pass"
    runtime.append(metadata[0])
    assert module.settings_complete(context).status == "fail"
    runtime.pop()
    context.files["app_environment"]["application"] = {"records_enabled": "false"}
    assert module.settings_complete(context).status == "fail"
    del context.files["app_environment"]["application"]
    for item in metadata:
        value = item["value"]
        item["value"] = SENTINEL
        result = module.settings_complete(context)
        assert result.status == "fail" and SENTINEL not in result.detail
        item["value"] = value
        management.append(item)
        assert module.settings_complete(context).status == "fail"
        management.pop()
    context.files["app_environment"]["application"] = {
        "records_enabled": True,
        "record_test_ttl": 60,
    }
    context.files["app_environment"]["data_store"] = {"records_storage_enabled": True}
    assert module.settings_complete(context).status == "fail"
    for item in metadata:
        if item["name"] == "CALLER_RECORDS_ENABLED":
            item["value"] = "true"
        if item["name"] == "CALLER_RECORD_TEST_TTL_SECONDS":
            item["value"] = "60"
    assert module.settings_complete(context).status == "pass"


@pytest.mark.parametrize(
    ("production", "test", "status"),
    [
        (7776000, 2592000, "pass"),
        (7776001, 2592000, "fail"),
        (7776000, 2592001, "fail"),
    ],
)
def test_record_times_stay_within_their_limits(case, production, test, status):
    module, world, _, build = case
    context = build()
    context.files["app_environment"]["application"] = {
        "record_production_ttl": production,
        "record_test_ttl": test,
    }
    values = {
        "CALLER_RECORD_PRODUCTION_TTL_SECONDS": str(production),
        "CALLER_RECORD_TEST_TTL_SECONDS": str(test),
    }
    for item in world[RUNTIME_ID]["properties"]["template"]["containers"][0]["env"]:
        item["value"] = values.get(item["name"], item["value"])
    check = module.settings_complete(context)
    assert check.status == status
    if status == "fail":
        assert check.detail == "invalid conversation record settings"


@pytest.mark.parametrize(
    ("environment", "storage", "recording", "status"),
    [
        ("int", True, True, "pass"),
        ("int", True, False, "pass"),
        ("int", None, None, "pass"),
        ("int", False, True, "fail"),
        ("int", None, True, "fail"),
        ("prd", True, True, "fail"),
        ("prd", True, False, "fail"),
        ("prd", None, None, "pass"),
        ("int", SENTINEL, False, "fail"),
        ("int", 1, False, "fail"),
        ("int", True, SENTINEL, "fail"),
        ("int", True, 1, "fail"),
    ],
)
def test_record_values_need_storage_and_int(case, environment, storage, recording, status):
    module, world, _, build = case
    context = build()
    context.environment = environment
    context.files["app_environment"]["data_store"] = {"records_storage_enabled": storage}
    context.files["app_environment"]["application"] = {"records_enabled": recording}
    for item in world[RUNTIME_ID]["properties"]["template"]["containers"][0]["env"]:
        if item["name"] == "CALLER_RECORDS_ENABLED":
            item["value"] = str(recording is True).lower()
    check = module.settings_complete(context)
    assert check.status == status
    if status == "fail":
        assert check.detail == "invalid conversation record settings"


def test_recording_bindings_are_checked_even_while_capture_is_off(case):
    module, world, _, build = case
    context = build()
    name = "callerintrecordings"
    account = f"{SUB}/providers/Microsoft.Storage/storageAccounts/{name}"
    endpoint = f"{SUB}/providers/Microsoft.Network/privateEndpoints/pe-{name}"
    blobs = account + "/blobServices/default"
    context.files["environment"]["location"] = "swedencentral"
    context.files["app_environment"] |= {
        "resource_group_name": "rg-app",
        "recordings": {"account_name": name},
    }
    context.manifest["recordings"] = {
        "account_name": name,
        "id": account,
        "enabled": False,
        "endpoint_id": endpoint,
    }
    context.manifest["private_endpoints"] = [*ENDPOINT_IDS, endpoint]
    world[endpoint] = {
        "properties": {
            "privateLinkServiceConnections": [
                {
                    "properties": {
                        "privateLinkServiceConnectionState": {"status": "Approved"},
                        "privateLinkServiceId": account,
                        "groupIds": ["blob"],
                    }
                }
            ]
        }
    }
    properties = {
        "publicNetworkAccess": "Disabled",
        "accessTier": "Hot",
        "minimumTlsVersion": "TLS1_2",
        "supportsHttpsTrafficOnly": True,
        "allowBlobPublicAccess": False,
        "allowSharedKeyAccess": False,
        "allowCrossTenantReplication": False,
        "encryption": {"services": {"blob": {"enabled": True}}},
    }
    world[account] = {
        "location": "swedencentral",
        "kind": "StorageV2",
        "sku": {"name": "Standard_LRS"},
        "properties": properties,
    }
    world[blobs] = {
        "properties": {
            "isVersioningEnabled": False,
            "deleteRetentionPolicy": {"enabled": False},
            "containerDeleteRetentionPolicy": {"enabled": False},
            "changeFeed": {"enabled": False},
            "restorePolicy": {"enabled": False},
        }
    }
    world[blobs + "/containers/recordings"] = {"properties": {"publicAccess": "None"}}
    rule = {
        "enabled": True,
        "type": "Lifecycle",
        "definition": {
            "filters": {"blobTypes": ["appendBlob"]},
            "actions": {"baseBlob": {"delete": {"daysAfterCreationGreaterThan": 30}}},
        },
    }
    world[account + "/managementPolicies/default"] = {"properties": {"policy": {"rules": [rule]}}}
    assert module.settings_complete(context).status == "fail"
    for app_id in (MANAGEMENT_ID, RUNTIME_ID):
        env = world[app_id]["properties"]["template"]["containers"][0]["env"]
        env.extend(
            [
                {"name": "CALLER_RECORDING_ACCOUNT", "value": name},
                {"name": "CALLER_RECORDING_ENVIRONMENT", "value": "int"},
            ]
        )
    env.append({"name": "CALLER_TEST_RECORDING_ENABLED", "value": "false"})
    assert module.run_checks(context)["result"] == "pass"
    for item, key, value in (
        (env[-1], "value", "true"),
        (context.manifest["recordings"], "id", STATE_ACCOUNT_ID),
        (world[account], "location", "eastus"),
        (world[account]["sku"], "name", "Standard_GRS"),
        (properties, "allowSharedKeyAccess", True),
        (properties, "publicNetworkAccess", "Enabled"),
        (world[blobs]["properties"], "isVersioningEnabled", True),
        (rule, "enabled", False),
        (
            world[endpoint]["properties"]["privateLinkServiceConnections"][0]["properties"],
            "groupIds",
            ["file"],
        ),
    ):
        before, item[key] = item[key], value
        assert module.run_checks(context)["result"] == "fail", key
        item[key] = before


@pytest.mark.parametrize(
    "failure",
    [
        subprocess.TimeoutExpired(["az", SENTINEL], 120, stderr=SENTINEL),
        OSError(SENTINEL),
        json.JSONDecodeError(SENTINEL, "", 0),
    ],
)
def test_run_checks_reports_persistent_app_read_failure_and_checks_other_app(
    case, monkeypatch, failure
):
    module, _world, _graph, build = case
    context = build(wait_seconds=3)
    arm = context.access.arm

    def read(path, version):
        if path == RUNTIME_ID:
            raise failure
        return arm(path, version)

    monkeypatch.setattr(context.access, "arm", read)

    report = module.run_checks(context)

    assert report["result"] == "fail" and SENTINEL not in json.dumps(report)
    checks = {item["id"]: item for item in report["checks"]}
    assert len(checks) == len(module.CHECKS)
    for check in ("services-provisioned", "settings-complete", "public-access-matches"):
        assert checks[check]["status"] == "fail" and "runtime" in checks[check]["detail"]
    assert checks["revisions-healthy"]["status"] == "fail"
    images = checks["images-running"]
    assert images["status"] == "fail" and images["service"] == "container-apps"
    expected = f"ghcr.io/x/runtime:sha-{'a' * 40}"
    assert images["detail"] == f"ca-runtime: expected {expected}, app_unreadable"
    assert context.access.requests.count((MANAGEMENT_REVISIONS, APP_API)) == 1
    assert (RUNTIME_REVISIONS, APP_API) not in context.access.requests
    assert context.access.sleeps == [3]
    assert checks["signin-redirect-matches"]["status"] == "pass"


def test_a_skipped_check_fails_the_run_unless_it_is_the_allowed_skip(case):
    module, _world, _graph, build = case

    def skipped(reason):
        return lambda context: module.Check("x", "y", "skipped", reason)

    assert module.run_checks(build(), (skipped("other"),))["result"] == "fail"
    assert module.run_checks(build(), (skipped("public_access_disabled"),))["result"] == "pass"


def test_no_output_contains_a_secret_or_an_input_value(case):
    module, world, _graph, build = case
    world[f"{VAULT_ID}/secrets/management-signin-secret"]["properties"]["value"] = SENTINEL
    world[RUNTIME_ID]["properties"]["template"]["containers"][0]["env"].append(
        {"name": "OTHER", "value": SENTINEL}
    )
    text = json.dumps(module.run_checks(build()))
    assert SENTINEL not in text and "keyVaultUrl" not in text


def test_services_provisioned_reports_missing_and_public_stores(case):
    module, world, _graph, build = case
    world[VAULT_ID]["properties"]["publicNetworkAccess"] = "Enabled"
    del world[WORKSPACE_ID]
    detail = module.services_provisioned(build()).detail
    assert "secret_store: public access" in detail and "workspace: missing" in detail


def test_settings_complete_names_missing_settings_and_plain_secrets(case):
    module, world, _graph, build = case
    env = world[RUNTIME_ID]["properties"]["template"]["containers"][0]["env"]
    world[RUNTIME_ID]["properties"]["template"]["containers"][0]["env"] = [
        item for item in env if item["name"] != "CALLER_MAX_CLOCK_SKEW_SECONDS"
    ]
    management = world[MANAGEMENT_ID]["properties"]["template"]["containers"][0]["env"]
    for item in management:
        if item["name"] == "CALLER_SIGNING_KEY_PEM":
            item.pop("secretRef")
            item["value"] = SENTINEL
    result = module.settings_complete(build())
    assert result.status == "fail" and "CALLER_MAX_CLOCK_SKEW_SECONDS" in result.detail
    assert "CALLER_SIGNING_KEY_PEM" in result.detail and SENTINEL not in result.detail


def test_an_empty_value_next_to_a_secret_reference_is_still_by_reference(case):
    module, world, _graph, build = case
    # The Container Apps API returns `value: ""` alongside `secretRef`.
    for item in world[MANAGEMENT_ID]["properties"]["template"]["containers"][0]["env"]:
        if item.get("secretRef"):
            item["value"] = ""
    for secret in world[MANAGEMENT_ID]["properties"]["configuration"].get("secrets", []):
        secret["value"] = None
    assert module.settings_complete(build()).status == "pass"


def test_revisions_must_be_healthy_within_five_minutes(case):
    module, world, _graph, build = case
    world[f"{RUNTIME_ID}/revisions/runtime--1"]["properties"] = {
        "healthState": "Unhealthy",
        "runningStateDetails": "start_reason_settings_missing",
    }
    context = build()
    result = module.revisions_healthy(context)
    assert result.status == "fail" and "start_reason_settings_missing" in result.detail
    assert context.clock() == 300
    world[f"{RUNTIME_ID}/revisions/runtime--1"]["properties"] = {
        "healthState": "Healthy",
        "runningState": "Running",
    }
    assert module.revisions_healthy(build()).status == "pass"


def test_a_healthy_revision_at_its_replica_limit_passes(case):
    module, world, _graph, build = case
    for key in (f"{RUNTIME_ID}/revisions/runtime--1", f"{MANAGEMENT_ID}/revisions/management--1"):
        world[key]["properties"] = {"healthState": "Healthy", "runningState": "RunningAtMaxScale"}
    assert module.revisions_healthy(build()).status == "pass"


def test_a_stopped_revision_names_its_running_state(case):
    module, world, _graph, build = case
    world[f"{RUNTIME_ID}/revisions/runtime--1"]["properties"] = {
        "healthState": "Healthy",
        "runningState": "Stopped",
    }
    clock = iter(range(0, 10000, 100))
    result = module.revisions_healthy(build(clock=lambda: next(clock)))
    assert result.status == "fail" and "Stopped" in result.detail


@pytest.fixture
def image_case(case):
    module, world, _graph, build = case
    return module, world, build(wait_seconds=0)


def compare_rollout_capture(module, build, prepare, wait_seconds=0):
    def run(capture):
        context = build(wait_seconds=wait_seconds, capture=capture)
        access = context.access
        access.world = copy.deepcopy(access.world)
        prepare(context)
        health = module.revisions_healthy(context)
        images = module.images_running(context)
        return health, images, access.requests, access.sleeps, context.rollout_deadline

    capture = module.RolloutCapture()
    baseline = run(None)
    assert run(capture) == baseline
    return capture, baseline


def test_rollout_capture_keeps_matching_and_failing_recipients_across_pages(case):
    module, _world, _graph, build = case
    page = f"{RUNTIME_REVISIONS}?next=2"

    def prepare(context):
        world = context.access.world
        first = world[RUNTIME_REVISIONS]
        older = first["value"].pop()
        first["value"][0]["properties"]["trafficWeight"] = 99
        first["nextLink"] = f"{module.ARM}{page}"
        older["properties"].update(
            trafficWeight=1,
            active=False,
            healthState="Unhealthy",
            runningStateDetails="ImagePullBackOff",
        )
        older["properties"]["template"]["containers"][0]["image"] = "ghcr.io/x/runtime:old"
        world[page] = {"value": [older]}

    capture, (health, images, requests, sleeps, deadline) = compare_rollout_capture(
        module, build, prepare
    )
    assert health.status == "pass" and images.status == "fail"
    assert (page, APP_API) in requests and not sleeps and deadline == 0
    assert capture.latest["runtime"].healthy
    runtime = capture.images["runtime"]
    assert runtime.template_matches and runtime.zero_weight_count == 0
    old, new = runtime.recipients
    assert (old.image, old.weight, old.active, old.healthy) == (
        "ghcr.io/x/runtime:old",
        1,
        False,
        False,
    )
    assert old.reasons == ("inactive", "unhealthy", "ImagePullBackOff", "image_mismatch")
    assert new.image == module.expected_image(build(), "runtime")
    assert (new.weight, new.active, new.healthy, new.reasons) == (99, True, True, ())
    management = capture.images["management"]
    assert management.zero_weight_count == 1
    assert [row.weight for row in management.recipients] == [100]


@pytest.mark.parametrize("retry", ["recovered", "partial", "wrong-template"])
def test_rollout_capture_replaces_only_the_retried_snapshot(case, retry):
    module, _world, _graph, build = case

    def prepare(context):
        access = context.access
        world = access.world
        serve_old_image(world)
        first = world[RUNTIME_REVISIONS]
        latest, older = first["value"]
        latest["properties"]["healthState"] = "Unhealthy"

        def advance(seconds):
            access.sleep(seconds)
            latest["properties"]["healthState"] = "Healthy"
            if access.now == 13:
                latest["properties"]["trafficWeight"] = 100
                older["properties"]["trafficWeight"] = 0
                if retry == "partial":
                    first["nextLink"] = f"{module.ARM}{RUNTIME_REVISIONS}?missing=1"
                elif retry == "wrong-template":
                    template = world[RUNTIME_ID]["properties"]["template"]
                    template["containers"][0]["image"] = "ghcr.io/x/runtime:wrong"

        context.sleep = advance

    capture, (health, images, requests, sleeps, deadline) = compare_rollout_capture(
        module, build, prepare, wait_seconds=13
    )
    assert sleeps == [10, 3] and deadline == 13
    assert requests.count((MANAGEMENT_REVISIONS, APP_API)) == 1
    assert health.status == "pass" and capture.latest["runtime"].healthy
    assert images.status == ("pass" if retry == "recovered" else "fail")
    assert len(capture.images["management"].recipients) == 1
    runtime = capture.images["runtime"]
    assert runtime.template_matches == (retry != "wrong-template")
    if retry == "recovered":
        assert runtime.latest_diagnostic is None
        assert runtime.zero_weight_count == 1
        assert [row.image for row in runtime.recipients] == [
            module.expected_image(build(), "runtime")
        ]
    else:
        assert runtime.latest_diagnostic.healthy
        assert runtime.zero_weight_count is None and not runtime.recipients


def test_rollout_capture_withholds_conflicting_images_and_untrusted_details(case):
    module, _world, _graph, build = case

    def prepare(context):
        world = context.access.world
        latest, older = copy.deepcopy(world[RUNTIME_REVISIONS]["value"])
        state = latest["properties"]
        state["template"]["containers"][0]["image"] = "ghcr.io/x/runtime:other"
        state.update(healthState="Unhealthy", runningStateDetails=SENTINEL)
        world[RUNTIME_REVISIONS]["value"] = [latest, older]

    capture, (health, images, *_) = compare_rollout_capture(module, build, prepare)
    assert health.status == "pass" and images.status == "fail"
    (recipient,) = capture.images["runtime"].recipients
    assert recipient.image is None
    assert "revisions_unreadable" in recipient.reasons
    assert "image_mismatch" in recipient.reasons
    assert SENTINEL not in repr(capture)


def test_rollout_capture_separates_latest_failure_from_named_recipient_evidence(case):
    module, _world, _graph, build = case

    def prepare(context):
        world = context.access.world
        latest, older = world[RUNTIME_REVISIONS]["value"]
        latest["properties"].update(
            trafficWeight=0, healthState="Unhealthy", runningStateDetails="ErrImagePull"
        )
        older["properties"]["trafficWeight"] = 100
        listed = copy.deepcopy(older)
        del listed["properties"]["template"]
        world[RUNTIME_REVISIONS]["value"] = [latest, listed]

    capture, (health, images, requests, sleeps, deadline) = compare_rollout_capture(
        module, build, prepare
    )
    assert health.status == "fail" and images.status == "pass"
    assert not sleeps and deadline is None
    assert not capture.latest["runtime"].healthy
    assert capture.latest["runtime"].reason == "ErrImagePull"
    assert (f"{RUNTIME_REVISIONS}/runtime--0", APP_API) in requests
    runtime = capture.images["runtime"]
    assert runtime.zero_weight_count == 1
    assert [row.image for row in runtime.recipients] == [module.expected_image(build(), "runtime")]


def test_simulated_traffic_moves_without_changing_revision_images(image_case):
    module, world, context = image_case
    access = context.access
    path = f"{RUNTIME_ID}/revisions"
    version = "2024-03-01"
    access.traffic[path] = iter(
        [{"runtime--0": 100, "runtime--1": 0}, {"runtime--0": 0, "runtime--1": 100}]
    )
    container = world[RUNTIME_ID]["properties"]["template"]["containers"][0]
    original = container["image"]
    container["image"] = "ghcr.io/x/runtime:new"
    before = access.arm(path, version)["value"]
    assert before[1] == module.fetch_revision(context, RUNTIME_ID, "runtime--0")
    context.sleep(10)
    after = access.arm(path, version)["value"]
    assert after[0] == module.fetch_revision(context, RUNTIME_ID, "runtime--1")
    assert [item["properties"]["trafficWeight"] for item in before] == [0, 100]
    assert [item["properties"]["trafficWeight"] for item in after] == [100, 0]
    assert after[0]["properties"]["template"]["containers"][0]["image"] == original
    assert access.requests.count((path, version)) == 2
    assert context.clock() == 10 and access.sleeps == [10]


@pytest.mark.parametrize("by_digest", [False, True], ids=["tag", "digest"])
@pytest.mark.parametrize("host", ["registry.example.test", "REGISTRY.example.test"])
def test_images_running_uses_reviewed_pin_not_stale_manifest_version(image_case, by_digest, host):
    module, world, context = image_case
    pin = context.files["app_environment"]["container_apps"]["runtime"]["image"]
    pin.update(repository="registry.example.test:5000/team/runtime", tag="v1.2.3", digest=None)
    if by_digest:
        pin.update(tag=None, digest="sha256:" + "b" * 64)
    version = "@" + pin["digest"] if by_digest else ":" + pin["tag"]
    for path in (RUNTIME_ID, f"{RUNTIME_ID}/revisions/runtime--1"):
        container = world[path]["properties"]["template"]["containers"][0]
        container["image"] = f"{host}:5000/team/runtime{version}"

    assert module.images_running(context).status == "pass"
    assert not context.access.sleeps


def test_images_running_rejects_template_matching_only_the_manifest(image_case):
    module, world, context = image_case
    context.files["app_environment"]["container_apps"]["runtime"]["image"]["tag"] = "v1.2.3"
    actual = world[RUNTIME_ID]["properties"]["template"]["containers"][0]["image"]

    result = module.images_running(context)

    assert result.status == "fail"
    assert "ca-runtime" in result.detail and "ghcr.io/x/runtime:v1.2.3" in result.detail
    assert actual in result.detail


@pytest.mark.parametrize(
    "repository",
    [
        "ghcr.io/other/runtime",
        "registry.example.test/x/runtime",
        "ghcr.io/x/Runtime",
        "ghcr.io/x/runtime-old",
        "ghcr.io:5000/x/runtime",
    ],
    ids=["wrong-repository", "wrong-host", "path-case", "prefix", "port"],
)
def test_images_running_rejects_the_right_tag_under_a_wrong_repository(image_case, repository):
    module, world, context = image_case
    container = world[RUNTIME_ID]["properties"]["template"]["containers"][0]
    expected = container["image"]
    actual = f"{repository}:{context.manifest['container_apps']['runtime']['image']}"
    container["image"] = actual

    result = module.images_running(context)

    assert result.status == "fail"
    assert "ca-runtime" in result.detail and expected in result.detail and actual in result.detail


@pytest.mark.parametrize("extra_digest", [False, True], ids=["wrong-tag", "extra-digest"])
def test_images_running_fails_immediately_on_wrong_template_version(case, extra_digest):
    module, world, _graph, build = case
    context = build()
    assert module.revisions_healthy(context).status == "pass"
    container = world[RUNTIME_ID]["properties"]["template"]["containers"][0]
    expected = container["image"]
    actual = expected + "@sha256:" + "a" * 64 if extra_digest else "ghcr.io/x/runtime:v2.0.0"
    container["image"] = actual
    context.access.requests.clear()

    result = module.images_running(context)

    assert result.status == "fail"
    assert "ca-runtime" in result.detail and expected in result.detail and actual in result.detail
    assert not context.access.sleeps
    assert context.access.requests.count((RUNTIME_ID, "2024-03-01")) == 1


@pytest.mark.parametrize(
    "pin",
    [
        None,
        {"tag": "v1.2.3"},
        {"repository": "ghcr.io/x/runtime"},
        {"repository": "ghcr.io/x/runtime", "tag": "v1.2.3", "digest": "sha256:" + "a" * 64},
    ],
    ids=["missing", "no-repository", "no-version", "ambiguous"],
)
def test_images_running_requires_a_complete_pin(image_case, pin):
    module, _world, context = image_case
    context.files["app_environment"]["container_apps"]["runtime"]["image"] = pin

    result = module.images_running(context)

    assert result.status == "fail" and "ca-runtime" in result.detail
    assert not context.access.sleeps


@pytest.mark.parametrize(
    "missing", ["file-app", "manifest-app", "id", "name", "wrong-id", "resource", "containers"]
)
def test_images_running_fails_closed_on_incomplete_app_data(image_case, missing):
    module, world, context = image_case
    apps = context.manifest["container_apps"]
    if missing == "file-app":
        del context.files["app_environment"]["container_apps"]["management"]
    elif missing == "manifest-app":
        del apps["management"]
    elif missing in ("id", "name"):
        del apps["management"][missing]
    elif missing == "wrong-id":
        apps["management"]["id"] = RUNTIME_ID
    elif missing == "resource":
        del world[MANAGEMENT_ID]
    else:
        world[MANAGEMENT_ID]["properties"]["template"]["containers"] = []

    result = module.images_running(context)

    assert result.status == "fail" and "management" in result.detail
    assert not context.access.sleeps
    if missing in ("resource", "containers"):
        assert "ghcr.io/x/management:sha-" + "a" * 40 in result.detail


def test_images_running_rejects_ambiguous_template_containers(image_case):
    module, world, context = image_case
    containers = world[RUNTIME_ID]["properties"]["template"]["containers"]
    containers.append({"image": "ghcr.io/x/other:v1.0.0"})

    result = module.images_running(context)

    assert result.status == "fail" and "ca-runtime" in result.detail
    assert "template_unreadable" in result.detail


def test_images_running_does_not_echo_malformed_template_images(image_case):
    module, world, context = image_case
    container = world[RUNTIME_ID]["properties"]["template"]["containers"][0]
    container["image"] = f"https://example.test/runtime?value={SENTINEL}"

    result = module.images_running(context)

    assert result.status == "fail" and "ca-runtime" in result.detail
    assert SENTINEL not in result.detail


@pytest.mark.parametrize(
    "wrong_image,actual",
    [
        ("template", "ghcr.io/other/management@sha256:" + "a" * 64),
        ("serving", "ghcr.io/other/management@sha256:" + "a" * 64),
        ("template", "ghcr.io/x/management@sha256:" + "b" * 64),
    ],
    ids=["template", "serving", "wrong-digest"],
)
def test_images_running_rejects_a_mismatched_digest_pin(image_case, wrong_image, actual):
    module, world, context = image_case
    digest = "sha256:" + "a" * 64
    pin = {"repository": "ghcr.io/x/management", "digest": digest}
    context.files["app_environment"]["container_apps"]["management"]["image"] = pin
    context.manifest["container_apps"]["management"]["image"] = digest
    expected = f"ghcr.io/x/management@{digest}"
    serving = world[f"{MANAGEMENT_ID}/revisions/management--1"]
    for source, resource in (("template", world[MANAGEMENT_ID]), ("serving", serving)):
        container = resource["properties"]["template"]["containers"][0]
        container["image"] = actual if source == wrong_image else expected

    result = module.images_running(context)

    assert result.status == "fail"
    assert "ca-management" in result.detail
    assert expected in result.detail and actual in result.detail
    if wrong_image == "serving":
        assert "management--1" in result.detail


@pytest.mark.parametrize("weight", [100, 1], ids=["all-traffic", "minority-split"])
def test_images_running_rejects_an_older_serving_image_despite_the_correct_template(
    image_case, weight
):
    module, world, context = image_case
    older = world[f"{RUNTIME_ID}/revisions/runtime--0"]
    older["properties"]["trafficWeight"] = weight
    world[f"{RUNTIME_ID}/revisions/runtime--1"]["properties"]["trafficWeight"] = 100 - weight
    actual = "ghcr.io/x/runtime:sha-" + "b" * 40
    older["properties"]["template"]["containers"][0]["image"] = actual
    expected = world[RUNTIME_ID]["properties"]["template"]["containers"][0]["image"]

    result = module.images_running(context)

    assert result.status == "fail"
    assert "ca-runtime" in result.detail and expected in result.detail and actual in result.detail
    assert "runtime--0" in result.detail


@pytest.mark.parametrize(
    "state,reason",
    [({"active": False}, "inactive"), ({"healthState": "Unhealthy"}, "unhealthy")],
    ids=["inactive", "unhealthy"],
)
def test_images_running_rejects_a_bad_recipient_on_the_expected_image(image_case, state, reason):
    module, world, context = image_case
    world[f"{RUNTIME_ID}/revisions/runtime--1"]["properties"]["trafficWeight"] = 90
    older = world[f"{RUNTIME_ID}/revisions/runtime--0"]["properties"]
    older.update(state, trafficWeight=10)
    expected = older["template"]["containers"][0]["image"]

    result = module.images_running(context)

    assert result.status == "fail"
    assert "ca-runtime" in result.detail and expected in result.detail
    assert "runtime--0" in result.detail and reason in result.detail.lower()


@pytest.mark.parametrize("reason", ["revisions_unreadable", "no_serving_revision"])
def test_images_running_reports_configured_image_without_serving_evidence(image_case, reason):
    module, world, context = image_case
    container = world[RUNTIME_ID]["properties"]["template"]["containers"][0]
    expected = container["image"]
    configured = expected.replace("ghcr.io", "GHCR.IO")
    container["image"] = configured
    if reason == "revisions_unreadable":
        del world[RUNTIME_REVISIONS]
    else:
        world[RUNTIME_REVISIONS]["value"][0]["properties"]["trafficWeight"] = 0
    context.rollout_deadline = context.clock() + 30

    result = module.images_running(context)

    assert result.status == "fail"
    assert f"ca-runtime: expected {expected}, configured {configured}, {reason}" in result.detail
    assert context.access.requests == [
        (RUNTIME_ID, APP_API),
        (RUNTIME_REVISIONS, APP_API),
        (f"{RUNTIME_REVISIONS}/runtime--1", APP_API),
        (MANAGEMENT_ID, APP_API),
        (MANAGEMENT_REVISIONS, APP_API),
    ]
    assert context.access.sleeps == []


def test_images_running_names_the_application_and_version_on_a_failed_pull(case):
    module, world, _graph, build = case
    world[MANAGEMENT_ID]["properties"]["template"]["containers"][0]["image"] = "ghcr.io/x/m:sha-old"
    world[f"{MANAGEMENT_ID}/revisions/management--1"]["properties"].update(
        healthState="Unhealthy", runningStateDetails="ImagePullBackOff"
    )
    context = build()
    result = module.images_running(context)
    assert result.status == "fail" and "ca-management" in result.detail
    assert "ghcr.io/x/management:sha-" + "a" * 40 in result.detail
    assert "ghcr.io/x/m:sha-old" in result.detail and "ImagePullBackOff" in result.detail
    assert "management--1" in result.detail and not context.access.sleeps


def test_images_running_omits_untrusted_pull_details_on_template_mismatch(image_case):
    module, world, context = image_case
    world[RUNTIME_ID]["properties"]["template"]["containers"][0]["image"] = "ghcr.io/x/r:v1.0.0"
    world[f"{RUNTIME_ID}/revisions/runtime--1"]["properties"].update(
        healthState="Unhealthy", runningStateDetails=f"pull failed: {SENTINEL}"
    )
    result = module.images_running(context)
    assert result.status == "fail" and "Unhealthy" in result.detail
    assert SENTINEL not in result.detail


def test_images_running_keeps_template_mismatch_when_diagnostics_time_out(image_case, monkeypatch):
    module, world, context = image_case
    arm = context.access.arm

    def timeout_on_revision(path, api_version):
        if path == f"{RUNTIME_ID}/revisions/runtime--1":
            raise TimeoutError(SENTINEL)
        return arm(path, api_version)

    monkeypatch.setattr(context.access, "arm", timeout_on_revision)
    container = world[RUNTIME_ID]["properties"]["template"]["containers"][0]
    expected = container["image"]
    container["image"] = "ghcr.io/x/other:v1.0.0"

    result = module.images_running(context)

    assert result.status == "fail" and "ca-runtime" in result.detail
    assert expected in result.detail and container["image"] in result.detail
    assert SENTINEL not in result.detail


def test_images_running_checks_recipients_across_pages(image_case):
    module, world, context = image_case
    first = world[RUNTIME_REVISIONS]
    older = first["value"].pop()
    older["properties"]["trafficWeight"] = 1
    older["properties"]["template"]["containers"][0]["image"] = "ghcr.io/x/runtime:v1.0.0"
    first["value"][0]["properties"]["trafficWeight"] = 99
    page = f"{RUNTIME_REVISIONS}?$skipToken=a%2Bb"
    first["nextLink"] = f"{module.ARM}{page}&api-version={APP_API}"
    world[page] = {"value": [older]}

    result = module.images_running(context)

    assert result.status == "fail" and "runtime--0" in result.detail
    assert (page, APP_API) in context.access.requests


def test_images_running_follows_case_variant_of_same_collection(image_case):
    module, world, context = image_case
    first = world[RUNTIME_REVISIONS]
    older = first["value"].pop()
    older["properties"]["trafficWeight"] = 1
    first["value"][0]["properties"]["trafficWeight"] = 99
    page = f"{RUNTIME_REVISIONS}?$skipToken=next"
    first["nextLink"] = module.ARM + page.replace("rg-app", "RG-App")
    world[page] = {"value": [older]}

    result = module.images_running(context)

    assert result.status == "pass"
    assert "ca-runtime runtime--0" in result.detail and "ca-runtime runtime--1" in result.detail
    assert (page, APP_API) in context.access.requests


@pytest.mark.parametrize(("first_weight", "second_weight"), [(100, 100), (50, 40)])
def test_images_running_rejects_an_inconsistent_traffic_total_across_pages(
    image_case, first_weight, second_weight
):
    module, world, context = image_case
    first = world[RUNTIME_REVISIONS]
    older = first["value"].pop()
    first["value"][0]["properties"]["trafficWeight"] = first_weight
    older["properties"]["trafficWeight"] = second_weight
    page = f"{RUNTIME_REVISIONS}?$skipToken=next"
    first["nextLink"] = f"{module.ARM}{page}&api-version={APP_API}"
    world[page] = {"value": [older]}

    result = module.images_running(context)

    assert result.status == "fail" and "ca-runtime" in result.detail
    assert "revisions_unreadable" in result.detail
    assert (page, APP_API) in context.access.requests


@pytest.mark.parametrize("weight", [None, True, "0", -1, 101, 0.5])
def test_images_running_rejects_invalid_traffic_evidence(image_case, weight):
    module, world, context = image_case
    historical = world[RUNTIME_REVISIONS]["value"][1]["properties"]
    if weight is None:
        del historical["trafficWeight"]
    else:
        historical["trafficWeight"] = weight

    result = module.images_running(context)

    assert result.status == "fail" and "ca-runtime" in result.detail
    assert "revisions_unreadable" in result.detail


@pytest.mark.parametrize("missing", ["all", "image", "unavailable", "malformed"])
def test_images_running_completes_only_serving_rows_by_name(image_case, missing):
    module, world, context = image_case
    world[RUNTIME_REVISIONS]["value"] = [
        {"name": "runtime--0", "properties": {"trafficWeight": 0}},
        {"name": "runtime--1", "properties": {"trafficWeight": 100}},
    ]
    path = f"{RUNTIME_REVISIONS}/runtime--1"
    if missing == "unavailable":
        del world[path]
    elif missing in ("image", "malformed"):
        state = world[RUNTIME_REVISIONS]["value"][1]["properties"]
        state["template"] = {"containers": [{} if missing == "image" else {"image": []}]}

    result = module.images_running(context)

    assert (f"{RUNTIME_REVISIONS}/runtime--0", APP_API) not in context.access.requests
    if missing in ("all", "image"):
        assert (path, APP_API) in context.access.requests
        assert result.status == "pass"
    else:
        assert result.status == "fail" and "revisions_unreadable" in result.detail


@pytest.mark.parametrize("named_image", [None, f"invalid {SENTINEL}"])
def test_images_running_reports_configured_not_served_for_unreadable_recipient(
    image_case, named_image
):
    module, world, context = image_case
    template = world[RUNTIME_ID]["properties"]["template"]["containers"][0]
    expected = template["image"]
    configured = expected.replace("ghcr.io", "GHCR.IO")
    template["image"] = configured
    path = f"{RUNTIME_REVISIONS}/runtime--1"
    del world[RUNTIME_REVISIONS]["value"][0]["properties"]["template"]
    world[path] = {"properties": {}}
    if named_image is not None:
        world[path]["properties"]["template"] = {"containers": [{"image": named_image}]}
    context.rollout_deadline = context.clock() + 30

    result = module.images_running(context)

    assert result.status == "fail"
    assert f"ca-runtime: expected {expected}" in result.detail
    assert f"configured {configured}" in result.detail and "served" not in result.detail
    assert "runtime--1" in result.detail and "revisions_unreadable" in result.detail
    assert SENTINEL not in result.detail
    for request in (RUNTIME_ID, RUNTIME_REVISIONS, path):
        assert context.access.requests.count((request, APP_API)) == 1
    assert context.access.sleeps == []


@pytest.mark.parametrize(
    "page",
    [
        None,
        {},
        {"value": "bad"},
        {"value": [{"properties": {"trafficWeight": 100}}]},
        {"value": [{"name": "../other", "properties": {"trafficWeight": 100}}]},
    ],
)
def test_images_running_rejects_unreadable_revision_pages(image_case, page):
    module, world, context = image_case
    if page is None:
        del world[RUNTIME_REVISIONS]
    else:
        world[RUNTIME_REVISIONS] = page

    result = module.images_running(context)

    assert result.status == "fail" and "ca-runtime" in result.detail
    assert "revisions_unreadable" in result.detail
    assert all(".." not in path for path, _ in context.access.requests)
    assert (MANAGEMENT_REVISIONS, APP_API) in context.access.requests


@pytest.mark.parametrize(
    "link",
    [
        f"http://management.azure.com{RUNTIME_REVISIONS}?page=2",
        f"https://other.example.test{RUNTIME_REVISIONS}?page=2",
        f"https://management.azure.com{MANAGEMENT_REVISIONS}?page=2",
        f"https://management.azure.com{RUNTIME_REVISIONS}?page=2&api-version=other",
        f"https://management.azure.com{RUNTIME_REVISIONS}?page=2#fragment",
        "not a link",
    ],
)
def test_images_running_does_not_follow_invalid_continuations(image_case, link):
    module, world, context = image_case
    world[RUNTIME_REVISIONS]["nextLink"] = link

    result = module.images_running(context)

    assert result.status == "fail" and "revisions_unreadable" in result.detail
    assert all(path in world and "?" not in path for path, _ in context.access.requests)
    assert context.access.requests.count((MANAGEMENT_REVISIONS, APP_API)) == 1


@pytest.mark.parametrize("cycle", [True, False], ids=["cycle", "missing-page"])
def test_images_running_never_accepts_a_partial_list(image_case, cycle):
    module, world, context = image_case
    page = f"{RUNTIME_REVISIONS}?page=2"
    link = module.ARM + page
    world[RUNTIME_REVISIONS]["nextLink"] = link
    if cycle:
        world[page] = {"value": [], "nextLink": link}

    result = module.images_running(context)

    assert result.status == "fail" and "revisions_unreadable" in result.detail
    assert context.access.requests.count((page, APP_API)) == 1


def test_images_running_bounds_distinct_pages(image_case, monkeypatch):
    module, world, context = image_case
    monkeypatch.setattr(module, "MAX_REVISION_PAGES", 2)
    page = f"{RUNTIME_REVISIONS}?page=2"
    world[RUNTIME_REVISIONS]["nextLink"] = module.ARM + page
    world[page] = {"value": []}
    assert module.images_running(context).status == "pass"
    assert (page, APP_API) in context.access.requests

    extra = f"{RUNTIME_REVISIONS}?page=3"
    world[page]["nextLink"] = module.ARM + extra
    assert module.images_running(context).status == "fail"
    assert (extra, APP_API) not in context.access.requests


@pytest.mark.parametrize("running", ["Running", "RunningAtMaxScale", "Processing", None])
def test_images_running_records_all_served_references(image_case, running):
    module, world, context = image_case
    digest = "sha256:" + "a" * 64
    pin = {"repository": "ghcr.io/x/management", "digest": digest}
    context.files["app_environment"]["container_apps"]["management"]["image"] = pin
    reference = f"ghcr.io/x/management@{digest}"
    for path in (MANAGEMENT_ID, f"{MANAGEMENT_REVISIONS}/management--1"):
        world[path]["properties"]["template"]["containers"][0]["image"] = reference
    for row in world[RUNTIME_REVISIONS]["value"]:
        row["properties"].update(trafficWeight=50, runningState=running)

    result = module.images_running(context)

    assert result.status == "pass"
    assert "ca-management" in result.detail and "management--1" in result.detail
    assert reference in result.detail and "management--0" not in result.detail
    assert "ca-runtime" in result.detail and result.detail.count("ghcr.io/x/runtime:sha-") == 2
    assert "runtime--0" in result.detail and "runtime--1" in result.detail
    world[RUNTIME_REVISIONS]["value"].reverse()
    assert module.images_running(context).detail == result.detail


def test_images_running_ignores_unhealthy_newest_without_traffic(image_case):
    module, world, context = image_case
    latest, older = world[RUNTIME_REVISIONS]["value"]
    latest["properties"].update(
        trafficWeight=0,
        active=False,
        healthState="Unhealthy",
        runningStateDetails="ImagePullBackOff",
    )
    older["properties"]["trafficWeight"] = 100

    result = module.images_running(context)

    assert result.status == "pass"
    assert "runtime--0" in result.detail and "runtime--1" not in result.detail
    assert "ImagePullBackOff" not in result.detail
    assert (f"{RUNTIME_REVISIONS}/runtime--1", APP_API) not in context.access.requests


def test_images_running_keeps_failures_when_completing_a_split(image_case):
    module, world, context = image_case
    latest, older = copy.deepcopy(world[RUNTIME_REVISIONS]["value"])
    world[RUNTIME_REVISIONS]["value"] = [latest, older]
    latest["properties"].update(trafficWeight=90, active=False)
    del latest["properties"]["template"]
    older["properties"].update(trafficWeight=10, healthState="Unhealthy")
    del older["properties"]["active"]

    result = module.images_running(context)

    assert result.status == "fail"
    assert "runtime--1" in result.detail and "inactive" in result.detail
    assert "runtime--0" in result.detail and "Unhealthy" in result.detail


@pytest.mark.parametrize(
    ("field", "value", "detail", "cause", "reason"),
    [
        ("active", False, "ImagePullBackOff", "inactive", "ImagePullBackOff"),
        ("healthState", "Unhealthy", SENTINEL, "unhealthy", "Unhealthy/Running"),
        ("runningState", "Stopped", None, "unhealthy", "Healthy/Stopped"),
    ],
)
def test_images_running_keeps_named_failures_when_completing_a_row(
    image_case, field, value, detail, cause, reason
):
    module, world, context = image_case
    latest = copy.deepcopy(world[RUNTIME_REVISIONS]["value"][0])
    world[RUNTIME_REVISIONS]["value"][0] = latest
    del latest["properties"]["template"]
    path = f"{RUNTIME_REVISIONS}/runtime--1"
    state = world[path]["properties"]
    state[field] = value
    state["runningStateDetails"] = detail
    image = state["template"]["containers"][0]["image"]

    result = module.images_running(context)

    assert result.status == "fail"
    assert f"runtime--1 served {image}, {cause}, {reason}" in result.detail
    assert SENTINEL not in result.detail
    assert (path, APP_API) in context.access.requests


@pytest.mark.parametrize(
    ("named_detail", "reason"),
    [
        (None, "ImagePullBackOff"),
        (SENTINEL, "ImagePullBackOff"),
        ("ErrImagePull", "ErrImagePull"),
    ],
)
def test_images_running_keeps_safe_reason_when_named_read_finds_inactive(
    image_case, named_detail, reason
):
    module, world, context = image_case
    path = f"{RUNTIME_REVISIONS}/runtime--1"
    listed = world[RUNTIME_REVISIONS]["value"][0]["properties"]
    del listed["active"]
    listed["runningStateDetails"] = "ImagePullBackOff"
    world[path] = {"properties": {"active": False}}
    if named_detail is not None:
        world[path]["properties"]["runningStateDetails"] = named_detail
    context.rollout_deadline = context.clock() + 30

    result = module.images_running(context)

    assert result.status == "fail"
    image = listed["template"]["containers"][0]["image"]
    assert f"runtime--1 served {image}, inactive, {reason}" in result.detail
    assert SENTINEL not in result.detail
    assert context.access.requests.count((path, APP_API)) == 1
    assert context.access.sleeps == []


@pytest.mark.parametrize(
    "named",
    [
        {"template": None},
        {"template": {"containers": None}},
        {"template": {"containers": []}},
        {"template": {"containers": [{}, {}]}},
        {"template": {"containers": [None]}},
        {"template": {"containers": [{"image": None}]}},
        {"template": {"containers": [{"image": f"invalid {SENTINEL}"}]}},
    ],
)
def test_images_running_rejects_malformed_named_images(image_case, named):
    module, world, context = image_case
    path = f"{RUNTIME_REVISIONS}/runtime--1"
    listed = world[RUNTIME_REVISIONS]["value"][0]["properties"]
    del listed["active"]
    container = listed["template"]["containers"][0]
    container["image"] = container["image"].replace("ghcr.io", "GHCR.IO")
    world[path] = {"properties": {"active": True, **named}}
    context.rollout_deadline = context.clock() + 30

    result = module.images_running(context)

    assert result.status == "fail"
    assert f"runtime--1 list image {container['image']}" in result.detail
    assert "revisions_unreadable" in result.detail and "image_mismatch" not in result.detail
    assert SENTINEL not in result.detail
    assert context.access.requests.count((RUNTIME_REVISIONS, APP_API)) == 1
    assert context.access.requests.count((path, APP_API)) == 1
    assert context.access.sleeps == []


@pytest.mark.parametrize("named", ["stale", "matching", "malformed"])
def test_images_running_keeps_named_evidence_for_malformed_list_template(image_case, named):
    module, world, context = image_case
    path = f"{RUNTIME_REVISIONS}/runtime--1"
    listed = world[RUNTIME_REVISIONS]["value"][0]["properties"]
    del listed["active"]
    listed["template"] = None
    configured = world[RUNTIME_ID]["properties"]["template"]["containers"][0]["image"]
    image = {
        "stale": "ghcr.io/x/runtime:old",
        "matching": configured.replace("ghcr.io", "GHCR.IO"),
        "malformed": f"invalid {SENTINEL}",
    }[named]
    world[path] = {"properties": {"active": True, "template": {"containers": [{"image": image}]}}}
    context.rollout_deadline = context.clock() + 30

    result = module.images_running(context)

    assert result.status == "fail"
    assert f"ca-runtime: expected {configured}" in result.detail
    assert "revisions_unreadable" in result.detail and "served" not in result.detail
    assert ("image_mismatch" in result.detail) == (named == "stale")
    if named == "malformed":
        assert f"runtime--1 configured {configured}" in result.detail
        assert "named image" not in result.detail
    else:
        assert f"runtime--1 named image {image}" in result.detail
        assert "configured" not in result.detail
    assert SENTINEL not in result.detail
    for request in (RUNTIME_ID, RUNTIME_REVISIONS, path):
        assert context.access.requests.count((request, APP_API)) == 1
    assert context.access.sleeps == []


@pytest.mark.parametrize("named", [{}, {"template": {}}, {"template": {"containers": [{}]}}])
def test_images_running_accepts_omitted_named_image_fields(image_case, named):
    module, world, context = image_case
    path = f"{RUNTIME_REVISIONS}/runtime--1"
    listed = world[RUNTIME_REVISIONS]["value"][0]["properties"]
    del listed["active"]
    world[path] = {"properties": {"active": True, **named}}

    result = module.images_running(context)

    assert result.status == "pass"
    assert f"runtime--1 {listed['template']['containers'][0]['image']}" in result.detail
    assert context.access.requests.count((path, APP_API)) == 1


@pytest.mark.parametrize("different_repository", ["list", "named", None])
def test_images_running_reconciles_images_when_completing_a_row(image_case, different_repository):
    module, world, context = image_case
    path = f"{RUNTIME_REVISIONS}/runtime--1"
    listed = copy.deepcopy(world[RUNTIME_REVISIONS]["value"][0])
    world[RUNTIME_REVISIONS]["value"][0] = listed
    del listed["properties"]["active"]
    list_container = listed["properties"]["template"]["containers"][0]
    named_container = world[path]["properties"]["template"]["containers"][0]
    expected = list_container["image"]
    wrong = expected.replace("/x/", "/other/")
    if different_repository == "list":
        list_container["image"] = wrong
    elif different_repository == "named":
        named_container["image"] = wrong
    else:
        named_container["image"] = expected.replace("ghcr.io", "GHCR.IO")
    context.rollout_deadline = context.clock() + 30

    result = module.images_running(context)

    if different_repository:
        assert result.status == "fail"
        assert f"ca-runtime: expected {expected}" in result.detail
        assert f"runtime--1 list image {list_container['image']}" in result.detail
        assert f"named image {named_container['image']}" in result.detail
        assert "revisions_unreadable" in result.detail and "image_mismatch" in result.detail
    else:
        assert result.status == "pass"
    assert context.access.requests.count((path, APP_API)) == 1
    assert context.access.sleeps == []


@pytest.mark.parametrize(
    ("listed_detail", "named_detail", "reason", "reads"),
    [
        (None, "ImagePullBackOff", "ImagePullBackOff", 1),
        ("", "ImagePullBackOff", "ImagePullBackOff", 1),
        (SENTINEL, "ImagePullBackOff", "ImagePullBackOff", 1),
        (SENTINEL, SENTINEL, "Unhealthy/Running", 1),
        ("ErrImagePull", "ImagePullBackOff", "ErrImagePull", 0),
    ],
)
def test_images_running_completes_unhealthy_serving_latest_reason(
    image_case, listed_detail, named_detail, reason, reads
):
    module, world, context = image_case
    latest, older = copy.deepcopy(world[RUNTIME_REVISIONS]["value"])
    world[RUNTIME_REVISIONS]["value"] = [latest, older]
    latest["properties"]["healthState"] = "Unhealthy"
    if listed_detail is not None:
        latest["properties"]["runningStateDetails"] = listed_detail
    path = f"{RUNTIME_REVISIONS}/runtime--1"
    world[path]["properties"]["runningStateDetails"] = named_detail
    context.rollout_deadline = context.clock() + 30

    result = module.images_running(context)

    assert result.status == "fail"
    assert "runtime--1" in result.detail and "unhealthy" in result.detail
    assert reason in result.detail and SENTINEL not in result.detail
    assert context.access.requests.count((path, APP_API)) == reads
    assert context.access.sleeps == []


def test_images_running_reports_all_failures_and_newest_reason(image_case):
    module, world, context = image_case
    latest, older = world[RUNTIME_REVISIONS]["value"]
    latest["properties"].update(
        trafficWeight=0, healthState="Unhealthy", runningStateDetails="ImagePullBackOff"
    )
    older["properties"].update(trafficWeight=100, active=False, runningState="Stopped")
    older["properties"]["template"]["containers"][0]["image"] = "ghcr.io/x/runtime:v1.0.0"
    world[MANAGEMENT_REVISIONS]["value"][0]["properties"]["trafficWeight"] = 0

    result = module.images_running(context)

    assert result.status == "fail"
    assert "ca-runtime" in result.detail and "runtime--1" in result.detail
    assert "ImagePullBackOff" in result.detail and "runtime--0" in result.detail
    assert "inactive" in result.detail and "Stopped" in result.detail
    assert "ghcr.io/x/runtime:v1.0.0" in result.detail and "ghcr.io/x/runtime:sha-" in result.detail
    assert "ca-management" in result.detail and "no_serving_revision" in result.detail


@pytest.mark.parametrize("field", ["settings", "image", "name", "detail", "exception"])
def test_images_running_report_excludes_untrusted_values(image_case, monkeypatch, field):
    module, world, context = image_case
    row = world[RUNTIME_REVISIONS]["value"][0]
    container = row["properties"]["template"]["containers"][0]
    container["env"].append({"name": "OTHER", "value": SENTINEL})
    if field == "image":
        container["image"] = {"bad": SENTINEL}
    elif field == "name":
        row["name"] = f"invalid/{SENTINEL}"
    elif field == "detail":
        row["properties"].update(healthState="Unhealthy", runningStateDetails=f"error: {SENTINEL}")
    elif field == "exception":
        arm = context.access.arm

        def read(path, version):
            if path == RUNTIME_REVISIONS:
                raise TimeoutError(SENTINEL)
            return arm(path, version)

        monkeypatch.setattr(context.access, "arm", read)

    report = module.run_checks(context)

    assert SENTINEL not in json.dumps(report)
    check = next(item for item in report["checks"] if item["id"] == "images-running")
    assert check["service"] == "container-apps" and "ca-runtime" in check["detail"]
    assert check["status"] == report["result"] == ("pass" if field == "settings" else "fail")
    if field == "detail":
        assert "Unhealthy" in check["detail"]


def serve_old_image(world, path=RUNTIME_REVISIONS):
    latest, older = world[path]["value"]
    latest["properties"]["trafficWeight"] = 0
    older["properties"]["trafficWeight"] = 100
    container = older["properties"]["template"]["containers"][0]
    container["image"] = container["image"].split(":")[0] + ":v1.0.0"


@pytest.mark.parametrize(
    ("listed_detail", "named", "reason"),
    [
        ("ImagePullBackOff", "timeout", "ImagePullBackOff"),
        ("ImagePullBackOff", "missing", "ImagePullBackOff"),
        ("ImagePullBackOff", {}, "ImagePullBackOff"),
        (
            "ImagePullBackOff",
            {"healthState": "Unhealthy", "runningStateDetails": SENTINEL},
            "ImagePullBackOff",
        ),
        (
            "ImagePullBackOff",
            {"healthState": "Unhealthy", "runningStateDetails": "ErrImagePull"},
            "ErrImagePull",
        ),
        (SENTINEL, "timeout", "Unhealthy/Stopped"),
        (
            SENTINEL,
            {"healthState": "Unhealthy", "runningStateDetails": SENTINEL},
            "Unhealthy/Stopped",
        ),
        (
            SENTINEL,
            {"healthState": "Unhealthy", "runningStateDetails": "ErrImagePull"},
            "ErrImagePull",
        ),
    ],
)
def test_images_running_preserves_zero_weight_newest_reason(
    image_case, monkeypatch, listed_detail, named, reason
):
    module, world, context = image_case
    serve_old_image(world)
    latest = world[RUNTIME_REVISIONS]["value"][0]["properties"]
    latest.update(
        healthState="Unhealthy", runningState="Stopped", runningStateDetails=listed_detail
    )
    path = f"{RUNTIME_REVISIONS}/runtime--1"
    world[path] = {"properties": {}}
    if named == "missing":
        del world[path]
    elif named == "timeout":
        arm = context.access.arm

        def read(resource, version):
            response = arm(resource, version)
            if resource == path:
                raise TimeoutError(SENTINEL)
            return response

        monkeypatch.setattr(context.access, "arm", read)
    else:
        world[path] = {"properties": named}
    context.rollout_deadline = context.clock() + 3

    result = module.images_running(context)

    assert result.status == "fail"
    assert "runtime--0 served ghcr.io/x/runtime:v1.0.0, image_mismatch" in result.detail
    assert f"runtime--1: {reason}" in result.detail and result.detail.count("runtime--1") == 1
    assert SENTINEL not in result.detail
    assert context.access.sleeps == [3]
    for request in (RUNTIME_ID, RUNTIME_REVISIONS, path):
        assert context.access.requests.count((request, APP_API)) == 2
    assert context.access.requests.count((MANAGEMENT_REVISIONS, APP_API)) == 1


@pytest.mark.parametrize("detail", ["ImagePullBackOff", SENTINEL])
def test_images_running_zero_traffic_diagnostics_never_create_a_recipient(image_case, detail):
    module, world, context = image_case
    latest = world[RUNTIME_REVISIONS]["value"][0]["properties"]
    latest.update(trafficWeight=0, healthState="Unhealthy", runningStateDetails=detail)
    path = f"{RUNTIME_REVISIONS}/runtime--1"
    world[path] = {"properties": {"healthState": "Healthy"}}
    context.rollout_deadline = context.clock() + 30

    result = module.images_running(context)

    assert result.status == "fail" and "no_serving_revision" in result.detail
    assert ("runtime--1: ImagePullBackOff" in result.detail) == (detail == "ImagePullBackOff")
    assert "served" not in result.detail and SENTINEL not in result.detail
    assert context.access.requests.count((path, APP_API)) == 1
    assert context.access.sleeps == []


@pytest.mark.parametrize("move", [True, False])
def test_images_running_spends_only_remaining_time(case, monkeypatch, move):
    module, world, _graph, build = case
    context = build(wait_seconds=13)
    access = context.access
    serve_old_image(world)
    latest = world[RUNTIME_REVISIONS]["value"][0]["properties"]
    latest["healthState"] = "Unhealthy"
    sleep = context.sleep

    def advance(seconds):
        sleep(seconds)
        latest["healthState"] = "Healthy"
        if move and access.now == 13:
            latest["trafficWeight"] = 100
            world[RUNTIME_REVISIONS]["value"][1]["properties"]["trafficWeight"] = 0

    monkeypatch.setattr(context, "sleep", advance)
    assert module.revisions_healthy(context).status == "pass"
    assert access.now == 10
    access.requests.clear()
    result = module.images_running(context)

    assert access.sleeps == [10, 3] and access.now == 13
    assert access.requests.count((RUNTIME_REVISIONS, APP_API)) == 2
    assert access.requests.count((MANAGEMENT_REVISIONS, APP_API)) == 1
    assert result.status == ("pass" if move else "fail")
    assert ("runtime--0" in result.detail) == (not move)


@pytest.mark.parametrize("health", ["failed", "expired", "not-run"])
def test_images_running_never_starts_a_new_timer(case, health):
    module, world, _graph, build = case
    context = build(wait_seconds=7)
    access = context.access
    serve_old_image(world)
    if health == "failed":
        world[RUNTIME_REVISIONS]["value"][0]["properties"]["healthState"] = "Unhealthy"
        assert module.revisions_healthy(context).status == "fail"
        assert access.sleeps == [7]
    elif health == "expired":
        assert module.revisions_healthy(context).status == "pass"
        access.now = 8
    access.requests.clear()
    access.sleeps.clear()

    result = module.images_running(context)

    assert result.status == "fail" and "runtime--0" in result.detail
    assert not access.sleeps
    for path in (RUNTIME_ID, MANAGEMENT_ID, RUNTIME_REVISIONS, MANAGEMENT_REVISIONS):
        assert access.requests.count((path, APP_API)) == 1


def test_images_running_observes_once_after_early_health_failure(case):
    module, world, _graph, build = case
    context = build(wait_seconds=7)
    del context.manifest["container_apps"]["management"]["id"]
    serve_old_image(world)

    report = module.run_checks(context)

    assert status(report, "revisions-healthy") == "fail"
    check = next(item for item in report["checks"] if item["id"] == "images-running")
    assert check["status"] == "fail"
    assert "runtime--0" in check["detail"] and "ca-management" in check["detail"]
    assert not context.access.sleeps
    assert context.access.requests.count((RUNTIME_REVISIONS, APP_API)) == 1


def test_images_running_decides_on_a_read_crossing_the_deadline(case, monkeypatch):
    module, world, _graph, build = case
    context = build(wait_seconds=5)
    assert module.revisions_healthy(context).status == "pass"
    serve_old_image(world)
    arm = context.access.arm

    def slow_read(path, version):
        if path == RUNTIME_REVISIONS:
            context.access.now += 6
        return arm(path, version)

    monkeypatch.setattr(context.access, "arm", slow_read)
    assert module.images_running(context).status == "fail"
    assert context.clock() == 6 and not context.access.sleeps
    assert context.access.requests.count((RUNTIME_REVISIONS, APP_API)) == 1


def test_images_running_polls_both_stale_apps_in_one_window(case):
    module, world, _graph, build = case
    context = build(wait_seconds=15)
    assert module.revisions_healthy(context).status == "pass"
    serve_old_image(world)
    serve_old_image(world, MANAGEMENT_REVISIONS)
    context.access.traffic[RUNTIME_REVISIONS] = iter([{}, {"runtime--1": 100, "runtime--0": 0}])

    result = module.images_running(context)

    assert result.status == "fail" and "management--0" in result.detail
    assert "runtime--0" not in result.detail
    assert context.access.sleeps == [10, 5]
    assert context.access.requests.count((RUNTIME_REVISIONS, APP_API)) == 2
    assert context.access.requests.count((MANAGEMENT_REVISIONS, APP_API)) == 3


@pytest.mark.parametrize("problem", ["inactive", "unhealthy", "no-traffic", "mixed-split"])
def test_images_running_does_not_retry_terminal_failures(case, problem):
    module, world, _graph, build = case
    context = build()
    assert module.revisions_healthy(context).status == "pass"
    latest, older = world[RUNTIME_REVISIONS]["value"]
    if problem == "no-traffic":
        latest["properties"]["trafficWeight"] = 0
    elif problem == "unhealthy":
        latest["properties"]["healthState"] = "Unhealthy"
    else:
        latest["properties"]["active"] = False
        if problem == "mixed-split":
            serve_old_image(world)
            latest["properties"]["trafficWeight"] = 50
            older["properties"]["trafficWeight"] = 50

    result = module.images_running(context)

    assert result.status == "fail" and not context.access.sleeps
    assert context.access.requests.count((RUNTIME_REVISIONS, APP_API)) == 1


def test_images_running_rechecks_template_only_for_pending_apps(case, monkeypatch):
    module, world, _graph, build = case
    context = build()
    assert module.revisions_healthy(context).status == "pass"
    context.access.requests.clear()
    serve_old_image(world)
    world[MANAGEMENT_REVISIONS]["value"][0]["properties"]["active"] = False

    def change_template(seconds):
        context.access.sleep(seconds)
        container = world[RUNTIME_ID]["properties"]["template"]["containers"][0]
        container["image"] = "ghcr.io/other/runtime:v1.0.0"

    monkeypatch.setattr(context, "sleep", change_template)
    result = module.images_running(context)

    assert result.status == "fail" and "ghcr.io/other/runtime:v1.0.0" in result.detail
    assert "ca-management" in result.detail and "inactive" in result.detail
    assert context.access.sleeps == [10]
    assert context.access.requests.count((RUNTIME_ID, APP_API)) == 2
    assert context.access.requests.count((MANAGEMENT_ID, APP_API)) == 1


def test_private_endpoints_report_pending_connections(case):
    module, world, _graph, build = case
    world[ENDPOINT_IDS[2]]["properties"]["privateLinkServiceConnections"][0]["properties"][
        "privateLinkServiceConnectionState"
    ]["status"] = "Pending"
    result = module.private_endpoints_approved(build())
    assert result.status == "fail" and "pe-c: Pending" in result.detail


def test_no_custom_outbound_rejects_rules_routes_nat_and_firewall(case):
    module, world, _graph, build = case
    assert module.no_custom_outbound(build()).status == "pass"
    world[NSG_ID]["properties"]["securityRules"] = [{"name": "custom"}]
    world[ROUTE_ID]["properties"]["routes"] = [{"name": "custom"}]
    world[f"{SUB}/resources"]["value"] = [
        {"type": "Microsoft.Network/natGateways"},
        {"type": "Microsoft.Network/azureFirewalls"},
    ]
    detail = module.no_custom_outbound(build()).detail
    assert "security rules" in detail and "routes" in detail
    assert "natgateways" in detail and "azurefirewalls" in detail


def test_model_access_needs_both_deployments_and_the_runtime_role(case):
    module, world, _graph, build = case
    assert module.model_access(build()).status == "pass"
    world[f"{MODEL_ID}/providers/Microsoft.Authorization/roleAssignments"]["value"] = []
    assert "holds no role" in module.model_access(build()).detail
    world[f"{MODEL_ID}/deployments"]["value"] = [{"name": "text"}]
    assert "fewer than two" in module.model_access(build()).detail


def test_the_speech_model_needs_its_deployment_and_its_runtime_setting(case):
    module, world, _graph, build = case
    context = build()
    runtime, management = (
        world[app_id]["properties"]["template"]["containers"][0]["env"]
        for app_id in (RUNTIME_ID, MANAGEMENT_ID)
    )
    setting = {"name": "CALLER_AUDIO_DEPLOYMENT", "value": "speech"}
    runtime.append(setting)
    assert module.settings_complete(context).status == "fail"
    context.files["app_environment"]["model"] = {"audio": {"deployment": "speech"}}
    assert module.settings_complete(context).status == "pass"
    assert "no speech deployment" in module.model_access(context).detail
    world[f"{MODEL_ID}/deployments"]["value"].append({"name": "speech"})
    assert module.model_access(context).status == "pass"
    management.append(setting)
    assert module.settings_complete(context).status == "fail"
    management.pop()
    runtime.pop()
    assert module.settings_complete(context).status == "fail"


def test_the_fast_text_model_needs_its_deployment_and_its_runtime_setting(case):
    module, world, _graph, build = case
    context = build()
    runtime, management = (
        world[app_id]["properties"]["template"]["containers"][0]["env"]
        for app_id in (RUNTIME_ID, MANAGEMENT_ID)
    )
    setting = {"name": "CALLER_TEXT_FAST_DEPLOYMENT", "value": "fast"}
    fast = {"text_fast": {"deployment": "fast"}}
    for model, in_runtime, in_management, status in (
        ({}, [], [], "pass"),
        ({}, [setting], [], "fail"),
        (fast, [], [], "fail"),
        (fast, [setting | {"value": "other"}], [], "fail"),
        (fast, [setting], [], "pass"),
        (fast, [setting], [setting], "fail"),
    ):
        context.files["app_environment"]["model"] = model
        runtime.extend(in_runtime)
        management.extend(in_management)
        assert module.settings_complete(context).status == status, (model, in_runtime)
        del runtime[len(runtime) - len(in_runtime) :]
        del management[len(management) - len(in_management) :]
    context.files["app_environment"]["model"] = fast
    assert "no fast text deployment" in module.model_access(context).detail
    world[f"{MODEL_ID}/deployments"]["value"].append({"name": "fast"})
    assert module.model_access(context).status == "pass"


def test_the_voice_model_in_use_needs_its_settings_and_every_deployment(case):
    module, world, _graph, build = case
    context = build()
    runtime, management = (
        world[app_id]["properties"]["template"]["containers"][0]["env"]
        for app_id in (RUNTIME_ID, MANAGEMENT_ID)
    )
    live = {"deployment": "gpt-live-1", "model": "gpt-live-1"}
    later = {"deployment": "voice-next", "model": "gpt-live-1.1"}
    settings = [
        {"name": "CALLER_LIVE_DEPLOYMENT", "value": "voice-next"},
        {"name": "CALLER_LIVE_MODEL", "value": "gpt-live-1.1"},
    ]
    both = {"live": live, "live_alternate": later}
    chosen = {**both, "live_in_use": "voice-next"}
    for model, added, status in (
        ({"live": live}, {}, "pass"),
        (both, {}, "pass"),
        ({**both, "live_in_use": "gpt-live-1"}, {}, "pass"),
        (both, {"runtime": settings}, "fail"),
        (chosen, {}, "fail"),
        (chosen, {"runtime": settings[:1]}, "fail"),
        (chosen, {"runtime": settings}, "pass"),
        ({"live_alternate": later, "live_in_use": "voice-next"}, {"runtime": settings}, "pass"),
        (chosen, {"runtime": settings, "management": settings}, "fail"),
    ):
        context.files["app_environment"]["model"] = model
        runtime.extend(added.get("runtime", []))
        management.extend(added.get("management", []))
        assert module.settings_complete(context).status == status, (model, added)
        for env in (runtime, management):
            env[:] = [item for item in env if item not in settings]

    context.files["app_environment"]["model"] = both
    deployments = world[f"{MODEL_ID}/deployments"]["value"]
    assert "no voice deployment" in module.model_access(context).detail
    deployments.append({"name": "gpt-live-1"})
    assert "no voice deployment" in module.model_access(context).detail
    deployments.append({"name": "voice-next"})
    assert module.model_access(context).status == "pass"


def test_the_release_gate_needs_its_setting_only_on_the_console(case):
    module, world, _graph, build = case
    context = build()
    runtime, management = (
        world[app_id]["properties"]["template"]["containers"][0]["env"]
        for app_id in (RUNTIME_ID, MANAGEMENT_ID)
    )
    setting = {"name": "CALLER_QUALITY_GATE", "value": "required"}
    application = context.files["app_environment"].setdefault("application", {})
    for required, apps, status in (
        (True, [], "fail"),
        (True, [management], "pass"),
        (True, [management, runtime], "fail"),
        (False, [management], "fail"),
        (False, [], "pass"),
    ):
        application["quality_gate_required"] = required
        for env in apps:
            env.append(setting)
        assert module.settings_complete(context).status == status
        for env in apps:
            env.pop()


def test_registration_roles_and_the_runtime_assignment_are_read_through_graph(case):
    module, _world, graph, build = case
    assert module.registration_and_roles_exist(build()).status == "pass"
    assert module.runtime_role_assigned(build()).status == "pass"
    management = f"/servicePrincipals?$filter=appId eq '{CLIENT_ID}'"
    runtime = f"/servicePrincipals?$filter=appId eq '{RUNTIME_CLIENT_ID}'"
    context = build()
    context.manifest["identity"]["roles"]["approver"] = None
    assert module.registration_and_roles_exist(context).status == "pass"
    context.manifest["identity"]["roles"]["approver"] = "Approver"
    assert "identity.roles.approver" in module.registration_and_roles_exist(context).detail
    graph[management]["value"][0]["appRoles"].pop()
    result = module.registration_and_roles_exist(build())
    assert result.status == "fail" and "identity.roles.runtime" in result.detail
    graph[runtime]["value"][0]["appRoles"] = []
    assert "identity.roles.management" in module.registration_and_roles_exist(build()).detail
    graph[runtime]["value"] = []
    assert "identity.runtime_app_client_id" in module.registration_and_roles_exist(build()).detail
    graph[management]["value"] = []
    result = module.registration_and_roles_exist(build())
    assert "identity.management_app_client_id" in result.detail


def test_the_management_identity_must_hold_the_management_role_on_the_runtime_registration(case):
    module, _world, graph, build = case
    assert module.management_role_assigned(build()).status == "pass"
    graph["/servicePrincipals/runtime-sp-id/appRoleAssignedTo"]["value"] = []
    result = module.management_role_assigned(build())
    assert result.status == "fail" and "lacks the role" in result.detail


def test_secrets_present_checks_names_and_expiry_without_values(case):
    module, world, _graph, build = case
    assert module.secrets_present(build()).status == "pass"
    del world[f"{VAULT_ID}/secrets/permit-private-key"]
    world[f"{VAULT_ID}/secrets/management-signin-secret"]["properties"]["attributes"]["exp"] = 1
    detail = module.secrets_present(build()).detail
    assert "permit-private-key: missing" in detail and "management-signin-secret: expired" in detail


@pytest.mark.parametrize(
    ("secrets", "failure"),
    [
        ([30], None),
        ([15], None),
        ([10, 30], None),
        ([30, -1], None),
        ([14], "ends at"),
        ([10], "ends at"),
        ([-1], "ends at"),
        ([10, 3], "ends at"),
        ([], "no end date"),
        ([None], "no end date"),
        (["soon"], "no end date"),
        ([30, None], "no end date"),
        (None, "no end date"),
    ],
)
def test_the_sign_in_secret_needs_more_than_14_days(case, secrets, failure):
    """A number is the days left, `None` a missing end date or an unreadable registration."""
    module, _world, graph, build = case
    now = datetime.now(UTC)
    if secrets is None:
        del graph["/applications?"]
    else:
        ends = [now + timedelta(days=d) if isinstance(d, int) else d for d in secrets]
        graph["/applications?"]["value"][0]["passwordCredentials"] = [
            {
                "hint": "Q~7",
                "endDateTime": f"{end:%Y-%m-%dT%H:%M:%SZ}" if isinstance(end, datetime) else end,
            }
            for end in ends
        ]
    result = module.secrets_present(build())
    assert result.status == ("fail" if failure else "pass")
    if failure:
        assert f"sign-in secret: {failure}" in result.detail
        assert "Q~7" not in result.detail
    if failure == "ends at":
        assert f"{max(ends):%Y-%m-%d %H:%M} UTC" in result.detail


def test_a_timeout_of_entra_fails_only_the_sign_in_secret(case, monkeypatch):
    module, _world, _graph, build = case
    context = build()
    graph = context.access.graph

    def read(path):
        if "passwordCredentials" in path:
            raise subprocess.TimeoutExpired(["az"], 120)
        return graph(path)

    monkeypatch.setattr(context.access, "graph", read)
    failures = [item for item in module.run_checks(context)["checks"] if item["status"] == "fail"]
    assert [item["id"] for item in failures] == ["secrets-present"]
    assert "sign-in secret: no end date" in failures[0]["detail"]


def test_the_sign_in_redirect_fails_until_it_is_registered(case):
    module, _world, graph, build = case
    assert module.signin_redirect_matches(build()).status == "pass"
    graph["/applications?"]["value"][0]["web"]["redirectUris"] = []
    assert module.signin_redirect_matches(build()).status == "fail"


def test_state_isolation_needs_distinct_keys_and_disabled_shared_keys(case):
    module, world, _graph, build = case
    assert module.state_isolated(build()).status == "pass"
    key = next(path for path in world if path.endswith("statestore"))
    world[key]["properties"]["allowSharedKeyAccess"] = True
    assert module.state_isolated(build()).status == "fail"


def test_alert_test_runs_only_when_requested(case):
    module, _world, _graph, build = case
    context = build()
    assert module.alert_test(context).status == "skipped"
    requested = build(test_alert=True)
    assert module.alert_test(requested).status == "pass"
    assert requested.access.posts == [f"{ACTION_ID}/createNotifications"]


def test_public_access_must_match_the_flag_and_a_closed_range_refuses_the_runner(case):
    module, world, _graph, build = case
    assert module.public_access_matches(build()).status == "pass"
    context = build(manifest=manifest(public=True, cidrs=["203.0.113.0/24"]))
    result = module.public_access_matches(context)
    assert result.status == "fail" and "does not match" in result.detail
    for item in (ENV_ID,):
        world[item]["properties"]["publicNetworkAccess"] = "Enabled"
    for item in (RUNTIME_ID, MANAGEMENT_ID):
        world[item]["properties"]["configuration"]["ingress"] = {
            "external": True,
            "ipSecurityRestrictions": [{"ipAddressRange": "203.0.113.0/24"}],
            "fqdn": "management.example.test",
        }
    refused = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(403)))
    served = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200)))
    ranges = manifest(public=True, cidrs=["203.0.113.0/24"])
    assert module.public_access_matches(build(manifest=ranges, http=refused)).status == "pass"
    assert module.public_access_matches(build(manifest=ranges, http=served)).status == "fail"


def test_an_open_range_reports_that_no_source_restriction_applies(case):
    module, world, _graph, build = case
    world[ENV_ID]["properties"]["publicNetworkAccess"] = "Enabled"
    for item in (RUNTIME_ID, MANAGEMENT_ID):
        world[item]["properties"]["configuration"]["ingress"] = {
            "external": True,
            "ipSecurityRestrictions": [{"ipAddressRange": "0.0.0.0/0"}],
        }
    result = module.public_access_matches(
        build(manifest=manifest(public=True, cidrs=["0.0.0.0/0"]))
    )
    assert result.status == "pass" and "no source restriction" in result.detail


# --- the functional journey (FR-048, FR-053, SC-012, SC-015) ---------------------------------

TENANT = "t"
TESTER_TOKEN = "synthetic-tester-token"
CREDIT = {"type": "audio.credit", "generation": 1, "availableSamples": 960}
SPOKEN = {"type": "transcript.delta", "speaker": "assistant", "fragment": "Hello"}
# Two output frames of generation 1, as the relay forwards Live speech.
OUTPUT = [struct.pack(">BII", 1, 1, number) + b"\x07\x00" * 480 for number in (1, 2)]
# What the runtime sends after the first credit while the greeting is being written and spoken.
GREETINGS = {
    "greeting-transcript": [CREDIT, {"type": "agent.changed"}, SPOKEN, CREDIT],
    "greeting-audio": [CREDIT, OUTPUT[0], SPOKEN, OUTPUT[1], CREDIT],
    "greeting-error": [CREDIT, {"type": "error", "code": "upstream_unavailable"}],
}


class Console:
    """A scripted console socket: answers the authenticate, text, stop and speech messages."""

    def __init__(self, mode, behaviour):
        self.mode, self.behaviour, self.queue, self.sent, self.closed = (
            mode,
            behaviour,
            [],
            [],
            False,
        )
        self.audio = []
        self.unread_at_stop = None

    def send(self, raw):
        if isinstance(raw, bytes):
            self.audio.append(raw)
            return
        message = json.loads(raw)
        self.sent.append(message)
        kind = message["type"]
        if kind == "authenticate":
            if self.behaviour != "not-ready":
                self.queue.append(
                    {"type": "ready", "sessionId": "console-1", "sequence": 1, "mode": self.mode}
                )
                if self.mode == "speech" and self.behaviour != "no-credit":
                    self.queue.append(
                        {
                            "type": "audio.credit",
                            "sessionId": "console-1",
                            "sequence": 2,
                            "generation": 1,
                            "availableSamples": 960,
                            "acceptedAudioSequence": 0,
                        }
                    )
                    self.queue.extend(GREETINGS.get(self.behaviour, []))
        elif kind == "text.submit" and self.mode == "text":
            if self.behaviour == "model-error":
                self.queue.append({"type": "error", "code": "upstream_unavailable"})
            elif self.behaviour == "empty-reply":
                self.queue.append({"type": "text.delta", "messageId": "m1", "text": " "})
                self.queue.append({"type": "text.completed", "messageId": "m1", "text": ""})
            elif self.behaviour != "no-reply":
                # As the runtime sends it: the reply in deltas, an empty end marker.
                self.queue.append({"type": "text.delta", "messageId": "m1", "text": "Hel"})
                self.queue.append({"type": "text.delta", "messageId": "m1", "text": "lo"})
                self.queue.append({"type": "text.completed", "messageId": "m1", "text": ""})
        elif kind == "stop":
            self.unread_at_stop = list(self.queue)
            status = "pending" if self.behaviour == "stop-pending" else "complete"
            self.queue.append({"type": "ended", "cleanupStatus": status})

    def recv(self, timeout=None):
        if not self.queue:
            raise TimeoutError("timed out")
        item = self.queue.pop(0)
        return item if isinstance(item, bytes) else json.dumps(item)

    def close(self):
        self.closed = True


def management_http(**overrides):
    seen = {"calls": []}

    def handler(request):
        host, path = request.url.host, request.url.path
        seen["calls"].append((request.method, host, path, request.headers.get("authorization")))
        seen.setdefault("cookies", []).append((path, request.headers.get("cookie")))
        # The live app refuses a bearer token that arrives together with any cookie.
        authorized = request.headers.get(
            "authorization"
        ) == f"Bearer {TESTER_TOKEN}" and not request.headers.get("cookie")
        if path in {"/healthz", "/readyz"}:
            status = overrides.get(host + path, 200)
            return httpx.Response(status, json={"mode": "live", "status": "ready"})
        if path == "/auth/login":
            location = overrides.get(
                "login", f"https://login.microsoftonline.com/{TENANT}/oauth2/v2.0/authorize"
            )
            return httpx.Response(
                overrides.get("login_status", 302),
                headers={
                    "location": location,
                    "set-cookie": "__Host-caller-login=flow; Max-Age=300; Path=/; Secure; HttpOnly",
                },
            )
        if path == "/v2/configuration":
            if not authorized:
                return httpx.Response(overrides.get("anonymous", 401))
            if "read" in overrides:
                return httpx.Response(overrides["read"])
            return httpx.Response(
                200,
                json={
                    "agents": [{"agentId": "a"}],
                    "communities": overrides.get(
                        "communities", [{"communityId": "c", "enabled": True}]
                    ),
                },
            )
        if path == "/v1/console/tickets":
            if not authorized or "ticket" in overrides:
                return httpx.Response(overrides.get("ticket", 403))
            body = json.loads(request.content)
            return httpx.Response(
                200,
                json={
                    "permit": "signed.permit.value",
                    "mode": body["mode"],
                    "requestId": body["requestId"],
                    "socketPath": "/v1/console/sessions",
                },
            )
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler)), seen


def journey(case, behaviour="ok", http=None, **keywords):
    module, _world, _graph, build = case
    client, seen = http or management_http()
    sockets = []

    def connect(url, **options):
        assert url == "wss://management.example.test/v1/console/sessions"
        assert options["additional_headers"] == {"Authorization": f"Bearer {TESTER_TOKEN}"}
        assert options["subprotocols"] == ["caller.console.v1"]
        if behaviour == "socket-refused":
            raise OSError("refused")
        mode = "speech" if len(sockets) % 2 else "text"
        sockets.append(Console(mode, behaviour))
        return sockets[-1]

    keywords.setdefault("manifest", manifest(public=True, cidrs=["0.0.0.0/0"]))
    context = build(
        functional=True, http=client, connect=connect, tester_token=TESTER_TOKEN, **keywords
    )
    return module.functional_journey(context), context, sockets, seen


def test_the_functional_journey_passes_and_stops_both_sessions_cleanly(case):
    result, _context, sockets, seen = journey(case)
    assert result.status == "pass", result.detail
    assert [socket.mode for socket in sockets] == ["text", "speech"]
    assert all(socket.closed for socket in sockets)
    sent = [message["type"] for message in sockets[0].sent]
    assert sent == ["authenticate", "text.submit", "stop"]
    assert [message["type"] for message in sockets[1].sent] == ["authenticate", "stop"]
    assert ("GET", "runtime.example.test", "/readyz", None) in seen["calls"]


def test_the_sign_in_cookie_never_reaches_an_application_request(case):
    result, _context, _sockets, seen = journey(case)
    assert result.status == "pass", result.detail
    assert [path for path, cookie in seen["cookies"] if cookie] == []


def test_the_journey_is_skipped_unless_asked_for_and_only_closed_access_skips_it(case):
    module, _world, _graph, build = case
    assert module.functional_journey(build()).detail == "not requested"
    closed = build(functional=True, manifest=manifest(public=False))
    result = module.functional_journey(closed)
    assert (result.status, result.detail) == ("skipped", "public_access_disabled")
    report = module.run_checks(closed)
    assert status(report, "functional-journey") == "skipped" and report["result"] == "pass"


def test_the_journey_asks_the_runner_identity_for_a_management_token(case):
    module, _world, _graph, build = case
    context = build(
        functional=True,
        http=management_http()[0],
        connect=lambda url, **options: Console("text", "ok"),
        manifest=manifest(public=True, cidrs=["0.0.0.0/0"]),
    )
    context.tester_token = None
    context.access.tokens.clear()
    module.functional_journey(context)
    assert context.access.tokens == [f"api://{CLIENT_ID}"]


def test_a_missing_tester_token_fails_with_a_fixed_reason(case):
    module, _world, _graph, build = case
    context = build(
        functional=True,
        http=management_http()[0],
        manifest=manifest(public=True, cidrs=["0.0.0.0/0"]),
    )
    context.access.token_failure = True
    result = module.functional_journey(context)
    assert (result.status, result.detail) == ("fail", "tester-token: token_unavailable")


@pytest.mark.parametrize(
    "overrides,detail",
    [
        ({"runtime.example.test/readyz": 503}, "runtime-probes: probe_readyz_failed"),
        ({"management.example.test/healthz": 500}, "management-probes: probe_healthz_failed"),
        ({"login_status": 200}, "sign-in-redirect: no_redirect_to_sign_in"),
        ({"login": "https://evil.example.net/"}, "sign-in-redirect: no_redirect_to_sign_in"),
        ({"anonymous": 200}, "sign-in-redirect: anonymous_read_not_refused"),
        ({"read": 403}, "configuration-read: read_refused"),
        # The runtime admits no test session until a business community is enabled.
        ({"communities": []}, "configuration-read: no_enabled_community"),
        (
            {"communities": [{"communityId": "c", "enabled": False}]},
            "configuration-read: no_enabled_community",
        ),
        ({"ticket": 403}, "text-conversation: ticket_refused"),
    ],
)
def test_each_failing_step_is_named_with_one_fixed_reason(case, overrides, detail):
    result, _context, _sockets, _seen = journey(case, http=management_http(**overrides))
    assert (result.status, result.detail) == ("fail", detail)


@pytest.mark.parametrize(
    "behaviour,detail",
    [
        ("socket-refused", "text-conversation: socket_refused"),
        ("not-ready", "text-conversation: timeout"),
        ("model-error", "text-conversation: model_error"),
        ("empty-reply", "text-conversation: empty_reply"),
        ("no-reply", "text-conversation: timeout"),
        ("stop-pending", "text-conversation: stop_not_confirmed"),
    ],
)
def test_a_failed_conversation_names_the_step_and_closes_the_socket(case, behaviour, detail):
    result, _context, sockets, _seen = journey(case, behaviour)
    assert (result.status, result.detail) == ("fail", detail)
    assert all(socket.closed for socket in sockets)


def test_the_journey_never_prints_the_token_or_the_permit(case):
    module, _world, _graph, build = case
    result, context, _sockets, _seen = journey(case)
    text = json.dumps(module.run_checks(context))
    assert TESTER_TOKEN not in text and "signed.permit.value" not in text
    assert TESTER_TOKEN not in repr(context) and TESTER_TOKEN not in result.detail


def test_the_speech_session_sends_silence_on_credit_and_confirms_stop(case):
    import struct

    result, _context, sockets, _seen = journey(case)
    assert result.status == "pass", result.detail
    audio = sockets[1].audio
    assert len(audio) == 1 and sockets[0].audio == []
    protocol, generation, sequence = struct.unpack(">BII", audio[0][:9])
    assert (protocol, generation, sequence) == (1, 1, 1)
    payload = audio[0][9:]
    assert len(payload) == 1920 and not any(payload)


def test_a_speech_session_that_never_grants_credit_fails_with_a_fixed_reason(case):
    result, _context, sockets, _seen = journey(case, "no-credit")
    assert (result.status, result.detail) == ("fail", "speech-session: timeout")
    assert sockets[1].audio == [] and all(socket.closed for socket in sockets)


@pytest.mark.parametrize(
    "behaviour,frames,played",
    [("greeting-transcript", 3, []), ("greeting-audio", 3, [(1, 1, 1), (2, 1, 2)])],
)
def test_the_speech_session_listens_like_the_test_page_before_it_stops(
    case, behaviour, frames, played
):
    import struct

    # GPT-Live speaks only while caller audio arrives; played audio must be acknowledged.
    result, _context, sockets, _seen = journey(case, behaviour)
    assert result.status == "pass", result.detail
    speech = sockets[1]
    assert speech.unread_at_stop == []
    assert [struct.unpack(">BII", frame[:9])[2] for frame in speech.audio] == list(
        range(1, frames + 1)
    )
    acks = [m for m in speech.sent if m["type"] == "audio.played"]
    assert [(m["sequence"], m["generation"], m["audioSequence"]) for m in acks] == played
    assert all(m["sessionId"] == "console-1" for m in acks)
    assert speech.sent[-1] == {"type": "stop", "sessionId": "console-1", "sequence": len(acks) + 1}


def test_the_speech_session_listens_for_a_fixed_window_from_the_first_frame(case):
    module, _world, _graph, _build = case
    times = iter([0.0, 0.0, 1.0, module.LISTEN_SECONDS + 1])
    socket = Console("speech", "ok")
    socket.queue.extend([CREDIT, SPOKEN, CREDIT, CREDIT])
    sequence = module.journey_listen(
        socket, "speech-session", "console-1", 15.0, lambda: next(times)
    )
    assert sequence == 1 and len(socket.audio) == 1 and socket.queue == [CREDIT, CREDIT]


def test_an_error_while_waiting_for_the_greeting_names_the_speech_step(case):
    result, _context, sockets, _seen = journey(case, "greeting-error")
    assert (result.status, result.detail) == ("fail", "speech-session: session_error")
    assert all(socket.closed for socket in sockets)
