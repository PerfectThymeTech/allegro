"""The setting names in the contract, the Terraform deployment and both applications must match."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CONTRACT = ROOT / "specs/004-int-environment-setup/contracts/application-settings.md"
TERRAFORM = ROOT / "code/infra/terraform/app_environment/container_apps.tf"
RECORDING_STORE = {"CALLER_RECORDING_ACCOUNT", "CALLER_RECORDING_ENVIRONMENT"}
RECORDING_FLAG = "CALLER_TEST_RECORDING_ENABLED"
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


def terraform_names(module: str, *, evaluation: bool = False, secrets: bool = False) -> set[str]:
    text = TERRAFORM.read_text(encoding="utf-8")
    block = re.search(rf'module "{module}" \{{(.*?)\n\}}\n', text, re.DOTALL)
    assert block is not None
    names: set[str] = set()
    keys = ("secret_references",) if secrets else ("settings", "secret_references")
    for key in keys:
        part = re.search(rf"{key}\s*=\s*merge\((.*?)\{{(.*?)\n  \}}", block.group(1), re.DOTALL)
        if part:
            base, _, optional = part.group(2).partition("}, local.evaluation_client ? {")
            values = optional if evaluation else base
            if not evaluation:
                for local in re.findall(r"local\.(\w+)", part.group(1)):
                    recording = re.search(
                        rf"^  {local}\s*= local\.recordings == null \? \{{\}} : \{{(.*?)\n  \}}",
                        text,
                        re.MULTILINE | re.DOTALL,
                    )
                    assert recording is not None
                    values += "\n" + recording.group(1)
            entries = re.findall(r"^\s+([A-Z][A-Z0-9_]+)\s*=\s*(.+)$", values, re.MULTILINE)
            for name, value in entries:
                assert name not in names
                if key == "secret_references":
                    assert value.endswith(".secret_id")
                names.add(name)
    return names


def application_names(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    body = text.split("class Settings(BaseSettings):", 1)[1].split("    @model_validator", 1)[0]
    fields = re.findall(r"^    ([a-z_]+): ", body, re.MULTILINE)
    names = {"CALLER_" + field.upper() for field in fields if field not in INTERNAL}
    names.discard("CALLER_AZURE_CLIENT_ID")
    names.add("AZURE_CLIENT_ID")
    return names


def test_runtime_names_match_in_the_contract_terraform_and_application() -> None:
    expected = contract_names("Runtime")
    assert expected, "the contract table was not found"
    assert terraform_names("runtime_app") == expected | RECORDING_STORE | {RECORDING_FLAG}
    runtime = application_names(ROOT / "code/backend/src/caller_runtime/settings.py")
    assert runtime == expected | RECORDING_STORE | {RECORDING_FLAG}


def test_management_names_match_in_the_contract_terraform_and_application() -> None:
    expected = contract_names("Management")
    assert expected, "the contract table was not found"
    assert terraform_names("management_app") == expected | RECORDING_STORE
    # The optional evaluation binding is independent of the original int deployment.
    evaluation = {
        "CALLER_EVALUATION_ENDPOINT",
        "CALLER_EVALUATION_KEY_ID",
        "CALLER_EVALUATION_KEY_PEM",
    }
    assert terraform_names("management_app", evaluation=True) == evaluation
    management = application_names(ROOT / "code/management/management_app/settings.py")
    assert management == expected | RECORDING_STORE | evaluation
    assert RECORDING_FLAG not in management


def test_secret_settings_are_only_key_vault_references_in_terraform() -> None:
    contract = CONTRACT.read_text(encoding="utf-8")
    secrets = re.findall(r"^\| `(CALLER_[A-Z_]+)` \| \*\*yes\*\*", contract, re.MULTILINE)
    assert set(secrets) == {"CALLER_ENTRA_CLIENT_SECRET", "CALLER_SIGNING_KEY_PEM"}
    assert terraform_names("management_app", secrets=True) == set(secrets)
    assert terraform_names("management_app", evaluation=True, secrets=True) == {
        "CALLER_EVALUATION_KEY_PEM"
    }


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
