"""Read-only reporting must not become a validation dependency."""

import importlib
import os
import re
import shutil
import socket
import subprocess
import sys
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = ROOT / ".github/workflows"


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
    native = jobs["native"]
    assert "ubuntu-24.04" in str(native)
    assert str(native).count("ci.py test") == 1
    assert "upload-artifact" not in str(native) and "ci.py diagnostics" not in str(native)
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
