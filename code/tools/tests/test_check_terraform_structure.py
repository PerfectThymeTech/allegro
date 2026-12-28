"""Contracts for the Terraform structure check, using good and bad fixture trees."""

import shutil
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"

VARIABLE = 'variable "name" {\n  description = "A name."\n  type        = string\n}\n'
OUTPUT = 'output "id" {\n  description = "An id."\n  value       = "x"\n}\n'
TERRAFORM = (
    'terraform {\n  required_version = "= 1.17.0"\n  required_providers {\n'
    '    azurerm = {\n      source  = "hashicorp/azurerm"\n'
    '      version = "= 5.11.0"\n    }\n  }\n}\n'
)


@pytest.fixture
def structure(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import check_terraform_structure

    base = tmp_path / "terraform"
    for name in check_terraform_structure.ROOT_NAMES:
        folder = base / name
        folder.mkdir(parents=True)
        (folder / "variables.tf").write_text(VARIABLE)
        (folder / "outputs.tf").write_text(OUTPUT)
        (folder / "providers.tf").write_text(TERRAFORM)
        (folder / "main.tf").write_text("locals {}\n")
        (folder / "service.tf").write_text('module "service" {\n  source = "../modules/one"\n}\n')
    module = base / "modules/one"
    (module / "tests").mkdir(parents=True)
    (module / "tests/one.tftest.hcl").write_text('run "x" {}\n')
    (module / "README.md").write_text("# one\n")
    (module / "main.tf").write_text("locals {}\n")
    (module / "variables.tf").write_text(VARIABLE)
    (module / "outputs.tf").write_text(OUTPUT)
    (module / "versions.tf").write_text(TERRAFORM)
    return check_terraform_structure, base


def findings(module, base):
    return module.check(base)[0]


def test_a_good_tree_is_valid(structure):
    module, base = structure
    assert module.check(base) == ([], 3, 1)


@pytest.mark.parametrize("missing", ["variables.tf", "providers.tf", "outputs.tf", "main.tf"])
def test_a_root_without_a_required_file_fails(structure, missing):
    module, base = structure
    (base / "state" / missing).unlink()
    assert any(f"state: missing {missing}" in item for item in findings(module, base))


def test_a_module_call_outside_a_service_file_fails(structure):
    module, base = structure
    (base / "bootstrap/main.tf").write_text('module "x" {\n  source = "../modules/one"\n}\n')
    assert any("bootstrap/main.tf" in item for item in findings(module, base))


@pytest.mark.parametrize(
    "missing", ["README.md", "main.tf", "variables.tf", "outputs.tf", "versions.tf"]
)
def test_a_module_without_a_standard_file_fails(structure, missing):
    module, base = structure
    (base / "modules/one" / missing).unlink()
    assert any(f"modules/one: missing {missing}" in item for item in findings(module, base))


def test_a_module_without_tests_fails(structure):
    module, base = structure
    shutil.rmtree(base / "modules/one/tests")
    assert any("missing tests" in item for item in findings(module, base))


def test_variables_and_outputs_need_descriptions(structure):
    module, base = structure
    (base / "modules/one/variables.tf").write_text('variable "x" {\n  type = string\n}\n')
    (base / "modules/one/outputs.tf").write_text('output "y" {\n  value = 1\n}\n')
    found = findings(module, base)
    assert any("variable x has no description" in item for item in found)
    assert any("output y has no description" in item for item in found)


def test_a_nested_module_call_outside_main_fails(structure):
    module, base = structure
    (base / "modules/one/extra.tf").write_text('module "n" {\n  source = "../two"\n}\n')
    assert any("nested module call outside main.tf" in item for item in findings(module, base))


def test_network_resources_belong_only_to_bootstrap_and_the_network_module(structure):
    module, base = structure
    (base / "app_environment/net.tf").write_text('resource "azurerm_subnet" "x" {}\n')
    (base / "bootstrap/net.tf").write_text('resource "azurerm_subnet" "x" {}\n')
    found = findings(module, base)
    assert any("app_environment/net.tf" in item for item in found)
    assert not any("bootstrap/net.tf" in item for item in found)


@pytest.mark.parametrize(
    "text",
    [
        'resource "azurerm_network_security_rule" "x" {}\n',
        'resource "azurerm_route" "x" {}\n',
        'resource "azurerm_nat_gateway" "x" {}\n',
        'resource "azurerm_firewall" "x" {}\n',
        'resource "azurerm_network_security_group" "x" {\n  security_rule {}\n}\n',
    ],
)
def test_custom_network_rules_fail_everywhere(structure, text):
    module, base = structure
    (base / "bootstrap/rules.tf").write_text(text)
    assert any("custom security rule" in item for item in findings(module, base))


def test_azuread_is_forbidden(structure):
    module, base = structure
    (base / "app_environment/identity.tf").write_text('data "azuread_client_config" "x" {}\n')
    assert any("azuread" in item for item in findings(module, base))


@pytest.mark.parametrize("version", ["~> 5.0", ">= 5.11.0", "5"])
def test_unpinned_versions_fail(structure, version):
    module, base = structure
    path = base / "modules/one/versions.tf"
    path.write_text(path.read_text().replace('"= 5.11.0"', f'"{version}"'))
    assert any("not pinned exactly" in item for item in findings(module, base))


def test_leftover_retired_layout_fails(structure):
    module, base = structure
    (base / "environments").mkdir()
    assert any("retired layout" in item for item in findings(module, base))


def test_the_repository_tree_is_valid():
    import check_terraform_structure as module

    found, roots, modules = module.check()
    assert found == [] and (roots, modules) == (3, 14)


def test_evaluation_storage_has_one_blob_grant_and_no_other_role():
    import re

    root = Path(__file__).resolve().parents[2] / "infra/terraform"
    app = (root / "app_environment/evaluation.tf").read_text(encoding="utf-8")
    storage = (root / "modules/evaluation-storage/main.tf").read_text(encoding="utf-8")
    assert re.findall(r'^(?:resource|module) "([^"]+)"', app, re.MULTILINE) == [
        "evaluation_storage",
        "evaluation_endpoint",
        "azurerm_role_assignment",
    ]
    assert re.findall(r'^resource "([^"]+)" "([^"]+)"', storage, re.MULTILINE) == [
        ("azapi_resource", "account"),
        ("azapi_update_resource", "blobs"),
        ("azapi_resource", "container"),
    ]
    assert "managementPolicies" not in storage
    cosmos = (root / "modules/data-store/main.tf").read_text(encoding="utf-8")
    # Only the conversation-records role (feature 118) exists; data_roles alone names evaluation.
    definitions = r'^resource "azurerm_cosmosdb_sql_role_definition" "([^"]+)"'
    assert re.findall(definitions, cosmos, re.MULTILINE) == ["records"]
    grants = re.findall(
        r'^resource "azurerm_cosmosdb_sql_role_(?:definition|assignment)" "[^"]+" \{\n(.*?)^\}',
        cosmos,
        re.MULTILINE | re.DOTALL,
    )
    assert len(grants) == 3 and not any("evaluation" in grant for grant in grants)


def test_only_the_console_gets_the_evaluation_storage_and_waits_for_it():
    app = Path(__file__).resolve().parents[2] / "infra/terraform/app_environment"
    roles = (app / "data_store.tf").read_text(encoding="utf-8").partition("data_roles")[2]
    runtime, _, management = roles.partition("management = {")
    assert "evaluation" not in runtime
    names = '["evaluation-control", "evaluation-records", "evaluation-audit"]'
    assert management.count(f"local.evaluation_enabled ? {names} : []") == 1

    apps = (app / "container_apps.tf").read_text(encoding="utf-8")
    runtime, _, management = apps.partition('module "management_app" {')
    assert "evaluation" not in runtime
    waits = management.partition("depends_on = [")[2].partition("]")[0]
    for dependency in (
        "module.data_store,",
        "module.data_store_endpoint,",
        "module.evaluation_endpoint,",
        "azurerm_role_assignment.evaluation,",
    ):
        assert dependency in waits


def test_only_the_console_gets_the_notifications_container():
    app = Path(__file__).resolve().parents[2] / "infra/terraform/app_environment"
    roles = (app / "data_store.tf").read_text(encoding="utf-8").partition("data_roles")[2]
    runtime, _, management = roles.partition("management = {")
    assert '"call-sessions"' in runtime and '"notifications"' not in runtime
    assert management.count('data_store.notifications_enabled ? ["notifications"] : []') == 1
    assert management.count('"notifications"') == 1


def test_the_monitoring_module_alerts_on_handover_failures():
    # Feature 007, FR-019: the query of the observability contract, alerting when Count > 0.
    import re

    root = Path(__file__).resolve().parents[3]
    main = (root / "code/infra/terraform/modules/monitoring/main.tf").read_text(encoding="utf-8")
    block = re.search(
        r'handover-failures = \{\s*query\s*=\s*"(?P<query>[^\n]*)"\s*threshold\s*=\s*(?P<at>\S+)',
        main,
    )
    assert block is not None and block["at"] == "0"
    contract = (
        root / "specs/007-shared-conversation-history/contracts/observability.md"
    ).read_text(encoding="utf-8")
    expected = re.search(r"## Alert: handover failures.*?```kusto\n(.*?)```", contract, re.S)
    assert expected is not None

    def normal(query: str) -> str:
        return " ".join(query.replace('"', "'").split())

    assert normal(block["query"]) == normal(expected[1])
