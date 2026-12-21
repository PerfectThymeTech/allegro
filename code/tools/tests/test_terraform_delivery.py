"""Offline contracts for protected, exact-plan Terraform delivery."""

import json
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def delivery_case(monkeypatch, tmp_path):
    import shutil

    monkeypatch.syspath_prepend(str(SCRIPTS))
    import terraform_delivery

    source = terraform_delivery.ENVIRONMENTS / "int"
    folder = tmp_path / "dev"
    shutil.copytree(source, folder)
    (folder / "int.tfvars.json").rename(folder / "dev.tfvars.json")
    document = json.loads((folder / "dev.tfvars.json").read_text())
    document["environment"]["name"] = "dev"
    document["app_environment"].pop("recordings", None)
    document["app_environment"].pop("evaluation")
    (folder / "dev.tfvars.json").write_text(json.dumps(document))
    for stack in ("state", "bootstrap", "app_environment"):
        path = folder / f"{stack}.azurerm.tfbackend.json"
        content = json.loads(path.read_text())
        content["key"] = f"dev/{stack}.tfstate"
        path.write_text(json.dumps(content))
    backend = json.loads((folder / "app_environment.azurerm.tfbackend.json").read_text())
    return terraform_delivery, tmp_path, backend, document["environment"]


def test_delivery_inputs_bind_environment_backend_and_plan_storage(delivery_case):
    module, directory, backend, variables = delivery_case
    inputs = module.load_inputs("dev", "app_environment", "tfplans", directory=directory)
    assert inputs.root == module.BASE / "app_environment"
    assert inputs.backend == backend
    assert inputs.variables["environment"] == variables
    assert inputs.plan_container == "tfplans"
    assert len(inputs.fingerprint) == 64


def test_commands_resolve_the_executable_on_path(delivery_case, monkeypatch, tmp_path):
    import subprocess

    module, _directory, _backend, _variables = delivery_case
    # On Windows the Azure CLI is az.cmd, which subprocess cannot start by its bare name.
    seen = []
    monkeypatch.setattr(module.shutil, "which", lambda name, **_: "C:/tools/az.cmd")

    def run(command, **_):
        seen.append(command)
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setattr(module.subprocess, "run", run)
    module.run_command(["az", "account", "show"], directory=tmp_path, values={}, timeout=5)
    assert seen == [["C:/tools/az.cmd", "account", "show"]]


@pytest.mark.parametrize("environment,stack", [("../prod", "app_environment"), ("dev", "destroy")])
def test_delivery_rejects_untrusted_environment_or_root(delivery_case, environment, stack):
    module, directory, _backend, _variables = delivery_case
    with pytest.raises(ValueError, match="terraform_delivery_inputs_invalid"):
        module.load_inputs(environment, stack, "tfplans", directory=directory)


def test_delivery_rejects_backend_credentials_and_wrong_state_binding(delivery_case):
    module, directory, backend, _variables = delivery_case
    path = directory / "dev" / "app_environment.azurerm.tfbackend.json"
    backend["access_" + "key"] = "synthetic-not-a-credential"
    path.write_text(json.dumps(backend))
    with pytest.raises(ValueError, match="terraform_delivery_inputs_invalid"):
        module.load_inputs("dev", "app_environment", "tfplans", directory=directory)
    del backend["access_" + "key"]
    for malformed in (
        "../prod/app_environment.tfstate",
        "platform.txt",
        "a b/app_environment.tfstate",
        7,
    ):
        backend["key"] = malformed
        path.write_text(json.dumps(backend))
        with pytest.raises(ValueError, match="terraform_delivery_inputs_invalid"):
            module.load_inputs("dev", "app_environment", "tfplans", directory=directory)


@pytest.mark.parametrize("stage", ["dev", "tst", "prd"])
def test_any_environment_name_works_and_the_state_key_comes_from_the_backend_file(
    delivery_case, stage
):
    module, directory, backend, _variables = delivery_case
    if stage != "dev":
        (directory / "dev").rename(directory / stage)
        (directory / stage / "dev.tfvars.json").rename(directory / stage / f"{stage}.tfvars.json")
        document = json.loads((directory / stage / f"{stage}.tfvars.json").read_text())
        document["environment"]["name"] = stage
        (directory / stage / f"{stage}.tfvars.json").write_text(json.dumps(document))
    backend["key"] = f"{stage}/app_environment.tfstate"
    (directory / stage / "app_environment.azurerm.tfbackend.json").write_text(json.dumps(backend))
    for other in ("state", "bootstrap"):
        other_path = directory / stage / f"{other}.azurerm.tfbackend.json"
        content = json.loads(other_path.read_text())
        content["key"] = f"{stage}/{other}.tfstate"
        other_path.write_text(json.dumps(content))
    inputs = module.load_inputs(stage, "app_environment", "tfplans", directory=directory)
    assert inputs.environment == stage and inputs.backend["key"] == backend["key"]


def test_each_root_receives_only_the_environment_and_its_own_object(delivery_case):
    module, directory, _backend, _variables = delivery_case
    expected = {
        "state": {"environment", "state"},
        "bootstrap": {"environment", "bootstrap"},
        "app_environment": {"environment", "state", "app_environment"},
    }
    for stack, keys in expected.items():
        inputs = module.load_inputs("dev", stack, "tfplans", directory=directory)
        assert set(inputs.variables) == keys
    app = module.load_inputs("dev", "app_environment", "tfplans", directory=directory)
    assert set(app.variables["state"]) == {"resource_group_name", "storage_account_name"}
    assert "evaluation" not in app.variables["app_environment"]


def test_invalid_environment_files_stop_the_delivery_before_any_command(delivery_case):
    module, directory, _backend, _variables = delivery_case
    path = directory / "dev" / "dev.tfvars.json"
    document = json.loads(path.read_text())
    del document["state"]
    path.write_text(json.dumps(document))
    with pytest.raises(ValueError, match="terraform_delivery_inputs_invalid"):
        module.load_inputs("dev", "bootstrap", "tfplans", directory=directory)


def test_a_missing_backend_file_refuses_to_fall_back_to_local_state(delivery_case):
    module, directory, _backend, _variables = delivery_case
    (directory / "dev" / "bootstrap.azurerm.tfbackend.json").unlink()
    with pytest.raises(ValueError, match="terraform_delivery_inputs_invalid"):
        module.load_inputs("dev", "bootstrap", "tfplans", directory=directory)


def test_the_sign_in_secret_reaches_only_the_app_environment_root(delivery_case):
    module, _directory, _backend, _variables = delivery_case
    values = {
        "TF_VAR_management_signin_secret": "synthetic-value",  # pragma: allowlist secret
        "PATH": "x",
    }
    assert "TF_VAR_management_signin_secret" in module.delivery_environment(
        values, "app_environment"
    )
    for stack in ("state", "bootstrap", ""):
        assert "TF_VAR_management_signin_secret" not in module.delivery_environment(values, stack)


def test_saved_plan_is_bound_to_commit_run_inputs_and_bytes(delivery_case):
    import hashlib

    module, directory, _backend, _variables = delivery_case
    inputs = module.load_inputs("dev", "app_environment", "tfplans", directory=directory)
    content = b"synthetic-private-plan"
    digest = hashlib.sha256(content).hexdigest()
    binding = {"source_sha": "a" * 40, "run_id": "123", "run_attempt": "1"}
    manifest = module.plan_manifest(inputs, binding, digest, now=1000)
    module.verify_plan(inputs, binding, manifest, content, digest, now=1001)
    with pytest.raises(ValueError, match="terraform_plan_binding_invalid"):
        module.verify_plan(inputs, binding, manifest, content + b"changed", digest, now=1001)
    with pytest.raises(ValueError, match="terraform_plan_binding_invalid"):
        module.verify_plan(
            inputs, {**binding, "source_sha": "b" * 40}, manifest, content, digest, now=1001
        )
    with pytest.raises(ValueError, match="terraform_plan_binding_invalid"):
        module.verify_plan(inputs, binding, manifest, content, digest, now=1000 + 86401)


def test_delivery_refuses_local_pr_and_missing_oidc_context(delivery_case):
    module, directory, _backend, _variables = delivery_case
    inputs = module.load_inputs("dev", "app_environment", "tfplans", directory=directory)
    for values in ({}, {"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "pull_request"}):
        with pytest.raises(ValueError, match="terraform_delivery_context_invalid"):
            module.require_context(inputs, "apply", values)


def test_delivery_blocks_destructive_plans_without_weakening_checks(delivery_case):
    module, _directory, _backend, _variables = delivery_case
    assert module.plan_changes({"resource_changes": [{"change": {"actions": ["create"]}}]}) == 1
    assert module.plan_changes({"resource_changes": [{"change": {"actions": ["no-op"]}}]}) == 0
    with pytest.raises(ValueError, match="terraform_destructive_plan_blocked"):
        module.plan_changes({"resource_changes": [{"change": {"actions": ["delete", "create"]}}]})


def test_only_the_text_model_deployment_may_be_replaced(delivery_case):
    module, _directory, _backend, _variables = delivery_case
    text = "module.model_access.azurerm_cognitive_deployment.text"
    for actions in (["delete", "create"], ["create", "delete"]):
        change = {"address": text, "change": {"actions": actions}}
        assert module.plan_changes({"resource_changes": [change]}) == 1
    for address, actions in (
        (text, ["delete"]),
        ("module.model_access.azurerm_cognitive_deployment.live", ["delete", "create"]),
        ("module.data_store.azurerm_cosmosdb_account.this", ["delete", "create"]),
        ("azapi_resource.recordings[0]", ["create", "delete"]),
        ("azapi_resource.recording_container[0]", ["delete", "create"]),
        ("azapi_resource.recording_policy[0]", ["delete"]),
    ):
        change = {"address": address, "change": {"actions": actions}}
        with pytest.raises(ValueError, match="terraform_destructive_plan_blocked"):
            module.plan_changes({"resource_changes": [change]})


def test_a_failure_names_only_the_fixed_code(delivery_case, capsys, monkeypatch):
    module, _directory, _backend, _variables = delivery_case
    arguments = ["--environment", "dev", "--plan-container", "tfplans", "--root"]
    assert module.main([*arguments, "unknown"]) == 2
    assert json.loads(capsys.readouterr().out)["reason"] == "terraform_delivery_arguments_invalid"

    def leak(*positional, **keywords):
        raise ValueError("Expecting value: synthetic-private-output")

    monkeypatch.setattr(module, "load_inputs", leak)
    assert module.main([*arguments, "app_environment"]) == 2
    output = capsys.readouterr().out
    assert json.loads(output)["reason"] == "unclassified"
    assert "synthetic-private-output" not in output


@pytest.fixture
def execution_case(delivery_case, monkeypatch):
    import subprocess

    module, directory, _backend, variables = delivery_case
    inputs = module.load_inputs("dev", "app_environment", "tfplans", directory=directory)
    values = {
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REPOSITORY": "marvinbuss/caller-ai",
        "GITHUB_REPOSITORY_ID": "1430241032",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": "a" * 40,
        "GITHUB_RUN_ID": "123",
        "GITHUB_RUN_ATTEMPT": "1",
        "TF_DEPLOYMENT_ENVIRONMENT": "dev",
        "ACTIONS_ID_TOKEN_REQUEST_URL": "https://token.actions.githubusercontent.com/fixture",
        "ACTIONS_ID_TOKEN_REQUEST_TOKEN": "synthetic-request-token",
        "GITHUB_TOKEN": "synthetic-github-token",
        **{
            "ARM_" + key.upper(): variables[key]
            for key in ("subscription_id", "tenant_id", "client_id")
        },
    }
    commands, blobs = [], {}
    monkeypatch.setattr(module, "require_toolchain", lambda: Path("terraform"))

    def execute(command, *, directory, values, timeout):
        commands.append(command)
        output = ""
        code = 0
        if command[:3] == ["git", "rev-parse", "HEAD"]:
            output = "a" * 40
        elif command[:4] == ["az", "storage", "account", "show"]:
            output = json.dumps(
                {
                    "publicNetworkAccess": "Enabled",
                    "allowSharedKeyAccess": False,
                    "allowBlobPublicAccess": False,
                    "enableHttpsTrafficOnly": True,
                    "minimumTlsVersion": "TLS1_2",
                    "encryption": {"services": {"blob": {"enabled": True}}},
                }
            )
        elif command[:4] == ["az", "storage", "container", "show"]:
            output = json.dumps({"properties": {"publicAccess": None}})
        elif command[0] == "terraform" and command[1] == "plan":
            path = next(
                value.removeprefix("-out=") for value in command if value.startswith("-out=")
            )
            Path(path).write_bytes(b"synthetic-private-plan")
            code = 2
        elif command[0] == "terraform" and command[1] == "output":
            output = json.dumps({"environment": "dev"})
        elif command[0] == "terraform" and command[1] == "show":
            output = (
                json.dumps({"resource_changes": [{"change": {"actions": ["create"]}}]})
                if "-json" in command
                else "synthetic-private-review"
            )
        elif command[:4] == ["az", "storage", "blob", "upload"]:
            assert command[command.index("--auth-mode") + 1] == "login"
            assert command[command.index("--overwrite") + 1] == "false"
            name = command[command.index("--name") + 1]
            assert name not in blobs
            blobs[name] = Path(command[command.index("--file") + 1]).read_bytes()
        elif command[:4] == ["az", "storage", "blob", "download"]:
            name = command[command.index("--name") + 1]
            Path(command[command.index("--file") + 1]).write_bytes(blobs[name])
        return subprocess.CompletedProcess(command, code, stdout=output, stderr="")

    return module, inputs, values, commands, blobs, execute


def test_delivery_applies_only_the_saved_checksum_bound_plan(execution_case):
    module, inputs, values, commands, blobs, execute = execution_case
    plan = module.deliver(
        inputs, "plan", values=values, runner=execute, protection_checker=lambda *args: None
    )
    assert plan["changes"] == 1 and len(plan["plan_sha256"]) == 64
    result = module.deliver(
        inputs,
        "apply",
        expected_digest=plan["plan_sha256"],
        values=values,
        runner=execute,
        protection_checker=lambda *args: None,
    )
    assert result["result"] == "terraform_plan_applied"
    apply = next(command for command in commands if command[:2] == ["terraform", "apply"])
    assert apply[-1].endswith("plan.tfplan")
    assert not any(value.startswith("-var") for value in apply)
    assert len(blobs) == 3


@pytest.fixture
def evaluation_case(execution_case, monkeypatch, request):
    import hashlib
    from dataclasses import replace

    from synthetic_evidence import sizing_fingerprint
    from synthetic_fixtures import RUN_CONTROL_SHA, fixed_clock, synthetic_environment

    module, inputs, values, commands, _, execute = execution_case
    env = inputs.variables["environment"]
    env["name"] = values["TF_DEPLOYMENT_ENVIRONMENT"] = "int"
    values["GITHUB_REPOSITORY"] = "PerfectThymeTech/allegro"
    values["GITHUB_SHA"] = RUN_CONTROL_SHA
    values["GITHUB_REPOSITORY_OWNER_ID"] = "101"
    values["GITHUB_ACTOR_ID"] = "102"
    values["RUNNER_ENVIRONMENT"] = "github-hosted"
    values["GITHUB_WORKFLOW_REF"] = (
        "PerfectThymeTech/allegro/.github/workflows/terraform-app-environment.yml@refs/heads/main"
    )
    inputs = replace(inputs, environment="int")
    app = inputs.variables["app_environment"]
    record = synthetic_environment()
    fixture = SCRIPTS.parent / "synthetic_evaluation/fixture.json"
    record["release"].update(
        profile="smoke",
        fixture_hash=hashlib.sha256(fixture.read_bytes()).hexdigest(),
        expected_counts={"cases": 1, "checks": 3},
        expected_calls={"model": 1, "detection": 1, "pii": 1},
    )
    record["sizing"]["schedule"]["model_calls"] = 1
    record["evidence"][0]["value_or_ref"]["subscription_id"] = env["subscription_id"]
    record["sizing"]["fingerprint"] = sizing_fingerprint(record, env["subscription_id"])
    app["synthetic_evaluation"] = record
    control = {
        "digest": "sha256:" + "c" * 64,
        "source_sha": "d" * 40,
        "owner_id": "101",
        "api_client_id": "00000000-0000-4000-8000-000000000040",
        "reviewers": [103],
    }
    app["synthetic_controller"] = control
    address = 'azurerm_cognitive_account.synthetic["model"]'
    change = {"actions": ["create"], "after": {"name": "fixture-model"}}
    document = {"resource_changes": [{"address": address, "change": change}]}
    proof = {
        "release": record["release"].copy(),
        "controller_digest": control["digest"],
        "controller_sha": control["source_sha"],
        "run_control_sha": RUN_CONTROL_SHA,
        "controller_author": 104,
        "controller_reviewer": 103,
        "reviewed_configuration": inputs.fingerprint,
        "reviewed_permissions": True,
        "reviewed_exposure": True,
    }
    status = {
        "frozen": True,
        "idle": True,
        "resources": {},
        "consumers": 0,
        "release": record["release"].copy(),
        "names": record["names"],
    }
    reviews = []
    if getattr(request, "param", None) != "http":
        monkeypatch.setattr(module, "evaluation_publication", lambda *args: proof, raising=False)
        monkeypatch.setattr(module, "evaluation_reviews", lambda *args: reviews, raising=False)
    freeze = module.evaluation_freeze

    def maintenance(*args, **kwargs):
        return freeze(*args, **kwargs) if "applied_state" in kwargs else status

    monkeypatch.setattr(module, "evaluation_freeze", maintenance)
    monkeypatch.setattr(module, "utc_today", lambda: fixed_clock().date(), raising=False)

    def runner(command, **kwargs):
        result = execute(command, **kwargs)
        if command == ["git", "rev-parse", "HEAD"]:
            result.stdout = RUN_CONTROL_SHA
        if (
            command[:2] == ["terraform", "plan"]
            and app["synthetic_evaluation"]["mode"] == "enabled"
        ):
            path = next(arg.split("=", 1)[1] for arg in command if arg.startswith("-var-file="))
            deployed = json.loads(Path(path).read_text())["app_environment"]["synthetic_controller"]
            deliver.planned_revision = deployed["run_control_sha"]
            assert "run_control_sha" not in control
        if command[:3] == ["terraform", "show", "-json"]:
            result.stdout = json.dumps(document)
        if command[:3] == ["az", "account", "get-access-token"]:
            result.stdout = "fixture"
        if command[:4] == ["az", "monitor", "action-group", "show"]:
            result.stdout = json.dumps(deliver.action_group)
        return result

    def deliver(operation="plan", digest="", *, approve=True, preflight=False, destroy=False):
        if approve:
            revision = (
                f" run-control {RUN_CONTROL_SHA}"
                if app["synthetic_evaluation"]["mode"] == "enabled"
                else ""
            )
            reviews.append(
                {
                    "state": "approved",
                    "user": {"id": 103, "type": "User"},
                    "environments": [{"name": "int"}],
                    "comment": (
                        f"synthetic-{operation} {inputs.fingerprint}{revision} {digest}".strip()
                    ),
                }
            )
        if preflight:
            return module.evaluation_guard(
                inputs, values, operation, digest, runner, "terraform", destroy
            )
        return module.deliver(
            inputs,
            operation,
            expected_digest=digest,
            destroy=destroy,
            values=values,
            runner=runner,
            protection_checker=lambda *args: None,
        )

    return module, deliver, commands, record, proof, status, document, app


@pytest.mark.parametrize("operation", ["plan", "apply"])
@pytest.mark.parametrize(
    "fault",
    [
        "stale",
        "release",
        "digest",
        "code",
        "publisher_as_dispatch",
        "missing_dispatch",
        "self_review",
        "permissions",
        "exposure",
        "active",
        "not_frozen",
        "unreviewed",
        "drift",
        "mixed_output",
        "wrong_resource",
    ],
)
def test_evaluation_guard_rechecks_before_each_operation(
    evaluation_case, monkeypatch, operation, fault
):
    from synthetic_fixtures import fixed_clock

    module, deliver, commands, record, proof, status, document, app = evaluation_case
    digest = deliver()["plan_sha256"] if operation == "apply" else ""
    commands.clear()
    if fault == "stale":
        monkeypatch.setattr(module, "utc_today", lambda: fixed_clock(31 * 86400).date())
    elif fault == "release":
        proof["release"]["source_sha"] = "e" * 40
    elif fault == "digest":
        proof["controller_digest"] = record["release"]["digest"]
    elif fault == "code":
        proof.pop("controller_sha")
    elif fault == "publisher_as_dispatch":
        proof["run_control_sha"] = record["release"]["control_sha"]
    elif fault == "missing_dispatch":
        proof.pop("run_control_sha")
    elif fault == "self_review":
        proof["controller_author"] = proof["controller_reviewer"]
    elif fault in ("permissions", "exposure"):
        proof.pop(f"reviewed_{fault}")
    elif fault == "active":
        status["idle"] = False
    elif fault == "not_frozen":
        status["frozen"] = False
    elif fault == "drift":
        document["resource_changes"][0]["address"] = "module.runtime_app.azurerm_container_app.this"
    elif fault == "mixed_output":
        document["output_changes"] = {"environment_manifest": {"actions": ["update"]}}
    elif fault == "wrong_resource":
        document["resource_changes"][0]["change"]["after"]["name"] = app["model"]["account_name"]
    with pytest.raises(ValueError, match="synthetic"):
        deliver(operation, digest, approve=fault != "unreviewed")
    assert not any(c[:2] == ["terraform", "apply"] for c in commands)
    if fault not in {"drift", "mixed_output", "wrong_resource"}:
        assert not any(c[:2] == ["terraform", "plan"] for c in commands)


@pytest.mark.parametrize("operation", ["plan", "apply"])
def test_joint_cost_floor_at_both_delivery_gates(evaluation_case, execution_case, operation):
    from dataclasses import replace

    from synthetic_evidence import sizing_fingerprint

    module, deliver, commands, record, proof, *_ = evaluation_case
    digest = deliver()["plan_sha256"] if operation == "apply" else ""
    commands.clear()
    # One smoke case costs 0.06, the application backlog 0.12, and fixed costs 0.20.
    record["sizing"]["cost_controls"]["planned_run"] = 0.379999
    subscription = record["evidence"][0]["value_or_ref"]["subscription_id"]
    record["sizing"]["fingerprint"] = sizing_fingerprint(record, subscription)
    proof["reviewed_configuration"] = replace(execution_case[1], environment="int").fingerprint
    with pytest.raises(module.EvidenceError) as error:
        deliver(operation, digest, preflight=True)
    assert [finding["field"] for finding in error.value.findings] == [
        "sizing.cost_controls.planned_run"
    ]
    assert not commands


@pytest.mark.parametrize("boundary", ["expiry", "day_31"])
def test_evidence_rollover_during_apply_preflight(
    evaluation_case, execution_case, monkeypatch, boundary
):
    from dataclasses import replace

    from synthetic_evidence import sizing_fingerprint
    from synthetic_fixtures import fixed_clock

    module, deliver, commands, record, proof, *_ = evaluation_case
    model = record["evidence"][0]
    subscription = model["value_or_ref"]["subscription_id"]
    day = 0 if boundary == "expiry" else 29
    today = fixed_clock(day * 86400).date()
    if boundary == "expiry":
        model["expiry"] = today.isoformat()
        record["sizing"]["fingerprint"] = sizing_fingerprint(record, subscription)
        proof["reviewed_configuration"] = replace(execution_case[1], environment="int").fingerprint
    monkeypatch.setattr(module, "utc_today", lambda: today)
    plan = deliver()["plan_sha256"]
    commands.clear()
    freeze = module.evaluation_freeze

    def cross_midnight(*args, **kwargs):
        nonlocal today
        today = fixed_clock((day + 1) * 86400).date()
        return freeze(*args, **kwargs)

    monkeypatch.setattr(module, "evaluation_freeze", cross_midnight)
    with pytest.raises(module.EvidenceError) as denied:
        deliver("apply", plan)
    expected = (
        {"field": "evidence.model.expiry", "problem": "expired"}
        if boundary == "expiry"
        else {"field": "sizing.prices.observed", "problem": "not_current"}
    )
    assert expected in denied.value.findings
    assert any(c[:3] == ["terraform", "show", "-json"] for c in commands)
    assert not any(c[:2] == ["terraform", "apply"] for c in commands)


@pytest.mark.parametrize("operation", ["plan", "apply"])
@pytest.mark.parametrize(
    "input_kind", ["model", "language", "handling", "network_identity", "price", "source"]
)
def test_sizing_cannot_predate_rebound_inputs(
    evaluation_case, execution_case, operation, input_kind
):
    from dataclasses import replace

    from synthetic_evidence import sizing_fingerprint
    from synthetic_fixtures import fixed_clock

    module, deliver, commands, record, *_ = evaluation_case
    plan = deliver()["plan_sha256"] if operation == "apply" else ""
    commands.clear()
    sizing = record["sizing"]
    items = {item["category"]: item for item in record["evidence"]}
    items["price"] = sizing["prices"]
    items["source"] = sizing["workloads"]["ci"]["sources"][0]
    for item in items.values():
        item["observed"] = fixed_clock(-86400).date().isoformat()
    items[input_kind]["observed"] = fixed_clock().date().isoformat()
    subscription = items["model"]["value_or_ref"]["subscription_id"]
    sizing["fingerprint"] = sizing_fingerprint(record, subscription)
    if operation == "apply":
        # Model a saved plan that already carries the new fingerprint, not a stale manifest.
        _, inputs, _, _, blobs, _ = execution_case
        name = next(key for key in blobs if key.endswith("manifest.json"))
        manifest = json.loads(blobs[name])
        manifest["configuration_sha256"] = replace(inputs, environment="int").fingerprint
        blobs[name] = json.dumps(manifest).encode()
    with pytest.raises(module.EvidenceError) as denied:
        deliver(operation, plan)
    assert denied.value.findings == [
        {"field": "evidence.sizing.observed", "problem": "predates_inputs"}
    ]
    assert not any(c[:2] == ["terraform", operation] for c in commands)


@pytest.mark.parametrize("operation", ["plan", "apply"])
@pytest.mark.parametrize("fault", ["fixture", "counts", "schedule", "payload", "exact"])
def test_verified_smoke_must_fit_before_provisioning(
    evaluation_case, execution_case, operation, fault, monkeypatch
):
    from dataclasses import replace

    from synthetic_evidence import sizing_fingerprint

    monkeypatch.syspath_prepend(str(SCRIPTS.parent))
    from synthetic_evaluation import worker

    module, deliver, commands, record, proof, *_ = evaluation_case
    plan = deliver()["plan_sha256"] if operation == "apply" else ""
    commands.clear()
    _, inputs, _, _, blobs, _ = execution_case
    sizing = record["sizing"]
    if fault == "fixture":
        record["release"]["fixture_hash"] = "e" * 64
        expected = {"release.fixture_hash"}
    elif fault == "counts":
        record["release"]["expected_counts"] = {"cases": 2, "checks": 6}
        expected = {"release.expected_counts"}
    elif fault == "schedule":
        sizing["schedule"]["model_calls"] = 2
        expected = {"sizing.schedule.model_calls"}
    else:
        bodies = worker.payloads()
        shortfall = int(fault == "payload")
        maxima = sizing["workloads"]["ci"]["maxima"]
        maxima.update(
            input_tokens=len(worker.encoded(bodies["model"])) + 64 - shortfall,
            output_tokens=bodies["model"]["max_completion_tokens"] - shortfall,
            request_bytes=max(len(worker.encoded(body)) for body in bodies.values()) - shortfall,
            document_chars=len(bodies["pii"]["analysisInput"]["documents"][0]["text"]) - shortfall,
        )
        maxima["context_tokens"] = maxima["input_tokens"] + maxima["output_tokens"]
        sizing["workloads"]["ci"]["k"] = maxima["context_tokens"]
        expected = {"sizing.workloads.ci.k"} | {
            f"sizing.workloads.ci.maxima.{key}"
            for key in (
                "input_tokens",
                "output_tokens",
                "context_tokens",
                "document_chars",
                "request_bytes",
            )
        }
    sizing["fingerprint"] = sizing_fingerprint(
        record, inputs.variables["environment"]["subscription_id"]
    )
    proof.update(
        release=record["release"].copy(),
        reviewed_configuration=replace(inputs, environment="int").fingerprint,
    )
    if operation == "apply":
        name = next(key for key in blobs if key.endswith("manifest.json"))
        manifest = json.loads(blobs[name])
        manifest["configuration_sha256"] = proof["reviewed_configuration"]
        blobs[name] = json.dumps(manifest).encode()
    monkeypatch.setattr(worker, "payloads", lambda: pytest.fail("privileged worker import"))
    if fault == "exact":
        deliver(operation, plan)
        assert any(c[:2] == ["terraform", operation] for c in commands)
        return
    with pytest.raises(module.EvidenceError) as denied:
        deliver(operation, plan)
    assert {item["field"] for item in denied.value.findings} == expected
    assert not any(c[:2] == ["terraform", operation] for c in commands)


@pytest.mark.parametrize("operation", ["plan", "apply"])
@pytest.mark.parametrize("fault", ["suite", "profile", "missing", "fixture", "counts", "calls"])
def test_delivery_admits_only_the_reviewed_smoke_profile(
    evaluation_case, execution_case, operation, fault
):
    from dataclasses import replace

    from synthetic_evidence import sizing_fingerprint
    from synthetic_fixtures import REFUSED, substituted_release

    module, deliver, commands, record, proof, *_ = evaluation_case
    plan = deliver()["plan_sha256"] if operation == "apply" else ""
    commands.clear()
    _, inputs, _, _, blobs, _ = execution_case
    record["release"] = substituted_release(fault)
    # Even a schedule sized for the substitute cannot make it admissible.
    record["sizing"]["schedule"]["model_calls"] = record["release"]["expected_calls"]["model"]
    record["sizing"]["fingerprint"] = sizing_fingerprint(
        record, inputs.variables["environment"]["subscription_id"]
    )
    proof.update(
        release=record["release"].copy(),
        reviewed_configuration=replace(inputs, environment="int").fingerprint,
    )
    if operation == "apply":
        name = next(key for key in blobs if key.endswith("manifest.json"))
        manifest = json.loads(blobs[name])
        manifest["configuration_sha256"] = proof["reviewed_configuration"]
        blobs[name] = json.dumps(manifest).encode()
    with pytest.raises(module.EvidenceError) as denied:
        deliver(operation, plan)
    assert REFUSED[fault] in {item["field"] for item in denied.value.findings}
    assert not any(c[:2] == ["terraform", operation] for c in commands)


@pytest.mark.parametrize("operation", ["plan", "apply"])
@pytest.mark.parametrize("fault", ["proof", "suite", "fixture", "source_sha", "digest"])
def test_delivery_refuses_a_proof_for_another_release(
    evaluation_case, monkeypatch, operation, fault
):
    from synthetic_fixtures import substituted_release

    module, deliver, commands, _, proof, *_ = evaluation_case
    plan = deliver()["plan_sha256"] if operation == "apply" else ""
    commands.clear()
    if fault == "proof":
        monkeypatch.setattr(module, "evaluation_publication", lambda *args: {})
    else:
        proof["release"] = substituted_release(fault)
    # The guard masks the release mismatch, like any other private refusal.
    with pytest.raises(ValueError, match="synthetic_delivery_denied"):
        deliver(operation, plan)
    assert not any(c[:2] == ["terraform", operation] for c in commands)


def test_evaluation_delivery_binds_plan_and_never_activates(evaluation_case):
    from synthetic_fixtures import RUN_CONTROL_SHA

    _, deliver, commands, _, _, _, _, _ = evaluation_case
    digest = deliver()["plan_sha256"]
    assert deliver.planned_revision == RUN_CONTROL_SHA
    with pytest.raises(ValueError):
        deliver("apply", "0" * 64)
    assert deliver("apply", digest)["result"] == "terraform_plan_applied"
    assert sum(c[:2] == ["terraform", "apply"] for c in commands) == 1
    assert not any("unfreeze" in str(c) for c in commands)


@pytest.fixture
def preservation_case(evaluation_case, execution_case, monkeypatch):
    import synthetic_plan

    module, deliver, commands, record, promotion, status, document, app = evaluation_case
    blobs = execution_case[4]
    names = record["names"]
    owned = synthetic_plan.owned_names(names)
    inventory = {address: f"/fixture/{index}" for index, address in enumerate(owned)}
    status.update(resources=inventory, sizing_fingerprint=record["sizing"]["fingerprint"])
    resources = {addr: {"id": inventory[addr], "name": name} for addr, name in owned.items()}
    for address, image in (
        (synthetic_plan.JOB, record["release"]["image"] + "@" + record["release"]["digest"]),
        (
            synthetic_plan.CONTROLLER,
            "ghcr.io/perfectthymetech/allegro/synthetic-control@"
            + app["synthetic_controller"]["digest"],
        ),
    ):
        resources[address]["template"] = [{"container": [{"image": image}]}]
    controller = resources[synthetic_plan.CONTROLLER]["template"][0]["container"][0]
    status.update(controller_image=controller["image"], run_control_sha="7" * 40)
    controller["env"] = [
        {"name": "ADMISSION", "value": "frozen"},
        {"name": "RELEASE", "value": json.dumps(record["release"])},
        {"name": "RUN_CONTROL_SHA", "value": status["run_control_sha"]},
    ]
    resources["module.foundation.azurerm_storage_account.this"] = {"id": "/foundation/store"}
    services = {
        "model_account_id": inventory['azurerm_cognitive_account.synthetic["model"]'],
        "language_account_id": inventory['azurerm_cognitive_account.synthetic["language"]'],
        "model_endpoint": f"https://{names['model']}.openai.azure.com",
        "language_endpoint": f"https://{names['language']}.cognitiveservices.azure.com",
        "deployment": "gpt-6-luna",
        "model_version": record["release"]["model_version"],
    }
    manifest = {}
    for name in ("runtime", "management"):
        image = app["container_apps"][name]["image"]
        image.pop("tag", None)
        image["digest"] = "sha256:" + "a" * 64
        manifest[name] = {"id": f"/app/{name}", "image": image["digest"]}
        resources[f"module.{name}_app.azurerm_container_app.this"] = {
            "id": manifest[name]["id"],
            "template": [{"container": [{"image": image["repository"] + "@" + image["digest"]}]}],
            "ingress": [{"external_enabled": False}],
        }
    outputs = {
        "evaluation_services": services,
        "environment_manifest": {"container_apps": manifest},
    }
    dependencies = {
        key: synthetic_plan.state_digest({"fixture": key})
        for key in (
            "environment",
            "network",
            "routing",
            "endpoints",
            "dns",
            "ingress",
            "storage",
            "monitoring",
            "alerts",
            "identities",
            "federation",
            "roles",
            "assignments",
            "inherited_access",
            "effective_access",
            "consumers",
        )
    }
    reviewed = {
        "lineage": "fixture-state",
        "serial": 7,
        "resources": resources,
        "outputs": outputs,
        "dependencies": dependencies,
        "release": deepcopy(record["release"]),
        "controller_digest": app["synthetic_controller"]["digest"],
        "sizing_fingerprint": status["sizing_fingerprint"],
        "root_data": {},
    }
    proof = {"reviewed": reviewed, "observed": deepcopy(reviewed)}
    reads = []

    @contextmanager
    def acquire(inputs, operation):
        reads.append(operation)
        now = module.time.time()
        yield {"observed_at": now, "valid_until": now + 30, **proof}

    def values(items, result):
        return {
            "root_module": {
                "resources": [
                    {"address": addr, "mode": "managed", "values": deepcopy(value)}
                    for addr, value in items.items()
                ]
            },
            "outputs": {k: {"value": deepcopy(v)} for k, v in result.items()},
        }

    def delta(before, after):
        return {
            "actions": ["no-op" if before == after else "update"],
            "before": deepcopy(before),
            "after": deepcopy(after),
            "after_unknown": {},
        }

    def prepare(*changed, source=True):
        if source:
            monkeypatch.setattr(module, "preservation_evidence", acquire, raising=False)
        planned = deepcopy(resources)
        result = deepcopy(outputs)
        for name in changed:
            image = app["container_apps"][name]["image"]
            image["digest"] = "sha256:" + "b" * 64
            item = planned[f"module.{name}_app.azurerm_container_app.this"]
            item["template"][0]["container"][0]["image"] = (
                image["repository"] + "@" + image["digest"]
            )
            result["environment_manifest"]["container_apps"][name]["image"] = image["digest"]
        configuration = replace(execution_case[1], environment="int").fingerprint
        promotion["reviewed_configuration"] = proof["configuration_sha256"] = configuration
        document.update(
            complete=True,
            errored=False,
            prior_state={"values": values(resources, outputs)},
            planned_values=values(planned, result),
            resource_changes=[
                {"address": addr, "mode": "managed", "change": delta(value, planned[addr])}
                for addr, value in resources.items()
            ],
            output_changes={k: delta(v, result[k]) for k, v in outputs.items()},
        )
        return deliver, commands, blobs, document, status, proof, promotion, reads

    return prepare


@pytest.mark.parametrize("address", ["data.terraform_remote_state.bootstrap", "data.other.app"])
def test_evaluation_lifecycle_read_requires_known_root_source(evaluation_case, address):
    _, deliver, commands, _, _, _, document, _ = evaluation_case
    document["resource_changes"].append(
        {"address": address, "mode": "data", "change": {"actions": ["read"], "after_unknown": {}}}
    )
    if address == "data.other.app":
        with pytest.raises(ValueError, match="synthetic_unowned_change"):
            deliver()
        assert not any(command[:2] == ["terraform", "apply"] for command in commands)
    else:
        assert deliver()["result"] == "terraform_plan_stored"


def test_preservation_rejects_matching_tag_even_in_a_noop(preservation_case, evaluation_case):
    _, _, _, _, _, _, _, app = evaluation_case
    image = app["container_apps"]["runtime"]["image"]
    image.pop("digest")
    image["tag"] = "sha-" + "a" * 40
    deliver, _, _, doc, _, proof, _, _ = preservation_case()
    address = "module.runtime_app.azurerm_container_app.this"
    tag = image["tag"]
    for snapshot in (proof["reviewed"], proof["observed"]):
        snapshot["resources"][address]["template"][0]["container"][0]["image"] = (
            image["repository"] + ":" + tag
        )
        snapshot["outputs"]["environment_manifest"]["container_apps"]["runtime"]["image"] = tag
    for view in (doc["prior_state"]["values"], doc["planned_values"]):
        resource = next(x for x in view["root_module"]["resources"] if x["address"] == address)
        resource["values"] = deepcopy(proof["reviewed"]["resources"][address])
        view["outputs"]["environment_manifest"]["value"]["container_apps"]["runtime"]["image"] = tag
    change = next(row["change"] for row in doc["resource_changes"] if row["address"] == address)
    for side in ("before", "after"):
        change[side] = deepcopy(proof["reviewed"]["resources"][address])
        doc["output_changes"]["environment_manifest"][side]["container_apps"]["runtime"][
            "image"
        ] = tag
    with pytest.raises(ValueError, match="synthetic_preservation_denied"):
        deliver()


@pytest.mark.parametrize("action", ["read", "no-op"])
@pytest.mark.parametrize("changed", [(), ("runtime",)])
def test_preservation_accepts_only_unchanged_root_data(preservation_case, changed, action):
    deliver, _, _, doc, _, proof, _, reads = preservation_case(*changed)
    for address in (
        "data.terraform_remote_state.bootstrap",
        "data.azurerm_resources.runtime_identity",
        "data.azurerm_user_assigned_identity.runtime",
    ):
        value = {"id": address}
        for snapshot in (proof["reviewed"], proof["observed"]):
            snapshot["root_data"][address] = value.copy()
        for view in (doc["prior_state"]["values"], doc["planned_values"]):
            view["root_module"]["resources"].append(
                {"address": address, "mode": "data", "values": value.copy()}
            )
        doc["resource_changes"].append(
            {
                "address": address,
                "mode": "data",
                "change": {
                    "actions": [action],
                    "before": value,
                    "after": value,
                    "after_unknown": {},
                },
            }
        )
    plan = deliver()
    assert plan["changes"] == 2 * len(changed)
    deliver("apply", plan["plan_sha256"])
    assert reads == ["plan", "apply"]


@pytest.mark.parametrize("substitution", ["prior", "planned"])
def test_preservation_rejects_root_data_not_in_authenticated_snapshot(
    preservation_case, substitution
):
    deliver, commands, _, doc, _, proof, _, reads = preservation_case()
    address = "data.terraform_remote_state.bootstrap"
    observed = {address: {"id": "fixture"}}
    proof["reviewed"]["root_data"] = observed
    proof["observed"]["root_data"] = observed
    row = {
        "address": address,
        "mode": "data",
        "change": {
            "actions": ["read"],
            "before": observed[address],
            "after": observed[address],
            "after_unknown": {},
        },
    }
    doc["resource_changes"].append(row)
    for view_name, view in (
        ("prior", doc["prior_state"]["values"]),
        ("planned", doc["planned_values"]),
    ):
        value = {"id": "substituted"} if view_name == substitution else observed[address].copy()
        view["root_module"]["resources"].append(
            {"address": address, "mode": "data", "values": value}
        )
    with pytest.raises(ValueError, match="synthetic_preservation"):
        deliver()
    assert not any(c[:2] == ["terraform", "apply"] for c in commands)


def _consistent_read(doc, address, value):
    """Show the same read in prior state, planned values and the change."""
    for view in (doc["prior_state"]["values"], doc["planned_values"]):
        rows = view["root_module"]["resources"]
        rows[:] = [row for row in rows if row["address"] != address]
        rows.append({"address": address, "mode": "data", "values": deepcopy(value)})
    doc["resource_changes"][:] = [r for r in doc["resource_changes"] if r["address"] != address]
    doc["resource_changes"].append(
        {
            "address": address,
            "mode": "data",
            "change": {
                "actions": ["read"],
                "before": deepcopy(value),
                "after": deepcopy(value),
                "after_unknown": {},
            },
        }
    )


@pytest.mark.parametrize("gate", ["plan", "apply"])
@pytest.mark.parametrize("reads", [False, True])
def test_preservation_requires_an_authenticated_root_data_map(
    preservation_case, evaluation_case, gate, reads
):
    import synthetic_plan

    app = evaluation_case[-1]
    deliver, commands, _, doc, _, proof, _, seen = preservation_case("runtime")
    address = "data.terraform_remote_state.bootstrap"
    if reads:
        _consistent_read(doc, address, {"id": "fixture"})
        for snapshot in (proof["reviewed"], proof["observed"]):
            snapshot["root_data"][address] = {"id": "fixture"}
    if gate == "apply":
        saved = deliver()["plan_sha256"]
    for snapshot in (proof["reviewed"], proof["observed"]):
        del snapshot["root_data"]
    # Omission is not proof of absence, even when every plan view agrees.
    with pytest.raises(ValueError, match="^synthetic_preservation_data$"):
        synthetic_plan.preservation_digest(doc, app, proof["reviewed"], proof["observed"])
    with pytest.raises(ValueError, match="synthetic_preservation_denied"):
        deliver() if gate == "plan" else deliver("apply", saved)
    assert seen == (["plan"] if gate == "plan" else ["plan", "apply"])
    assert not any(c[:2] == ["terraform", "apply"] for c in commands)


@pytest.mark.parametrize("gate", ["plan", "apply"])
@pytest.mark.parametrize("proof_of", ["other_value", "proven_empty"])
def test_preservation_rejects_a_consistent_root_data_substitution(
    preservation_case, gate, proof_of
):
    deliver, commands, _, doc, _, proof, _, seen = preservation_case("runtime")
    address = "data.terraform_remote_state.bootstrap"
    if proof_of == "other_value":
        for snapshot in (proof["reviewed"], proof["observed"]):
            snapshot["root_data"][address] = {"id": "fixture"}
    if gate == "apply":
        if proof_of == "other_value":
            _consistent_read(doc, address, {"id": "fixture"})
        saved = deliver()["plan_sha256"]
    # Prior state, planned values and the change agree with each other, not with the proof.
    _consistent_read(doc, address, {"id": "substituted"})
    with pytest.raises(ValueError, match="synthetic_preservation_denied"):
        deliver() if gate == "plan" else deliver("apply", saved)
    assert seen == (["plan"] if gate == "plan" else ["plan", "apply"])
    assert not any(c[:2] == ["terraform", "apply"] for c in commands)


@pytest.mark.parametrize(
    "fault", ["drift", "unknown", "write", "moved", "duplicate", "spoof", "changed_at_apply"]
)
def test_preservation_rejects_unsafe_data_reads(preservation_case, fault):
    deliver, commands, _, doc, _, proof, *_ = preservation_case()
    address = "data.terraform_remote_state.bootstrap"
    value = {"id": "fixture"}
    for snapshot in (proof["reviewed"], proof["observed"]):
        snapshot["root_data"][address] = value.copy()
    row = {
        "address": address,
        "mode": "data",
        "change": {"actions": ["read"], "before": value, "after": value, "after_unknown": {}},
    }
    for view in (doc["prior_state"]["values"], doc["planned_values"]):
        view["root_module"]["resources"].append(
            {"address": address, "mode": "data", "values": value.copy()}
        )
    doc["resource_changes"].append(row)
    if fault == "drift":
        doc["planned_values"]["root_module"]["resources"][-1]["values"]["id"] = "changed"
    elif fault == "unknown":
        row["change"]["after_unknown"] = {"id": True}
    elif fault == "write":
        row["change"]["actions"] = ["update"]
    elif fault == "moved":
        row["previous_address"] = "data.other"
    elif fault == "duplicate":
        doc["resource_changes"].append(row)
    elif fault == "spoof":
        row["address"] = doc["resource_changes"][0]["address"]
    elif fault == "changed_at_apply":
        saved = deliver()["plan_sha256"]
        value["id"] = "changed"
        for view in (doc["prior_state"]["values"], doc["planned_values"]):
            view["root_module"]["resources"][-1]["values"] = value.copy()
        with pytest.raises(ValueError, match="synthetic_preservation"):
            deliver("apply", saved)
        assert not any(c[:2] == ["terraform", "apply"] for c in commands)
        return
    with pytest.raises(ValueError, match="synthetic_preservation_denied"):
        deliver()
    assert not any(c[:2] == ["terraform", "apply"] for c in commands)


@pytest.mark.parametrize("changed", [(), ("runtime",), ("management",), ("runtime", "management")])
def test_preservation_rechecks_the_exact_reviewed_plan(preservation_case, changed):
    from synthetic_fixtures import RUN_CONTROL_SHA

    deliver, commands, blobs, _, status, proof, _, reads = preservation_case(*changed)
    plan = deliver()
    manifest = json.loads(next(v for k, v in blobs.items() if k.endswith("/manifest.json")))
    assert deliver.planned_revision == status["run_control_sha"] != RUN_CONTROL_SHA
    assert manifest["source_sha"] == RUN_CONTROL_SHA
    assert manifest["schema_version"] == 2 and manifest["class"] == "preserve"
    import synthetic_plan

    assert manifest["boundary_sha256"] == synthetic_plan.state_digest(proof["reviewed"])
    review = next(v for k, v in blobs.items() if k.endswith("/review.txt"))
    assert b"class: preserve" in review and manifest["boundary_sha256"].encode() in review
    assert "fixture-state" not in json.dumps(manifest)
    assert plan["changes"] == len(changed) + bool(changed)
    deliver("apply", plan["plan_sha256"])
    assert reads == ["plan", "apply"]
    assert sum(c[:2] == ["terraform", "plan"] for c in commands) == 1
    applies = [c for c in commands if c[:2] == ["terraform", "apply"]]
    assert len(applies) == int(bool(changed))
    if applies:
        assert "-lock-timeout=300s" in applies[0] and applies[0][-1].endswith("plan.tfplan")
    assert not any(k.endswith(("/activation.json", "/applied.json")) for k in blobs)


@pytest.mark.parametrize("operation", ["plan", "apply"])
@pytest.mark.parametrize("fault", ["absent", "conflict", "duplicate", "zero", "publisher", "write"])
def test_preservation_requires_the_deployed_dispatch_binding(preservation_case, operation, fault):
    import synthetic_plan

    deliver, commands, _, doc, status, proof, *_ = preservation_case()
    digest = deliver()["plan_sha256"] if operation == "apply" else ""
    commands.clear()
    if fault == "write":
        change = next(
            row["change"]
            for row in doc["resource_changes"]
            if row["address"] == synthetic_plan.CONTROLLER
        )
        change["actions"] = ["update"]
        change["after"]["template"][0]["container"][0]["env"][-1]["value"] = "8" * 40
    elif fault == "conflict":
        status["run_control_sha"] = "8" * 40
    else:
        for snapshot in (proof["reviewed"], proof["observed"]):
            controller = snapshot["resources"][synthetic_plan.CONTROLLER]
            env = controller["template"][0]["container"][0]["env"]
            if fault == "absent":
                env.pop()
            elif fault == "duplicate":
                env.append(env[-1].copy())
            else:
                revision = "0" * 40 if fault == "zero" else status["release"]["control_sha"]
                env[-1]["value"] = status["run_control_sha"] = revision
    with pytest.raises(ValueError, match="synthetic_preservation"):
        deliver(operation, digest)
    assert not any(cmd[:2] == ["terraform", "apply"] for cmd in commands)
    if fault != "write":
        assert not any(cmd[:2] == ["terraform", "plan"] for cmd in commands)


@pytest.mark.parametrize("operation", ["plan", "apply"])
@pytest.mark.parametrize(
    "fault",
    ["grant", "scope", "principal", "network", "job", "unknown", "settings", "secret", "output"],
)
def test_rotation_rejects_unreviewed_changes(preservation_case, operation, fault):
    import synthetic_plan
    from synthetic_fixtures import RUN_CONTROL_SHA

    deliver, commands, blobs, doc, status, *_ = preservation_case()
    changes = {row["address"]: row["change"] for row in doc["resource_changes"]}
    controller = changes[synthetic_plan.CONTROLLER]
    old = synthetic_plan.CONTROL_IMAGE + "sha256:" + "e" * 64
    controller["before"]["template"][0]["container"][0]["image"] = status["controller_image"] = old
    controller["actions"] = ["update"]
    env = controller["after"]["template"][0]["container"][0]["env"]
    env[-1]["value"] = RUN_CONTROL_SHA
    saved = deliver()["plan_sha256"] if operation == "apply" else ""
    if fault == "unknown":
        controller["after_unknown"] = {"identity": True}
    elif fault == "secret":
        env[-1]["secret_name"] = env[-1]["name"].lower()
    elif fault == "output":
        doc["output_changes"]["evaluation_services"]["actions"] = ["update"]
    else:
        address, field, value = {
            "grant": ('azurerm_role_definition.synthetic["job"]', "permissions", ["extra"]),
            "scope": ('azurerm_role_assignment.synthetic["model"]', "scope", "/other"),
            "principal": ('azurerm_role_assignment.synthetic["state"]', "principal_id", "other"),
            "network": (
                'azurerm_cognitive_account.synthetic["model"]',
                "public_network_access_enabled",
                True,
            ),
            "job": (synthetic_plan.JOB, "identity", ["other"]),
            "settings": ("azapi_resource.synthetic_storage[0]", "body", {"public": True}),
        }[fault]
        changes[address]["actions"] = ["update"]
        changes[address]["after"][field] = value
    with pytest.raises(ValueError, match="synthetic"):
        deliver(operation, saved)
    assert not any(cmd[:2] == ["terraform", "apply"] for cmd in commands)
    assert not any(k.endswith("applied.json") for k in blobs)


def test_destroy_cannot_enter_preservation(preservation_case):
    deliver, commands, blobs, _, _, _, _, reads = preservation_case()
    with pytest.raises(ValueError, match="^terraform_destroy_forbidden$"):
        deliver(destroy=True)
    assert not reads and not blobs
    assert not any(cmd[:2] in (["terraform", "plan"], ["terraform", "apply"]) for cmd in commands)


def test_reviewed_controller_image_only_rotation(preservation_case):
    import synthetic_plan
    from synthetic_fixtures import RUN_CONTROL_SHA

    deliver, _, blobs, doc, status, _, _, reads = preservation_case()
    change = next(
        row["change"]
        for row in doc["resource_changes"]
        if row["address"] == synthetic_plan.CONTROLLER
    )
    old = synthetic_plan.CONTROL_IMAGE + "sha256:" + "e" * 64
    change["before"]["template"][0]["container"][0]["image"] = status["controller_image"] = old
    change["actions"] = ["update"]
    change["after"]["template"][0]["container"][0]["env"][-1]["value"] = RUN_CONTROL_SHA
    plan = deliver()
    assert deliver("apply", plan["plan_sha256"])["result"] == "terraform_plan_applied"
    assert not reads and any(k.endswith("/applied.json") for k in blobs)


@pytest.mark.parametrize(
    "fault", ["none", "prior", "proposed", "audience", "job_scope", "fingerprint", "job_settings"]
)
def test_explicit_reviewed_release_rotation_promotes_delivery_revision(preservation_case, fault):
    import synthetic_plan
    from synthetic_fixtures import RUN_CONTROL_SHA

    deliver, _, blobs, doc, status, proof, _, reads = preservation_case()
    status["release"]["digest"] = "sha256:" + "e" * 64
    status["sizing_fingerprint"] = "d" * 64
    change = next(
        row["change"]
        for row in doc["resource_changes"]
        if row["address"] == synthetic_plan.CONTROLLER
    )
    change["actions"] = ["update"]
    env = change["after"]["template"][0]["container"][0]["env"]
    change["before"]["template"][0]["container"][0]["env"][1]["value"] = json.dumps(
        status["release"]
    )
    env[-1]["value"] = RUN_CONTROL_SHA
    job = next(
        row["change"] for row in doc["resource_changes"] if row["address"] == synthetic_plan.JOB
    )
    job["actions"] = ["update"]
    marker = next(
        row["change"]
        for row in doc["resource_changes"]
        if row["address"] == "terraform_data.synthetic[0]"
    )
    marker["actions"] = ["update"]
    marker["after_unknown"] = {"output": True}
    for side in ("before", "after"):
        release = status["release"] if side == "before" else json.loads(env[1]["value"])
        fingerprint = (
            status["sizing_fingerprint"]
            if side == "before"
            else proof["reviewed"]["sizing_fingerprint"]
        )
        marker[side]["input"] = fingerprint
        if side == "before":
            marker[side]["output"] = fingerprint
        container = job[side]["template"][0]["container"][0]
        container["image"] = release["image"] + "@" + release["digest"]
        settings = {
            "RELEASE": json.dumps(release),
            "SIZING_FINGERPRINT": fingerprint,
            "MODEL_PRIVATE_IP": "10.0.0.1",
        }
        container["env"] = [{"name": k, "value": v} for k, v in settings.items()]
        if fault == "job_settings" and side == "after":
            settings["MODEL_PRIVATE_IP"] = "10.0.0.2"
        change[side]["template"][0]["container"][0]["env"].append(
            {"name": "JOB_SETTINGS", "value": json.dumps(settings)}
        )
    if fault == "job_scope":
        job["after"]["identity"] = ["other"]
    if fault == "fingerprint":
        marker["after"]["input"] = "e" * 64
    if fault == "audience":
        env.append({"name": "CONTROL_AUDIENCE", "value": "arbitrary-audience"})
    if fault != "none":
        side = "before" if fault == "prior" else "after"
        if fault in ("prior", "proposed"):
            change[side]["template"][0]["container"][0]["env"][2]["value"] = "8" * 40
        with pytest.raises(ValueError, match="synthetic_rotation_denied"):
            deliver()
        assert not blobs
        return
    digest = deliver()["plan_sha256"]
    assert deliver.planned_revision == RUN_CONTROL_SHA != status["run_control_sha"]
    assert deliver("apply", digest)["result"] == "terraform_plan_applied"
    assert not reads and any(k.endswith("/applied.json") for k in blobs)


@pytest.mark.parametrize("operation", ["plan", "apply"])
@pytest.mark.parametrize(
    "fault",
    [
        "inventory",
        "output",
        "network",
        "dns",
        "monitoring",
        "inherited_access",
        "grant",
        "unknown",
        "move",
        "import",
        "mixed",
        "stale",
        "freeze",
        "approval",
        "duplicate",
        "missing",
        "planned",
        "ingress",
        "data",
        "drift",
        "deferred",
        "incomplete",
        "wrong_image",
        "mismatched_job",
        "missing_dependency",
        "foundation_write",
        "old_observation",
        "failed_plan",
        "access_unknown",
        "extra_action",
        "manifest_leaf",
        "lineage",
        "serial",
        "untrusted",
    ],
)
def test_preservation_refuses_uncertainty_at_each_gate(preservation_case, operation, fault):
    deliver, commands, _, doc, status, proof, promotion, _ = preservation_case("management")
    digest = deliver()["plan_sha256"] if operation == "apply" else ""
    commands.clear()
    changes = doc["resource_changes"]
    app_change = changes[-1]
    observed = proof["observed"]
    if fault == "inventory":
        status["resources"].pop(next(iter(status["resources"])))
    elif fault == "output":
        doc["output_changes"]["evaluation_services"]["after"]["model_version"] = "other"
    elif fault in ("network", "dns", "monitoring", "inherited_access"):
        observed["dependencies"][fault] = "0" * 64
    elif fault == "grant":
        changes.append(
            {"address": "azurerm_role_assignment.extra", "change": {"actions": ["create"]}}
        )
    elif fault == "unknown":
        app_change["change"]["after_unknown"] = {"template": [{"container": [{"image": True}]}]}
    elif fault == "move":
        app_change["previous_address"] = "module.other"
    elif fault == "import":
        app_change["change"]["importing"] = {"id": "other"}
    elif fault == "mixed":
        changes[0]["change"]["actions"] = ["update"]
    elif fault == "stale":
        proof["valid_until"] = 1
    elif fault == "freeze":
        status["frozen"] = False
    elif fault == "approval":
        promotion["reviewed_configuration"] = "0" * 64
    elif fault == "duplicate":
        changes.append(deepcopy(changes[0]))
    elif fault == "missing":
        changes.pop(0)
    elif fault == "planned":
        doc["planned_values"]["root_module"]["resources"][0]["values"]["id"] = "other"
    elif fault == "ingress":
        app_change["change"]["after"]["ingress"][0]["external_enabled"] = 0
    elif fault == "data":
        changes.append({"address": "data.extra", "mode": "data", "change": {"actions": ["read"]}})
    elif fault == "drift":
        doc["resource_drift"] = [changes[0]]
    elif fault == "deferred":
        doc["deferred_changes"] = [changes[0]]
    elif fault == "incomplete":
        doc["complete"] = False
    elif fault == "wrong_image":
        app_change["change"]["after"]["template"][0]["container"][0]["image"] = "other:latest"
    elif fault == "mismatched_job":
        import synthetic_plan

        address = synthetic_plan.JOB
        item = next(row for row in changes if row["address"] == address)
        for view in (doc["planned_values"], doc["prior_state"]["values"]):
            row = next(r for r in view["root_module"]["resources"] if r["address"] == address)
            row["values"]["template"][0]["container"][0]["image"] = "other:latest"
        for snapshot in (observed, proof["reviewed"]):
            snapshot["resources"][address]["template"][0]["container"][0]["image"] = "other:latest"
        for side in ("before", "after"):
            item["change"][side]["template"][0]["container"][0]["image"] = "other:latest"
    elif fault == "missing_dependency":
        for snapshot in (observed, proof["reviewed"]):
            del snapshot["dependencies"]["routing"]
    elif fault == "foundation_write":
        changes[-3]["change"].update(actions=["update"], after={"id": "/foundation/other"})
    elif fault == "old_observation":
        proof["observed_at"] = 1
    elif fault == "failed_plan":
        doc["errored"] = True
    elif fault == "access_unknown":
        doc["proposed_unknown"] = {"outputs": {"evaluation_services": True}}
    elif fault == "extra_action":
        doc["action_invocations"] = [{"type": "other"}]
    elif fault == "manifest_leaf":
        doc["output_changes"]["environment_manifest"]["after"]["other"] = True
    elif fault == "lineage":
        observed["lineage"] = "other"
    elif fault == "serial":
        observed["serial"] += 1
    elif fault == "untrusted":
        proof["configuration_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="synthetic"):
        deliver(operation, digest)
    assert not any(c[:2] == ["terraform", "apply"] for c in commands)


@pytest.mark.parametrize("fault", ["bytes", "downgrade", "boundary", "expired", "rebaseline"])
def test_preservation_does_not_trust_saved_class_or_changed_proof(preservation_case, fault):
    deliver, commands, blobs, _, _, proof, *_ = preservation_case("runtime")
    digest = deliver()["plan_sha256"]
    key = next(k for k in blobs if k.endswith("/manifest.json"))
    manifest = json.loads(blobs[key])
    if fault == "bytes":
        blobs[key.replace("manifest.json", "plan.tfplan")] += b"changed"
    elif fault == "downgrade":
        manifest["schema_version"] = 1
        del manifest["class"], manifest["boundary_sha256"]
    elif fault == "boundary":
        manifest["boundary_sha256"] = "0" * 64
    elif fault == "expired":
        manifest["created_at"] -= 86401
    else:
        for snap in ("observed", "reviewed"):
            proof[snap]["serial"] += 1
    blobs[key] = json.dumps(manifest).encode()
    with pytest.raises(ValueError, match="synthetic|terraform_plan_binding_invalid"):
        deliver("apply", digest)
    assert not any(c[:2] == ["terraform", "apply"] for c in commands)


def test_preservation_without_trusted_source_refuses_even_noop(preservation_case):
    deliver, commands, *_ = preservation_case(source=False)
    with pytest.raises(ValueError, match="synthetic"):
        deliver()
    assert not any(c[:3] == ["az", "storage", "blob"] for c in commands)


def test_preservation_expires_during_final_evidence_check(
    preservation_case, evaluation_case, monkeypatch
):
    module = evaluation_case[0]
    deliver, commands, _, _, _, proof, *_ = preservation_case("runtime")
    digest = deliver()["plan_sha256"]
    original = module.verify_evaluation_evidence
    clock = [module.time.time()]
    monkeypatch.setattr(module.time, "time", lambda: clock[0])
    proof["valid_until"] = clock[0] + 20
    checks = 0

    def verify(inputs):
        nonlocal checks
        original(inputs)
        checks += 1
        if checks == 2:
            clock[0] = proof["valid_until"]

    monkeypatch.setattr(module, "verify_evaluation_evidence", verify)
    with pytest.raises(ValueError, match="synthetic_preservation_expired"):
        deliver("apply", digest)
    assert not any(c[:2] == ["terraform", "apply"] for c in commands)


@pytest.mark.parametrize("component", ["job", "controller"])
def test_plan_cannot_substitute_either_promoted_image(evaluation_case, component):
    import synthetic_plan

    _, deliver, _, record, _, _, document, app = evaluation_case
    image = (
        "ghcr.io/perfectthymetech/allegro/synthetic-control@"
        + app["synthetic_controller"]["digest"]
        if component == "controller"
        else f"{record['release']['image']}@{record['release']['digest']}"
    )
    container = {"image": image}
    document["resource_changes"].append(
        {
            "address": synthetic_plan.JOB if component == "job" else synthetic_plan.CONTROLLER,
            "change": {
                "actions": ["create"],
                "after": {
                    "name": record["names"][component],
                    "template": [{"container": [container]}],
                },
            },
        }
    )
    digest = deliver()["plan_sha256"]
    container["image"] = "other:latest"
    with pytest.raises(ValueError, match="synthetic_plan_image_mismatch"):
        deliver("apply", digest)


@pytest.mark.parametrize(
    "fault", ["consumer", "active", "mismatch", "replace", "unrelated", "none"]
)
def test_only_idle_owned_deletes_can_retire(evaluation_case, fault):
    _, deliver, _, record, _, status, document, app = evaluation_case
    app["synthetic_evaluation"] = {"mode": "retire", "release": record["release"]}
    resource = document["resource_changes"][0]
    resource_id = (
        "/subscriptions/fixture/resourceGroups/test/providers/"
        "Microsoft.CognitiveServices/accounts/fixture-model"
    )
    resource["change"] = {"actions": ["delete"], "before": {"id": resource_id}}
    status["resources"] = {resource["address"]: resource_id}
    if fault == "consumer":
        status["consumers"] = 1
    elif fault == "active":
        status["idle"] = False
    elif fault == "mismatch":
        status["release"]["digest"] = "sha256:" + "9" * 64
    elif fault == "replace":
        resource["change"]["actions"].append("create")
    elif fault == "unrelated":
        resource["change"]["before"]["id"] += "-other"
    if fault == "none":
        assert deliver("apply", deliver()["plan_sha256"])["result"] == "terraform_plan_applied"
    else:
        with pytest.raises(ValueError, match="synthetic"):
            deliver()


def test_evaluation_cannot_activate_through_delivery(evaluation_case):
    _, deliver, _, _, _, _, _, app = evaluation_case
    app["synthetic_controller"]["unfreeze"] = True
    with pytest.raises(ValueError, match="synthetic"):
        deliver()


def test_activation_hold_precedes_approval_consumption(evaluation_case, execution_case):
    _, deliver, commands, record, _, status, *_ = evaluation_case
    digest = deliver()["plan_sha256"]
    deliver("apply", digest)
    status.update(
        resources={"controller": "existing"},
        alerts_verified=True,
        sizing_fingerprint=record["sizing"]["fingerprint"],
    )
    commands.clear()
    with pytest.raises(ValueError, match="synthetic_activation_blocked"):
        deliver("unfreeze", digest)
    assert not commands
    assert not any(name.endswith("/activation.json") for name in execution_case[4])


@pytest.mark.parametrize("mode", ["off", "missing"])
@pytest.mark.parametrize("moved", [False, True])
def test_omission_cannot_destroy_prior_evaluation_even_with_root_destroy(
    execution_case, mode, moved
):
    module, inputs, values, _, _, execute = execution_case
    if mode == "off":
        inputs.variables["app_environment"]["synthetic_evaluation"] = {"mode": "off"}

    def runner(command, **kwargs):
        result = execute(command, **kwargs)
        if command[:3] == ["terraform", "show", "-json"]:
            address = "azurerm_container_app_job.synthetic[0]"
            change = {"address": address, "change": {"actions": ["delete"]}}
            if moved:
                change.update(previous_address=address, address="azurerm_container_app_job.app")
            result.stdout = json.dumps({"resource_changes": [change]})
        return result

    with pytest.raises(ValueError, match="synthetic"):
        module.deliver(
            inputs,
            "plan",
            destroy=True,
            values=values,
            runner=runner,
            protection_checker=lambda *args: None,
        )


def test_retirement_rejects_unowned_address_even_if_id_is_known(evaluation_case):
    _, deliver, _, record, _, status, document, app = evaluation_case
    app["synthetic_evaluation"] = {"mode": "retire", "release": record["release"]}
    address = 'module.synthetic_identity["job"].azurerm_role_assignment.this["writer"]'
    status["resources"] = {address: "app-role"}
    document["resource_changes"] = [
        {"address": address, "change": {"actions": ["delete"], "before": {"id": "app-role"}}}
    ]
    with pytest.raises(ValueError, match="synthetic"):
        deliver()


def test_unverified_publication_cannot_reach_terraform(evaluation_case, monkeypatch):
    module, deliver, commands, *_ = evaluation_case
    monkeypatch.setattr(module, "evaluation_publication", lambda *args: None)
    with pytest.raises(ValueError, match="synthetic"):
        deliver()
    assert not any(c[:2] == ["terraform", "plan"] for c in commands)


def test_evidence_refusal_reports_all_fixed_fields(evaluation_case, monkeypatch):
    from synthetic_fixtures import fixed_clock

    module, deliver, _, record, *_ = evaluation_case
    monkeypatch.setattr(module, "utc_today", lambda: fixed_clock(31 * 86400).date())
    with pytest.raises(module.EvidenceError) as failure:
        deliver()
    fields = {finding["field"] for finding in failure.value.findings}
    assert all(f"evidence.{item['category']}.observed" in fields for item in record["evidence"])
    assert "fixture-platform" not in str(failure.value.findings)


@pytest.mark.parametrize("fault", ["missing", "wrong_release", "routing", "changed_cost", "none"])
def test_apply_never_substitutes_for_cost_review(evaluation_case, fault):
    module, deliver, _, record, _, status, _, _ = evaluation_case
    digest = deliver()["plan_sha256"]
    deliver("apply", digest)
    status.update(
        resources={"controller": "existing"},
        alerts_verified=fault != "routing",
        sizing_fingerprint=record["sizing"]["fingerprint"] if fault != "changed_cost" else "",
    )
    if fault == "wrong_release":
        status["release"]["digest"] = "sha256:" + "f" * 64
    if fault == "none":
        assert deliver("unfreeze", digest, preflight=True)["frozen"]
    else:
        with pytest.raises(ValueError, match="synthetic"):
            deliver("unfreeze", digest, approve=fault != "missing", preflight=True)


@pytest.mark.parametrize(
    "fault",
    [
        "no_apply",
        "failed",
        "early",
        "cancelled_job",
        "ambiguous_job",
        "other_sha",
        "recipient",
        "escalation",
        "disabled_group",
        "disabled_email",
        "misrouted",
        "disabled_alert",
        "absent",
        "changed",
        "expired",
        "drift",
        "review",
        "busy",
        "alerts",
        "controller",
        "wrong_run_control",
        "cost",
        "none",
    ],
)
def test_only_applied_and_separately_reviewed_state_can_enable(
    evaluation_case, execution_case, monkeypatch, fault
):
    import httpx
    import synthetic_plan

    module, deliver, commands, record, _, status, document, app = evaluation_case
    # Exercise the remaining protected checks after both release holds are satisfied.
    monkeypatch.setattr(module, "require_activation_ready", lambda: None)
    blobs = execution_case[4]
    sizing = record["sizing"]
    release = record["release"]
    host = record["names"]["controller"] + ".test.swedencentral.azurecontainerapps.io"
    resources = {
        addr: {"name": name, "id": addr}
        for addr, name in synthetic_plan.owned_names(record["names"]).items()
    }
    resources[synthetic_plan.ENVIRONMENT] = {
        "id": "env",
        "name": app["container_apps"]["environment_name"],
        "default_domain": host.split(".", 1)[1],
        "public_network_access": "Enabled",
    }
    group = "module.monitoring.azurerm_monitor_action_group.this"
    group_id = (
        "/subscriptions/fixture/resourceGroups/rg/providers/Microsoft.Insights/actionGroups/int"
    )
    recipients = [sizing["cost_controls"][key] for key in ("recipient", "escalation")]
    resources[group] = {
        "id": group_id,
        "enabled": True,
        "email_receiver": [{"email_address": address} for address in recipients],
    }
    deliver.action_group = {
        "id": group_id,
        "enabled": fault != "disabled_group",
        "emailReceivers": [
            {
                "emailAddress": address,
                "status": "Disabled" if fault == "disabled_email" else "Enabled",
            }
            for address in recipients
        ],
    }
    if fault == "recipient":
        resources[group]["email_receiver"].pop(0)
    if fault == "escalation":
        deliver.action_group["emailReceivers"].pop()
    for key in synthetic_plan.ALERTS:
        resources[f'azurerm_monitor_scheduled_query_rules_alert_v2.synthetic["{key}"]'].update(
            enabled=not (fault == "disabled_alert" and key == "cost"),
            action=[
                {
                    "action_groups": [
                        "other" if fault == "misrouted" and key == "failure" else group_id
                    ]
                }
            ],
        )
    resources[synthetic_plan.JOB]["template"] = [
        {"container": [{"image": f"{release['image']}@{release['digest']}"}]}
    ]
    controller = app["synthetic_controller"]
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
    if fault == "cost":
        limits["alert_threshold"] += 1
    settings = {
        "CONTROL_AUDIENCE": controller["api_client_id"],
        "RUN_CONTROL_SHA": release["control_sha"]
        if fault == "wrong_run_control"
        else execution_case[2]["GITHUB_SHA"],
        "JOB_ID": synthetic_plan.JOB,
        "RELEASE": json.dumps(release),
        "COST_CONTROLS": json.dumps(limits),
        "JOB_SETTINGS": json.dumps({"SIZING_FINGERPRINT": sizing["fingerprint"]}),
    }
    container = {
        "image": "ghcr.io/perfectthymetech/allegro/synthetic-control@" + controller["digest"],
        "env": [{"name": key, "value": value} for key, value in settings.items()],
    }
    if fault == "controller":
        container["image"] = "wrong"
    resources[synthetic_plan.CONTROLLER].update(
        ingress=[{"fqdn": host}],
        container_app_environment_id="env",
        template=[{"container": [container]}],
    )
    document["values"] = {
        "outputs": {
            "environment_manifest": {
                "value": {
                    "environment": "int",
                    "services": {"container_environment": "env", "action_group_id": group_id},
                }
            }
        },
        "root_module": {
            "resources": [
                {"address": addr, "mode": "managed", "values": value}
                for addr, value in resources.items()
            ]
        },
    }
    calls = []

    def respond(request):
        if request.method == "GET":
            assert (
                request.url.path
                == "/repos/PerfectThymeTech/allegro/actions/runs/123/attempts/1/jobs"
            )
            job = {
                "name": "deploy / apply",
                "status": "completed",
                "run_id": 123,
                "run_attempt": 1,
                "conclusion": "cancelled" if fault == "cancelled_job" else "success",
                "head_sha": "b" * 40 if fault == "other_sha" else execution_case[2]["GITHUB_SHA"],
            }
            jobs = [job, job] if fault == "ambiguous_job" else [job]
            return httpx.Response(200, json={"jobs": jobs, "total_count": len(jobs)})
        calls.append(str(request.url))
        assert json.loads(request.content) == {"operation": "unfreeze", "release": release}
        return httpx.Response(
            200,
            json={
                "job_id": synthetic_plan.JOB,
                "release": release,
                "frozen": False,
                "idle": True,
                "alerts_verified": True,
                "sizing_fingerprint": sizing["fingerprint"],
            },
        )

    original = httpx.Client
    monkeypatch.setattr(
        httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(respond))
    )
    digest = deliver()["plan_sha256"]
    if fault == "early":
        with pytest.raises(ValueError):
            deliver("unfreeze", digest, preflight=True)
    if fault in ("failed", "early"):
        if fault == "failed":
            document["resource_drift"] = [{}]
        with pytest.raises(ValueError):
            deliver("apply", digest)
        assert not any(name.endswith("/applied.json") for name in blobs)
    elif fault != "no_apply":
        deliver("apply", digest)
        name = next(key for key in blobs if key.endswith("/applied.json"))
        if fault == "absent":
            del blobs[name]
        if fault == "changed":
            blobs[name] = b"{}"
        if fault == "expired":
            monkeypatch.setattr(module.time, "time", lambda: 10**10)
        if fault == "drift":
            document["values"]["outputs"]["other"] = {"value": True}
    assert not calls
    status.update(
        resources={"controller": "existing"},
        idle=fault != "busy",
        alerts_verified=fault != "alerts",
        sizing_fingerprint=sizing["fingerprint"],
    )
    if fault == "none":
        assert deliver("unfreeze", digest)["result"] == "synthetic_admission_enabled"
        assert calls == [f"https://{host}/v1/maintenance"]
        with pytest.raises(ValueError):
            deliver("unfreeze", digest, approve=False)
        assert len(calls) == 1
    else:
        with pytest.raises(ValueError):
            deliver("unfreeze", digest, approve=fault not in ("review", "early"))
        assert not calls
    assert sum(c[:2] == ["terraform", "apply"] for c in commands) <= 1


def test_protected_history_reads_only_current_run(execution_case, monkeypatch):
    import httpx

    module, _, values, *_ = execution_case
    original = httpx.Client

    def respond(request):
        assert request.url.path == "/repos/marvinbuss/caller-ai/actions/runs/123/approvals"
        assert request.headers["Authorization"] == "Bearer " + values["GITHUB_TOKEN"]
        return httpx.Response(200, json=[{"state": "approved"}])

    monkeypatch.setattr(
        module.httpx, "Client", lambda **kwargs: original(transport=httpx.MockTransport(respond))
    )
    assert module.evaluation_reviews(values) == [{"state": "approved"}]


@pytest.mark.parametrize("fault", ["bypass", "other", "self", "none"])
def test_evaluation_environment_requires_owner_only_reviews(execution_case, monkeypatch, fault):
    import httpx

    module, inputs, values, *_ = execution_case
    app = inputs.variables["app_environment"]
    app["synthetic_evaluation"] = {"mode": "enabled"}
    app["synthetic_controller"] = {"reviewers": [103]}
    original = httpx.Client
    policy = {
        "deployment_branch_policy": {"protected_branches": True},
        "can_admins_bypass": fault == "bypass",
        "protection_rules": [
            {
                "type": "required_reviewers",
                "prevent_self_review": fault != "self",
                "reviewers": [
                    {"type": "User", "reviewer": {"id": 104 if fault == "other" else 103}}
                ],
            }
        ],
    }

    def respond(request):
        if request.url.path.endswith("/branches/main"):
            return httpx.Response(200, json={"protected": True})
        return httpx.Response(200, json=policy)

    monkeypatch.setattr(
        module.httpx, "Client", lambda **kwargs: original(transport=httpx.MockTransport(respond))
    )
    for operation in ("plan", "apply"):
        if fault == "none":
            module.verify_environment_protection(inputs, operation, values)
        else:
            with pytest.raises(ValueError, match="terraform_environment_unprotected"):
                module.verify_environment_protection(inputs, operation, values)


@pytest.mark.parametrize(
    "fault",
    ["first", "private", "lost_state", "wrong_host", "uncertain", "dependent", "oversized", "none"],
)
def test_freeze_uses_the_prior_root_not_the_candidate(execution_case, monkeypatch, fault):
    import httpx
    import synthetic_plan
    from synthetic_fixtures import OversizedResponse, synthetic_environment

    _, inputs, *_ = execution_case
    app = inputs.variables["app_environment"]
    record = synthetic_environment()
    app["synthetic_evaluation"] = record
    audience = "00000000-0000-4000-8000-000000000040"
    app["synthetic_controller"] = {"api_client_id": audience}
    env = {
        "id": "environment",
        "name": app["container_apps"]["environment_name"],
        "public_network_access": "Disabled" if fault == "private" else "Enabled",
        "default_domain": "test.swedencentral.azurecontainerapps.io",
    }
    manifest = {"environment": "int", "services": {"container_environment": env["id"]}}
    outputs = {"environment_manifest": {"value": manifest}}
    resources = {synthetic_plan.ENVIRONMENT: env}
    host = "fixture-control." + env["default_domain"]
    release = {**record["release"], "digest": "sha256:" + "8" * 64}
    if fault not in {"first", "private"}:
        outputs["evaluation_services"] = {"value": {}}
    if fault not in {"first", "private", "lost_state"}:
        for addr, name in synthetic_plan.owned_names(record["names"]).items():
            resources[addr] = {"name": name, "id": addr}
        settings = {
            "RELEASE": json.dumps(release),
            "RUN_CONTROL_SHA": "7" * 40,
            "JOB_ID": synthetic_plan.JOB,
            "CONTROL_AUDIENCE": audience,
        }
        resources[synthetic_plan.CONTROLLER].update(
            template=[
                {
                    "container": [
                        {
                            "image": "ghcr.io/perfectthymetech/allegro/synthetic-control@sha256:"
                            + "1" * 64,
                            "env": [{"name": k, "value": v} for k, v in settings.items()],
                        }
                    ]
                }
            ],
            ingress=[{"fqdn": "elsewhere.invalid" if fault == "wrong_host" else host}],
            container_app_environment_id=env["id"],
        )
        image = f"{release['image']}@{release['digest']}"
        resources[synthetic_plan.JOB]["template"] = [{"container": [{"image": image}]}]
        if fault == "dependent":
            record["mode"] = "retire"
            resources["azurerm_role_assignment.application"] = {
                "scope": 'azurerm_cognitive_account.synthetic["model"]'
            }
    state = {
        "outputs": outputs,
        "root_module": {
            "resources": [
                {"mode": "managed", "address": address, "values": values}
                for address, values in resources.items()
            ]
        },
    }
    calls = []
    stream = OversizedResponse(16384)

    def command(args):
        if args == ["terraform", "show", "-json"]:
            return json.dumps({"values": state})
        assert fault != "private"
        assert args[:3] == ["az", "account", "get-access-token"]
        assert f"api://{audience}/.default" in args
        return "fixture"

    def respond(request):
        assert str(request.url) == f"https://{host}/v1/maintenance"
        assert json.loads(request.content) == {"operation": "freeze", "release": release}
        calls.append(request.method)
        if fault == "oversized":
            return httpx.Response(200, stream=stream, headers={"Transfer-Encoding": "chunked"})
        return httpx.Response(
            202 if fault == "uncertain" else 200,
            json={"release": release, "job_id": synthetic_plan.JOB, "idle": True, "frozen": True},
        )

    original = httpx.Client
    monkeypatch.setattr(
        synthetic_plan.httpx,
        "Client",
        lambda **kwargs: original(transport=httpx.MockTransport(respond)),
    )
    if fault in {"first", "none"}:
        status = synthetic_plan.freeze(inputs.variables, command, "terraform")
        assert status["frozen"] and status["idle"]
        assert bool(status["resources"]) == (fault == "none")
        if fault == "none":
            assert status["run_control_sha"] == "7" * 40
            assert status["controller_image"].endswith("1" * 64)
    else:
        with pytest.raises(ValueError, match="synthetic"):
            synthetic_plan.freeze(inputs.variables, command, "terraform")
    assert calls == (["POST"] if fault in {"none", "uncertain", "oversized"} else [])
    if fault == "oversized":
        assert stream.events == ["limit", "overflow", "closed"]


@pytest.mark.parametrize(
    "setting",
    [None, {"mode": "invalid"}, {"mode": "enabled"}, {"mode": "off", "extra": True}],
)
def test_invalid_evaluation_refused_before_delivery(delivery_case, setting):
    module, directory, _, _ = delivery_case
    path = directory / "dev/dev.tfvars.json"
    document = json.loads(path.read_text())
    document["app_environment"]["synthetic_evaluation"] = setting
    path.write_text(json.dumps(document))
    with pytest.raises(module.EvidenceError):
        module.load_inputs("dev", "app_environment", "tfplans", directory=directory)


def test_disabled_delivery_upgrade_and_rollback(execution_case, delivery_case, monkeypatch):
    module, _, values, commands, blobs, execute = execution_case
    directory = delivery_case[1]
    path = directory / "dev/dev.tfvars.json"
    original = path.read_text()
    for check in ("evaluation_guard", "evaluation_freeze", "preservation_evidence"):
        monkeypatch.setattr(module, check, lambda *_: pytest.fail("unexpected evaluation call"))

    def deliver(inputs, operation, digest=""):
        return module.deliver(
            inputs,
            operation,
            expected_digest=digest,
            values=values,
            runner=execute,
            protection_checker=lambda *_: None,
        )

    traces = []
    digest = ""
    for index, mode in enumerate(("omitted", "off", "rollback")):
        if mode == "off":
            document = json.loads(original)
            document["app_environment"]["synthetic_evaluation"] = {"mode": "off"}
            path.write_text(json.dumps(document))
        else:
            path.write_text(original)
        inputs = module.load_inputs("dev", "app_environment", "tfplans", directory=directory)
        if traces:
            # An earlier saved plan cannot authorize a different effective input.
            commands.clear()
            with pytest.raises(ValueError, match="terraform_plan_binding_invalid"):
                deliver(inputs, "apply", digest)
            assert not any(cmd[:2] == ["terraform", "apply"] for cmd in commands)
        values["GITHUB_RUN_ID"] = str(123 + index)
        commands.clear()
        before = set(blobs)
        plan = deliver(inputs, "plan")
        digest = plan["plan_sha256"]
        assert plan["result"] == "terraform_plan_stored"
        assert deliver(inputs, "apply", digest)["result"] == "terraform_plan_applied"
        assert sorted(Path(key).name for key in set(blobs) - before) == [
            "manifest.json",
            "plan.tfplan",
            "review.txt",
        ]
        traces.append([cmd[:4] if cmd[0] == "az" else cmd[:2] for cmd in commands])
    assert traces[0] == traces[1] == traces[2]


def test_apply_writes_the_environment_manifest_for_the_environment_check(execution_case, tmp_path):
    module, inputs, values, commands, _blobs, execute = execution_case
    plan = module.deliver(
        inputs, "plan", values=values, runner=execute, protection_checker=lambda *args: None
    )
    target = tmp_path / "manifest.json"
    values["ENVIRONMENT_MANIFEST_PATH"] = str(target)
    module.deliver(
        inputs,
        "apply",
        expected_digest=plan["plan_sha256"],
        values=values,
        runner=execute,
        protection_checker=lambda *args: None,
    )
    assert json.loads(target.read_text()) == {"environment": "dev"}
    assert any(command[:3] == ["terraform", "output", "-json"] for command in commands)


def test_delivery_rejects_tampered_blob_before_apply(execution_case):
    module, inputs, values, commands, blobs, execute = execution_case
    plan = module.deliver(
        inputs, "plan", values=values, runner=execute, protection_checker=lambda *args: None
    )
    for name in blobs:
        if name.endswith("plan.tfplan"):
            blobs[name] += b"changed"
    with pytest.raises(ValueError, match="terraform_plan_binding_invalid"):
        module.deliver(
            inputs,
            "apply",
            expected_digest=plan["plan_sha256"],
            values=values,
            runner=execute,
            protection_checker=lambda *args: None,
        )
    assert not any(command[:2] == ["terraform", "apply"] for command in commands)


def test_delivery_requires_environment_protection_before_any_command(execution_case):
    module, inputs, values, commands, _blobs, execute = execution_case

    def denied(*arguments):
        raise ValueError("terraform_environment_unprotected")

    with pytest.raises(ValueError, match="terraform_environment_unprotected"):
        module.deliver(inputs, "plan", values=values, runner=execute, protection_checker=denied)
    assert commands == []


@pytest.mark.parametrize("name", ["dev-terraform-app-environment-plan", "prod", ""])
def test_delivery_runs_only_in_the_github_environment_named_after_the_environment(
    execution_case, name
):
    module, inputs, values, commands, _blobs, execute = execution_case
    values["TF_DEPLOYMENT_ENVIRONMENT"] = name
    with pytest.raises(ValueError, match="terraform_delivery_context_invalid"):
        module.deliver(
            inputs, "plan", values=values, runner=execute, protection_checker=lambda *args: None
        )
    assert commands == []


def test_delivery_rejects_public_or_shared_key_plan_storage(execution_case):
    import subprocess

    module, inputs, values, commands, _blobs, execute = execution_case

    def public_storage(command, **keywords):
        if command[:4] == ["az", "storage", "account", "show"]:
            return subprocess.CompletedProcess(
                command,
                0,
                stdout=json.dumps({"publicNetworkAccess": "Enabled", "allowSharedKeyAccess": True}),
                stderr="",
            )
        return execute(command, **keywords)

    with pytest.raises(ValueError, match="terraform_storage_policy_invalid"):
        module.deliver(
            inputs,
            "plan",
            values=values,
            runner=public_storage,
            protection_checker=lambda *args: None,
        )
    assert not any(command[:2] == ["terraform", "init"] for command in commands)


def test_delivery_environment_cannot_inherit_keys_or_terraform_argument_injection(delivery_case):
    module, _directory, _backend, _variables = delivery_case
    synthetic_value = "-".join(("synthetic", "untrusted", "value"))
    values = module.delivery_environment(
        {
            "ARM_CLIENT_SECRET": synthetic_value,
            "ARM_ACCESS_KEY": synthetic_value,
            "AZURE_STORAGE_KEY": synthetic_value,
            "TF_VAR_environment": "prod",
            "TF_CLI_ARGS_apply": "-lock=false",
            "ARM_CLIENT_ID": "kept",
        }
    )
    assert values["ARM_CLIENT_ID"] == "kept"
    assert not any(
        key in values
        for key in (
            "ARM_CLIENT_SECRET",
            "ARM_ACCESS_KEY",
            "AZURE_STORAGE_KEY",
            "TF_VAR_environment",
            "TF_CLI_ARGS_apply",
        )
    )
    assert values["ARM_USE_OIDC"] == values["ARM_USE_AZUREAD"] == "true"
    assert values["ARM_USE_CLI"] == "false" and values["TF_WORKSPACE"] == "default"


@pytest.mark.parametrize("protected", [True, False])
def test_delivery_verifies_actual_main_branch_protection(delivery_case, monkeypatch, protected):
    import httpx

    module, directory, _backend, _variables = delivery_case
    inputs = module.load_inputs("dev", "app_environment", "tfplans", directory=directory)
    original = httpx.Client

    def respond(request):
        if request.url.path.endswith("/branches/main"):
            return httpx.Response(200, json={"protected": protected})
        return httpx.Response(
            200,
            json={
                "deployment_branch_policy": {"protected_branches": True},
                "protection_rules": [
                    {
                        "type": "required_reviewers",
                        "reviewers": [{"type": "Team"}],
                        "prevent_self_review": True,
                    }
                ],
            },
        )

    monkeypatch.setattr(
        module.httpx, "Client", lambda **keywords: original(transport=httpx.MockTransport(respond))
    )
    if protected:
        module.verify_environment_protection(
            inputs,
            "apply",
            {
                "GITHUB_TOKEN": "synthetic-token",
                "GITHUB_REPOSITORY": "marvinbuss/caller-ai",
                "TF_DEPLOYMENT_ENVIRONMENT": "dev",
            },
        )
    else:
        with pytest.raises(ValueError, match="terraform_environment_unprotected"):
            module.verify_environment_protection(
                inputs,
                "apply",
                {
                    "GITHUB_TOKEN": "synthetic-token",
                    "GITHUB_REPOSITORY": "marvinbuss/caller-ai",
                    "TF_DEPLOYMENT_ENVIRONMENT": "dev",
                },
            )


def protected_api(module, monkeypatch, seen):
    """A GitHub API double that records the paths asked for and reports full protection."""
    import httpx

    original = httpx.Client

    def respond(request):
        seen.append(request.url.path)
        if request.url.path.endswith("/branches/main"):
            return httpx.Response(200, json={"protected": True})
        return httpx.Response(
            200,
            json={
                "deployment_branch_policy": {"protected_branches": True},
                "protection_rules": [
                    {
                        "type": "required_reviewers",
                        "reviewers": [{"type": "Team"}],
                        "prevent_self_review": True,
                    }
                ],
            },
        )

    monkeypatch.setattr(
        module.httpx, "Client", lambda **keywords: original(transport=httpx.MockTransport(respond))
    )


@pytest.mark.parametrize("repository", ["marvinbuss/caller-ai", "marvinbuss/allegro"])
def test_the_repository_id_guards_delivery_before_and_after_the_rename(
    execution_case, monkeypatch, repository
):
    # Feature 008 (R5): the guard is the repository ID; the API follows the repository's name.
    module, inputs, values, _commands, _blobs, _execute = execution_case
    assert module.REPOSITORY_ID == "1430241032"
    values["GITHUB_REPOSITORY"] = repository
    assert module.require_context(inputs, "plan", values)["run_id"] == "123"
    seen = []
    protected_api(module, monkeypatch, seen)
    module.verify_environment_protection(
        inputs,
        "apply",
        {
            "GITHUB_TOKEN": "synthetic-token",
            "GITHUB_REPOSITORY": repository,
            "TF_DEPLOYMENT_ENVIRONMENT": "dev",
        },
    )
    assert seen == [f"/repos/{repository}/branches/main", f"/repos/{repository}/environments/dev"]


@pytest.mark.parametrize("identifier", [None, "", "1430241033", " 1430241032", "0"])
def test_another_repository_id_is_refused(execution_case, identifier):
    module, inputs, values, _commands, _blobs, _execute = execution_case
    if identifier is None:
        values.pop("GITHUB_REPOSITORY_ID")
    else:
        values["GITHUB_REPOSITORY_ID"] = identifier
    with pytest.raises(ValueError, match="terraform_delivery_context_invalid"):
        module.require_context(inputs, "plan", values)


@pytest.mark.parametrize(
    "repository",
    [
        "",
        "marvinbuss",
        "marvinbuss/allegro/branches",
        "marvinbuss/..",
        "marvin_buss/allegro",
        "marvinbuss/allegro?x=1",
        "https://github.com/marvinbuss/allegro",
        "marvinbuss/allegro ",
    ],
)
def test_an_invalid_repository_value_is_refused(execution_case, monkeypatch, repository):
    module, inputs, values, _commands, _blobs, _execute = execution_case
    values["GITHUB_REPOSITORY"] = repository
    with pytest.raises(ValueError, match="terraform_delivery_context_invalid"):
        module.require_context(inputs, "plan", values)
    seen = []
    protected_api(module, monkeypatch, seen)
    with pytest.raises(ValueError, match="terraform_environment_unprotected"):
        module.verify_environment_protection(
            inputs,
            "apply",
            {
                "GITHUB_TOKEN": "synthetic-token",
                "GITHUB_REPOSITORY": repository,
                "TF_DEPLOYMENT_ENVIRONMENT": "dev",
            },
        )
    assert seen == []


def test_output_only_plan_changes_are_not_skipped(delivery_case):
    module, _directory, _backend, _variables = delivery_case
    assert (
        module.plan_changes(
            {
                "resource_changes": [],
                "output_changes": {"environment": {"actions": ["update"]}},
            }
        )
        == 1
    )


def test_reusable_workflows_keep_plan_apply_and_bootstrap_protected():
    import re

    import yaml

    directory = SCRIPTS.parents[2] / ".github/workflows"
    reusable_path = directory / "terraform-deploy.yml"
    source = reusable_path.read_text(encoding="utf-8")
    workflow = yaml.load(source, Loader=yaml.BaseLoader)
    assert set(workflow["on"]) == {"workflow_call"}
    assert workflow["on"]["workflow_call"]["inputs"]["apply_changes"]["default"] == "false"
    assert set(workflow["jobs"]) == {"plan", "apply"}
    # An empty plan is still applied, so the environment check runs on a repeat run.
    apply_condition = workflow["jobs"]["apply"]["if"]
    assert "inputs.apply_changes" in apply_condition
    assert "needs.plan.result == 'success'" in apply_condition
    assert "outputs.changes" not in apply_condition
    assert "needs.plan.outputs.plan_sha256" in source
    assert "--expected-plan-sha256" in source
    assert "refs/heads/main" in source and "workflow_dispatch" in source
    # Feature 008 (R5): guarded by the repository ID, which survives the rename.
    assert workflow["jobs"]["plan"]["if"].startswith("github.repository_id == '1430241032' && ")
    assert "github.repository ==" not in source
    assert "upload-artifact" not in source and "download-artifact" not in source
    assert "terraform apply" not in source and "-auto-approve" not in source
    for operation in ("plan", "apply"):
        job = workflow["jobs"][operation]
        assert job["environment"] == "${{ inputs.environment }}"
        assert job["env"]["TF_DEPLOYMENT_ENVIRONMENT"] == "${{ inputs.environment }}"
        assert job["permissions"]["contents"] == "read"
        assert job["permissions"]["id-token"] == "write"
        assert any("--operation guard" in step.get("run", "") for step in job["steps"])
        assert all(
            "@" not in step.get("uses", "") or re.search(r"@[a-f0-9]{40}$", step["uses"])
            for step in job["steps"]
        )
    for name, stack in (
        ("terraform-state.yml", "state"),
        ("terraform-bootstrap.yml", "bootstrap"),
        ("terraform-app-environment.yml", "app_environment"),
    ):
        caller = yaml.load((directory / name).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        assert set(caller["on"]) == {"workflow_dispatch"}
        assert caller["jobs"]["deploy"]["uses"] == "./.github/workflows/terraform-deploy.yml"
        assert caller["jobs"]["deploy"]["with"]["root"] == stack
        assert "slug" not in caller["jobs"]["deploy"]["with"]
        assert "inherit" not in json.dumps(caller)
        # A reusable workflow sees an environment secret only when the caller passes it by name.
        passed = caller["jobs"]["deploy"].get("secrets", {})
        expected = {"AZURE_CLIENT_ID", "AZURE_TENANT_ID", "AZURE_SUBSCRIPTION_ID"}
        if stack == "app_environment":
            expected.add("MANAGEMENT_SIGNIN_SECRET")
        assert set(passed) == expected
        assert all(passed[key] == "${{ secrets." + key + " }}" for key in expected)
    declared = workflow["on"]["workflow_call"]["secrets"]
    assert {key for key, value in declared.items() if value.get("required") == "true"} == {
        "AZURE_CLIENT_ID",
        "AZURE_TENANT_ID",
        "AZURE_SUBSCRIPTION_ID",
    }
    assert declared["MANAGEMENT_SIGNIN_SECRET"]["required"] == "false"


def _state_values(variables):
    return {
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REPOSITORY": "marvinbuss/caller-ai",
        "GITHUB_REPOSITORY_ID": "1430241032",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": "a" * 40,
        "GITHUB_RUN_ID": "123",
        "GITHUB_RUN_ATTEMPT": "1",
        "TF_DEPLOYMENT_ENVIRONMENT": "dev",
        "ACTIONS_ID_TOKEN_REQUEST_URL": "https://token.actions.githubusercontent.com/fixture",
        "ACTIONS_ID_TOKEN_REQUEST_TOKEN": "synthetic-request-token",
        "GITHUB_TOKEN": "synthetic-github-token",
        **{
            "ARM_" + key.upper(): variables[key]
            for key in ("subscription_id", "tenant_id", "client_id")
        },
    }


@pytest.fixture
def state_case(delivery_case, monkeypatch):
    import subprocess

    module, directory, _backend, variables = delivery_case
    inputs = module.load_inputs("dev", "state", "tfplans", directory=directory)
    monkeypatch.setattr(module, "require_toolchain", lambda: Path("terraform"))
    log = {"commands": [], "blob": False, "migrate_failures": 0, "migrated": False, "override": []}

    def execute(command, *, directory, values, timeout):
        log["commands"].append(command)
        if command[0] == "terraform":
            override = inputs.root / module.LOCAL_BACKEND_OVERRIDE
            log["override"].append(
                (command[1], override.exists() and 'backend "local"' in override.read_text())
            )
        output, code = "", 0
        if command[:4] == ["az", "storage", "blob", "exists"]:
            output = json.dumps({"exists": log["blob"]})
        elif command[1] == "plan":
            path = next(v.removeprefix("-out=") for v in command if v.startswith("-out="))
            Path(path).write_bytes(b"synthetic")
            code = 2
        elif command[1] == "show":
            output = json.dumps({"resource_changes": [{"change": {"actions": ["create"]}}]})
        elif command[1] == "init" and "-migrate-state" in command:
            if log["migrate_failures"] > 0:
                log["migrate_failures"] -= 1
                code = 1
            else:
                log["blob"] = True
                log["migrated"] = True
        return subprocess.CompletedProcess(command, code, stdout=output, stderr="")

    return module, inputs, _state_values(variables), log, execute


def test_state_create_plans_only_without_the_confirmation(state_case):
    module, inputs, values, log, execute = state_case
    report = module.state_create(inputs, values=values, runner=execute)
    assert report["result"] == "terraform_state_planned"
    assert not any(c[1] == "apply" for c in log["commands"] if c[0] == "terraform")
    assert not (inputs.root / module.LOCAL_BACKEND_OVERRIDE).exists()


def test_state_create_uses_a_local_backend_until_the_migration(state_case):
    # Terraform refuses to plan a root with an uninitialized azurerm backend block.
    module, inputs, values, log, execute = state_case
    module.state_create(
        inputs, confirm_apply=True, values=values, runner=execute, sleep=lambda seconds: None
    )
    first_init = next(c for c in log["commands"] if c[1] == "init")
    assert "-backend=false" not in first_init
    assert all(present for step, present in log["override"] if step in ("plan", "apply"))
    migration = [present for step, present in log["override"] if step == "init"][-1]
    assert migration is False
    assert not (inputs.root / module.LOCAL_BACKEND_OVERRIDE).exists()


def test_state_create_applies_migrates_and_removes_local_state(state_case):
    module, inputs, values, log, execute = state_case
    (inputs.root / "terraform.tfstate").write_text("{}")
    try:
        report = module.state_create(
            inputs,
            confirm_apply=True,
            values=values,
            runner=execute,
            sleep=lambda seconds: None,
        )
        assert report["result"] == "terraform_state_created"
        assert log["migrated"] and not (inputs.root / "terraform.tfstate").exists()
        init = next(c for c in log["commands"] if "-migrate-state" in c)
        assert "-force-copy" in init
    finally:
        (inputs.root / "terraform.tfstate").unlink(missing_ok=True)


def test_state_create_retries_migration_for_role_propagation(state_case):
    module, inputs, values, log, execute = state_case
    log["migrate_failures"] = 2
    pauses = []
    report = module.state_create(
        inputs,
        confirm_apply=True,
        values=values,
        runner=execute,
        sleep=pauses.append,
    )
    assert report["result"] == "terraform_state_created" and len(pauses) == 2


def test_state_create_keeps_local_state_when_migration_fails(state_case):
    module, inputs, values, log, execute = state_case
    log["migrate_failures"] = 99
    (inputs.root / "terraform.tfstate").write_text("{}")
    try:
        with pytest.raises(ValueError, match="terraform_state_migration_failed"):
            module.state_create(
                inputs,
                confirm_apply=True,
                values=values,
                runner=execute,
                sleep=lambda seconds: None,
                attempts=3,
            )
        assert (inputs.root / "terraform.tfstate").exists()
        assert not (inputs.root / module.LOCAL_BACKEND_OVERRIDE).exists()
    finally:
        (inputs.root / "terraform.tfstate").unlink(missing_ok=True)


def test_state_create_refuses_an_existing_state_blob_and_other_roots(state_case, delivery_case):
    module, inputs, values, log, execute = state_case
    log["blob"] = True
    with pytest.raises(ValueError, match="terraform_state_exists"):
        module.state_create(
            inputs,
            confirm_apply=True,
            values=values,
            runner=execute,
        )
    _module, directory, _backend, _variables = delivery_case
    other = module.load_inputs("dev", "bootstrap", "tfplans", directory=directory)
    with pytest.raises(ValueError, match="terraform_state_create_forbidden"):
        module.state_create(other, values=values, runner=execute)


def test_expect_no_changes_fails_when_the_plan_has_changes(execution_case):
    module, inputs, values, _commands, _blobs, execute = execution_case
    with pytest.raises(ValueError, match="terraform_unexpected_changes"):
        module.deliver(
            inputs,
            "plan",
            expect_no_changes=True,
            values=values,
            runner=execute,
            protection_checker=lambda *a: None,
        )


def test_destroy_is_refused_for_the_state_root_and_needs_a_saved_plan(
    execution_case, delivery_case
):
    module, inputs, values, commands, blobs, execute = execution_case
    _module, directory, _backend, _variables = delivery_case
    state = module.load_inputs("dev", "state", "tfplans", directory=directory)
    with pytest.raises(ValueError, match="terraform_destroy_forbidden"):
        module.deliver(state, "plan", destroy=True, values=values, runner=execute)
    assert commands == []
    assert (
        module.plan_changes(
            {"resource_changes": [{"change": {"actions": ["delete"]}}]}, allow_delete=True
        )
        == 1
    )
    module.deliver(
        inputs,
        "plan",
        destroy=True,
        values=values,
        runner=execute,
        protection_checker=lambda *a: None,
    )
    assert any("-destroy" in c for c in commands if c[:2] == ["terraform", "plan"])
    assert json.loads(blobs[next(n for n in blobs if n.endswith("manifest.json"))])["destroy"]


def test_the_apply_job_checks_the_environment_and_callers_offer_the_new_inputs():
    import yaml

    directory = SCRIPTS.parents[2] / ".github/workflows"
    reusable = yaml.load(
        (directory / "terraform-deploy.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )
    steps = reusable["jobs"]["apply"]["steps"]
    names = [step["name"] for step in steps]
    check = next(step for step in steps if step["name"] == "Check the deployed environment")
    assert names.index(check["name"]) > names.index(
        "Apply only the reviewed checksum-bound saved plan"
    )
    assert "check_environment.py" in check["run"] and "--manifest" in check["run"]
    assert "--functional" in check["run"]
    assert "app_environment" in check["if"] and "destroy" in check["if"]
    # The OIDC assertion expires during a long apply, so the check signs in again first.
    login = steps[names.index(check["name"]) - 1]
    assert login["uses"].startswith("azure/login@") and login["if"] == check["if"]
    inputs = reusable["on"]["workflow_call"]["inputs"]
    assert {"expect_no_changes", "destroy"} <= set(inputs)
    for name, destroy in (
        ("terraform-state.yml", False),
        ("terraform-bootstrap.yml", True),
        ("terraform-app-environment.yml", True),
    ):
        caller = yaml.load((directory / name).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        offered = set(caller["on"]["workflow_dispatch"]["inputs"])
        assert ("destroy" in offered) is destroy and "expect_no_changes" in offered


def test_state_create_runs_locally_with_the_cli_login_and_no_github_context(state_case):
    module, inputs, _values, log, _execute = state_case
    seen = []

    def execute(command, *, directory, values, timeout):
        seen.append((command, values))
        return _execute(command, directory=directory, values=values, timeout=timeout)

    module.state_create(inputs, confirm_apply=True, values={}, runner=execute, sleep=lambda s: None)
    assert all(env["ARM_USE_CLI"] == "true" and env["ARM_USE_OIDC"] == "false" for _, env in seen)
    migration = next(c for c, _ in seen if "-migrate-state" in c)
    assert "-backend-config=use_cli=true" in migration and "-reconfigure" not in migration
    assert log["migrated"]
