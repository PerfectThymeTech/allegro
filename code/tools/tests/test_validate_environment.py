"""Tests for the environment file validator."""

import copy
import json
import re
import shutil
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import validate_environment as validator  # noqa: E402
import verify_terraform as terraform  # noqa: E402

INT = validator.ENVIRONMENTS / "int"


@pytest.fixture
def base(tmp_path: Path) -> Path:
    shutil.copytree(INT, tmp_path / "int")
    return tmp_path


def read(base: Path, name: str = "int") -> dict:
    return json.loads((base / name / f"{name}.tfvars.json").read_text())


def write(base: Path, data: dict, name: str = "int") -> None:
    (base / name / f"{name}.tfvars.json").write_text(json.dumps(data))


def problems(base: Path, selected: str | None = "int") -> set[tuple[str, str]]:
    report = validator.validate(selected, base=base)
    return {(finding["setting"], finding["problem"]) for finding in report.errors}


def mutate(base: Path, path: str, value) -> None:
    data = read(base)
    node = data
    parts = path.split(".")
    for part in parts[:-1]:
        node = node[part]
    if value is KeyError:
        del node[parts[-1]]
    else:
        node[parts[-1]] = value
    write(base, data)


def test_repository_int_environment_is_valid():
    report = validator.validate("int")
    assert report.errors == []


def test_only_the_checked_in_int_environment_selects_the_shell():
    for path in validator.ENVIRONMENTS.glob("*/*.tfvars.json"):
        application = json.loads(path.read_text())["app_environment"]["application"]
        if path.name == "int.tfvars.json":
            assert application["management_shell"] == "v2"
            assert application["shell_v2"]
        else:
            assert not {"shell_v2", "management_shell"} & application.keys()


def test_management_shell_requires_exact_selection_and_bound_int(base):
    selector = "app_environment.application.management_shell"
    mutate(base, "app_environment.application.shell_v2", KeyError)
    mutate(base, selector, "legacy")
    assert not problems(base)
    for value in (None, False, {}, [], "", "V2", " v2", "other", "v2"):
        mutate(base, selector, value)
        assert (selector, "invalid_format") in problems(base)
    mutate(
        base,
        "app_environment.application.shell_v2",
        {
            "environment_name": "Fixture environment",
            "environment_description": "Synthetic only",
            "tenant_display_name": "Fixture organization",
        },
    )
    assert not problems(base)
    for environment in ("dev", "tst", "prd"):
        mutate(base, "environment.name", environment)
        assert (selector, "invalid_format") in problems(base)


def test_shell_binding_requires_only_complete_printable_labels(base):
    setting = "app_environment.application.shell_v2"
    binding = {
        "environment_name": "Test environment",
        "environment_description": "Isolated · test only",
        "tenant_display_name": "Fixture organization",
    }
    mutate(base, setting, binding)
    assert not problems(base)
    for invalid in (None, {}, "test", binding | {"environment_code": "DEV"}):
        mutate(base, setting, invalid)
        assert any(key.startswith(setting) for key, _ in problems(base))
    for key in binding:
        for value in (None, False, "", "  ", " test", "a\nb", "a\u202eb", KeyError):
            mutate(base, setting, binding)
            mutate(base, f"{setting}.{key}", value)
            assert any(path.startswith(setting) for path, _ in problems(base))


def test_invalid_recording_upgrade_can_revert_to_the_unbound_inputs(base):
    mutate(base, "app_environment.recordings", KeyError)
    original = read(base)
    for binding in ({"enabled": True}, {"account_name": "synthetic123", "enabled": "false"}):
        mutate(base, "app_environment.recordings", binding)
        assert any(key.startswith("app_environment.recordings.") for key, _ in problems(base))
        write(base, original)
        assert not problems(base)


def test_recordings_require_a_dedicated_account_and_explicit_int_only_enablement(base):
    setting = "app_environment.recordings"
    account = {"account_name": "callerintrecordings"}
    mutate(base, setting, account)
    assert not problems(base)
    mutate(base, setting, account | {"enabled": True})
    assert not problems(base)
    mutate(base, "environment.name", "prd")
    assert any(key == setting + ".enabled" for key, _ in problems(base))
    for invalid in (
        {},
        {"account_name": read(base)["state"]["storage_account_name"]},
        {"account_name": "https://unreviewed.example"},
        account | {"enabled": "true"},
        account | {"endpoint": "custom"},
    ):
        mutate(base, setting, invalid)
        assert any(key.startswith(setting) for key, _ in problems(base))


@pytest.mark.parametrize("switch", ["notifications_enabled", "drafts_enabled"])
def test_an_optional_part_of_the_console_is_on_in_int(base, switch):
    assert read(base)["app_environment"]["data_store"][switch] is True
    assert not problems(base)
    mutate(base, f"app_environment.data_store.{switch}", KeyError)
    assert not problems(base)


GATE = "app_environment.application.quality_gate_required"
SHELL = "app_environment.application.management_shell"
DRAFTS = "app_environment.data_store.drafts_enabled"


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({GATE: True}, []),
        ({GATE: True, "app_environment.evaluation.enabled": KeyError}, ["evaluation.enabled"]),
        ({GATE: True, "app_environment.evaluation": KeyError}, ["evaluation.enabled"]),
        ({GATE: True, DRAFTS: False}, ["data_store.drafts_enabled"]),
        ({GATE: True, DRAFTS: 1}, ["data_store.drafts_enabled"]),
        ({GATE: True, SHELL: KeyError}, ["application.management_shell"]),
        (
            {GATE: True, "app_environment.evaluation": None, SHELL: "legacy", DRAFTS: KeyError},
            ["application.management_shell", "data_store.drafts_enabled", "evaluation.enabled"],
        ),
    ],
)
def test_the_release_gate_names_each_value_that_it_misses(base, changes, expected):
    for path, value in changes.items():
        mutate(base, path, value)
    found = sorted(problems(base))
    assert [path.removeprefix("app_environment.") for path, _ in found] == expected
    assert all("because quality_gate_required is true" in problem for _, problem in found)
    # Without the gate, the same file is fine: nothing else needs these values together.
    for value in (False, None, KeyError):
        mutate(base, GATE, value)
        assert not problems(base)
    mutate(base, GATE, "true")
    assert problems(base) == {(GATE, "invalid_format")}


def test_evaluation_and_recordings_are_on_in_int(base):
    app = read(base)["app_environment"]
    assert app["evaluation"] == {"storage_account": "callerintevaluation", "enabled": True}
    assert app["recordings"] == {"account_name": "callerintrecordings", "enabled": True}
    mutate(base, "environment.location", "eastus2")
    assert ("environment.location", "invalid_format") in problems(base)


@pytest.mark.parametrize("off", [KeyError, None], ids=["omitted", "null"])
def test_evaluation_upgrade_repeat_and_unapplied_rollback(base, off):
    selected = read(base)
    mutate(base, "app_environment.evaluation", off)
    original = read(base)
    for fixture in (original, selected, selected, original):
        write(base, fixture)
        assert not problems(base)
        assert read(base) == fixture


@pytest.mark.parametrize(
    ("invalid", "suffix", "problem"),
    [
        ({}, ".storage_account", "missing"),
        (False, "", "invalid_format"),
        ([], "", "invalid_format"),
        ("obsolete-input", "", "invalid_format"),
    ],
)
def test_malformed_evaluation_fails_without_echoing_values(base, invalid, suffix, problem):
    setting = "app_environment.evaluation"
    mutate(base, setting, invalid)
    report = validator.validate("int", base=base)
    assert [(e["setting"], e["problem"]) for e in report.errors] == [(setting + suffix, problem)]
    assert "obsolete-input" not in json.dumps(report.errors)


@pytest.mark.parametrize(
    "extra",
    [
        {"name": "ca-test"},
        {"key_id": "eval-1"},
        {"catalogue": {}},
        {"image_digest": "sha256:" + "a" * 64},
        {"bind_management": False},
        {"bind_management": True},
        {"allow_real": True},
        {"public_access": True},
        {"model": "unexpected"},
    ],
)
def test_evaluation_rejects_non_storage_settings(base, extra):
    setting = "app_environment.evaluation"
    mutate(base, setting, {"storage_account": "callerintevaluation"} | extra)
    assert (setting, "unknown_key") in problems(base)


@pytest.mark.parametrize("account", [123, None, "not-an-account", "ab", "a" * 25])
def test_evaluation_requires_a_storage_name(base, account):
    mutate(base, "app_environment.evaluation", {"storage_account": account})
    assert ("app_environment.evaluation.storage_account", "invalid_format") in problems(base)


@pytest.mark.parametrize("enabled", [True, False])
def test_evaluation_accepts_a_boolean_switch(base, enabled):
    mutate(base, "app_environment.evaluation.enabled", enabled)
    assert not problems(base)


@pytest.mark.parametrize("enabled", [None, "true", 1, 0, {}])
def test_evaluation_refuses_any_other_switch(base, enabled):
    setting = "app_environment.evaluation.enabled"
    mutate(base, setting, enabled)
    assert problems(base) == {(setting, "invalid_format")}


@pytest.mark.parametrize(
    ("path", "value", "expected"),
    [
        ("environment.name", "dev", ("app_environment.evaluation", "invalid_format")),
        ("environment.location", "eastus2", ("environment.location", "invalid_format")),
        (
            "app_environment.evaluation.allow_real",
            True,
            ("app_environment.evaluation", "unknown_key"),
        ),
        (
            "app_environment.evaluation.storage_account",
            KeyError,
            ("app_environment.evaluation.storage_account", "missing"),
        ),
    ],
)
def test_the_evaluation_switch_relaxes_no_other_rule(base, path, value, expected):
    mutate(base, "app_environment.evaluation.enabled", True)
    mutate(base, path, value)
    assert expected in problems(base)


def test_evaluation_cannot_reuse_recording_or_state_storage(base):
    setting = "app_environment.evaluation.storage_account"
    mutate(base, "app_environment.recordings", {"account_name": "callerintrecordings"})
    for name in ("callerintrecordings", read(base)["state"]["storage_account_name"]):
        mutate(base, setting, name)
        assert (setting, "must_differ") in problems(base)


def mocked_plans(name, tmp_path_factory, directory=terraform.BASE / "app_environment"):
    # Keep mock state in Terraform's test workspace; never print plan contents.
    result = terraform.execute(
        terraform.require_toolchain(),
        ["test", "-json", "-verbose", f"-filter={Path(f'tests/{name}.tftest.hcl')}"],
        directory=directory,
        values=terraform.verification_environment(tmp_path_factory.mktemp(name)),
    )
    terraform.native_test_count(result.stdout)
    graphs = {}
    outputs = {}
    for event in map(json.loads, result.stdout.splitlines()):
        if event["type"] != "test_plan" or "resource_changes" not in event["test_plan"]:
            continue
        run = event["@testrun"]
        plan = event["test_plan"]
        graphs[run] = {
            item["address"]: {
                "mode": item.get("mode"),
                "moved_from": item.get("previous_address"),
                **item["change"],
            }
            for item in plan["resource_changes"]
        }
        outputs[run] = plan["output_changes"]
    return graphs, outputs


@pytest.fixture(scope="module")
def evaluation_plans(tmp_path_factory):
    return mocked_plans("evaluation", tmp_path_factory)


@pytest.fixture(scope="module")
def record_plans(tmp_path_factory):
    return mocked_plans("records", tmp_path_factory)


RECORD_STORAGE = {
    "module.data_store.azurerm_cosmosdb_sql_container.records[0]",
    "module.data_store.azurerm_cosmosdb_sql_stored_procedure.text_order[0]",
    "module.data_store.azurerm_cosmosdb_sql_role_definition.records[0]",
    "module.data_store.azurerm_cosmosdb_sql_role_assignment.records[0]",
    "module.monitoring.azurerm_monitor_scheduled_query_rules_alert_v2.records[0]",
}
RUNTIME_APP = "module.runtime_app.azurerm_container_app.this"


def test_records_storage_adds_five_objects_and_recording_changes_only_the_runtime(record_plans):
    graphs, _ = record_plans
    neither, storage, both = (graphs[run] for run in ("neither", "storage_only", "both"))
    assert storage.keys() - neither.keys() == RECORD_STORAGE
    assert all(storage[address] == change for address, change in neither.items())
    assert storage.keys() == both.keys()
    assert {address for address in both if both[address] != storage[address]} == {RUNTIME_APP}


@pytest.mark.parametrize("run", ["switched_off", "switched_on_again"])
def test_switching_recording_after_an_apply_updates_only_the_runtime(record_plans, run):
    graphs, outputs = record_plans
    changed = {
        address: change["actions"]
        for address, change in graphs[run].items()
        if change["mode"] == "managed" and change["actions"] != ["no-op"]
    }
    assert changed == {RUNTIME_APP: ["update"]}
    assert RECORD_STORAGE <= graphs[run].keys()
    assert all(change["actions"] == ["no-op"] for change in outputs[run].values())


# The one voice deployment as it was before the second one (#586). The state is made from it.
VOICE_BEFORE = """\
resource "azurerm_cognitive_deployment" "live" {
  name                   = var.live.deployment
  cognitive_account_id   = azurerm_cognitive_account.this.id
  version_upgrade_option = "NoAutoUpgrade"

  model {
    format  = "OpenAI"
    name    = var.live.model
    version = var.live.version
  }

  sku {
    name     = var.live.sku
    capacity = var.live.capacity
  }

  depends_on = [azurerm_cognitive_deployment.text]
}

"""
VOICE_UPGRADE = """
run "before" {
  command   = apply
  state_key = "voice"
  module {
    source = "../../before/app_environment"
  }
}

run "unchanged_file" {
  command   = plan
  state_key = "voice"
}

run "second_voice" {
  command   = plan
  state_key = "voice"
  variables {
    app_environment = merge(var.app_environment, {
      model = merge(var.app_environment.model, {
        live_alternate = merge(var.app_environment.model.live, {
          deployment = "gpt-live-1.1"
          model      = "gpt-live-1.1"
        })
      })
    })
  }
}
"""


@pytest.fixture(scope="module")
def voice_upgrade_plans(tmp_path_factory):
    infra = tmp_path_factory.mktemp("infra")
    shutil.copytree(validator.ENVIRONMENTS, infra / "environments")
    # `int` can have the second deployment already; the comparison starts without it.
    values = read(infra / "environments")
    for name in ("live_alternate", "live_in_use"):
        values["app_environment"]["model"].pop(name, None)
    write(infra / "environments", values)
    for copy_name in ("terraform", "before"):
        shutil.copytree(
            terraform.BASE, infra / copy_name, ignore=shutil.ignore_patterns(".terraform")
        )
    module = infra / "before/modules/model-access/main.tf"
    text = module.read_text(encoding="utf-8")
    start = text.index("# The two places for a voice deployment")
    text = text[:start] + VOICE_BEFORE + text[text.index("locals {", start) :]
    text = text.replace(", azurerm_cognitive_deployment.live_alternate]", "]")
    text = text.replace("azurerm_cognitive_deployment.live_alternate, ", "")
    assert "deployment.live_alternate" not in text and "moved {" not in text
    module.write_text(text, encoding="utf-8")
    # The runtime got neither of the two settings.
    apps = infra / "before/app_environment/container_apps.tf"
    text, found = re.subn(
        r"\n +module\.model_access\.live_deployment == .+ \? \{\} : \{",
        "\n    true ? {} : {",
        apps.read_text(encoding="utf-8"),
    )
    assert found == 1
    apps.write_text(text, encoding="utf-8")
    directory = infra / "terraform/app_environment"
    records = (directory / "tests/records.tftest.hcl").read_text(encoding="utf-8")
    mocks, _, _ = records.partition('run "')
    (directory / "tests/voice_upgrade.tftest.hcl").write_text(
        mocks + VOICE_UPGRADE, encoding="utf-8"
    )
    terraform.execute(
        terraform.require_toolchain(),
        [
            "init",
            "-backend=false",
            "-input=false",
            "-lockfile=readonly",
            f"-plugin-dir={terraform.BASE / 'app_environment/.terraform/providers'}",
        ],
        directory=directory,
        values=terraform.verification_environment(infra),
    )
    return mocked_plans("voice_upgrade", tmp_path_factory, directory)


@pytest.mark.parametrize(
    ("run", "expected"),
    [
        ("unchanged_file", {}),
        (
            "second_voice",
            {
                "module.model_access.azurerm_cognitive_deployment.live_alternate[0]": ["create"],
                # It gets the names of the voice that a call can start with instead.
                "module.runtime_app.azurerm_container_app.this": ["update"],
            },
        ),
    ],
)
def test_a_state_from_before_the_second_voice_keeps_everything(voice_upgrade_plans, run, expected):
    graphs, outputs = voice_upgrade_plans
    managed = {
        address: change for address, change in graphs[run].items() if change["mode"] == "managed"
    }
    assert {
        address: change["actions"]
        for address, change in managed.items()
        if change["actions"] != ["no-op"]
    } == expected
    voice = "module.model_access.azurerm_cognitive_deployment.live"
    assert {
        address: change["moved_from"] for address, change in managed.items() if change["moved_from"]
    } == {f"{voice}[0]": voice}
    assert all(change["actions"] == ["no-op"] for change in outputs[run].values())


def test_evaluation_mock_repeat_after_apply_has_no_managed_changes(evaluation_plans):
    graphs, _ = evaluation_plans
    repeated = graphs["repeat_selection_after_apply"]
    containers = "module.data_store.azurerm_cosmosdb_sql_container.this"
    storage = "module.evaluation_storage[0]"
    expected_storage = {
        f"{storage}.azapi_resource.account",
        f"{storage}.azapi_update_resource.blobs",
        f"{storage}.azapi_resource.container",
        "module.evaluation_endpoint[0].azurerm_private_endpoint.this",
        f'{containers}["evaluation-control"]',
        f'{containers}["evaluation-records"]',
        f'{containers}["evaluation-audit"]',
    }

    assert expected_storage <= repeated.keys()
    assert all(
        repeated[address]["mode"] == "managed" and repeated[address]["actions"] == ["no-op"]
        for address in expected_storage
    )
    managed = [change for change in repeated.values() if change["mode"] == "managed"]
    assert managed
    assert all(change["actions"] == ["no-op"] for change in managed)


def test_evaluation_mock_upgrade_adds_only_private_storage(evaluation_plans):
    graphs, outputs = evaluation_plans
    original = graphs["evaluation_omitted"]
    selected = graphs["int_only_adds_empty_storage"]
    containers = "module.data_store.azurerm_cosmosdb_sql_container.this"
    storage = "module.evaluation_storage[0]"
    endpoint = "module.evaluation_endpoint[0].azurerm_private_endpoint.this"
    additions = {
        f"{storage}.azapi_resource.account",
        f"{storage}.azapi_update_resource.blobs",
        f"{storage}.azapi_resource.container",
        endpoint,
        f'{containers}["evaluation-control"]',
        f'{containers}["evaluation-records"]',
        f'{containers}["evaluation-audit"]',
    }
    assert not any("evaluation" in address for address in original)
    store = read(validator.ENVIRONMENTS)["app_environment"]["data_store"]
    assert {
        change["after"]["name"]: change["after"]["default_ttl"]
        for address, change in original.items()
        if address.startswith(containers)
    } == {
        "configuration": -1,
        "configuration-audit": store["configuration_audit_ttl"],
        "call-sessions": store["call_session_ttl"],
        "call-audit": store["call_audit_ttl"],
        "text-conversations": -1,
        "notifications": 30 * 86400,
    }
    assert selected.keys() - original.keys() == additions
    assert all(selected[key]["actions"] == ["create"] for key in additions)
    assert not {key for key in original if original[key] != selected.get(key)}

    # The ordered IDs are checked separately with deterministic overrides in HCL.
    upgraded = copy.deepcopy(outputs["int_only_adds_empty_storage"])
    for key in ("after", "after_unknown"):
        upgraded["environment_manifest"][key]["private_endpoints"].pop()
    baseline = outputs["evaluation_omitted"]
    assert upgraded.keys() == baseline.keys()
    assert not {key for key in baseline if upgraded[key] != baseline[key]}

    service = selected[endpoint]["after"]
    assert service["location"] == "swedencentral"
    assert service["subnet_id"].endswith("/virtualNetworks/vnet/subnets/private")
    (connection,) = service["private_service_connection"]
    assert connection["subresource_names"] == ["blob"]
    (zone_group,) = service["private_dns_zone_group"]
    (zone,) = zone_group["private_dns_zone_ids"]
    assert zone.endswith("/privateDnsZones/privatelink.blob.core.windows.net")


@pytest.mark.parametrize(
    ("run", "reference"),
    [
        ("repeat_selection", "int_only_adds_empty_storage"),
        ("rollback_unapplied_selection", "evaluation_omitted"),
    ],
)
def test_evaluation_mock_resources_and_outputs_do_not_drift(evaluation_plans, run, reference):
    for snapshots in evaluation_plans:
        before, after = snapshots[reference], snapshots[run]
        assert before.keys() == after.keys()
        assert not {key for key in before if before[key] != after[key]}


@pytest.mark.parametrize(
    "image",
    [
        {"repository": "ghcr.io/perfectthymetech/allegro/runtime", "tag": "sha-" + "f" * 40},
        {"repository": "ghcr.io/perfectthymetech/allegro/runtime", "digest": "sha256:" + "a" * 64},
        {"repository": "ghcr.io/example/history/runtime", "tag": "sha-" + "b" * 40},
    ],
)
def test_reviewed_image_references_can_change(base, image):
    data = read(base)
    data["app_environment"]["container_apps"]["runtime"]["image"] = image
    write(base, data)
    assert problems(base) == set()


def test_open_range_warns_but_passes(base):
    report = validator.validate("int", base=base)
    assert report.errors == []
    assert [w["warning"] for w in report.warnings] == ["open_range"]


@pytest.mark.parametrize(
    ("path", "value", "setting", "problem"),
    [
        ("environment.name", "prod", "environment.name", "invalid_format"),
        (
            "environment.subscription_id",
            "not-a-guid",
            "environment.subscription_id",
            "invalid_format",
        ),
        (
            "environment.public_access.allowed_cidrs",
            [],
            "environment.public_access.allowed_cidrs",
            "required_when_enabled",
        ),
        (
            "environment.public_access.allowed_cidrs",
            ["nonsense"],
            "environment.public_access.allowed_cidrs",
            "invalid_cidr",
        ),
        ("state.storage_account_name", "Bad_Name", "state.storage_account_name", "invalid_format"),
        ("state.storage_account_name", "ab", "state.storage_account_name", "invalid_format"),
        ("state.state_retention_days", 6, "state.state_retention_days", "invalid_format"),
        ("state.state_retention_days", 366, "state.state_retention_days", "invalid_format"),
        (
            "bootstrap.container_apps_subnet_cidr",
            "10.60.0.0/28",
            "bootstrap.container_apps_subnet_cidr",
            "invalid_format",
        ),
        (
            "bootstrap.container_apps_subnet_cidr",
            "10.99.0.0/26",
            "bootstrap.container_apps_subnet_cidr",
            "invalid_format",
        ),
        (
            "bootstrap.private_endpoint_subnet_cidr",
            "10.60.0.0/26",
            "bootstrap.private_endpoint_subnet_cidr",
            "invalid_format",
        ),
        (
            "app_environment.signing_key.key_id",
            "-bad",
            "app_environment.signing_key.key_id",
            "invalid_format",
        ),
        (
            "app_environment.model.text.deployment",
            "gpt-live-1",
            "app_environment.model.text.deployment",
            "must_differ",
        ),
        (
            "app_environment.model.live.deployment",
            "real time",
            "app_environment.model.live.deployment",
            "invalid_format",
        ),
        (
            "app_environment.model.live.model",
            "gpt-realtime",
            "app_environment.model.live.model",
            "invalid_format",
        ),
        (
            "app_environment.model.account_name",
            "Bad_Name",
            "app_environment.model.account_name",
            "invalid_format",
        ),
        (
            "app_environment.model.text.sku",
            "Premium",
            "app_environment.model.text.sku",
            "invalid_format",
        ),
        (
            "app_environment.model.live.capacity",
            0,
            "app_environment.model.live.capacity",
            "invalid_format",
        ),
        (
            "app_environment.model.text.version",
            "",
            "app_environment.model.text.version",
            "missing",
        ),
        (
            "app_environment.model.account_id",
            "/subscriptions/x",
            "app_environment.model.account_id",
            "unknown_key",
        ),
        (
            "app_environment.monitoring.montly_model_budget",
            50,
            "app_environment.monitoring.montly_model_budget",
            "unknown_key",
        ),
        (
            "app_environment.identity.user_group_id",
            KeyError,
            "app_environment.identity.user_group_id",
            "missing",
        ),
        (
            "app_environment.container_apps.runtime.app_name",
            "A",
            "app_environment.container_apps.runtime.app_name",
            "invalid_format",
        ),
        (
            "app_environment.container_apps.runtime.image.tag",
            "latest",
            "app_environment.container_apps.runtime.image.tag",
            "invalid_format",
        ),
    ],
)
def test_invalid_values_are_reported_by_setting(base, path, value, setting, problem):
    mutate(base, path, value)
    assert (setting, problem) in problems(base)


def test_enabled_without_allow_list_key_is_required(base):
    mutate(base, "environment.public_access.allowed_cidrs", KeyError)
    assert ("environment.public_access.allowed_cidrs", "required_when_enabled") in problems(base)


def test_absent_public_access_means_disabled(base):
    mutate(base, "environment.public_access", KeyError)
    report = validator.validate("int", base=base)
    assert report.errors == [] and report.warnings == []


def test_image_needs_exactly_one_of_tag_or_digest(base):
    data = read(base)
    image = data["app_environment"]["container_apps"]["runtime"]["image"]
    image["digest"] = "sha256:" + "a" * 64
    write(base, data)
    assert ("app_environment.container_apps.runtime.image", "invalid_format") in problems(base)
    del image["tag"]
    write(base, data)
    assert problems(base) == set()
    image["digest"] = "sha256:short"
    write(base, data)
    assert ("app_environment.container_apps.runtime.image.digest", "invalid_format") in problems(
        base
    )


def test_monthly_model_budget_is_accepted(base):
    mutate(base, "app_environment.monitoring.monthly_model_budget", 50)
    assert problems(base) == set()


def test_semver_tag_is_accepted(base):
    mutate(base, "app_environment.container_apps.management.image.tag", "v1.2.3")
    assert problems(base) == set()


def test_unknown_and_missing_top_level_keys(base):
    data = read(base)
    data["extra"] = {}
    del data["state"]
    write(base, data)
    found = problems(base)
    assert ("extra", "unknown_key") in found
    assert ("state", "missing") in found


def test_duplicate_keys_and_invalid_json(base):
    (base / "int" / "int.tfvars.json").write_text('{"environment": {}, "environment": {}}')
    assert ("$", "duplicate_key") in problems(base)
    (base / "int" / "int.tfvars.json").write_text("{not json")
    assert ("$", "invalid_format") in problems(base)


def test_file_set_must_be_exact(base):
    (base / "int" / "notes.txt").write_text("x")
    (base / "int" / "state.azurerm.tfbackend.json").unlink()
    found = problems(base)
    assert ("$", "unknown_key") in found
    assert ("$", "missing") in found


@pytest.mark.parametrize(
    "key", ["client_secret", "db_password", "api_token", "connection_string", "sas_url"]
)
def test_secret_like_key_names_are_rejected(base, key):
    data = read(base)
    data["app_environment"][key] = "x"
    write(base, data)
    assert (f"app_environment.{key}", "secret_like_key") in problems(base)


def test_allow_listed_key_names_are_accepted(base):
    assert problems(base) == set()


@pytest.mark.parametrize(
    "value",
    [
        "-----BEGIN PRIVATE KEY-----",  # pragma: allowlist secret
        "A" * 44,
        "eyJhbGciOiJSUzI1NiJ9.payload.sig",
        "AccountKey=abc",
    ],
)
def test_secret_like_values_are_rejected(base, value):
    mutate(base, "app_environment.application.voice", value)
    assert ("app_environment.application.voice", "secret_like_value") in problems(base)


def test_reviewed_fingerprint_digest_is_not_a_secret(base):
    mutate(base, "app_environment.application.reviewed_fingerprint", "0f" * 32)
    assert problems(base) == set()
    mutate(base, "app_environment.application.voice", "0f" * 32)
    assert ("app_environment.application.voice", "secret_like_value") in problems(base)


def test_a_runbook_address_is_checked_per_url_part(base):
    # Feature 008: the renamed repository's runbook address has a long run of letters and
    # slashes that is no secret; a long encoded value inside a URL part still is.
    setting = "app_environment.monitoring.alerts.runbook_url"
    address = "https://github.com/marvinbuss/allegro/blob/main/docs/runbooks/monitoring.md"
    mutate(base, setting, address)
    assert problems(base) == set()
    for value in (
        "https://example.invalid/runbook?sig=" + "A" * 44,
        "https://example.invalid/" + "A" * 44 + "/monitoring.md",
    ):
        mutate(base, setting, value)
        assert (setting, "secret_like_value") in problems(base)


def test_messages_never_contain_the_offending_value(base):
    secret = "-----BEGIN PRIVATE KEY-----"  # pragma: allowlist secret
    mutate(base, "app_environment.application.voice", secret)
    report = validator.validate("int", base=base)
    assert secret not in json.dumps(report.errors)


def test_backend_rules(base):
    path = base / "int" / "bootstrap.azurerm.tfbackend.json"
    data = json.loads(path.read_text())
    data.update(
        {
            "access_key": "x",
            "key": "int/state.tfstate",
            "storage_account_name": "other",
            "use_cli": True,
        }
    )
    path.write_text(json.dumps(data))
    found = problems(base)
    assert ("access_key", "secret_like_key") in found
    assert ("key", "invalid_format") in found
    assert ("storage_account_name", "invalid_format") in found
    assert ("use_cli", "invalid_format") in found


def clone(base: Path, name: str) -> None:
    shutil.copytree(base / "int", base / name)
    (base / name / "int.tfvars.json").rename(base / name / f"{name}.tfvars.json")
    data = read(base, name)
    data["environment"]["name"] = name
    for key in ("management_shell", "shell_v2"):  # Console v2 is selected in int only.
        del data["app_environment"]["application"][key]
    write(base, data, name)
    for deployment in validator.DEPLOYMENTS:
        path = base / name / f"{deployment}.azurerm.tfbackend.json"
        backend = json.loads(path.read_text())
        backend["key"] = f"{name}/{deployment}.tfstate"
        path.write_text(json.dumps(backend))


@pytest.fixture
def distinct_dev(base):
    clone(base, "dev")
    data = read(base, "dev")
    data["environment"]["subscription_id"] = "00000000-0000-4000-8000-0000000000aa"
    data["state"]["storage_account_name"] = "callerdevstate0001"
    data["app_environment"]["recordings"] = {"account_name": "callerdevrecordings"}
    data["app_environment"]["data_store"]["name"] = "cosmos-caller-dev"
    data["app_environment"].pop("evaluation")
    data["app_environment"]["secret_store"]["name"] = "kv-caller-dev"
    data["app_environment"]["model"]["account_name"] = "aif-caller-dev"
    write(base, data, "dev")
    for deployment in validator.DEPLOYMENTS:
        path = base / "dev" / f"{deployment}.azurerm.tfbackend.json"
        backend = json.loads(path.read_text())
        backend["storage_account_name"] = "callerdevstate0001"
        path.write_text(json.dumps(backend))
    return data


def test_second_environment_with_distinct_names_and_capture_off_is_valid(base, distinct_dev):
    assert validator.validate(None, base=base).errors == []


ZONES = "bootstrap.shared_private_dns_resource_group_id"
IDENTITY = "00000000-0000-4000-8000-0000000000b1"


def put(data: dict, path: str, value) -> None:
    *parents, last = path.split(".")
    for part in parents:
        data = data[part]
    if value is KeyError:
        del data[last]
    else:
        data[last] = value


@pytest.fixture
def sharing_dev(base, distinct_dev):
    """Like distinct_dev, but with the state account and the zones of int."""
    data, owner = distinct_dev, read(base)
    data["state"] = {
        "shared_from": "int",
        "resource_group_name": owner["state"]["resource_group_name"],
        "storage_account_name": owner["state"]["storage_account_name"],
    }
    data["bootstrap"]["shared_private_dns_resource_group_id"] = (
        f"/subscriptions/{owner['environment']['subscription_id']}"
        f"/resourceGroups/{owner['bootstrap']['resource_group_name']}"
    )
    write(base, data, "dev")
    (base / "dev/state.azurerm.tfbackend.json").unlink()
    for deployment in ("bootstrap", "app_environment"):
        change_backend(
            base, deployment, storage_account_name=owner["state"]["storage_account_name"]
        )
        change_backend(base, deployment, container_name="tfstate-dev")
    return data


def change_backend(base: Path, deployment: str, **values) -> None:
    path = base / "dev" / f"{deployment}.azurerm.tfbackend.json"
    path.write_text(json.dumps(json.loads(path.read_text()) | values))


def test_a_test_stage_shares_the_account_and_the_zones_of_int(base, sharing_dev):
    mutate(base, "state.shared_with", {"dev": [IDENTITY]})
    assert validator.validate(None, base=base).errors == []
    assert problems(base, "dev") == set()


def test_a_test_stage_shares_only_the_account(base, sharing_dev):
    put(sharing_dev, ZONES, KeyError)
    write(base, sharing_dev, "dev")
    assert validator.validate(None, base=base).errors == []


def test_a_test_stage_shares_only_the_zones(base, distinct_dev):
    owner = read(base)
    group = owner["bootstrap"]["resource_group_name"]
    subscription = owner["environment"]["subscription_id"]
    put(distinct_dev, ZONES, f"/subscriptions/{subscription}/resourceGroups/{group}")
    write(base, distinct_dev, "dev")
    assert validator.validate(None, base=base).errors == []


@pytest.mark.parametrize(
    "path,value,problem",
    [
        ("state.shared_from", "prd", "invalid_format"),
        ("state.shared_from", "dev", "invalid_format"),
        ("state.shared_from", None, "invalid_format"),
        ("state.storage_account_name", "callerdevstate0001", "invalid_format"),
        ("state.storage_account_name", KeyError, "missing"),
        ("state.resource_group_name", "rg-other", "invalid_format"),
        ("state.state_retention_days", 30, "unknown_key"),
        ("state.writer_principal_ids", [IDENTITY], "unknown_key"),
        ("state.shared_with", {"tst": [IDENTITY]}, "unknown_key"),
        (ZONES, "/subscriptions/00000000-0000-4000-8000-0000000000aa/resourceGroups/rg", None),
        (ZONES, "rg-caller-int-network", None),
        (ZONES, None, None),
    ],
)
def test_other_sharing_of_a_test_stage_is_refused(base, sharing_dev, path, value, problem):
    put(sharing_dev, path, value)
    write(base, sharing_dev, "dev")
    assert (path, problem or "invalid_format") in problems(base, "dev")


def test_a_sharing_stage_uses_its_own_container_and_has_no_state_root(base, sharing_dev):
    for container in ("tfstate", "tfstate-tst"):
        change_backend(base, "bootstrap", container_name=container)
        assert problems(base, "dev") == {("container_name", "invalid_format")}
    change_backend(base, "bootstrap", container_name="tfstate-dev")
    shutil.copy(base / "int/state.azurerm.tfbackend.json", base / "dev")
    report = validator.validate("dev", base=base)
    assert [(Path(e["file"]).name, e["problem"]) for e in report.errors] == [
        ("state.azurerm.tfbackend.json", "unknown_key")
    ]


@pytest.mark.parametrize("name", ["int", "prd"])
def test_int_and_production_share_nothing_from_another_stage(base, sharing_dev, name):
    if name == "int":
        mutate(base, "state.shared_from", "int")
        mutate(base, ZONES, sharing_dev["bootstrap"]["shared_private_dns_resource_group_id"])
    else:
        (base / "dev").rename(base / "prd")
        (base / "prd/dev.tfvars.json").rename(base / "prd/prd.tfvars.json")
        sharing_dev["environment"]["name"] = "prd"
        write(base, sharing_dev, "prd")
    found = problems(base, name)
    assert {("state.shared_from", "invalid_format"), (ZONES, "invalid_format")} <= found


@pytest.mark.parametrize(
    "value",
    [
        {"prd": [IDENTITY]},
        {"int": [IDENTITY]},
        {"tst": []},
        {"tst": ["id-caller-tst-deploy"]},
        {"tst": [7]},
        {"tst": IDENTITY},
        {"tst": [IDENTITY, IDENTITY]},
        {"dev": [IDENTITY], "tst": [IDENTITY.upper()]},
        {"tst": ["the writer of int"]},
        [IDENTITY],
        None,
    ],
)
def test_int_names_only_test_stages_with_identities_of_their_own(base, value):
    if value == {"tst": ["the writer of int"]}:
        value = {"tst": [read(base)["state"]["writer_principal_ids"][0].upper()]}
    mutate(base, "state.shared_with", value)
    assert problems(base) == {("state.shared_with", "invalid_format")}


def test_only_int_names_stages_that_share_its_account(base, distinct_dev):
    put(distinct_dev, "state.shared_with", {"tst": [IDENTITY]})
    write(base, distinct_dev, "dev")
    assert problems(base, "dev") == {("state.shared_with", "invalid_format")}


def test_the_same_account_without_shared_from_stays_a_clash(base, sharing_dev):
    sharing_dev["state"] = read(base)["state"]
    write(base, sharing_dev, "dev")
    assert ("state.storage_account_name", "duplicate_across_environments") in problems(base, "dev")


@pytest.mark.parametrize("value", [None, "text", 7, ["list"]])
@pytest.mark.parametrize("name", ["int", "dev"])
def test_a_state_that_is_no_object_is_missing(base, sharing_dev, name, value):
    data = read(base, name)
    data["state"] = value
    write(base, data, name)
    for field in ("resource_group_name", "storage_account_name", "writer_principal_ids"):
        assert (f"state.{field}", "missing") in problems(base, name)


def test_a_file_without_state_names_it(base, sharing_dev):
    for name in ("int", "dev"):
        data = read(base, name)
        del data["state"]
        write(base, data, name)
        assert ("state", "missing") in problems(base, name)


@pytest.mark.parametrize("writers", [None, IDENTITY, 7])
def test_writers_that_are_no_list_are_reported_beside_shared_with(base, writers):
    mutate(base, "state.shared_with", {"tst": [IDENTITY]})
    mutate(base, "state.writer_principal_ids", writers)
    assert problems(base) == {("state.writer_principal_ids", "invalid_format")}


def test_no_real_stage_shares_yet():
    assert validator.validate().errors == []
    for path in validator.ENVIRONMENTS.glob("*/*.tfvars.json"):
        data = json.loads(path.read_text())
        assert not {"shared_from", "shared_with"} & data["state"].keys()
        assert "shared_private_dns_resource_group_id" not in data["bootstrap"]


EXAMPLE = validator.ENVIRONMENTS.parent / "examples/tst"


@pytest.fixture
def with_example(tmp_path):
    """The real environments with the example beside them."""
    shutil.copytree(validator.ENVIRONMENTS, tmp_path / "environments")
    shutil.copytree(EXAMPLE, tmp_path / "environments/tst")
    return tmp_path / "environments"


def test_the_example_of_a_new_stage_is_valid_beside_the_real_ones(with_example):
    assert validator.validate(None, base=with_example).errors == []
    assert validator.validate("tst", base=with_example).errors == []
    data = read(with_example, "tst")
    data["state"]["storage_account_name"] = "callertststate0001"
    write(with_example, data, "tst")
    assert ("state.storage_account_name", "invalid_format") in problems(with_example, "tst")


def test_the_example_is_no_real_stage_and_names_only_the_shared_resources_of_int():
    assert not (validator.ENVIRONMENTS / "tst").exists()
    owner = json.loads((INT / "int.tfvars.json").read_text())
    subscription = owner["environment"]["subscription_id"].lower()
    for path in EXAMPLE.iterdir():
        text = path.read_text()
        if path.name == "tst.tfvars.json":
            zones = json.loads(text)["bootstrap"]["shared_private_dns_resource_group_id"]
            assert subscription in zones
            text = text.replace(zones, "")
        real = {found.lower() for found in validator.GUID.findall(json.dumps(owner))}
        assert len(real) > 5
        assert not real & {found.lower() for found in validator.GUID.findall(text)}


def test_the_example_keeps_the_features_of_int_and_public_access_off():
    data = json.loads((EXAMPLE / "tst.tfvars.json").read_text())
    assert data["environment"]["public_access"] == {"enabled": False, "allowed_cidrs": []}
    app = data["app_environment"]
    assert not {"evaluation", "recordings", "synthetic_evaluation"} & app.keys()
    assert not {"management_shell", "shell_v2", "quality_gate_required"} & app["application"].keys()


def test_evaluation_rejects_non_int_selection(base, distinct_dev):
    data = distinct_dev
    data["app_environment"]["evaluation"] = {"storage_account": "callerdevtest"}
    write(base, data, "dev")
    assert problems(base, "dev") == {("app_environment.evaluation", "invalid_format")}


@pytest.mark.parametrize("account", ["callerdevstate0001", "callerdevrecordings"])
def test_evaluation_cannot_reuse_another_environments_storage(base, distinct_dev, account):
    setting = "app_environment.evaluation.storage_account"
    mutate(base, setting, account)
    assert problems(base) == {(setting, "duplicate_across_environments")}


def test_cross_environment_clashes_are_reported(base):
    mutate(
        base, "app_environment.recordings", {"account_name": "callerintrecordings", "enabled": True}
    )
    clone(base, "dev")
    found = problems(base, None)
    assert ("environment.subscription_id", "duplicate_across_environments") in found
    assert ("state.storage_account_name", "duplicate_across_environments") in found
    assert ("app_environment.evaluation.storage_account", "duplicate_across_environments") in found
    assert ("app_environment.recordings.account_name", "duplicate_across_environments") in found
    assert ("app_environment.recordings.enabled", "invalid_format") in found


def test_other_environment_problems_are_reported_only_for_itself(base):
    clone(base, "dev")
    data = read(base, "dev")
    data["environment"]["subscription_id"] = "00000000-0000-4000-8000-0000000000bb"
    data["app_environment"].pop("evaluation")
    data["app_environment"].pop("recordings", None)
    data["app_environment"]["data_store"]["name"] = "cosmos-caller-dev"
    data["app_environment"]["secret_store"]["name"] = "kv-caller-dev"
    data["app_environment"]["model"]["account_name"] = "aif-caller-dev"
    del data["state"]
    write(base, data, "dev")
    assert problems(base, "int") == set()
    assert ("state", "missing") in problems(base, "dev")


def test_findings_are_single_line_json_with_file_setting_problem(base, capsys, monkeypatch):
    mutate(base, "state.state_retention_days", 1)
    monkeypatch.setattr(validator, "ENVIRONMENTS", base)
    monkeypatch.setattr(sys, "argv", ["validate_environment.py", "--environment", "int"])
    assert validator.main() == 1
    lines = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
    errors = [line for line in lines if "problem" in line]
    assert errors and set(errors[0]) == {"file", "setting", "problem"}


def test_success_output_lists_environments(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["validate_environment.py"])
    assert validator.main() == 0
    out = json.loads(capsys.readouterr().out)
    assert out == {"result": "environment_valid", "environments": ["int"]}


def test_unused_copy_import_is_available():
    assert copy.deepcopy({"a": 1}) == {"a": 1}


def test_the_runtime_registration_must_differ_from_the_management_registration(base):
    mutate(
        base,
        "app_environment.identity.runtime_app_client_id",
        read(base)["app_environment"]["identity"]["management_app_client_id"],
    )
    assert ("app_environment.identity.runtime_app_client_id", "must_differ") in problems(base)


def test_the_management_role_name_is_required(base):
    mutate(base, "app_environment.identity.roles.management", "")
    assert ("app_environment.identity.roles.management", "missing") in problems(base)


def test_an_approver_role_is_optional_but_needs_a_name_of_its_own(base):
    setting = "app_environment.identity.roles.approver"
    assert not {path for path, _problem in problems(base)} & {setting}
    mutate(base, setting, "Configuration.Approver")
    assert not {path for path, _problem in problems(base)} & {setting}
    mutate(base, setting, " ")
    assert (setting, "missing") in problems(base)
    mutate(base, setting, read(base)["app_environment"]["identity"]["roles"]["editor"])
    assert (setting, "must_differ") in problems(base)


AUDIO = {
    "deployment": "gpt-audio-1.5",
    "model": "gpt-audio-1.5",
    "version": "2026-02-23",
    "sku": "GlobalStandard",
    "capacity": 10,
}


@pytest.mark.parametrize(
    ("audio", "expected"),
    [
        (AUDIO, set()),
        (None, set()),
        (KeyError, set()),
        ("gpt-audio-1.5", {("", "invalid_format")}),
        ({**AUDIO, "voice": "alloy"}, {(".voice", "unknown_key")}),
        ({k: v for k, v in AUDIO.items() if k != "sku"}, {(".sku", "missing")}),
        ({**AUDIO, "capacity": 0}, {(".capacity", "invalid_format")}),
        ({**AUDIO, "deployment": "gpt-6.2-sol"}, {(".deployment", "must_differ")}),
        ({**AUDIO, "deployment": "gpt-live-1"}, {(".deployment", "must_differ")}),
    ],
)
def test_the_speech_model_is_optional_but_complete_with_a_name_of_its_own(base, audio, expected):
    assert read(base)["app_environment"]["model"]["audio"] == AUDIO
    mutate(base, "app_environment.model.audio", audio)
    assert problems(base) == {
        ("app_environment.model.audio" + field, problem) for field, problem in expected
    }


TEXT_FAST = {
    "deployment": "gpt-6-luna",
    "model": "gpt-6-luna",
    "version": "2026-09-22",
    "sku": "DataZoneStandard",
    "capacity": 50,
}


@pytest.mark.parametrize(
    ("fast", "expected"),
    [
        (None, set()),
        (KeyError, set()),
        (TEXT_FAST, set()),
        ("gpt-6-luna", {("", "invalid_format")}),
        ({**TEXT_FAST, "effort": "low"}, {(".effort", "unknown_key")}),
        *(
            ({k: v for k, v in TEXT_FAST.items() if k != field}, {("." + field, "missing")})
            for field in TEXT_FAST
        ),
        ({**TEXT_FAST, "model": " "}, {(".model", "missing")}),
        ({**TEXT_FAST, "version": " "}, {(".version", "missing")}),
        ({**TEXT_FAST, "sku": "Premium"}, {(".sku", "invalid_format")}),
        ({**TEXT_FAST, "capacity": 0}, {(".capacity", "invalid_format")}),
        ({**TEXT_FAST, "deployment": "a name"}, {(".deployment", "invalid_format")}),
        *(
            ({**TEXT_FAST, "deployment": taken}, {(".deployment", "must_differ")})
            for taken in ("gpt-6.2-sol", "gpt-audio-1.5", "gpt-live-1")
        ),
    ],
)
def test_the_fast_text_model_is_optional_but_complete_with_a_name_of_its_own(base, fast, expected):
    assert read(base)["app_environment"]["model"]["text_fast"] == TEXT_FAST
    mutate(base, "app_environment.model.text_fast", fast)
    assert problems(base) == {
        ("app_environment.model.text_fast" + field, problem) for field, problem in expected
    }


LIVE = {
    "deployment": "gpt-live-1",
    "model": "gpt-live-1",
    "version": "2026-09-10",
    "sku": "GlobalStandard",
    "capacity": 10,
}
NEXT = {**LIVE, "deployment": "gpt-live-1.1", "model": "gpt-live-1.1", "version": "2026-11-19"}


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({"live_alternate": NEXT}, set()),
        ({"live_alternate": None, "live_in_use": None}, set()),
        ({"live": {**LIVE, "deployment": "voice"}}, set()),
        ({"live": {**NEXT, "deployment": "voice"}, "live_in_use": "voice"}, set()),
        ({"live_alternate": NEXT, "live_in_use": "gpt-live-1.1"}, set()),
        ({"live_alternate": NEXT, "live_in_use": "gpt-live-1"}, set()),
        ({"live": KeyError, "live_alternate": NEXT, "live_in_use": "gpt-live-1.1"}, set()),
        (
            {"live_alternate": {**NEXT, "model": "gpt-live-1.2", "deployment": "gpt-live-1.2"}},
            set(),
        ),
        ({"live_alternate": "gpt-live-1.1"}, {("live_alternate", "invalid_format")}),
        (
            {"live_alternate": {**NEXT, "voice": "marin"}},
            {("live_alternate.voice", "unknown_key")},
        ),
        (
            {"live_alternate": {k: v for k, v in NEXT.items() if k != "version"}},
            {("live_alternate.version", "missing")},
        ),
        (
            {"live_alternate": {**NEXT, "capacity": 0}},
            {("live_alternate.capacity", "invalid_format")},
        ),
        (
            {"live_alternate": {**NEXT, "sku": "Premium"}},
            {("live_alternate.sku", "invalid_format")},
        ),
        (
            {"live_alternate": {**NEXT, "model": "gpt-live-2"}},
            {("live_alternate.model", "invalid_format")},
        ),
        ({"live": {**LIVE, "deployment": "gpt-6.2-sol"}}, {("live.deployment", "must_differ")}),
        (
            {"live_alternate": {**NEXT, "deployment": "gpt-live-1"}},
            {("live_alternate.deployment", "must_differ")},
        ),
        (
            {"live_alternate": {**NEXT, "deployment": "gpt-audio-1.5"}},
            {("audio.deployment", "must_differ")},
        ),
        (
            {
                "live": {**LIVE, "deployment": "voice"},
                "audio": {**AUDIO, "deployment": "gpt-live-1"},
            },
            {("audio.deployment", "must_differ")},
        ),
        ({"live_in_use": "gpt-live-1.1"}, {("live_in_use", "invalid_format")}),
        ({"live_in_use": ""}, {("live_in_use", "invalid_format")}),
        ({"live_in_use": 1}, {("live_in_use", "invalid_format")}),
        ({"live": KeyError, "live_alternate": NEXT}, {("live_in_use", "missing")}),
        ({"live": KeyError}, {("live", "missing")}),
    ],
)
def test_two_voice_deployments_and_the_choice_between_them(base, values, expected):
    assert read(base)["app_environment"]["model"]["live"] == LIVE
    # `int` can have a second deployment already; each case starts without one.
    for key, value in {"live_alternate": None, "live_in_use": None, **values}.items():
        mutate(base, f"app_environment.model.{key}", value)
    assert problems(base) == {("app_environment.model." + path, name) for path, name in expected}


COSMOS_CONTAINERS = "module.data_store.azurerm_cosmosdb_sql_container.this"
COSMOS_GRANTS = "module.data_store.azurerm_cosmosdb_sql_role_assignment.this"
CONSOLE = "module.management_app.azurerm_container_app.this"
EVALUATION_GRANTS = {
    f'{COSMOS_GRANTS}["management/evaluation-control"]',
    f'{COSMOS_GRANTS}["management/evaluation-records"]',
    f'{COSMOS_GRANTS}["management/evaluation-audit"]',
    "azurerm_role_assignment.evaluation[0]",
}
EXPIRING = {
    f'{COSMOS_CONTAINERS}["evaluation-records"]',
    f'{COSMOS_CONTAINERS}["evaluation-audit"]',
}


def test_evaluation_switch_false_is_the_plan_without_the_value(evaluation_plans):
    graphs, outputs = evaluation_plans
    assert graphs["switched_off_explicitly"] == graphs["int_only_adds_empty_storage"]
    assert outputs["switched_off_explicitly"] == outputs["int_only_adds_empty_storage"]


@pytest.mark.parametrize(
    ("run", "grants", "before", "after"),
    [
        ("switch_on_after_apply", "create", None, 2592000),
        ("switch_off_after_apply", "delete", 2592000, None),
    ],
)
def test_evaluation_switch_changes_only_access_setting_and_expiry(
    evaluation_plans, run, grants, before, after
):
    graph = evaluation_plans[0][run]
    changed = {
        address: change["actions"]
        for address, change in graph.items()
        if change["mode"] == "managed" and change["actions"] != ["no-op"]
    }
    assert changed == dict.fromkeys(EVALUATION_GRANTS, [grants]) | dict.fromkeys(
        EXPIRING | {CONSOLE}, ["update"]
    )
    for address in EXPIRING:
        assert graph[address]["before"]["default_ttl"] == before
        assert graph[address]["after"]["default_ttl"] == after


def test_evaluation_switch_grants_the_console_one_container_each(evaluation_plans):
    graph = evaluation_plans[0]["switch_on_after_apply"]
    # The mocked principal of the console; the one of the runtime ends with 5.
    console = "00000000-0000-4000-8000-000000000003"
    assert {graph[address]["after"]["principal_id"] for address in EVALUATION_GRANTS} == {console}
    for name in ("control", "records", "audit"):
        grant = graph[f'{COSMOS_GRANTS}["management/evaluation-{name}"]']["after"]
        assert grant["scope"].endswith(f"/databaseAccounts/test/dbs/caller/colls/evaluation-{name}")
