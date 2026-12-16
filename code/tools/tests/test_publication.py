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


def fixture_env(root: Path) -> dict[str, str]:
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
    return env


def run(root: Path, *args: str, expected: int = 0) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        args,
        cwd=root,
        env=fixture_env(root),
        capture_output=True,
        text=True,
        errors="replace",
        timeout=30,
    )
    # Pytest's assertion rewriting would include the offending output in a failure.
    check_output(result.stdout, result.stderr)
    if result.returncode != expected:
        pytest.fail(f"unexpected fixture exit status: {result.returncode}", pytrace=False)
    return result


def check_output(*streams: str):
    for stream in streams:
        if any(marker in stream.lower() for marker in ("feedproxy", "://", "registry=")):
            pytest.fail("fixture output disclosed package settings", pytrace=False)


@pytest.fixture
def guard(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / GUARD.parent))
    import check_publication

    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    for key, value in fixture_env(tmp_path / "work").items():
        monkeypatch.setenv(key, value)
    return check_publication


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


def oid(repository: Path, revision: str = "HEAD") -> str:
    return run(repository, "git", "rev-parse", revision).stdout.strip()


def test_history_reads_binary_blobs_in_parent_order(repository, guard):
    base = oid(repository)
    assert guard.first_introduction(repository, [base]) is None
    (repository / LOCK).write_bytes(b"\x00\xff" + PRIVATE.upper().encode())
    run(repository, "git", "commit", "-am", "Binary change")
    introduction = oid(repository)
    run(repository, "git", "revert", "--no-edit", "HEAD")
    tip = oid(repository)
    assert guard.first_introduction(repository, [tip], [base]) == introduction
    assert guard.first_introduction(repository, [tip], [introduction]) is None


def test_clean_range_does_not_narrow_local_all_ref_check(repository, guard):
    head = oid(repository)
    (repository / LOCK).write_text(PRIVATE, encoding="utf-8")
    run(repository, "git", "add", str(LOCK))
    tree = run(repository, "git", "write-tree").stdout.strip()
    other = run(repository, "git", "commit-tree", tree, "-m", "Unrelated").stdout.strip()
    run(repository, "git", "tag", "unrelated", other)
    run(repository, "git", "restore", "--staged", "--worktree", str(LOCK))
    assert guard.first_introduction(repository, [head]) is None
    assert guard.first_introduction(repository, [other]) == other
    result = run(repository, sys.executable, str(GUARD), "check", expected=1)
    assert result.stderr.strip() == "publication_history_contains_private_origin"


@pytest.mark.parametrize("side_change", [True, False])
def test_history_visits_side_parents_and_merge_resolutions(repository, guard, side_change):
    def commit(message, tree, *parents):
        args = [arg for parent in parents for arg in ("-p", parent)]
        return run(repository, "git", "commit-tree", tree, *args, "-m", message).stdout.strip()

    base = oid(repository)
    clean = oid(repository, "HEAD^{tree}")
    (repository / LOCK).write_bytes(PUBLIC.strip().encode() + b"\0" + PRIVATE.encode())
    run(repository, "git", "add", str(LOCK))
    changed = run(repository, "git", "write-tree").stdout.strip()
    left = commit("Main", clean, base)
    right = commit("Side", changed if side_change else clean, base)
    merge = commit("Merge", clean if side_change else changed, left, right)
    assert guard.first_introduction(repository, [merge], [base]) == (
        right if side_change else merge
    )


def test_blob_limit_rejects_oversize_without_reading_contents(repository, guard, monkeypatch):
    monkeypatch.setattr(guard, "MAX_BATCH_BYTES", 1)
    blob = oid(repository, f"HEAD:{LOCK.as_posix()}").encode()
    with pytest.raises(guard.PublicationError, match="^publication_input_invalid"):
        guard.first_private_blob(repository, [blob])


def test_truncated_blob_batch_is_not_clean(guard, monkeypatch, tmp_path):
    blob = b"a" * 40
    header = blob + b" blob 10\n"
    replies = iter([header, header + b"short\n"])
    monkeypatch.setattr(guard, "git", lambda *args, **kwargs: next(replies))
    with pytest.raises(guard.PublicationError, match="^publication_history_incomplete"):
        guard.first_private_blob(tmp_path, [blob])


def test_truncated_history_is_not_clean(repository, guard, monkeypatch):
    head = oid(repository)
    original = guard.git

    def truncated(root, *args, **kwargs):
        result = original(root, *args, **kwargs)
        return result[:-1] if args[0] == "log" else result

    monkeypatch.setattr(guard, "git", truncated)
    with pytest.raises(guard.PublicationError, match="^publication_input_invalid"):
        guard.first_introduction(repository, [head])


@pytest.mark.parametrize("missing", ["commit", "blob", "shallow"])
def test_required_history_must_be_complete_before_exclusion(repository, guard, missing):
    head = oid(repository)
    if missing == "shallow":
        (repository / ".git/shallow").write_bytes((head + "\n").encode())
    else:
        obj = head if missing == "commit" else oid(repository, f"HEAD:{LOCK.as_posix()}")
        (repository / ".git/objects" / obj[:2] / obj[2:]).unlink()
    with pytest.raises(guard.PublicationError) as error:
        guard.first_introduction(repository, [head], [head])
    message = str(error.value)
    check_output(message)
    assert message.startswith("publication_history_incomplete")
    assert "git fetch" in message
    assert ("--unshallow" in message) == (missing == "shallow")


@pytest.mark.parametrize("revision", ["HEAD", "--all", "0" * 40, "a" * 39, "b" * 40 + "\n"])
def test_reject_non_object_ids_before_running_git(guard, monkeypatch, tmp_path, revision):
    def unexpected(*args, **kwargs):
        pytest.fail("Git received an invalid revision")

    monkeypatch.setattr(subprocess, "run", unexpected)
    with pytest.raises(guard.PublicationError, match="^publication_input_invalid"):
        guard.first_introduction(tmp_path, [revision])


def test_reject_non_commit_tip(repository, guard):
    with pytest.raises(guard.PublicationError, match="^publication_input_invalid"):
        guard.first_introduction(repository, [oid(repository, "HEAD^{tree}")])


@pytest.mark.parametrize("failure", ["timeout", "missing", "nonzero"])
def test_git_failures_are_fixed_and_redacted(guard, monkeypatch, capsys, failure):
    def fail(command, **options):
        assert options["capture_output"] and 0 < options["timeout"] <= 30
        if failure == "timeout":
            raise subprocess.TimeoutExpired(command, 30, stderr=PRIVATE.encode())
        if failure == "missing":
            raise FileNotFoundError("unavailable")
        raise subprocess.CalledProcessError(128, command, stderr=PRIVATE.encode())

    monkeypatch.setattr(subprocess, "run", fail)
    monkeypatch.setattr(sys, "argv", ["check_publication.py", "check"])
    status = guard.main()
    output = capsys.readouterr()
    check_output(output.out, output.err)
    assert status == 1 and not output.out
    assert output.err.startswith("publication_git_check_unavailable")
    assert "retry" in output.err and "Traceback" not in output.err


def test_check_suppresses_unsafe_filenames(repository):
    (repository / "registry=fixture").write_text(PRIVATE, encoding="utf-8")
    result = run(repository, sys.executable, str(GUARD), "check", expected=1)
    assert "private_package_origin" in result.stderr
    assert "fixture" not in result.stderr


def test_invalid_cli_input_cannot_echo_settings(repository):
    result = run(repository, sys.executable, str(GUARD), "registry=fixture", expected=1)
    assert result.stderr.startswith("publication_input_invalid")
