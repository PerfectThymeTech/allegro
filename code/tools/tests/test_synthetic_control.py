"""Protected dispatch must not confuse a launch, projection or stale reply with success."""

from pathlib import Path

import pytest
from synthetic_fixtures import (
    fixed_clock,
    github_responses,
    redaction_sentinels,
    synthetic_environment,
)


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
