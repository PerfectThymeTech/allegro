"""The setting names in the contract, the Terraform deployment and both applications must match."""

import json
import re
from contextlib import nullcontext
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
CONTRACT = ROOT / "specs/004-int-environment-setup/contracts/application-settings.md"
TERRAFORM = ROOT / "code/infra/terraform/app_environment/container_apps.tf"
RECORDING_STORE = {"CALLER_RECORDING_ACCOUNT", "CALLER_RECORDING_ENVIRONMENT"}
RECORDING_FLAG = "CALLER_TEST_RECORDING_ENABLED"
SHELL_SETTINGS = {
    "CALLER_MANAGEMENT_SHELL",
    "CALLER_ENVIRONMENT_CODE",
    "CALLER_ENVIRONMENT_NAME",
    "CALLER_ENVIRONMENT_DESCRIPTION",
    "CALLER_TENANT_DISPLAY_NAME",
}
# Off in every environment until the reviews in #273. Terraform sets it only behind its switch.
EVALUATION_STORAGE = "CALLER_EVALUATION_STORAGE"
# Off in every environment until the reviews in #297. Terraform sets it only behind its switch.
NOTIFICATION_STORAGE = "CALLER_NOTIFICATION_STORAGE"
# Off in every environment until the reviews in #298. Terraform sets it only behind its switch.
DRAFT_STORAGE = "CALLER_DRAFT_STORAGE"
# Terraform sets it only for an environment that names the role.
APPROVER_ROLE = "CALLER_APPROVER_ROLE"
# Off in every environment until #297, so Terraform doesn't know it.
DRAFT_APPROVAL = "CALLER_DRAFT_APPROVAL"
# Off in every environment until the reviews in #273. Terraform sets it only behind its switch.
QUALITY_GATE = "CALLER_QUALITY_GATE"
MCP_SERVERS = "CALLER_MCP_SERVERS"
# Terraform sets it only for an environment that names a speech model.
AUDIO_DEPLOYMENT = "CALLER_AUDIO_DEPLOYMENT"
# Terraform sets it only for an environment that names a second, faster text model.
TEXT_FAST_DEPLOYMENT = "CALLER_TEXT_FAST_DEPLOYMENT"
# Terraform sets them only if the voice in use isn't `gpt-live-1`, deployed under that name.
VOICE_MODEL = {"CALLER_LIVE_DEPLOYMENT", "CALLER_LIVE_MODEL"}
# Terraform sets them only for an environment with two voices. They name the one that isn't in use.
OTHER_VOICE = {"CALLER_LIVE_OTHER_DEPLOYMENT", "CALLER_LIVE_OTHER_MODEL"}
INTERNAL = {
    "instance_id",
    "trace_destination",
    "trace_include_content",
    "agents_sdk_tracing_enabled",
    "realtime_tracing_enabled",
}


def contract_names(section: str) -> set[str]:
    text = CONTRACT.read_text(encoding="utf-8")
    body = re.search(rf"^## {section}\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    assert body is not None
    names: set[str] = set()
    for line in body.group(1).splitlines():
        if line.startswith("| `"):
            cell = line.split("|")[1]
            names.update(re.findall(r"`([A-Z][A-Z0-9_]+)`", cell))
    return names


def terraform_names(module: str) -> set[str]:
    text = TERRAFORM.read_text(encoding="utf-8")
    block = re.search(rf'module "{module}" \{{(.*?)\n\}}\n', text, re.DOTALL)
    assert block is not None
    bodies = [block.group(1)]
    merged = re.search(r"settings\s*=\s*merge\((.*?)\{", block.group(1), re.DOTALL)
    assert merged is not None
    for local in re.findall(r"local\.(\w+)", merged.group(1)):
        optional = re.search(
            rf"^  {local}\s*= local\.(?:recordings|shell_v2) == null \? \{{\}} : \{{(.*?)\n  \}}",
            text,
            re.MULTILINE | re.DOTALL,
        )
        assert optional is not None
        bodies.append(optional.group(1))
    return set(re.findall(r"^\s+([A-Z][A-Z0-9_]+)\s*=", "\n".join(bodies), re.MULTILINE))


def application_names(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    body = text.split("class Settings(BaseSettings):", 1)[1].split("    @model_validator", 1)[0]
    fields = re.findall(r"^    ([a-z_]+): ", body, re.MULTILINE)
    names = {"CALLER_" + field.upper() for field in fields if field not in INTERNAL}
    names.discard("CALLER_AZURE_CLIENT_ID")
    names.add("AZURE_CLIENT_ID")
    return names


def require_records_only_in_int(path: Path) -> None:
    settings = json.loads(path.read_text(encoding="utf-8"))["app_environment"]
    storage = settings["data_store"].get("records_storage_enabled")
    recording = settings["application"].get("records_enabled")
    assert all(value is None or type(value) is bool for value in (storage, recording)), path.name
    assert storage or not recording, path.name
    assert path.name == "int.tfvars.json" or not storage, path.name


def test_all_reviewed_environments_leave_conversation_metadata_off() -> None:
    environments = list((ROOT / "code/infra/environments").glob("*/*.tfvars.json"))
    assert environments
    for path in environments:
        require_records_only_in_int(path)


@pytest.mark.parametrize(
    ("environment", "storage", "recording", "allowed"),
    [
        ("int", True, True, True),
        ("int", True, None, True),
        ("prd", None, False, True),
        ("int", None, True, False),
        ("prd", True, True, False),
        ("prd", True, False, False),
        ("prd", None, True, False),
        ("int", "true", False, False),
        ("int", 1, False, False),
        ("int", True, "true", False),
        ("int", True, 1, False),
    ],
)
def test_only_int_may_switch_conversation_metadata_on(
    tmp_path, environment, storage, recording, allowed
) -> None:
    path = tmp_path / f"{environment}.tfvars.json"
    settings = {
        "data_store": {"records_storage_enabled": storage},
        "application": {"records_enabled": recording},
    }
    path.write_text(json.dumps({"app_environment": settings}), encoding="utf-8")
    with nullcontext() if allowed else pytest.raises(AssertionError, match=path.name):
        require_records_only_in_int(path)


def require_runtime_waits_for_records(text: str) -> None:
    module = re.search(r'^module "runtime_app" \{\n(.*?)^\}', text, re.MULTILINE | re.DOTALL)
    assert module is not None
    code = re.sub(r"#.*|//.*|/\*[\s\S]*?\*/", "", module.group(1))
    waits = re.search(r"^  depends_on = \[(.*?)\]", code, re.MULTILINE | re.DOTALL)
    assert waits is not None and re.search(r"\bmodule\.data_store\b", waits.group(1))


def test_the_runtime_waits_for_the_storage_of_the_records_and_its_access() -> None:
    text = TERRAFORM.read_text(encoding="utf-8")
    require_runtime_waits_for_records(text)
    # The dependency covers only what the module holds.
    store = (TERRAFORM.parents[1] / "modules/data-store/main.tf").read_text(encoding="utf-8")
    for kind in ("container", "role_definition", "role_assignment"):
        assert f'resource "azurerm_cosmosdb_sql_{kind}" "records" {{' in store
    # The console still waits for the storage, so only the runtime's own list counts.
    # Terraform ignores a name in a comment.
    for instead in ("", "# module.data_store,\n    "):
        with pytest.raises(AssertionError):
            require_runtime_waits_for_records(text.replace("module.data_store, ", instead, 1))


def test_runtime_names_match_in_the_contract_terraform_and_application() -> None:
    expected = contract_names("Runtime")
    assert expected, "the contract table was not found"
    # Feature 118 extends the original environment contract for the runtime only.
    records = {
        "CALLER_RECORDS_ENABLED",
        "CALLER_RECORD_PRODUCTION_TTL_SECONDS",
        "CALLER_RECORD_TEST_TTL_SECONDS",
        "CALLER_SUMMARIES_ENABLED",
    }
    expected |= records | RECORDING_STORE | {RECORDING_FLAG, AUDIO_DEPLOYMENT} | VOICE_MODEL
    expected |= {TEXT_FAST_DEPLOYMENT} | OTHER_VOICE
    check = (ROOT / "code/tools/scripts/check_environment.py").read_text(encoding="utf-8")
    assert all(name in check for name in records)
    assert terraform_names("runtime_app") == expected
    runtime = application_names(ROOT / "code/backend/src/caller_runtime/settings.py")
    assert runtime == expected


def test_no_environment_switches_summaries_on() -> None:
    files = sorted((ROOT / "code/infra/environments").rglob("*.tfvars.json"))
    assert files
    for file in files:
        assert "summaries_enabled" not in file.read_text(encoding="utf-8"), file.name


def test_management_names_match_in_the_contract_terraform_and_application() -> None:
    expected = contract_names("Management")
    assert expected, "the contract table was not found"
    optional = RECORDING_STORE | SHELL_SETTINGS
    optional |= {EVALUATION_STORAGE, NOTIFICATION_STORAGE, DRAFT_STORAGE, APPROVER_ROLE}
    optional |= {QUALITY_GATE, MCP_SERVERS}
    assert terraform_names("management_app") == expected | optional
    management = application_names(ROOT / "code/management/management_app/settings.py")
    assert management == expected | optional | {DRAFT_APPROVAL}
    runtime_only = (
        {RECORDING_FLAG, AUDIO_DEPLOYMENT, TEXT_FAST_DEPLOYMENT} | VOICE_MODEL | OTHER_VOICE
    )
    assert not runtime_only & management


def test_the_two_secret_settings_are_only_key_vault_references_in_terraform() -> None:
    text = TERRAFORM.read_text(encoding="utf-8")
    block = re.search(r"secret_references\s*=\s*\{(.*?)\n  \}", text, re.DOTALL)
    assert block is not None
    assert set(re.findall(r"^\s+([A-Z][A-Z0-9_]+)\s*=", block.group(1), re.MULTILINE)) == {
        "CALLER_ENTRA_CLIENT_SECRET",
        "CALLER_SIGNING_KEY_PEM",
    }
    contract = CONTRACT.read_text(encoding="utf-8")
    secrets = re.findall(r"^\| `(CALLER_[A-Z_]+)` \| \*\*yes\*\*", contract, re.MULTILINE)
    assert set(secrets) == {"CALLER_ENTRA_CLIENT_SECRET", "CALLER_SIGNING_KEY_PEM"}


def test_the_runtime_tuning_settings_come_only_from_the_optional_tuning_object() -> None:
    tuning = {
        "CALLER_TRANSCRIPTION_WAIT_SECONDS": "transcription_wait_seconds",
        "CALLER_REASONING_EFFORT": "reasoning_effort",
        "CALLER_VOICE_DELEGATION_UPDATES": "voice_delegation_updates",
    }
    assert set(tuning) <= terraform_names("runtime_app")
    assert not set(tuning) & terraform_names("management_app")
    text = TERRAFORM.read_text(encoding="utf-8")
    for name, key in tuning.items():
        assert re.search(rf"^\s+{name}\s*=\s*local\.runtime_tuning\.{key}$", text, re.MULTILINE)
    variables = (TERRAFORM.parent / "variables.tf").read_text(encoding="utf-8")
    block = re.search(r"tuning = optional\(object\(\{(.*?)\}\), \{\}\)", variables, re.DOTALL)
    assert block is not None
    assert re.findall(r"^\s+([a-z_]+)\s*=\s*optional\(", block.group(1), re.MULTILINE) == list(
        tuning.values()
    )
    main = (TERRAFORM.parent / "main.tf").read_text(encoding="utf-8")
    for key in tuning.values():
        # An unset value must reach the runtime as an empty string, never as a default.
        assert re.search(rf'{key}\s*=\s*local\.tuning\.{key} == null \? "" :', main)


@pytest.mark.parametrize(
    ("value", "setting", "users"),
    [
        ("notifications_enabled", NOTIFICATION_STORAGE, {"int.tfvars.json"}),
        ("drafts_enabled", DRAFT_STORAGE, {"int.tfvars.json"}),
    ],
)
def test_only_the_switch_sets_a_storage_and_no_other_environment_uses_it(
    value, setting, users
) -> None:
    switch = re.search(
        value + r" \? \{\s+(\w+) = \"enabled\"\s+\} : \{\}",
        TERRAFORM.read_text(encoding="utf-8"),
    )
    assert switch is not None and switch.group(1) == setting
    files = [path for path in (ROOT / "code/infra/environments").rglob("*") if path.is_file()]
    assert files
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert setting not in text, path.name
        assert (value in text) == (path.name in users), path.name


def test_only_the_switch_sets_the_evaluation_storage_and_only_int_uses_it() -> None:
    text = TERRAFORM.read_text(encoding="utf-8")
    assert re.search(rf"local\.evaluation_enabled \? \{{\s+{EVALUATION_STORAGE} = ", text)
    assert text.count(EVALUATION_STORAGE) == 1
    files = [path for path in (ROOT / "code/infra/environments").rglob("*") if path.is_file()]
    assert files
    for path in files:
        assert EVALUATION_STORAGE not in path.read_text(encoding="utf-8"), path.name
        if path.name.endswith(".tfvars.json"):
            app = json.loads(path.read_text(encoding="utf-8"))["app_environment"]
            enabled = (app.get("evaluation") or {}).get("enabled", False)
            assert enabled is (path.name == "int.tfvars.json"), path.name


def test_the_drafts_switch_changes_one_setting_and_no_resource() -> None:
    files = (ROOT / "code/infra/terraform").rglob("*.tf")
    used = [path.name for path in files if "drafts_enabled" in path.read_text("utf-8")]
    # variables.tf also names it in the condition of the release gate, which needs drafts.
    assert sorted(used) == ["container_apps.tf", "variables.tf"]
    text = TERRAFORM.read_text(encoding="utf-8")
    assert text.count("drafts_enabled") == text.count(DRAFT_STORAGE) == 1
