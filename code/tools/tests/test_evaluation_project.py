"""Keep the evaluation project in the locked verification and audit paths."""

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


@pytest.mark.parametrize("tier", ["quick", "test"])
def test_evaluation_pytest_tiers(commands, monkeypatch, tier):
    import ci

    monkeypatch.setattr(sys, "argv", ["ci.py", tier])
    monkeypatch.setattr(ci, "management", lambda *args, snapshot: None)
    monkeypatch.setattr(ci, "clear_editor_diagnostic", lambda: None)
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
