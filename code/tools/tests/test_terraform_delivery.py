"""Offline contracts for protected, exact-plan Terraform delivery."""

import json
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
    for key in ("management_shell", "shell_v2"):  # Console v2 is selected in int only.
        del document["app_environment"]["application"][key]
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
    assert set(app.variables["state"]) == {
        "resource_group_name",
        "storage_account_name",
        "container_name",
    }
    assert app.variables["state"]["container_name"] == "tfstate"
    assert "evaluation" not in app.variables["app_environment"]


@pytest.mark.parametrize("stack", ["state", "bootstrap", "app_environment"])
def test_the_example_stage_can_not_be_delivered(monkeypatch, stack):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import terraform_delivery as module

    assert (module.ENVIRONMENTS.parent / "examples/tst/tst.tfvars.json").is_file()
    with pytest.raises(ValueError, match="terraform_delivery_inputs_invalid"):
        module.load_inputs("tst", stack, "tfplans-tst")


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


SPEECH_MODEL = "module.model_access.azurerm_cognitive_deployment.audio[0]"


def test_only_the_text_model_deployment_may_be_replaced(delivery_case):
    module, _directory, _backend, _variables = delivery_case
    text = "module.model_access.azurerm_cognitive_deployment.text"
    for actions in (["delete", "create"], ["create", "delete"]):
        change = {"address": text, "change": {"actions": actions}}
        assert module.plan_changes({"resource_changes": [change]}) == 1
    for address, actions in (
        (text, ["delete"]),
        ("module.model_access.azurerm_cognitive_deployment.live", ["delete"]),
        (SPEECH_MODEL, ["delete", "create"]),
        (SPEECH_MODEL, ["create", "delete"]),
        ("module.model_access.azurerm_cognitive_deployment.live", ["delete", "create"]),
        ("module.data_store.azurerm_cosmosdb_account.this", ["delete", "create"]),
        ("azapi_resource.recordings[0]", ["create", "delete"]),
        ("azapi_resource.recording_container[0]", ["delete", "create"]),
        ("azapi_resource.recording_policy[0]", ["delete"]),
    ):
        change = {"address": address, "change": {"actions": actions}}
        with pytest.raises(ValueError, match="terraform_destructive_plan_blocked"):
            module.plan_changes({"resource_changes": [change]})


EVALUATION = (
    "terraform_data.synthetic_evidence[0]",
    'azurerm_cognitive_account.synthetic["model"]',
    'azurerm_cognitive_account.synthetic["language"]',
    "azurerm_cognitive_deployment.synthetic[0]",
    'module.synthetic_endpoint["model"].azurerm_private_endpoint.this',
    'module.synthetic_endpoint["language"].azurerm_private_endpoint.this',
)


def evaluation_teardown(*others):
    deleted = [{"address": a, "change": {"actions": ["delete"]}} for a in EVALUATION]
    unchanged = [
        {
            "address": "module.data_store.azurerm_cosmosdb_account.this",
            "change": {"actions": ["no-op"]},
        },
        {"address": "data.azurerm_client_config.current", "change": {"actions": ["read"]}},
    ]
    return {
        "resource_changes": [*unchanged, *deleted, *others],
        "output_changes": {"evaluation_services": {"actions": ["update"]}},
    }


def test_removable_evaluation_teardown_needs_no_destroy_plan(delivery_case):
    module, _directory, _backend, _variables = delivery_case
    assert module.REMOVABLE == frozenset(EVALUATION)
    assert module.plan_changes(evaluation_teardown()) == 7
    assert module.plan_changes(evaluation_teardown(), allow_delete=True) == 7


def test_removable_exception_refuses_every_other_deletion_plan(delivery_case):
    module, _directory, _backend, _variables = delivery_case
    plans = [
        {"resource_changes": [{"address": a, "change": {"actions": ["delete"]}}]}
        for a in EVALUATION
    ]
    teardown = evaluation_teardown()
    subset = teardown["resource_changes"][:-1]
    plans.append({"resource_changes": subset})
    plans.append({"resource_changes": [*subset, subset[-1], teardown["resource_changes"][-1]]})
    for address in EVALUATION:
        for actions in (["delete", "create"], ["create", "delete"]):
            replaced = [
                {"address": a, "change": {"actions": actions if a == address else ["no-op"]}}
                for a in EVALUATION
            ]
            plans.append({"resource_changes": replaced})
    for address, actions in (
        ("azapi_resource.recordings[0]", ["create"]),
        ("module.data_store.azurerm_cosmosdb_account.this", ["update"]),
        ('azurerm_cognitive_account.synthetic["model"]', ["update"]),
        ("module.model_access.azurerm_cognitive_deployment.text", ["delete", "create"]),
        ("module.data_store.azurerm_cosmosdb_account.this", ["delete"]),
        ("azurerm_cognitive_account.synthetic", ["delete"]),
        ('module.synthetic_endpoint["other"].azurerm_private_endpoint.this', ["delete"]),
    ):
        plans.append(evaluation_teardown({"address": address, "change": {"actions": actions}}))
    for plan in plans:
        with pytest.raises(ValueError, match="terraform_destructive_plan_blocked"):
            module.plan_changes(plan)


EVALUATION_GRANTS = (
    'module.data_store.azurerm_cosmosdb_sql_role_assignment.this["management/evaluation-control"]',
    'module.data_store.azurerm_cosmosdb_sql_role_assignment.this["management/evaluation-records"]',
    'module.data_store.azurerm_cosmosdb_sql_role_assignment.this["management/evaluation-audit"]',
    "azurerm_role_assignment.evaluation[0]",
)
CONSOLE_UPDATE = {
    "address": "module.management_app.azurerm_container_app.this",
    "change": {"actions": ["update"]},
}


def deletions(*addresses):
    return [{"address": address, "change": {"actions": ["delete"]}} for address in addresses]


def test_the_evaluation_switch_may_delete_its_four_grants(delivery_case):
    module, _directory, _backend, _variables = delivery_case
    assert module.SWITCHED_GRANTS == frozenset(EVALUATION_GRANTS)
    # Some are already gone after an apply that failed halfway.
    for grants in (EVALUATION_GRANTS, EVALUATION_GRANTS[2:], EVALUATION_GRANTS[:1]):
        plan = {"resource_changes": [*deletions(*grants), CONSOLE_UPDATE]}
        assert module.plan_changes(plan) == len(grants) + 1
        assert module.plan_changes(plan, allow_delete=True) == len(grants) + 1


def test_taking_the_speech_model_out_may_delete_its_deployment(delivery_case):
    module, _directory, _backend, _variables = delivery_case
    for others in ([], [CONSOLE_UPDATE], deletions(*EVALUATION_GRANTS)):
        plan = {"resource_changes": [*deletions(SPEECH_MODEL), *others]}
        assert module.plan_changes(plan) == 1 + len(others)


TEXT_MODEL = "module.model_access.azurerm_cognitive_deployment.text"
FAST_TEXT_MODEL = "module.model_access.azurerm_cognitive_deployment.text_fast[0]"
GONE = {"app_environment": {"value": {"model": {"text": {"deployment": "gpt-6.2-sol"}}}}}
EMPTY = {"app_environment": {"value": {"model": {"text_fast": None}}}}
NAMED = {"app_environment": {"value": {"model": {"text_fast": {"deployment": "gpt-6-luna"}}}}}


@pytest.mark.parametrize(
    ("address", "actions", "variables", "accepted"),
    [
        (FAST_TEXT_MODEL, ["create"], NAMED, True),
        (FAST_TEXT_MODEL, ["delete"], GONE, True),
        (FAST_TEXT_MODEL, ["delete"], EMPTY, True),
        (FAST_TEXT_MODEL, ["delete"], NAMED, False),
        # A plan that doesn't show the file proves nothing.
        *(
            (FAST_TEXT_MODEL, ["delete"], unreadable, False)
            for unreadable in (
                None,
                {},
                {"app_environment": None},
                {"app_environment": {"value": None}},
                {"app_environment": {"value": {"model": None}}},
            )
        ),
        (FAST_TEXT_MODEL, ["delete", "create"], GONE, False),
        (FAST_TEXT_MODEL, ["delete", "create"], NAMED, False),
        (FAST_TEXT_MODEL, ["create", "delete"], NAMED, False),
        (FAST_TEXT_MODEL.replace("[0]", "[1]"), ["delete"], GONE, False),
        (TEXT_MODEL, ["delete"], GONE, False),
        (TEXT_MODEL, ["delete"], NAMED, False),
        # A model change replaces it, as before this feature.
        (TEXT_MODEL, ["delete", "create"], GONE, True),
    ],
)
def test_only_a_fast_text_model_that_the_file_no_longer_names_may_be_deleted(
    delivery_case, address, actions, variables, accepted
):
    module, _directory, _backend, _variables = delivery_case
    change = {"address": address, "change": {"actions": actions}}
    runtime = {"address": module.RUNTIME_APP, "change": {"actions": ["update"]}}
    for changes in ([change], [change, runtime], [runtime, change]):
        plan = {"resource_changes": changes, "variables": variables}
        if accepted:
            assert module.plan_changes(plan) == len(changes)
        else:
            with pytest.raises(ValueError, match="terraform_destructive_plan_blocked"):
                module.plan_changes(plan)


VOICE_PLACES = tuple(
    f"module.model_access.azurerm_cognitive_deployment.{name}[0]"
    for name in ("live", "live_alternate")
)
DEPLOYMENT, MODEL = "CALLER_LIVE_DEPLOYMENT", "CALLER_LIVE_MODEL"
# Neither setting of the runtime is there, so it uses gpt-live-1.
NO_SETTING = object()
OLD, NEW = "gpt-live-1", "gpt-live-1.1"


def runtime_env(*entries):
    env = [{"name": "CALLER_MODE", "secret_name": None, "value": "live"}, *entries]
    return {"template": [{"container": [{"env": env}]}]}


def setting(name, value):
    return {"name": name, "secret_name": None, "value": value}


VOICE_PAIR = (setting(DEPLOYMENT, NEW), setting(MODEL, NEW))
# The voice that steps in may still be the one that goes.
OTHER_PAIR = (
    setting("CALLER_LIVE_OTHER_DEPLOYMENT", OLD),
    setting("CALLER_LIVE_OTHER_MODEL", OLD),
)


def voice_settings(deployment, model=NEW):
    return runtime_env(setting(DEPLOYMENT, deployment), setting(MODEL, model))


def runtime_app(before, after, actions=("update",)):
    """The runtime in a plan, with both settings, without them, or with any other content."""
    states = {}
    for moment, value in (("before", before), ("after", after)):
        if value is NO_SETTING:
            value = runtime_env()
        elif isinstance(value, str):
            value = voice_settings(value)
        states[moment] = value
    return {
        "address": "module.runtime_app.azurerm_container_app.this",
        "change": {"actions": list(actions), **states},
    }


def voice_change(place, deployment, *actions):
    return {"address": place, "change": {"actions": list(actions), "before": {"name": deployment}}}


@pytest.mark.parametrize("place", VOICE_PLACES)
@pytest.mark.parametrize(
    ("deployment", "before", "after", "accepted"),
    [
        (OLD, NEW, NEW, True),
        (OLD, runtime_env(*VOICE_PAIR, *OTHER_PAIR), NEW, True),
        (OLD, runtime_env(*OTHER_PAIR), NEW, False),
        (NEW, OLD, OLD, True),
        (NEW, NO_SETTING, NO_SETTING, True),
        ("voice-3", OLD, NEW, True),
        (OLD, voice_settings("voice-3", OLD), NEW, True),
        (OLD, NEW, OLD, False),
        (OLD, OLD, NEW, False),
        (OLD, NEW, NO_SETTING, False),
        (OLD, NO_SETTING, NEW, False),
        (OLD, NO_SETTING, NO_SETTING, False),
        (NEW, NEW, NEW, False),
        (None, NEW, NEW, False),
        *[
            case
            for unreadable in (
                None,
                {},
                {"template": []},
                {"template": [{"container": [{}]}]},
                {"template": [{"container": [{"env": [{"value": OLD}]}]}]},
                {"template": [{"container": [{"env": ["CALLER_MODE"]}]}]},
                {"template": runtime_env()["template"] * 2},
                {"template": [{"container": runtime_env()["template"][0]["container"] * 2}]},
                # Each of the two settings alone, twice, and with a value that names nothing.
                *[
                    runtime_env(*entries)
                    for one, other in (VOICE_PAIR, VOICE_PAIR[::-1])
                    for entries in (
                        [one],
                        [one, one],
                        [one, one, other],
                        [{**one, "value": ""}, other],
                        [{**one, "value": None}, other],
                        [{**one, "value": 1}, other],
                        [{**one, "value": "gpt live"}, other],
                        # Terraform leaves out a value that it doesn't know yet.
                        [{"name": one["name"], "secret_name": None}, other],
                        [{"name": one["name"], "secret_name": "voice", "value": ""}, other],
                    )
                ],
                voice_settings(NEW, "gpt-live-2"),
            )
            for case in ((OLD, unreadable, NEW, False), (OLD, NEW, unreadable, False))
        ],
    ],
)
def test_only_an_unused_voice_deployment_may_be_deleted(
    delivery_case, place, deployment, before, after, accepted
):
    module, _directory, _backend, _variables = delivery_case
    changes = [voice_change(place, deployment, "delete"), runtime_app(before, after)]
    for plan in ({"resource_changes": changes}, {"resource_changes": changes[::-1]}):
        if accepted:
            assert module.plan_changes(plan) == 2
        else:
            with pytest.raises(ValueError, match="terraform_destructive_plan_blocked"):
                module.plan_changes(plan)
        # A reviewed plan that removes the whole environment stays as it is.
        assert module.plan_changes(plan, allow_delete=True) == 2


@pytest.mark.parametrize("place", VOICE_PLACES)
def test_an_unused_voice_deployment_excuses_no_other_change(delivery_case, place):
    module, _directory, _backend, _variables = delivery_case
    unused = voice_change(place, OLD, "delete")
    runtime = runtime_app(NEW, NEW, ["no-op"])
    assert module.plan_changes({"resource_changes": [unused, runtime, CONSOLE_UPDATE]}) == 2
    moved = {**voice_change(place, OLD, "no-op"), "previous_address": place.removesuffix("[0]")}
    assert module.plan_changes({"resource_changes": [moved, runtime]}) == 0
    for changes in (
        [unused],
        [unused, runtime, runtime],
        [voice_change(place, OLD, "delete", "create"), runtime],
        [voice_change(place, OLD, "create", "delete"), runtime],
        [voice_change(place.removesuffix("[0]"), OLD, "delete"), runtime],
        [voice_change(place.replace("[0]", "[1]"), OLD, "delete"), runtime],
        [unused, runtime, *deletions("module.model_access.azurerm_cognitive_deployment.text")],
        [unused, runtime, *deletions(*EVALUATION)],
    ):
        with pytest.raises(ValueError, match="terraform_destructive_plan_blocked"):
            module.plan_changes({"resource_changes": changes})


@pytest.mark.parametrize(
    "others",
    [
        *[
            [{"address": address, "change": {"actions": actions}}]
            for address in EVALUATION_GRANTS
            for actions in (["delete", "create"], ["create", "delete"])
        ],
        deletions('module.data_store.azurerm_cosmosdb_sql_container.this["evaluation-records"]'),
        deletions(
            'module.data_store.azurerm_cosmosdb_sql_role_assignment.this["management/configuration"]'
        ),
        deletions("azurerm_role_assignment.evaluation"),
        deletions("module.evaluation_storage[0].azapi_resource.account"),
        deletions(*EVALUATION),
    ],
)
def test_the_evaluation_switch_excuses_no_other_deletion(delivery_case, others):
    module, _directory, _backend, _variables = delivery_case
    named = {item["address"] for item in others}
    grants = deletions(*[address for address in EVALUATION_GRANTS if address not in named])
    for changes in ([*grants, *others], [*others, *grants]):
        with pytest.raises(ValueError, match="terraform_destructive_plan_blocked"):
            module.plan_changes({"resource_changes": changes})


QUERY_ALERTS = "module.monitoring.azurerm_monitor_scheduled_query_rules_alert_v2.this"
LATENCY_ALERT = f'{QUERY_ALERTS}["latency"]'
MODEL_BUDGET = "module.monitoring.azurerm_consumption_budget_resource_group.models[0]"


def test_the_latency_alert_and_the_budget_may_be_deleted(delivery_case):
    module, _directory, _backend, _variables = delivery_case
    for removed in ([LATENCY_ALERT], [MODEL_BUDGET], [LATENCY_ALERT, MODEL_BUDGET]):
        for others in ([], [CONSOLE_UPDATE]):
            plan = {"resource_changes": [*deletions(*removed), *others]}
            assert module.plan_changes(plan) == len(removed) + len(others)


@pytest.mark.parametrize(
    "blocked",
    [
        *[
            {"address": address, "change": {"actions": actions}}
            for address in (LATENCY_ALERT, MODEL_BUDGET)
            for actions in (["delete", "create"], ["create", "delete"])
        ],
        *deletions(
            f'{QUERY_ALERTS}["dependency-failures"]',
            f'{QUERY_ALERTS}["model-failures"]',
            QUERY_ALERTS,
            "module.monitoring.azurerm_consumption_budget_resource_group.models",
            'module.monitoring.azurerm_monitor_metric_alert.this["runtime-5xx"]',
            "module.monitoring.azurerm_monitor_action_group.this",
            "module.monitoring.azurerm_log_analytics_workspace.this",
        ),
    ],
)
def test_no_other_part_of_the_monitoring_may_be_deleted(delivery_case, blocked):
    module, _directory, _backend, _variables = delivery_case
    allowed = [a for a in (LATENCY_ALERT, MODEL_BUDGET) if a != blocked["address"]]
    for changes in ([blocked], [*deletions(*allowed), blocked], [blocked, *deletions(*allowed)]):
        with pytest.raises(ValueError, match="terraform_destructive_plan_blocked"):
            module.plan_changes({"resource_changes": changes})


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


@pytest.fixture
def sharing_case(delivery_case):
    """The stage dev with the state account of int, which lies beside it."""
    import shutil

    module, directory, _backend, _variables = delivery_case
    shutil.copytree(module.ENVIRONMENTS / "int", directory / "int")
    path = directory / "dev" / "dev.tfvars.json"
    document = json.loads(path.read_text())
    document["environment"]["subscription_id"] = "00000000-0000-4000-8000-0000000000aa"
    document["app_environment"]["data_store"]["name"] = "cosmos-caller-dev"
    document["app_environment"]["secret_store"]["name"] = "kv-caller-dev"
    document["app_environment"]["model"]["account_name"] = "aif-caller-dev"
    document["state"] = {
        "shared_from": "int",
        "resource_group_name": document["state"]["resource_group_name"],
        "storage_account_name": document["state"]["storage_account_name"],
    }
    path.write_text(json.dumps(document))
    (directory / "dev" / "state.azurerm.tfbackend.json").unlink()
    for stack in ("bootstrap", "app_environment"):
        path = directory / "dev" / f"{stack}.azurerm.tfbackend.json"
        path.write_text(
            json.dumps(json.loads(path.read_text()) | {"container_name": "tfstate-dev"})
        )
    return module, directory


def test_a_sharing_stage_reads_its_own_container_and_has_no_state_root(sharing_case):
    module, directory = sharing_case
    app = module.load_inputs("dev", "app_environment", "tfplans-dev", directory=directory)
    assert app.variables["state"]["container_name"] == "tfstate-dev"
    assert "shared_from" not in app.variables["state"]
    assert module.load_inputs("dev", "bootstrap", "tfplans-dev", directory=directory)
    with pytest.raises(ValueError, match="terraform_delivery_inputs_invalid"):
        module.load_inputs("dev", "state", "tfplans-dev", directory=directory)


@pytest.mark.parametrize("plans", ["tfplans", "tfplans-tst", "tfplans-dev-two"])
@pytest.mark.parametrize("stack", ["bootstrap", "app_environment"])
def test_a_sharing_stage_keeps_its_plans_only_in_its_own_container(sharing_case, stack, plans):
    module, directory = sharing_case
    with pytest.raises(ValueError, match="terraform_delivery_inputs_invalid"):
        module.load_inputs("dev", stack, plans, directory=directory)


@pytest.mark.parametrize("stack", ["bootstrap", "app_environment"])
@pytest.mark.parametrize("public", [None, "tfstate-dev", "tfplans-dev"])
def test_a_sharing_stage_checks_its_containers_but_not_the_account(
    execution_case, sharing_case, stack, public
):
    import subprocess

    module, directory = sharing_case
    _module, _inputs, values, commands, _blobs, execute = execution_case
    inputs = module.load_inputs("dev", stack, "tfplans-dev", directory=directory)
    values["ARM_SUBSCRIPTION_ID"] = inputs.variables["environment"]["subscription_id"]

    def runner(command, **keywords):
        if command[:4] == ["az", "storage", "container", "show"] and public in command:
            commands.append(command)
            return subprocess.CompletedProcess(
                command, 0, stdout=json.dumps({"properties": {"publicAccess": "blob"}}), stderr=""
            )
        return execute(command, **keywords)

    def deliver(operation, run, **keywords):
        return module.deliver(
            inputs,
            operation,
            values=values,
            runner=run,
            protection_checker=lambda *args: None,
            **keywords,
        )

    if public is None:
        plan = deliver("plan", runner)
        deliver("apply", runner, expected_digest=plan["plan_sha256"])
        shown = [
            c[c.index("--name") + 1] for c in commands if c[1:4] == ["storage", "container", "show"]
        ]
        assert shown == ["tfstate-dev", "tfplans-dev"] * 2
    else:
        for operation in ("plan", "apply"):
            with pytest.raises(ValueError, match="terraform_storage_policy_invalid"):
                deliver(operation, runner, expected_digest="a" * 64)
        assert not any(command[:2] == ["terraform", "init"] for command in commands)
    assert not any(command[:4] == ["az", "storage", "account", "show"] for command in commands)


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


def planned(address, *actions, **values):
    return {"address": address, "change": {"actions": list(actions), **values}}


def plan_step(case, document, summary, *, storable=True, **options):
    """Run the plan step for this plan and return its result, or the code it stops with."""
    module, inputs, values, _commands, _blobs, execute = case

    def runner(command, **settings):
        result = execute(command, **settings)
        if command[:3] == ["terraform", "show", "-json"]:
            result.stdout = document if isinstance(document, str) else json.dumps(document)
        if "upload" in command and not storable:
            result.returncode = 1
        return result

    try:
        return module.deliver(
            inputs,
            "plan",
            values={**values, "GITHUB_STEP_SUMMARY": str(summary)},
            runner=runner,
            protection_checker=lambda *args: None,
            **options,
        )
    except ValueError as error:
        return str(error)


def test_the_plan_summary_shows_what_changes(execution_case, tmp_path, capsys):
    replaced = "module.model_access.azurerm_cognitive_deployment.text"
    document = {
        "resource_changes": [
            planned("azurerm_a.same", "no-op", before={"name": "MARK"}, after={"name": "MARK"}),
            planned("data.azurerm_b.read", "read", after={"name": "MARK"}),
            planned(
                "azurerm_c.changed",
                "update",
                before={
                    "backup": [{"MARK": 1}],
                    "fqdn": "MARK",
                    "MARK": 1,
                    "name": "MARK",
                    "network": [{"MARK": 1}],
                    "tags": {"MARK": "MARK"},
                    "value": "MARK old",
                },
                after={
                    "backup": [{"MARK": 2}],
                    "MARK": 2,
                    "identity": [{"type": "MARK"}],
                    "name": "MARK",
                    "network": [{"MARK": 1}],
                    "tags": None,
                    "value": "MARK new",
                },
                after_unknown={"fqdn": True, "identity": [{"MARK": True}], "network": [{}]},
                after_sensitive={"value": True},
            ),
            planned('azurerm_d.new["one"]', "create", after={"value": "MARK"}),
            planned(replaced, "delete", "create", before={"name": "MARK"}, after={"name": "MARK"}),
            planned(EVALUATION_GRANTS[3], "delete", before={"scope": "MARK"}, after=None),
        ],
        "output_changes": {
            "MARK": {"actions": ["update"], "before": "MARK", "after": "MARK new"},
            "same": {"actions": ["no-op"], "before": "MARK", "after": "MARK"},
        },
    }
    summary = tmp_path / "summary.md"
    summary.touch()
    result = plan_step(execution_case, document, summary)
    assert summary.read_text(encoding="utf-8") == (
        "2 to add, 1 to change, 2 to destroy\n\n"
        "1 object is replaced. It counts as one to add and one to destroy.\n\n"
        "Outputs that change: 1\n\n"
        "**Destroyed (1)**\n\n```text\nazurerm_role_assignment.evaluation[0]\n```\n\n"
        f"**Replaced (1)**\n\n```text\n{replaced}\n```\n\n"
        '**Added (1)**\n\n```text\nazurerm_d.new["one"]\n```\n\n'
        "**Changed (1)**\n\n```text\n"
        "azurerm_c.changed: backup, fqdn, identity, tags, value\n```\n"
    )
    assert result["changes"] == 5
    assert "MARK" not in json.dumps(result) + "".join(capsys.readouterr())


NOTHING = "0 to add, 0 to change, 0 to destroy\n\n"
STOPPED = "Stopped: `{}`. This plan was not stored and can't be applied.\n"


@pytest.mark.parametrize(
    "changes,outputs,options,outcome,expected",
    [
        ([], {}, {}, 0, NOTHING + "No changes.\n"),
        ([], {"a": {"actions": ["create"]}}, {}, 1, NOTHING + "Outputs that change: 1\n"),
        (
            [
                planned('a.b["<b>\n**"]', "update", before={"name": "x"}, after={"name": "x"}),
                {"change": {"actions": ["update"]}},
            ],
            {},
            {},
            2,
            "0 to add, 2 to change, 0 to destroy\n\nOutputs that change: 0\n\n"
            '**Changed (2)**\n\n```text\na.b["<b>?**"]\n(no address)\n```\n',
        ),
        (
            [planned("a" * 400_000, "create")] * 3,
            {},
            {},
            3,
            "3 to add, 0 to change, 0 to destroy\n\nOutputs that change: 0\n\n"
            f"**Added (3)**\n\n```text\n{'a' * 400_000}\n{'a' * 400_000}\n```\n\n"
            "Addresses left out because the list is too long: 1\n",
        ),
        (
            [planned("a.b", "create")],
            {},
            {"expect_no_changes": True},
            "terraform_unexpected_changes",
            "1 to add, 0 to change, 0 to destroy\n\n"
            + STOPPED.format("terraform_unexpected_changes")
            + "\nOutputs that change: 0\n\n**Added (1)**\n\n```text\na.b\n```\n",
        ),
        (
            [planned("a.b", "delete")],
            {},
            {},
            "terraform_destructive_plan_blocked",
            "0 to add, 0 to change, 1 to destroy\n\n"
            + STOPPED.format("terraform_destructive_plan_blocked")
            + "\nOutputs that change: 0\n\n**Destroyed (1)**\n\n```text\na.b\n```\n",
        ),
        (
            [planned("a.b", "delete"), "broken"],
            {},
            {},
            "terraform_destructive_plan_blocked",
            STOPPED.format("terraform_destructive_plan_blocked"),
        ),
        (
            [planned("a.b", "create"), planned("a.c", "forget")],
            {},
            {},
            "terraform_plan_invalid",
            STOPPED.format("terraform_plan_invalid"),
        ),
        (
            [planned("a.b", "create")],
            {"a": {"actions": ["forget"]}},
            {},
            "terraform_plan_invalid",
            STOPPED.format("terraform_plan_invalid"),
        ),
    ],
    ids=[
        "no-changes",
        "outputs-only",
        "unusual-addresses",
        "too-long",
        "unexpected",
        "blocked",
        "blocked-and-broken",
        "invalid",
        "invalid-output",
    ],
)
def test_the_plan_summary_covers_unusual_plans(
    execution_case, tmp_path, changes, outputs, options, outcome, expected
):
    summary = tmp_path / "summary.md"
    summary.touch()
    document = {"resource_changes": changes, "output_changes": outputs}
    result = plan_step(execution_case, document, summary, **options)
    assert (result["changes"] if isinstance(result, dict) else result) == outcome
    assert summary.read_text(encoding="utf-8") == expected


def test_a_plan_that_is_not_json_shows_only_that_it_was_stopped(execution_case, tmp_path):
    summary = tmp_path / "summary.md"
    summary.touch()
    assert plan_step(execution_case, '{"MARK', summary) == "terraform_plan_invalid"
    assert summary.read_text(encoding="utf-8") == STOPPED.format("terraform_plan_invalid")


def test_only_a_stored_plan_is_shown_and_an_unwritable_summary_stops_nothing(
    execution_case, tmp_path
):
    summary = tmp_path / "summary.md"
    summary.touch()
    document = {"resource_changes": [planned("a.b", "create")]}
    failure = plan_step(execution_case, document, summary, storable=False)
    assert failure == "terraform_delivery_command_failed"
    assert summary.read_text(encoding="utf-8") == ""
    execution_case[4].clear()
    assert plan_step(execution_case, document, tmp_path)["changes"] == 1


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
