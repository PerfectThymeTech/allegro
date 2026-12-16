"""Protected dispatch must not confuse a launch, projection or stale reply with success."""

import hashlib
import json
from pathlib import Path

import pytest
from synthetic_fixtures import (
    fixed_clock,
    github_responses,
    redaction_sentinels,
    synthetic_environment,
)
from test_synthetic_controller import control as control
from test_synthetic_publication import image
from test_synthetic_worker import responses
from test_terraform_delivery import delivery_case as delivery_case
from test_terraform_delivery import evaluation_case as evaluation_case
from test_terraform_delivery import execution_case as execution_case


@pytest.fixture
def caller(monkeypatch):
    tools = Path(__file__).resolve().parents[1]
    monkeypatch.syspath_prepend(str(tools))
    monkeypatch.syspath_prepend(str(tools / "scripts"))
    from scripts import synthetic_control

    return synthetic_control


@pytest.mark.parametrize(
    "fault",
    ["attempt", "branch", "event", "workflow", "sha", "override", "review", "queue", "none"],
)
def test_only_original_approved_dispatch(caller, fault):
    record = synthetic_environment()
    run = github_responses()["dispatch"]
    inputs = {"operation": "run", "pr": 101, "sha": record["release"]["source_sha"]}
    approval = caller.approval_key(run, record)
    if fault == "attempt":
        run["run_attempt"] = 2
    elif fault == "branch":
        run["head_branch"] = "feature"
    elif fault == "event":
        run["event"] = "pull_request"
    elif fault == "workflow":
        run["path"] = ".github/workflows/images.yml"
    elif fault == "sha":
        inputs["sha"] = "0" * 40
    elif fault == "override":
        inputs["command"] = "override"
    elif fault == "review":
        record["release"]["digest"] = "sha256:" + "0" * 64
    now = fixed_clock(1800 if fault == "queue" else 200).timestamp()
    if fault == "none":
        grant = caller.grant(run, inputs, record, approval, now)
        assert grant["deadline"] == fixed_clock(1800).timestamp()
    else:
        with pytest.raises(ValueError):
            caller.grant(run, inputs, record, approval, now)


def test_each_http_action_has_a_distinct_non_reusable_audience(caller):
    binding = caller.new_binding(github_responses()["dispatch"], synthetic_environment())
    path = f"/v1/runs/{binding['execution_ref']}/cancel"
    audience = caller.audience("api", "POST", path, binding, {})
    assert audience.startswith("allegro:int-evaluation:v1:")
    for key, value in (("nonce", "new"), ("run_id", 106), ("deadline", 0)):
        assert caller.audience("api", "POST", path, {**binding, key: value}, {}) != audience
    assert caller.audience("other", "POST", path, binding, {}) != audience
    assert caller.audience("api", "GET", path, binding, {}) != audience
    assert caller.audience("api", "POST", path, binding, {"override": 1}) != audience


@pytest.mark.parametrize(
    "fault", ["start", "id", "extra", "stale", "substitute", "lost", "late", "early_pass", "none"]
)
def test_only_timely_joint_confirmation_passes(caller, fault, capsys):
    record = synthetic_environment()
    binding = caller.new_binding(github_responses()["dispatch"], record)
    clock = [fixed_clock(300).timestamp()]
    calls = []
    result = caller.summary(binding, "pass")
    sentinel = redaction_sentinels()["output"]

    def request(method, path, body):
        calls.append(path)
        if path == "/v1/runs":
            return {"status": "pending", "execution_ref": binding["execution_ref"]}
        if path.endswith("/cancel"):
            return {}
        if path.endswith("/confirm"):
            assert body == {"projection": caller.digest(result)}
            if fault == "lost":
                raise TimeoutError(sentinel)
            if fault == "late":
                clock[0] = binding["deadline"]
            if fault == "substitute":
                return {**result, "commit_sha": "d" * 40}
            return result
        if fault == "start":
            return {"status": "Started"}
        if fault == "id":
            return {"execution_ref": "old"}
        if fault == "early_pass":
            return result
        projection = result.copy()
        if fault == "extra":
            projection["sample"] = sentinel
        if fault == "stale":
            projection["execution_ref"] = "old"
        return {"status": "pending", "projection": projection}

    report = caller.observe(binding, request, lambda: clock[0], lambda _: None)
    assert report["status"] == ("pass" if fault == "none" else "fail")
    assert set(report) == set(result)
    assert sentinel not in str(report) + str(capsys.readouterr())
    if fault != "none":
        assert calls[-1] == f"/v1/runs/{binding['execution_ref']}/cancel"


@pytest.fixture
def promoted_smoke(caller, evaluation_case, control, monkeypatch):
    import synthetic_plan
    import synthetic_publication as publication
    from synthetic_evidence import sizing_fingerprint

    from synthetic_evaluation import worker

    delivery, deliver, commands, record, proof, status, plan_data, _ = evaluation_case
    github = github_responses()
    release, sizing = record["release"], record["sizing"]
    release["expected_counts"] = {"cases": 1, "checks": 3}
    release["fixture_hash"] = hashlib.sha256(worker.FIXTURE.read_bytes()).hexdigest()
    publication.review(release, github)
    manifest, layers = image(release)
    proof["release"] = release.copy()
    sizing["schedule"]["model_calls"] = 1
    subscription = record["evidence"][0]["value_or_ref"]["subscription_id"]
    sizing["fingerprint"] = sizing_fingerprint(record, subscription)
    container = {"image": f"{release['image']}@{release['digest']}"}
    job = {"name": record["names"]["job"], "template": [{"container": [container]}]}
    plan_data["resource_changes"].append(
        {"address": synthetic_plan.JOB, "change": {"actions": ["create"], "after": job}}
    )
    verified = []

    def verify(inputs, _values):
        candidate = inputs.variables["app_environment"]["synthetic_evaluation"]["release"]
        publication.review(candidate, github)
        publication.verify_image(
            candidate, github["artifact"], proof["release"], manifest, layers.__getitem__
        )
        verified.append(candidate["digest"])
        return {**proof, "reviewed_configuration": inputs.fingerprint}

    monkeypatch.setattr(delivery, "evaluation_publication", verify)
    plan = deliver()["plan_sha256"]
    assert deliver("apply", plan)["result"] == "terraform_plan_applied"
    assert verified == [release["digest"]] * 2
    assert sum(cmd[:2] == ["terraform", "apply"] for cmd in commands) == 1

    # Simulate the deployed template and separately initialized, frozen control record.
    control.record = record
    control.sizing = sizing
    props = control.responses["execution"]["properties"]
    for template in (control.expected["properties"]["template"], props["template"]):
        template["containers"][0]["image"] = container["image"]
    props["status"] = "Running"
    control.store.value.update(frozen=True, reviewed=caller.digest(record), consumers=0)
    status.update(control.maintenance("freeze"), resources={synthetic_plan.JOB: control.job})
    assert deliver("unfreeze", plan)["frozen"]
    assert not control.maintenance("unfreeze")["frozen"]
    dispatch = github["dispatch"]
    inputs = {"operation": "run", "sha": release["source_sha"], "pr": release["pr"]}
    binding = caller.grant(
        dispatch, inputs, record, caller.approval_key(dispatch, record), control.now()
    )
    return binding, deliver, plan


@pytest.mark.parametrize("scenario", ["success", "cancel", "runner_loss", "extra_field"])
def test_offline_smoke_journey(promoted_smoke, caller, control, scenario, monkeypatch, capsys):
    from synthetic_control import execution
    from synthetic_evaluation import supervisor, worker

    binding, deliver, plan = promoted_smoke
    release = binding["release"]
    props = control.responses["execution"]["properties"]
    ref = binding["execution_ref"]
    path = f"/v1/runs/{ref}"
    sentinel = redaction_sentinels()["output"]
    monkeypatch.setenv("RELEASE", json.dumps(release))
    monkeypatch.setenv("SIZING_FINGERPRINT", binding["fingerprint"])
    monkeypatch.setenv("MODEL_DEPLOYMENT", "gpt-6-luna")
    monkeypatch.setenv("LANGUAGE", "en")

    def job_request(operation, body):
        if operation == "claim":
            return control.claim(body) if "signature" in body else control.challenge(body)
        return control.message(operation, body)

    def evaluate(grant, message):
        worker.smoke_limit(release, control.sizing["workloads"]["ci"], control.sizing["schedule"])

        def transport(kind, payload, before_send):
            before_send()
            return {**responses()[kind], "diagnostic": sentinel}

        client = worker.Client(message, transport, control.now, grant["deadline"])
        return worker.score({k: client.call(k, v) for k, v in worker.payloads().items()})

    def request(method, route, body):
        if route == "/v1/runs":
            return control.start(body)
        if route == path + "/cancel":
            control.cancel(binding)
            return {}
        if route == path + "/confirm":
            return execution.confirm(control, binding, body)
        assert method == "GET" and route == path
        if scenario == "cancel":
            raise InterruptedError(sentinel)
        with monkeypatch.context() as clock:
            clock.setattr(supervisor.time, "time", control.now)
            assert supervisor.run(control.responses["start"]["name"], job_request, evaluate) == 0
        result = execution.observe(control, binding)
        if scenario == "extra_field":
            result["projection"]["output"] = sentinel
        return result

    if scenario == "runner_loss":
        control.start(binding)
        control.clock[0] = binding["deadline"]
        control.reconcile()
        assert control.store.value["run"]["decided_at"] == binding["deadline"]
    else:
        report = caller.observe(binding, request, control.now, lambda _: None)
        assert report == {
            "status": "pass" if scenario == "success" else "fail",
            "commit_sha": release["source_sha"],
            "image_digest": release["digest"],
            "model_version": release["model_version"],
            "execution_ref": ref,
            "counts": {"passed": int(scenario == "success"), "failed": int(scenario != "success")},
        }

    control.reconcile()
    with pytest.raises(ValueError):
        control.maintenance("freeze")
    posts = [path for method, path, _ in control.calls if method == "POST"]
    expected = [control.job + "/start"]
    if scenario != "success":
        expected.append(control.responses["start"]["id"] + "/stop")
    assert posts == expected
    control.clock[0] = binding["deadline"] + 60
    props["status"] = "Succeeded"
    props["endTime"] = fixed_clock(1850).isoformat()
    control.reconcile()
    assert control.store.value["run"]["status"] == ("pass" if scenario == "success" else "fail")
    frozen = control.maintenance("freeze")
    assert frozen["idle"] and frozen["frozen"]
    dispatch = {
        **github_responses()["dispatch"],
        "id": 106,
        "created_at": fixed_clock(1860).isoformat(),
    }
    fresh = caller.new_binding(dispatch, control.record)
    with pytest.raises(ValueError):
        control.start(fresh)
    # A rollback requires a fresh protected plan, not a second apply of the old one.
    with pytest.raises(ValueError, match="synthetic_existing_resource"):
        deliver("apply", plan, approve=False)
    assert sentinel not in str(capsys.readouterr())
