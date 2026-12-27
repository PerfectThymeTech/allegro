"""Read-only reporting must not become a validation dependency."""

import importlib
import os
import re
import shutil
import socket
import subprocess
import sys
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = ROOT / ".github/workflows"


def controller_snapshot(*, same_head=False):
    """Synthetic, normalized provider evidence. IDs intentionally run against time order."""
    previous, current = "a" * 40, "b" * 40
    common = dict(
        repository="PerfectThymeTech/allegro",
        workflow_id=398048547,
        path=".github/workflows/ci.yml",
        event="pull_request",
        run_attempt=1,
        head_repo="example/fork",
        pull_requests=[7],
    )
    return {
        "trigger": dict(
            common, id=100, head_sha=current, created_at="2026-12-17T10:05:00Z", status="queued"
        ),
        "target": dict(
            common,
            id=200,
            head_sha=current if same_head else previous,
            created_at="2026-12-17T10:02:00Z",
            status="in_progress",
        ),
        "pr": dict(number=7, state="open", draft=False, head_sha=current, head_repo="example/fork"),
        "commits_complete": True,
        "commits": [previous, current],
        "comparison": dict(base=previous, head=current, status="ahead"),
        "timeline_complete": True,
        "timeline": [
            {"event": "ready_for_review", "at": "2026-12-17T10:01:00Z"},
            {"event": "convert_to_draft", "at": "2026-12-17T10:03:00Z"},
            {"event": "ready_for_review", "at": "2026-12-17T10:04:00Z"},
        ],
    }


def controller_cases():
    for same_head in (False, True):
        first = controller_snapshot(same_head=same_head)
        label = "ready" if same_head else "revision"
        yield pytest.param((first, deepcopy(first), 200, None), id=label)
        for section, field, value in (
            ("pr", "head_sha", "c" * 40),
            ("trigger", "run_attempt", 2),
            ("trigger", "id", 101),
            ("target", "id", 201),
            ("target", "run_attempt", 2),
            ("target", "status", "completed"),
            ("target", "head_repo", "another/fork"),
            ("timeline", -1, {"event": "ready_for_review", "at": "2026-12-17T10:04:30Z"}),
        ):
            second = deepcopy(first)
            second[section][field] = value
            yield pytest.param(
                (first, second, None, (section, field, value)),
                id=f"{label}-recheck-{section}-{field}",
            )
        yield pytest.param((first, None, None, "unavailable"), id=f"{label}-recheck-error")

    cases = [
        ("duplicate-after-completion", "target", "status", "completed"),
        ("stale", "trigger", "head_sha", "c" * 40),
        ("cross-pr", "target", "pull_requests", [8]),
        ("ambiguous", "trigger", "pull_requests", [7, 8]),
        ("other-source", "target", "head_repo", "other/fork"),
        ("other-repository", "trigger", "repository", "other/project"),
        ("other-workflow", "target", "workflow_id", 457635107),
        ("other-path", "trigger", "path", ".github/workflows/windows-validation.yml"),
        ("rerun", "target", "run_attempt", 2),
        ("closed", "pr", "state", "closed"),
        ("tie", "target", "created_at", "2026-12-17T10:05:00Z"),
        ("not-ancestor", "comparison", "status", "diverged"),
        ("wrong-base", "comparison", "base", "c" * 40),
    ]
    for event in ("merge_group", "push", "workflow_dispatch"):
        for section in ("trigger", "target"):
            cases.append((f"{section}-{event}", section, "event", event))
    for label, section, field, value in cases:
        first = controller_snapshot()
        first[section][field] = value
        yield pytest.param((first, deepcopy(first), None, None), id=label)
    for status in ("queued", "in_progress"):
        first = controller_snapshot(same_head=True)
        first["target"].update(status=status, created_at="2026-12-17T10:04:01Z")
        yield pytest.param((first, deepcopy(first), None, None), id=f"protected-ready-{status}")


@pytest.fixture(params=list(controller_cases()))
def controller_pair(request):
    return deepcopy(request.param)


def test_paired_controller_evidence_has_only_the_intended_recheck_change(controller_pair):
    first, second, expected, change = controller_pair
    trigger, target = first["trigger"], first["target"]
    assert trigger["id"] != target["id"]
    if expected is not None:
        assert target["created_at"] < trigger["created_at"]
        assert expected == target["id"] > trigger["id"]
        if target["head_sha"] == trigger["head_sha"]:
            earlier, draft, ready = first["timeline"]
            assert earlier["at"] < target["created_at"] < draft["at"]
            assert draft["at"] < ready["at"] < trigger["created_at"]
        else:
            assert first["commits"] == [target["head_sha"], trigger["head_sha"]]
    if change == "unavailable":
        assert second is None
        return
    assert first is not second and first["target"] is not second["target"]
    if change:
        section, field, value = change
        assert second[section][field] == value != first[section][field]
        second[section][field] = first[section][field]
    assert first == second


@pytest.fixture
def cancel_target(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "code/tools/scripts"))

    def forbidden(*args, **kwargs):
        pytest.fail("decision attempted external action")

    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(Path, "write_text", forbidden)
    monkeypatch.setattr(Path, "write_bytes", forbidden)
    from ci_cancel import cancellation_target

    return cancellation_target


def test_cancel_only_a_rechecked_older_run(cancel_target, controller_pair, capsys):
    first, second, expected, _ = controller_pair
    original = deepcopy(controller_pair)
    assert cancel_target(first, second) == expected
    assert controller_pair == original and capsys.readouterr() == ("", "")


@pytest.mark.parametrize(
    ("section", "key", "invalid"),
    [
        ("trigger", "id", 200),
        ("target", "id", True),
        ("target", "run_attempt", True),
        ("target", "conclusion", "success"),
        ("trigger", "run_attempt", 2),
        ("trigger", "head_sha", "missing"),
        ("target", "created_at", "2026-02-30T10:00:00Z"),
        ("target", "created_at", "2026-12-17T10:06:00Z"),
        ("target", "pull_requests", []),
        ("pr", "draft", None),
        ("pr", "head_repo", None),
        ("pr", "error", "incomplete"),
        ("comparison", "head", "c" * 40),
        ("comparison", "status", "behind"),
        (None, "commits", ["b" * 40]),
        (None, "commits", ["b" * 40, "a" * 40]),
        (None, "commits", ["a" * 40, "a" * 40, "b" * 40]),
        (None, "commits_complete", False),
        (None, "error", "incomplete"),
    ],
)
def test_invalid_metadata_never_supplies_a_target(cancel_target, section, key, invalid):
    snapshot = controller_snapshot()
    (snapshot[section] if section else snapshot)[key] = invalid
    assert cancel_target(snapshot, deepcopy(snapshot)) is None


def test_latest_ready_boundary_is_strict_and_protects_new_work(cancel_target):
    snapshot = controller_snapshot(same_head=True)
    earlier, draft, ready = snapshot["timeline"]
    for changes in (
        {"timeline_complete": False},
        {"timeline": []},
        {"timeline": [earlier, draft]},
        {"timeline": [earlier, draft, ready, ready]},
        {"timeline": [ready, draft, earlier]},
        {"timeline": [dict(ready, at=snapshot["target"]["created_at"])]},
        {"timeline": [dict(ready, at=snapshot["trigger"]["created_at"])]},
        {"pr": snapshot["pr"] | {"draft": True}},
    ):
        invalid = snapshot | changes
        assert cancel_target(invalid, deepcopy(invalid)) is None
    snapshot["target"]["status"] = "queued"
    assert cancel_target(snapshot, deepcopy(snapshot)) == 200
    snapshot["target"]["status"] = "completed"
    assert cancel_target(snapshot, deepcopy(snapshot)) is None


def test_recheck_rejects_missing_or_changed_proof_even_if_still_plausible(cancel_target):
    first = controller_snapshot()
    for section in first:
        second = deepcopy(first)
        del second[section]
        assert cancel_target(first, second) is None
    for invalid in (None, {}, [], {"error": "unavailable"}):
        assert cancel_target(invalid, invalid) is None
    second = deepcopy(first)
    second["target"]["status"] = "queued"
    assert cancel_target(first, second) is None
    second = deepcopy(first)
    second["trigger"]["run_attempt"] = True
    assert cancel_target(first, second) is None


@pytest.mark.parametrize("event", ["push", "merge_group", "workflow_dispatch"])
def test_no_non_pr_overlap_is_superseded(cancel_target, event):
    for i in range(3):
        evidence = controller_snapshot()
        evidence["trigger"].update(event=event, id=i + 1)
        evidence["target"].update(event=event, id=i + 10)
        assert cancel_target(evidence, deepcopy(evidence)) is None


@pytest.fixture
def delivery(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "code/tools/scripts"))
    import ci_delivery

    return ci_delivery


def test_foundation_retains_independent_gates_and_full_ubuntu_work():
    ci = yaml.load((WORKFLOWS / "ci.yml").read_text(), Loader=yaml.BaseLoader)
    assert ci["permissions"] == {"contents": "read"}
    assert {"pull_request", "merge_group", "push"} <= ci["on"].keys()
    jobs = ci["jobs"]
    assert {jobs[k]["name"] for k in ("project", "harness", "dependency-review")} == {
        "Project checks",
        "Harness checks",
        "Dependency review",
    }
    assert not {"harness", "dependency-review", "delivery"}.intersection(jobs["project"]["needs"])
    sdd = yaml.load((WORKFLOWS / "sdd-gates.yml").read_text(), Loader=yaml.BaseLoader)
    assert "SDD gates" in {job.get("name") for job in sdd["jobs"].values()}
    for name, suite in (
        ("native", "management-core"),
        ("browser", "management-browser"),
        ("runtime", "backend"),
    ):
        job = str(jobs[name])
        assert "ubuntu-24.04" in job
        assert job.count("ci.py test") == job.count(f"ci.py test --only {suite}") == 1
        assert "upload-artifact" not in job and "ci.py diagnostics" not in job
    for job in jobs.values():
        for step in job["steps"]:
            if "ci_observe.py" in step.get("run", ""):
                assert "always()" in step["if"] and step["continue-on-error"] == "true"
            if "uses" in step:
                assert re.search("@[0-9a-f]{40}$", step["uses"])


def test_normal_producers_have_no_delivery_wiring():
    scripts = ROOT / "code/tools/scripts"
    for path in (
        scripts / "ci.py",
        scripts / "run_pester.py",
        scripts / "test_images.py",
        scripts / "verify_terraform.py",
        WORKFLOWS / "ci.yml",
        WORKFLOWS / "windows-validation.yml",
    ):
        source = path.read_text(encoding="utf-8")
        assert not re.search(r"CI_DELIVERY_|ci_observe|ci_delivery|delivery-v1", source), path


@pytest.mark.parametrize(
    ("workflow", "required"),
    [
        (
            "ci.yml",
            {"native", "browser", "runtime", "images", "terraform", "e2e", "candidate-history"},
        ),
        ("windows-validation.yml", {"windows"}),
    ],
)
def test_draft_predictions_cannot_route_or_skip_validation(workflow, required):
    config = yaml.load((WORKFLOWS / workflow).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    assert not re.search(
        r"ci_impact|impact-v1|shadow|selection|github\.event\.pull_request\.draft",
        str(config),
        re.IGNORECASE,
    )
    for event in config["on"].values():
        if isinstance(event, dict):
            assert not {"paths", "paths-ignore"}.intersection(event)
    for name in required:
        job = config["jobs"][name]
        assert "if" not in job and "continue-on-error" not in job
        assert all("if" not in step and "continue-on-error" not in step for step in job["steps"])
    if workflow == "ci.yml":
        assert set(config["jobs"]["project"]["needs"]) == required
        assert config["jobs"]["project"]["if"] == "always()"


def test_offline_install_upgrade_and_rollback_preserve_commands(tmp_path, monkeypatch, capsys):
    source = ROOT / "code/tools/scripts"
    scripts = tmp_path / "code/tools/scripts"
    scripts.mkdir(parents=True)
    producers = ("ci", "run_pester", "verify_terraform", "smoke", "test_images")
    tools = ("ci_observe", "ci_delivery")
    for name in producers:
        shutil.copyfile(source / f"{name}.py", scripts / f"{name}.py")
    contract = Path("code/contracts/foundation.openapi.json")
    (tmp_path / contract).parent.mkdir()
    shutil.copyfile(ROOT / contract, tmp_path / contract)
    monkeypatch.syspath_prepend(str(scripts))
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    monkeypatch.setattr(socket, "create_connection", lambda *a, **kw: pytest.fail("network"))
    monkeypatch.setattr(shutil, "which", lambda _: "pwsh")
    monkeypatch.setattr(
        os, "environ", {"PYTEST_PLUGINS": "existing", "GH_TOKEN": "dummy", "GITHUB_TOKEN": "dummy"}
    )
    for name in producers + tools:
        # Restore even modules that were not loaded before this test.
        monkeypatch.setitem(sys.modules, name, None)
    calls = []

    def run(command, **options):
        calls.append((command, options))
        return SimpleNamespace(returncode=7 if command[0] == "pwsh" else 0)

    @contextmanager
    def spawn(command, *, cwd, env):
        calls.append((command, cwd, env))
        yield SimpleNamespace(wait=lambda timeout: 0), ci.ChildOutput()

    monkeypatch.setattr(subprocess, "run", run)

    def docker(*args):
        calls.append(args)
        if args[0] == "build":
            raise subprocess.TimeoutExpired("docker", 1)
        return "linux"

    def trace():
        calls.clear()
        for command in ("quick", "test", "e2e"):
            monkeypatch.setattr(sys, "argv", ["ci.py", command])
            ci.main()
        ci.run("uv", "run", "--project", "code/tools", "pytest", "code/tools/tests")
        assert pester.main(tmp_path) == 7
        calls.append(terraform.verification_environment(tmp_path))
        with pytest.raises(subprocess.TimeoutExpired):
            images.main()
        assert calls[-1][:2] == ("volume", "rm")
        return calls.copy()

    output = tmp_path / "output"
    output.mkdir()
    stale = output / "delivery-0.json"
    stale.write_bytes(b"old")
    empty = tmp_path / "empty"
    empty.mkdir()
    settings = [None, "", "bad\0path", str(stale), str(output), str(empty)]
    if os.name != "nt":
        link = tmp_path / "alias"
        link.symlink_to(empty, target_is_directory=True)
        settings.append(str(link))
    baseline = {}
    for stage in ("base", "upgrade", "rollback", "clean-install"):
        for name in producers + tools:
            sys.modules.pop(name, None)
        for name in tools:
            path = scripts / f"{name}.py"
            if stage == "rollback":
                path.unlink()
            elif stage != "base":
                shutil.copyfile(source / path.name, path)
        ci = importlib.import_module("ci")
        pester = importlib.import_module("run_pester")
        terraform = importlib.import_module("verify_terraform")
        images = importlib.import_module("test_images")
        assert not any(name in sys.modules for name in tools)
        monkeypatch.setattr(ci, "management_workspace", lambda: nullcontext(tmp_path))
        monkeypatch.setattr(ci, "owned_process", spawn)
        monkeypatch.setattr(images, "free_ports", lambda n: (8001, 8002))
        monkeypatch.setattr(images, "uuid4", lambda: SimpleNamespace(hex="fixture"))
        monkeypatch.setattr(images, "docker", docker)
        for setting in settings:
            for key in ("CI_DELIVERY_DIR", "CI_DELIVERY_COUNTS"):
                if setting is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = setting if key.endswith("DIR") else str(empty / "counts")
            before = os.environ.copy()
            if stage in ("upgrade", "clean-install"):
                module = importlib.import_module("ci_delivery")
                assert Path(module.__file__).parent == scripts
                assert not hasattr(sys.modules["ci_observe"], "pytest_configure")
            result = trace()
            if stage == "base":
                baseline[setting] = result
            else:
                assert result == baseline[setting]
            assert os.environ == before
            assert list(output.iterdir()) == [stale] and stale.read_bytes() == b"old"
            assert not list(empty.iterdir())
    assert capsys.readouterr() == ("", "")


def test_completed_utc_week_and_collection_limits(delivery):
    assert delivery.previous_week("2026-12-16T14:23:10Z") == (
        "2026-12-07T00:00:00Z",
        "2026-12-14T00:00:00Z",
    )
    assert delivery.previous_week("2026-12-21T00:00:00Z")[1] == "2026-12-21T00:00:00Z"
    reader = delivery.Reader(
        "example/fixture", lambda *_: pytest.fail("unexpected request"), seconds=0
    )
    with pytest.raises(delivery.Incomplete):
        reader.get("actions/workflows/ci.yml/runs")


@pytest.mark.parametrize(
    "change",
    [
        {"event": "pull_request"},
        {"head_branch": "topic"},
        {"path": ".github/workflows/ci.yml"},
        {"repository": {"full_name": "other/repo"}},
        {"id": 3},
        {"status": "in_progress"},
    ],
)
def test_only_trusted_scheduled_artifacts_are_eligible(delivery, change):
    run = dict(
        id=2,
        event="schedule",
        head_branch="main",
        path=".github/workflows/ci-delivery.yml",
        repository={"full_name": "example/fixture"},
        status="completed",
        conclusion="success",
    )
    artifact = {
        "workflow_run": {"id": 2},
        "expired": False,
        "size_in_bytes": 4096,
        "created_at": "2026-12-15T01:00:00Z",
    }

    def accepted(source=run, **kwargs):
        return delivery.trusted_artifact(
            artifact | kwargs, source, "example/fixture", "2026-12-16T00:00:00Z"
        )

    assert accepted() and not accepted(run | change)
    assert not accepted(expired=True) and not accepted(size_in_bytes=2**30)
    assert not accepted(created_at="2026-11-01T00:00:00Z")


def test_reporting_schedule_and_permissions():
    def check(workflow):
        assert set(workflow["on"]) == {"schedule"}
        assert workflow["permissions"] == {"contents": "read", "checks": "read", "actions": "read"}
        schedules = [entry["cron"].split() for entry in workflow["on"]["schedule"]]
        assert any(s[1:] == ["*"] * 4 for s in schedules)
        assert any(s[4].isdigit() and s[1].isdigit() for s in schedules)
        for job in workflow["jobs"].values():
            assert 0 < int(job["timeout-minutes"]) < 60 and "permissions" not in job
            for step in job["steps"]:
                if "uses" in step:
                    assert re.search("@[0-9a-f]{40}$", step["uses"])
                    if "upload-artifact" in step["uses"]:
                        assert step["with"]["retention-days"] == "14"
                assert "ci.py test" not in str(step)

    fixture = {
        "on": {"schedule": [{"cron": "15 * * * *"}, {"cron": "30 4 * * 1"}]},
        "permissions": {"contents": "read", "checks": "read", "actions": "read"},
        "jobs": {"report": {"timeout-minutes": "10", "steps": [{"run": "ci_delivery.py"}]}},
    }
    check(fixture)
    with pytest.raises(AssertionError):
        check(fixture | {"permissions": {"actions": "write"}})
    with pytest.raises(AssertionError):
        check(fixture | {"on": {"schedule": [{"cron": "15 * * * *"}]}})
    # Installation requires a separate workflow decision. Once approved, require the file too.
    for path in WORKFLOWS.glob("ci-delivery.y*ml"):
        check(yaml.load(path.read_text(), Loader=yaml.BaseLoader))
