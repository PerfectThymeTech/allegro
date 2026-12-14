"""Keep the evaluation project in the locked verification and audit paths."""

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def commands(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import ci

    recorded = []
    monkeypatch.setattr(ci, "run", lambda *args: recorded.append(args))
    monkeypatch.setattr(ci, "local_feed_settings", lambda values: {})
    return recorded


def test_prepare_and_check_evaluation(commands):
    import ci

    ci.prepare()
    assert ("uv", "sync", "--locked", "--project", "code/evaluation", "--group", "dev") in commands
    ci.check()
    assert ("uv", "lock", "--check", "--offline", "--project", "code/evaluation") in commands
    assert any("mypy" in cmd and "code/evaluation" in cmd and "--locked" in cmd for cmd in commands)


def test_pre_commit_preserves_all_files_within_windows_command_limit(commands, monkeypatch):
    import ci

    files = [f"code/evaluation/tests/contract/test caller {i}.py" for i in range(1000)]
    monkeypatch.setattr(
        ci.subprocess,
        "run",
        lambda *a, **kw: subprocess.CompletedProcess(a, 0, stdout="\n".join(files)),
    )
    monkeypatch.setattr(Path, "exists", lambda self: True)
    ci.check()
    checked = []
    for command in commands:
        if "pre-commit" not in command:
            continue
        assert "--locked" in command
        assert len(subprocess.list2cmdline(command).encode("utf-16-le")) < 32767 * 2
        checked.extend(command[command.index("--files") + 1 :])
    assert checked == files


@pytest.mark.parametrize("tier", ["quick", "test"])
def test_evaluation_pytest_tiers(commands, monkeypatch, tier):
    import ci

    monkeypatch.setattr(sys, "argv", ["ci.py", tier])
    ci.main()
    (command,) = [cmd for cmd in commands if "code/evaluation" in cmd]
    assert "--locked" in command and "pytest" in command
    assert ("quick" in command) == (tier == "quick")


def test_publication_and_audit_include_evaluation(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import audit_dependencies
    import check_publication

    assert "evaluation" in check_publication.PROJECTS
    audited = []

    def record(project, temporary, *, gaps):
        audited.append(project)
        return {"approved_mirror_gaps": 0}

    monkeypatch.setattr(sys, "argv", ["audit_dependencies.py"])
    monkeypatch.setattr(audit_dependencies, "check", lambda: None)
    monkeypatch.setattr(audit_dependencies, "load_mirror_gaps", lambda *args, **kwargs: ())
    monkeypatch.setattr(audit_dependencies, "audit_python", record)
    monkeypatch.setattr(
        audit_dependencies, "audit_frontend", lambda *args, **kwargs: {"approved_mirror_gaps": 0}
    )
    audit_dependencies.main()
    assert tuple(audited) == check_publication.PROJECTS
