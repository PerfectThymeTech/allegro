"""Tests for the environment file validator."""

import copy
import json
import shutil
import sys
from pathlib import Path

import pytest
from synthetic_fixtures import synthetic_environment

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


def test_no_checked_in_environment_binds_the_shell():
    for path in validator.ENVIRONMENTS.glob("*/*.tfvars.json"):
        application = json.loads(path.read_text())["app_environment"]["application"]
        assert not {"shell_v2", "management_shell"} & application.keys()


def test_management_shell_requires_exact_selection_and_bound_int(base):
    selector = "app_environment.application.management_shell"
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
    original = read(base)
    assert "recordings" not in original["app_environment"]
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


def test_evaluation_selects_empty_storage_only(base):
    app = read(base)["app_environment"]
    assert app["evaluation"] == {"storage_account": "callerintevaluation"}
    assert "recordings" not in app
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


def test_evaluation_cannot_reuse_recording_or_state_storage(base):
    setting = "app_environment.evaluation.storage_account"
    mutate(base, "app_environment.recordings", {"account_name": "callerintrecordings"})
    for name in ("callerintrecordings", read(base)["state"]["storage_account_name"]):
        mutate(base, setting, name)
        assert (setting, "must_differ") in problems(base)


@pytest.fixture(scope="module")
def evaluation_plans(tmp_path_factory):
    # Keep mock state in Terraform's test workspace; never print plan contents.
    result = terraform.execute(
        terraform.require_toolchain(),
        ["test", "-json", "-verbose", f"-filter={Path('tests/evaluation.tftest.hcl')}"],
        directory=terraform.BASE / "app_environment",
        values=terraform.verification_environment(tmp_path_factory.mktemp("evaluation")),
    )
    terraform.native_test_count(result.stdout)
    graphs = {}
    outputs = {}
    for event in map(json.loads, result.stdout.splitlines()):
        if event["type"] != "test_plan" or "resource_changes" not in event["test_plan"]:
            continue
        name = event["@testrun"]
        plan = event["test_plan"]
        graphs[name] = {
            item["address"]: {"mode": item.get("mode"), **item["change"]}
            for item in plan["resource_changes"]
        }
        outputs[name] = plan["output_changes"]
    return graphs, outputs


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
            "realtime",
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


EVALUATION = "app_environment.synthetic_evaluation"
NESTED_SENTINEL = "synthetic-nested-value-never-printed"
SECOND_NESTED_SENTINEL = "synthetic-second-nested-value-never-printed"


@pytest.mark.parametrize("account", ["model", "language"])
@pytest.mark.parametrize("length", [63, 64])
def test_synthetic_account_label_boundary_before_provisioning(base, account, length):
    import terraform_delivery

    record = synthetic_environment()
    label = "a" * length
    record["names"][account] = label
    mutate(base, EVALUATION, record)
    report = validator.validate("int", base=base)
    if length == 63:
        assert not report.errors
        return
    # Only a valid declared name is exempt from the secret scan; an invalid one is scanned too.
    assert sorted((e["setting"], e["problem"]) for e in report.errors) == [
        (f"{EVALUATION}.names", "secret_like_value"),
        (f"{EVALUATION}.names.{account}", "invalid_format"),
    ]
    assert label not in str(report.errors)
    with pytest.raises(terraform_delivery.EvidenceError) as refusal:
        terraform_delivery.load_inputs("int", "app_environment", "tfplans", directory=base)
    assert label not in str(refusal.value.findings)


@pytest.mark.parametrize("account", ["model", "language"])
@pytest.mark.parametrize(("label", "valid"), [("a", False), ("ab", True), ("a-", False)])
def test_synthetic_short_account_labels_and_ends(base, account, label, valid):
    record = synthetic_environment()
    record["names"][account] = label
    mutate(base, EVALUATION, record)
    errors = validator.validate("int", base=base).errors
    expected = [] if valid else [(f"{EVALUATION}.names.{account}", "invalid_format")]
    assert [(e["setting"], e["problem"]) for e in errors] == expected


@pytest.mark.parametrize("mode", ["off", "enabled", "retire"])
def test_synthetic_structure_is_not_a_deployment_decision(base, mode):
    record = synthetic_environment()
    if mode == "off":
        record = {"mode": "off"}
    elif mode == "retire":
        record = {"mode": mode, "release": record["release"]}
    mutate(base, EVALUATION, record)
    assert not problems(base)


def test_controller_is_closed_separate_and_inert_without_a_release(base):
    path = "app_environment.synthetic_controller"
    control = {
        "digest": "sha256:" + "c" * 64,
        "source_sha": "d" * 40,
        "api_client_id": "00000000-0000-4000-8000-000000000040",
        "owner_id": "101",
        "reviewers": [103],
    }
    mutate(base, path, control)
    assert problems(base)
    record = synthetic_environment()
    mutate(base, EVALUATION, record)
    assert not problems(base)
    for changes in (
        {"digest": record["release"]["digest"]},
        {"reviewers": [True]},
        {"api_client_id": read(base)["environment"]["client_id"]},
        {"untrusted-key": "not-echoed"},
    ):
        mutate(base, path, {**control, **changes})
        assert problems(base)
        assert "untrusted-key" not in str(problems(base))


def test_duplicate_synthetic_field_is_rejected_at_load(base):
    mutate(base, EVALUATION, {"mode": "off"})
    path = base / "int/int.tfvars.json"
    path.write_text(path.read_text().replace('"mode": "off"', '"mode": "enabled", "mode": "off"'))
    assert problems(base) == {("$", "duplicate_key")}


@pytest.mark.parametrize(
    "value",
    [None, False, {}, {"mode": "disabled"}, {"mode": "off", "capacity": 2}, {"mode": "retire"}],
)
def test_invalid_synthetic_mode_cannot_silently_disable_or_retire(base, value):
    mutate(base, EVALUATION, value)
    assert any(key.startswith(EVALUATION) for key, _ in problems(base))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("region", "eastus"),
        ("language_tier", "unknown"),
        ("capacity", True),
        ("capacity", 0),
        ("names.job", "invalid/name"),
        ("names.model", "fixture-language"),
        ("names.storage", "invalid-name"),
        ("sizing", []),
        ("release", KeyError),
        ("release.repository_id", 123),
        ("release.source_sha", "a" * 39),
        ("release.source_sha", "0" * 40),
        ("release.control_sha", "A" * 40),
        ("release.digest", "latest"),
        ("release.pr", True),
        ("release.review_id", 0),
        ("release.workflow", "../workflow.yml"),
        ("release.run_id", -1),
        ("release.attempt", 2),
        ("release.attempt", True),
        ("release.artifact_id", 1.5),
        ("release.checksum", "sha256:" + "b" * 64),
        ("release.profile", "arbitrary"),
        ("release.fixture_hash", "x" * 64),
        ("release.expected_counts.cases", 0),
        ("release.expected_counts.checks", False),
        ("release.expected_calls.detection", 0),
        ("release.image", "example.invalid/evaluator"),
        ("release.scan", "skipped"),
        ("release.model_version", "latest"),
    ],
)
def test_synthetic_invalid_fields_are_identified(base, field, value):
    mutate(base, EVALUATION, synthetic_environment())
    mutate(base, f"{EVALUATION}.{field}", value)
    assert f"{EVALUATION}.{field}" in {key for key, _ in problems(base)}


def test_retirement_also_requires_the_original_release_shape(base):
    release = synthetic_environment()["release"]
    release.update(repository_id=1, attempt=2, checksum=release["digest"])
    mutate(base, EVALUATION, {"mode": "retire", "release": release})
    assert {setting for setting, _ in problems(base)} == {
        f"{EVALUATION}.release.{field}" for field in ("repository_id", "attempt", "checksum")
    }


@pytest.mark.parametrize("field", ["environment.name", "environment.location"])
def test_only_int_in_sweden_central_can_opt_in(base, field):
    mutate(base, EVALUATION, synthetic_environment())
    mutate(base, field, "dev" if field.endswith("name") else "eastus")
    assert (EVALUATION, "unsupported_environment") in problems(base)


def test_evaluation_names_must_not_alias_existing_resources(base):
    data = read(base)
    app = data["app_environment"]
    record = synthetic_environment()
    record["names"].update(
        language=app["model"]["account_name"],
        controller=app["container_apps"]["runtime"]["app_name"],
        storage=data["state"]["storage_account_name"],
    )
    mutate(base, EVALUATION, record)
    assert problems(base) >= {
        (f"{EVALUATION}.names.{field}", "must_differ")
        for field in ("language", "controller", "storage")
    }


@pytest.mark.parametrize("ref", ["../file", "https://example.invalid/?sig=value", "x\nlog", ""])
def test_synthetic_references_are_opaque(base, ref):
    record = synthetic_environment()
    record["evidence"][-1]["value_or_ref"] = ref
    mutate(base, EVALUATION, record)
    assert f"{EVALUATION}.evidence.sizing.value_or_ref" in {key for key, _ in problems(base)}


def test_unknown_synthetic_keys_and_categories_are_not_echoed(base):
    record = synthetic_environment()
    record["release"]["untrusted_token"] = "untrusted_value"
    record["evidence"][0]["category"] = "untrusted_category"
    record["sizing"]["workloads"]["ci"]["untrusted_override"] = 1
    record["sizing"]["workloads"]["ci"]["untrusted_nested"] = {
        "password": NESTED_SENTINEL,
        "children": [{"api_key": SECOND_NESTED_SENTINEL}],
    }
    mutate(base, EVALUATION, record)
    errors = validator.validate("int", base=base).errors
    assert "untrusted" not in json.dumps(errors)
    assert {e["setting"] for e in errors} >= {
        f"{EVALUATION}.release",
        f"{EVALUATION}.evidence",
        f"{EVALUATION}.sizing.workloads.ci",
    }
    assert {e["problem"] for e in errors} >= {"secret_like_key"}
    assert NESTED_SENTINEL not in json.dumps(errors)
    assert SECOND_NESTED_SENTINEL not in json.dumps(errors)


def test_unknown_synthetic_workload_names_are_not_echoed(base):
    record = synthetic_environment()
    record["sizing"]["workloads"]["SENSITIVE_MARKER"] = {
        "password": NESTED_SENTINEL,
        "ref": "AccountKey=" + SECOND_NESTED_SENTINEL,
    }
    mutate(base, EVALUATION, record)
    errors = validator.validate("int", base=base).errors
    assert "SENSITIVE_MARKER" not in json.dumps(errors)
    assert NESTED_SENTINEL not in json.dumps(errors)
    assert SECOND_NESTED_SENTINEL not in json.dumps(errors)
    assert {(e["setting"], e["problem"]) for e in errors} >= {
        (f"{EVALUATION}.sizing.workloads", "secret_like_key"),
        (f"{EVALUATION}.sizing.workloads", "secret_like_value"),
    }


DIGEST = "sha256:" + "a" * 64


@pytest.mark.parametrize(
    ("place", "setting"),
    [
        (
            lambda r, c: r["sizing"]["workloads"]["ci"].update(unexpected={"ref": "AccountKey=x"}),
            "sizing.workloads.ci",
        ),
        (lambda r, c: r["sizing"]["workloads"]["ci"].update(digest=DIGEST), "sizing.workloads.ci"),
        (lambda r, c: r["release"].update(unexpected={"digest": DIGEST}), "release"),
        (lambda r, c: r["names"].update(source_sha="a" * 40), "names"),
        (lambda r, c: r["evidence"][0].update(digest=DIGEST), "evidence"),
        (lambda r, c: r.update(unexpected={"image": "A" * 44}), ""),
        (lambda r, c: r.update({"names.model": "a" * 63}), "names"),
        (lambda r, c: c.update(checksum=DIGEST), None),
    ],
)
def test_synthetic_lookalike_paths_are_scanned(base, place, setting):
    record = synthetic_environment()
    control = {
        "digest": "sha256:" + "c" * 64,
        "source_sha": "d" * 40,
        "api_client_id": "00000000-0000-4000-8000-000000000040",
        "owner_id": "101",
        "reviewers": [103],
    }
    place(record, control)
    mutate(base, EVALUATION, record)
    mutate(base, "app_environment.synthetic_controller", control)
    expected = (
        "app_environment.synthetic_controller"
        if setting is None
        else f"{EVALUATION}.{setting}".rstrip(".")
    )
    assert (expected, "secret_like_value") in problems(base)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("release.source_sha", "A" * 40),
        ("release.digest", "sha256:" + "A" * 64),
        ("release.fixture_hash", "x" * 64),
        ("names.model", "a" * 64),
    ],
)
def test_invalid_values_at_declared_synthetic_paths_are_scanned(base, field, value):
    mutate(base, EVALUATION, synthetic_environment())
    mutate(base, f"{EVALUATION}.{field}", value)
    found = problems(base)
    assert (f"{EVALUATION}.{field}", "invalid_format") in found or any(
        key == f"{EVALUATION}.{field}" for key, _ in found
    )
    assert (f"{EVALUATION}.{field.split('.')[0]}", "secret_like_value") in found
    assert value not in str(found)
