"""Exercise the publication guard against disposable local Git repositories."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path("code/tools/scripts/check_publication.py")
LOCK = Path("reflex.lock/bun.lock")
PUBLIC = "https://registry.npmjs.org/example\n"
PRIVATE = "https://" + "feedproxy" + ".example.invalid/npm/example\n"


def run(root: Path, *args: str, expected: int = 0) -> subprocess.CompletedProcess[str]:
    # Don't inherit the caller's index, worktree, config overrides or package settings.
    env = {
        key: os.environ[key]
        for key in ("PATH", "SYSTEMROOT", "COMSPEC", "PATHEXT", "TEMP", "TMP", "TMPDIR")
        if key in os.environ
    }
    env.update(
        HOME=str(root.parent),
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_ALLOW_PROTOCOL="file",
        GIT_TERMINAL_PROMPT="0",
    )
    result = subprocess.run(
        args, cwd=root, env=env, capture_output=True, text=True, errors="replace", timeout=30
    )
    # Pytest's assertion rewriting would include the offending output in a failure.
    for stream in (result.stdout, result.stderr):
        if any(marker in stream.lower() for marker in ("feedproxy", "://", "registry=")):
            pytest.fail("fixture output disclosed package settings", pytrace=False)
    if result.returncode != expected:
        pytest.fail(f"unexpected fixture exit status: {result.returncode}", pytrace=False)
    return result


@pytest.fixture
def repository(tmp_path: Path) -> Path:
    work = tmp_path / "work"
    receiver = tmp_path / "receiver.git"
    work.mkdir()
    receiver.mkdir()
    run(receiver, "git", "init", "--bare", "--initial-branch=main", "--template=")
    run(work, "git", "init", "--initial-branch=main", "--template=")
    run(work, "git", "config", "user.name", "Fixture")
    run(work, "git", "config", "user.email", "fixture@example.invalid")
    run(work, "git", "remote", "add", "origin", str(receiver))
    # The CLI resolves its repository root relative to its own location.
    (work / GUARD).parent.mkdir(parents=True)
    shutil.copyfile(Path(__file__).resolve().parents[3] / GUARD, work / GUARD)
    (work / LOCK).parent.mkdir()
    (work / LOCK).write_text(PUBLIC, encoding="utf-8")
    run(work, "git", "add", str(LOCK), str(GUARD))
    run(work, "git", "commit", "-m", "Clean baseline")
    return work


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_fixture_rejects_unsafe_output_without_echo(monkeypatch, tmp_path, stream):
    result = subprocess.CompletedProcess(["git"], 1, stdout="", stderr="")
    setattr(result, stream, PRIVATE)
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: result)
    with pytest.raises(pytest.fail.Exception, match="^fixture output disclosed package settings$"):
        run(tmp_path, "git", expected=1)


def test_clean_publication(repository: Path):
    run(repository, sys.executable, str(GUARD), "check")
    assert not run(repository, "git", "ls-remote", "origin").stdout
    receiver = repository.parent / "receiver.git"
    run(receiver, "git", "fetch", str(repository), "main:refs/heads/main")
    head = run(repository, "git", "rev-parse", "HEAD").stdout
    assert run(receiver, "git", "rev-parse", "main").stdout == head


def test_check_sees_staged_origin_behind_clean_worktree(repository: Path):
    (repository / LOCK).write_text(PRIVATE, encoding="utf-8")
    run(repository, "git", "add", str(LOCK))
    (repository / LOCK).write_text(PUBLIC, encoding="utf-8")
    result = run(repository, sys.executable, str(GUARD), "check", expected=1)
    assert result.stderr.strip() == "publication_index_contains_private_origin"


def test_check_sees_reverted_origin_in_local_history(repository: Path):
    (repository / LOCK).write_text(PRIVATE, encoding="utf-8")
    run(repository, "git", "commit", "-am", "Change lock")
    run(repository, "git", "revert", "--no-edit", "HEAD")
    result = run(repository, sys.executable, str(GUARD), "check", expected=1)
    assert result.stderr.strip() == "publication_history_contains_private_origin"
    assert not run(repository, "git", "ls-remote", "origin").stdout
