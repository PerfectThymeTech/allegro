"""Exercise the publication guard against disposable local Git repositories."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path("code/tools/scripts/check_publication.py")
INSTALLER = GUARD.with_name("publication_hooks.py")
LOCK = Path("reflex.lock/bun.lock")
PUBLIC = "https://registry.npmjs.org/example\n"
PRIVATE = "https://" + "feedproxy" + ".example.invalid/npm/example\n"
FULL_HISTORY_DIAGNOSTIC = (
    "publication_history_contains_private_origin see docs/security.md#package-origin-recovery"
)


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


def run(
    root: Path,
    *args: str,
    expected: int | tuple[int, ...] = 0,
    stdin: str = "",
    index: Path | None = None,
    event: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = fixture_env(root)
    if event:
        env.update(event)
    if index:
        env["GIT_INDEX_FILE"] = str(index)
    raw = subprocess.run(
        args,
        cwd=root,
        env=env,
        input=stdin.encode(),
        capture_output=True,
        timeout=30,
    )
    result = subprocess.CompletedProcess(
        args,
        raw.returncode,
        raw.stdout.decode(errors="replace"),
        raw.stderr.decode(errors="replace"),
    )
    # Pytest's assertion rewriting would include the offending output in a failure.
    check_output(result.stdout, result.stderr)
    if result.returncode not in ((expected,) if isinstance(expected, int) else expected):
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
    result = subprocess.CompletedProcess(["git"], 1, stdout=b"", stderr=b"")
    setattr(result, stream, PRIVATE.encode())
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


def test_check_sees_staged_binary_origin_behind_clean_worktree(repository: Path):
    (repository / LOCK).write_bytes(b"\0\xff" + PRIVATE.encode())
    run(repository, "git", "add", str(LOCK))
    (repository / LOCK).write_text(PUBLIC, encoding="utf-8")
    result = run(repository, sys.executable, str(GUARD), "check", expected=1)
    assert result.stderr.startswith(f"{LOCK.as_posix()}: publication_index_contains_private_origin")


def test_check_sees_reverted_origin_in_local_history(repository: Path):
    (repository / LOCK).write_text(PRIVATE, encoding="utf-8")
    run(repository, "git", "commit", "-am", "Change lock")
    run(repository, "git", "revert", "--no-edit", "HEAD")
    result = run(repository, sys.executable, str(GUARD), "check", expected=1)
    assert result.stderr.strip() == FULL_HISTORY_DIAGNOSTIC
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
    assert result.stderr.strip() == FULL_HISTORY_DIAGNOSTIC


def merge_history(repository, side_change, *, binary=True):
    def commit(message, tree, *parents):
        args = [arg for parent in parents for arg in ("-p", parent)]
        return run(repository, "git", "commit-tree", tree, *args, "-m", message).stdout.strip()

    base = oid(repository)
    clean = oid(repository, "HEAD^{tree}")
    prefix = PUBLIC.strip().encode() + b"\0" if binary else b""
    (repository / LOCK).write_bytes(prefix + PRIVATE.encode())
    run(repository, "git", "add", str(LOCK))
    changed = run(repository, "git", "write-tree").stdout.strip()
    left = commit("Main", clean, base)
    right = commit("Side", changed if side_change else clean, base)
    merge = commit("Merge", clean if side_change else changed, left, right)
    return merge, right if side_change else merge


@pytest.mark.parametrize("side_change", [True, False])
def test_history_visits_side_parents_and_merge_resolutions(repository, guard, side_change):
    merge, introduction = merge_history(repository, side_change)
    assert guard.first_introduction(repository, [merge], [oid(repository)]) == introduction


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
        loose = repository / ".git/objects" / obj[:2] / obj[2:]
        loose.chmod(0o600)  # Git writes read-only objects; Windows requires write access to unlink.
        loose.unlink()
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


def install(repository: Path, expected=0):
    shutil.copyfile(Path(__file__).resolve().parents[3] / INSTALLER, repository / INSTALLER)
    return run(repository, sys.executable, str(INSTALLER), "install", expected=expected)


@pytest.mark.parametrize("deleted", [True, False])
def test_commit_rechecks_exact_index(repository, deleted):
    if deleted:
        run(repository, "git", "config", "core.hooksPath", ".git/copilot-hooks")
    install(repository)
    run(repository, "git", "commit", "--allow-empty", "-m", "Clean control")
    head = oid(repository)
    (repository / LOCK).write_bytes(b"\0" + PRIVATE.encode())
    run(repository, "git", "add", str(LOCK))
    if deleted:
        (repository / LOCK).unlink()
    else:
        (repository / LOCK).write_text(PUBLIC, encoding="utf-8")
    result = run(repository, "git", "commit", "-m", "Blocked", expected=1)
    assert "publication_index_contains_private_origin" in result.stderr
    assert LOCK.as_posix() in result.stderr and "re-stage" in result.stderr
    assert oid(repository) == head


def test_index_uses_alternate_snapshot_and_rejects_changes(repository, guard, monkeypatch):
    index = repository / ".git/alternate"
    run(repository, "git", "read-tree", "HEAD", index=index)
    run(repository, sys.executable, str(GUARD), "index", index=index)
    (repository / LOCK).write_text(PRIVATE, encoding="utf-8")
    run(repository, "git", "add", str(LOCK), index=index)
    run(repository, sys.executable, str(GUARD), "index")
    result = run(repository, sys.executable, str(GUARD), "index", index=index, expected=1)
    assert "publication_index_contains_private_origin" in result.stderr

    def change_index(root, ids):
        run(root, "git", "add", str(LOCK))
        return None

    monkeypatch.setattr(guard, "first_private_blob", change_index)
    with pytest.raises(guard.PublicationError, match="^publication_input_invalid"):
        guard.check_index(repository)


def reverted(repository):
    (repository / LOCK).write_text(PRIVATE, encoding="utf-8")
    run(repository, "git", "commit", "-am", "Introduction")
    introduction = oid(repository)
    run(repository, "git", "revert", "--no-edit", "HEAD")
    return introduction


def candidate_checkout(repository, base, head, tree="HEAD^{tree}", extra=()):
    parents = [arg for parent in (base, head, *extra) for arg in ("-p", parent)]
    merge = run(
        repository, "git", "commit-tree", oid(repository, tree), *parents, "-m", "PR"
    ).stdout.strip()
    run(repository, "git", "update-ref", "refs/heads/test-merge", merge)
    work = repository.parent / "candidate"
    work.mkdir()
    run(work, "git", "init", "--template=")
    run(work, "git", "fetch", "--depth=2147483647", "--no-tags", str(repository), merge)
    run(work, "git", "checkout", "--detach", merge)
    return work, {
        "GITHUB_EVENT_NAME": "pull_request",
        "GITHUB_SHA": merge,
        "PUBLICATION_BASE": base,
        "PUBLICATION_HEAD": head,
    }


def candidate(work, event, expected=0):
    return run(work, sys.executable, str(GUARD), "candidate", event=event, expected=expected).stderr


def test_history_jobs_reject_contaminated_tools_lock_without_site_packages(repository):
    base = oid(repository)
    lock = Path("code/tools/uv.lock")
    (repository / lock).write_text(f'registry="{PRIVATE.strip()}"\n')
    run(repository, "git", "add", str(lock))
    run(repository, "git", "commit", "-m", "Contaminated tools lock")
    head = oid(repository)
    work, event = candidate_checkout(repository, base, head)
    command = (sys.executable, "-I", "-S", str(GUARD))
    for args in (("candidate",), ("check", "--require-complete")):
        result = run(work, *command, *args, event=event, expected=1)
        assert not result.stdout
        assert "private_package_origin: correct the file and retry" in result.stderr
        assert "Traceback" not in result.stderr
        if args == ("candidate",):
            assert f"publication_history_contains_private_origin: {head} " in result.stderr


def locate_history_matches(repository, diagnostic):
    import re

    assert diagnostic == FULL_HISTORY_DIAGNOSTIC
    inventory = run(repository, "git", "for-each-ref", "--format=%(objectname) %(refname)")
    refs = [line.split(" ", 1) for line in inventory.stdout.splitlines()]
    matches = {}
    for tip, ref in [*refs, (oid(repository), "HEAD")]:
        update = f"HEAD {tip} refs/heads/recovery-probe {'0' * len(tip)}\n"
        result = run(
            repository,
            sys.executable,
            "-I",
            "-S",
            str(GUARD),
            "outbound",
            stdin=update,
            expected=(0, 1),
        )
        if result.returncode:
            match = re.fullmatch(
                r"publication_history_contains_private_origin: ([0-9a-f]{40}|[0-9a-f]{64}) "
                r"see docs/security.md#package-origin-recovery",
                result.stderr.strip(),
            )
            assert match is not None
            matches[ref] = (tip, match[1])
    assert matches
    return matches


def test_package_origin_recovery(repository, tmp_path):
    run(repository, "git", "branch", "clean")
    expected_intro = reverted(repository)
    expected_removal = oid(repository)
    run(repository, "git", "tag", "-a", "reviewed-tip", "-m", "Published tag")
    (repository / "feature").write_bytes(b"reviewed change\n")
    run(repository, "git", "add", "feature")
    run(repository, "git", "commit", "-m", "Keep this change")

    # Only the local bare fixture represents published history.
    receiver = tmp_path / "receiver.git"
    ref = "refs/heads/main"
    run(receiver, "git", "fetch", str(repository), f"{ref}:{ref}")
    original = run(
        repository, sys.executable, str(GUARD), "check", "--require-complete", expected=1
    )
    matches = locate_history_matches(repository, original.stderr.strip())
    assert set(matches) == {ref, "HEAD", "refs/tags/reviewed-tip"}
    recorded, introduction = matches[ref]
    assert matches["HEAD"] == matches[ref]
    assert matches["refs/tags/reviewed-tip"][1] == introduction == expected_intro
    assert oid(receiver, ref) == recorded
    _, base = run(
        repository, "git", "rev-list", "--parents", "-n", "1", introduction
    ).stdout.split()
    assert base == oid(repository, "clean")
    run(
        repository,
        sys.executable,
        "-I",
        "-S",
        str(GUARD),
        "outbound",
        stdin=f"HEAD {base} refs/heads/recovery-probe {'0' * len(base)}\n",
    )
    tree = oid(receiver, f"{recorded}^{{tree}}")
    published = run(receiver, "git", "rev-list", "--reverse", f"{base}..{recorded}").stdout
    assert published.splitlines() == [introduction, expected_removal, recorded]

    # Build a separate clean line without moving the original ref.
    run(repository, "git", "checkout", "-b", "replacement", base)
    assert oid(repository, "HEAD^{tree}") != tree  # Dropping the reviewed change is not a repair.
    run(repository, "git", "restore", "--source", recorded, "--staged", "--worktree", "feature")
    run(repository, "git", "commit", "-m", "Reviewed replacement")
    replacement = oid(repository)
    assert replacement != recorded and oid(repository, "HEAD^{tree}") == tree
    assert oid(receiver, ref) == recorded

    fresh = tmp_path / "fresh"
    fresh.mkdir()
    run(fresh, "git", "init", "--template=")
    run(fresh, "git", "fetch", "--no-tags", str(repository), replacement)
    run(fresh, "git", "checkout", "--detach", replacement)
    assert oid(fresh) == replacement and oid(fresh, "HEAD^{tree}") == tree
    assert run(fresh, "git", "rev-list", f"{base}..HEAD").stdout.strip() == replacement
    run(fresh, sys.executable, str(GUARD), "index")
    run(fresh, sys.executable, str(GUARD), "check", "--require-complete")
    update = f"HEAD {replacement} refs/heads/replacement {'0' * len(replacement)}\n"
    run(fresh, sys.executable, str(GUARD), "outbound", stdin=update)
    work, event = candidate_checkout(repository, base, replacement)
    candidate(work, event)

    # Even an empty follow-up invalidates approval of the recorded head.
    run(repository, "git", "checkout", "main")
    run(repository, "git", "commit", "--allow-empty", "-m", "Concurrent update")
    run(receiver, "git", "fetch", str(repository), f"{ref}:{ref}")
    assert oid(receiver, ref) != recorded and oid(receiver, f"{ref}^{{tree}}") == tree
    assert run(receiver, "git", "rev-list", "--reverse", f"{base}..{recorded}").stdout == published


def test_package_origin_recovery_link(guard):
    from verify_docs import heading_fragments

    path, fragment = guard.history_diagnostic("a" * 40).split()[-1].split("#")
    assert fragment in heading_fragments(guard.ROOT / path)


@pytest.mark.parametrize("case", ["draft", "ready", "dispatch", "group", "main", "side", "merge"])
def test_candidate_names_introduction_and_still_runs_full_guard(repository, case):
    base = oid(repository)
    if case in ("side", "merge"):
        merge, introduction = merge_history(repository, case == "side")
        base, head = oid(repository, merge + "^1"), oid(repository, merge + "^2")
        work, event = candidate_checkout(repository, base, head, merge + "^{tree}")
        if case == "merge":
            introduction = event["GITHUB_SHA"]
    else:
        introduction = reverted(repository)
        work, event = candidate_checkout(repository, base, oid(repository))
        event["GITHUB_DRAFT"] = str(case == "draft").lower()
        if case == "dispatch":
            event.update(
                GITHUB_EVENT_NAME="workflow_dispatch",
                PUBLICATION_MERGE=event["GITHUB_SHA"],
                GITHUB_SHA=event["PUBLICATION_HEAD"],
            )
        elif case == "group":
            event.update(GITHUB_EVENT_NAME="merge_group", PUBLICATION_HEAD=event["GITHUB_SHA"])
        elif case == "main":
            event.update(GITHUB_EVENT_NAME="push", GITHUB_REF="refs/heads/main")
    error = candidate(work, event, 1)
    assert "publication_history_contains_private_origin: " + introduction in error
    assert "docs/security.md#package-origin-recovery" in error
    if case == "draft":
        (work / "extra").write_text(PRIVATE)
        assert "extra: private_package_origin" in candidate(work, event, 1)


def clean_tip_with_contaminated_history(repository, case):
    if case == "revert":
        reverted(repository)
    else:
        # Keep the text introduction and its removal on merges, invisible to ordinary -G.
        binary = case == "binary"
        merge, _ = merge_history(repository, side_change=binary, binary=binary)
        run(repository, "git", "restore", "--staged", "--worktree", str(LOCK))
        run(repository, "git", "merge", "--no-ff", "-s", "ours", "-m", "Clean tree", merge)


@pytest.mark.parametrize("case", ["revert", "merge", "binary"])
def test_candidate_isolated_from_unrelated_history_but_report_fails(repository, case):
    base = oid(repository)
    run(repository, "git", "commit", "--allow-empty", "-m", "Clean")
    head = oid(repository)
    run(repository, "git", "checkout", "-b", "other")
    clean_tip_with_contaminated_history(repository, case)
    assert oid(repository, "HEAD^{tree}") == oid(repository, f"{head}^{{tree}}")
    run(repository, "git", "tag", "unrelated")
    run(repository, "git", "checkout", "main")
    work, event = candidate_checkout(repository, base, head)
    candidate(work, event)
    result = run(repository, sys.executable, str(GUARD), "check", "--require-complete", expected=1)
    assert result.stderr.strip() == FULL_HISTORY_DIAGNOSTIC
    run(work, "git", "fetch", str(repository), "other:refs/remotes/origin/other")
    assert "publication_input_invalid" in candidate(work, event, 1)


@pytest.mark.parametrize("case", ["revert", "merge", "binary"])
def test_candidate_checks_base_history_outside_pr_range(repository, case):
    clean_tree = oid(repository, "HEAD^{tree}")
    clean_tip_with_contaminated_history(repository, case)
    base = oid(repository)
    assert oid(repository, "HEAD^{tree}") == clean_tree
    run(repository, "git", "commit", "--allow-empty", "-m", "Clean")
    work, event = candidate_checkout(repository, base, oid(repository))
    assert candidate(work, event, 1).strip() == FULL_HISTORY_DIAGNOSTIC


def test_candidate_binds_event_to_actual_checkout_and_both_parents(repository):
    base = oid(repository)
    run(repository, "git", "commit", "--allow-empty", "-m", "Clean")
    head = oid(repository)
    work, event = candidate_checkout(repository, base, head)
    candidate(work, event)
    for change in (
        {"PUBLICATION_BASE": head},
        {"PUBLICATION_HEAD": base},
        {"PUBLICATION_HEAD": ""},
        {"PUBLICATION_BASE": "registry=hidden"},
        {"GITHUB_SHA": head},
        {"GITHUB_EVENT_NAME": "unknown"},
    ):
        assert "publication_input_invalid" in candidate(work, event | change, 1)
    merge = event["GITHUB_SHA"]
    event.update(GITHUB_EVENT_NAME="workflow_dispatch", PUBLICATION_MERGE=merge, GITHUB_SHA=head)
    candidate(work, event)
    assert "publication_input_invalid" in candidate(work, event | {"GITHUB_SHA": base}, 1)
    group = dict(event, GITHUB_EVENT_NAME="merge_group", GITHUB_SHA=merge, PUBLICATION_HEAD=merge)
    candidate(work, group)
    assert "publication_input_invalid" in candidate(work, group | {"PUBLICATION_HEAD": head}, 1)
    unrelated = run(
        work,
        "git",
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "commit-tree",
        oid(work, "HEAD^{tree}"),
        "-m",
        "Other",
    ).stdout.strip()
    assert "publication_input_invalid" in candidate(
        work, group | {"PUBLICATION_BASE": unrelated}, 1
    )
    push = {"GITHUB_EVENT_NAME": "push", "GITHUB_SHA": merge, "GITHUB_REF": "refs/heads/main"}
    candidate(work, push)
    assert "publication_input_invalid" in candidate(work, push | {"GITHUB_SHA": head}, 1)


@pytest.mark.parametrize("event_name", ["pull_request", "workflow_dispatch"])
@pytest.mark.parametrize("private", [None, "main", "pull", "merge"])
def test_candidate_scans_from_moved_base(repository, event_name, private):
    recorded = oid(repository)
    run(repository, "git", "checkout", "-b", "pull")
    introduction = reverted(repository) if private == "pull" else None
    run(repository, "git", "commit", "--allow-empty", "-m", "Pull request")
    head = oid(repository)
    run(repository, "git", "checkout", "main")
    if private == "main":
        reverted(repository)
    run(repository, "git", "commit", "--allow-empty", "-m", "Main moved")
    moved = oid(repository)
    tree = "HEAD^{tree}"
    if private == "merge":
        (repository / LOCK).write_text(PRIVATE, encoding="utf-8")
        run(repository, "git", "add", str(LOCK))
        tree = run(repository, "git", "write-tree").stdout.strip()
    work, event = candidate_checkout(repository, moved, head, tree)
    if private == "merge":
        introduction = event["GITHUB_SHA"]
    event["PUBLICATION_BASE"] = recorded
    if event_name == "workflow_dispatch":
        event.update(
            GITHUB_EVENT_NAME=event_name, PUBLICATION_MERGE=event["GITHUB_SHA"], GITHUB_SHA=head
        )
    error = candidate(work, event, int(private is not None))
    if private == "main":
        # Full ancestry still fails, but no commit is attributed to the pull request.
        assert error.strip() == FULL_HISTORY_DIAGNOSTIC
    elif private:
        assert f"publication_history_contains_private_origin: {introduction} " in error


@pytest.mark.parametrize("case", ["older", "sibling", "octopus"])
def test_candidate_refuses_first_parent_outside_recorded_base(repository, case):
    older = oid(repository)
    run(repository, "git", "commit", "--allow-empty", "-m", "Recorded base")
    recorded = oid(repository)
    run(repository, "git", "commit", "--allow-empty", "-m", "Pull request")
    head = oid(repository)
    sibling = run(
        repository, "git", "commit-tree", "HEAD^{tree}", "-p", older, "-m", "Sibling"
    ).stdout.strip()
    first = {"older": older, "sibling": sibling, "octopus": recorded}[case]
    extra = [sibling] if case == "octopus" else []
    work, event = candidate_checkout(repository, first, head, extra=extra)
    event["PUBLICATION_BASE"] = recorded
    assert "publication_input_invalid" in candidate(work, event, 1)


@pytest.mark.parametrize("missing", ["shallow", "ancestor", "blob"])
def test_candidate_and_repository_report_require_complete_objects(repository, missing):
    base = oid(repository)
    run(repository, "git", "commit", "--allow-empty", "-m", "Clean")
    work, event = candidate_checkout(repository, base, oid(repository))
    run(work, sys.executable, str(GUARD), "check", "--require-complete")
    if missing == "shallow":
        (work / ".git/shallow").write_bytes((base + "\n").encode())
    else:
        obj = base if missing == "ancestor" else oid(work, f"HEAD:{LOCK.as_posix()}")
        loose = work / ".git/objects" / obj[:2] / obj[2:]
        loose.chmod(0o600)
        loose.unlink()
    report = run(work, sys.executable, str(GUARD), "check", "--require-complete", expected=1)
    for error in (candidate(work, event, 1), report.stderr):
        assert "publication_history_incomplete" in error and "git fetch" in error


@pytest.mark.parametrize("case", ["empty", "stale", "tag", "merge", "existing"])
def test_push_blocks_every_update_before_transfer(repository, case):
    base = oid(repository)
    if case == "existing":
        run(repository, "git", "push", "origin", "main")
    before = run(repository, "git", "ls-remote", "origin").stdout
    ref = "main"
    if case == "merge":
        merge, introduction = merge_history(repository, False)
        ref = f"{merge}:refs/heads/merge"
    else:
        introduction = reverted(repository)
    if case == "stale":
        run(repository, "git", "update-ref", "refs/remotes/origin/main", oid(repository))
        other = repository.parent / "other.git"
        run(repository, "git", "init", "--bare", str(other))
        run(repository, "git", "remote", "add", "other", str(other))
        run(repository, "git", "push", "other", "main")
        run(repository, "git", "config", "core.hooksPath", ".git/copilot-hooks")
    if case == "tag":
        run(repository, "git", "tag", "-a", "release", "-m", "Release")
        ref = "refs/tags/release"
    install(repository)
    result = run(repository, "git", "push", "origin", f"{base}:refs/heads/clean", ref, expected=1)
    assert "publication_history_contains_private_origin" in result.stderr
    assert (
        introduction in result.stderr
        and "docs/security.md#package-origin-recovery" in result.stderr
    )
    assert run(repository, "git", "ls-remote", "origin").stdout == before


def test_clean_first_push_deletion_and_incomplete_history(repository):
    install(repository)
    run(repository, "git", "push", "origin", "HEAD:refs/heads/new")
    assert oid(repository.parent / "receiver.git", "new") == oid(repository)
    run(repository, "git", "push", "origin", ":refs/heads/new")
    (repository / ".git/shallow").write_bytes((oid(repository) + "\n").encode())
    result = run(repository, "git", "push", "origin", "main", expected=1)
    assert "publication_history_incomplete" in result.stderr and "--unshallow" in result.stderr
    assert not run(repository, "git", "ls-remote", "origin").stdout


def test_outbound_uses_only_advertised_history(repository):
    introduction = reverted(repository)
    head = oid(repository)
    update = f"refs/heads/main {head} refs/heads/main "
    run(repository, sys.executable, str(GUARD), "outbound", stdin=update + introduction + "\n")
    for old in ("0" * 40, "f" * 40, "--all", "0" * 39):
        result = run(
            repository,
            sys.executable,
            str(GUARD),
            "outbound",
            stdin=update + old + "\n",
            expected=1,
        )
        if old.startswith("f"):
            assert "publication_history_incomplete" in result.stderr
        elif len(old) == 40:
            assert introduction in result.stderr
        else:
            assert "publication_input_invalid" in result.stderr


def test_outbound_rejects_malformed_and_non_commit_updates(repository, guard):
    head = oid(repository)
    zero = "0" * len(head)
    for line in (
        f"HEAD {head} refs/heads/bad..name {zero}\n",
        f"HEAD {head} refs/heads/main {zero}",
        f"HEAD {zero} refs/heads/main {head}\n",
        f"(delete) {head} refs/heads/main {zero}\n",
        f"HEAD {oid(repository, 'HEAD^{tree}')} refs/tags/tree {zero}\n",
    ):
        with pytest.raises(guard.PublicationError, match="^publication_input_invalid"):
            guard.check_outbound(repository, line.encode())


def listener(path: Path, body: str):
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(f"#!/bin/sh\n{body}\n".encode())
    path.chmod(0o755)


@pytest.mark.parametrize("redirect", [False, True])
def test_install_twice_preserves_listeners_and_trailer(repository, redirect):
    hooks = repository / ".git/hooks"
    if redirect:
        hooks = repository / ".git/agent hooks"
        run(repository, "git", "config", "core.hooksPath", str(hooks))
    listener(hooks / "prepare-commit-msg", 'echo "Trailer: kept" >> "$1"')
    trailer = (hooks / "prepare-commit-msg").read_bytes()
    listener(hooks / "pre-commit", "echo called >> .git/commits")
    listener(
        hooks / "pre-push",
        'test "$1" = origin && test "$2" = "$(git remote get-url origin)" || exit 42\n'
        "cat >> .git/received",
    )
    install(repository)
    install(repository)
    run(repository, sys.executable, str(INSTALLER), "verify")
    assert (hooks / "prepare-commit-msg").read_bytes() == trailer
    run(repository, "git", "commit", "--allow-empty", "-m", "Clean")
    assert "Trailer: kept" in run(repository, "git", "log", "-1", "--format=%B").stdout
    assert (repository / ".git/commits").read_text() == "called\n"
    run(repository, "git", "push", "origin", "main")
    head = oid(repository)
    assert (repository / ".git/received").read_bytes() == (
        f"refs/heads/main {head} refs/heads/main {'0' * len(head)}\n".encode()
    )
    run(repository, "git", "config", "core.hooksPath", ".git/changed")
    result = run(repository, sys.executable, str(INSTALLER), "verify", expected=1)
    assert "publication_hooks_unavailable" in result.stderr
    install(repository)
    run(repository, sys.executable, str(INSTALLER), "verify")


def test_prior_commit_listener_changes_are_checked(repository):
    listener(repository / ".git/hooks/pre-commit", f"git add {LOCK.as_posix()}")
    install(repository)
    (repository / LOCK).write_text(PRIVATE, encoding="utf-8")
    result = run(repository, "git", "commit", "--allow-empty", "-m", "Blocked", expected=1)
    assert "publication_index_contains_private_origin" in result.stderr


def test_missing_prior_listener_blocks_install_and_commit(repository):
    hooks = repository / ".git/hooks"
    listener(hooks / "pre-commit", "exit 17")
    install(repository)
    (hooks / "pre-commit.before-publication").unlink()
    assert "publication_hooks_unavailable" in install(repository, expected=1).stderr
    result = run(repository, "git", "commit", "--allow-empty", "-m", "Blocked", expected=1)
    assert "publication_hooks_unavailable" in result.stderr


@pytest.mark.parametrize("hook", ["pre-commit", "pre-push"])
def test_prior_hook_failure_is_preserved_and_redacted(repository, hook):
    listener(repository / ".git/hooks" / hook, "echo registry=hidden >&2\nexit 23")
    install(repository)
    result = run(repository, "git", "hook", "run", hook, expected=23)
    assert "hidden\n" not in result.stderr
    assert ("publication_hooks_unavailable" in result.stderr) == (hook == "pre-push")
    if hook == "pre-commit":
        assert "publication_checks_failed: a pre-commit check failed" in result.stderr
        assert "pre-commit run --config code/.pre-commit-config.yaml" in result.stderr


@pytest.mark.parametrize("unsafe", ["outside", "tracked", "occupied", "linked", "readonly"])
def test_unsafe_hook_destination_is_not_modified(repository, unsafe):
    hooks = repository / ".git/hooks"
    if unsafe in ("outside", "tracked"):
        hooks = (repository.parent if unsafe == "outside" else repository) / "shared"
        run(repository, "git", "config", "core.hooksPath", str(hooks))
    hooks.mkdir()
    prior = hooks / "pre-push"
    listener(prior, "exit 17")
    if unsafe == "occupied":
        prior.unlink()
        prior.mkdir()
    elif unsafe == "linked":
        os.link(prior, repository / ".git/other")
    elif unsafe == "readonly":
        if os.name == "nt":
            pytest.skip("Windows directory chmod does not set ACLs")
        hooks.chmod(0o555)
    try:
        result = install(repository, expected=1)
        assert "publication_hooks_unavailable" in result.stderr and "install" in result.stderr
        assert not (hooks / "pre-commit").exists()
        if unsafe != "occupied":
            assert prior.read_bytes() == b"#!/bin/sh\nexit 17\n"
    finally:
        hooks.chmod(0o755)


AGENT_HOOKS = ".git/copilot-hooks"


def agent_redirect(repository: Path, setup_listeners: bool) -> Path:
    """Mirror a cloud session: setup guards `.git/hooks`, the agent then redirects hooks to
    listeners that invoke the original hooks, and session start guards those listeners."""
    setup = repository / ".git/hooks"
    if setup_listeners:
        listener(setup / "pre-commit", "echo setup >> .git/commits")
        listener(setup / "pre-push", "cat >> .git/received")
    install(repository)
    run(repository, "git", "config", "core.hooksPath", AGENT_HOOKS)
    agent = repository / AGENT_HOOKS
    listener(agent / "pre-commit", "echo pre-commit >> .git/agent\nexec .git/hooks/pre-commit")
    listener(
        agent / "pre-push",
        'test "$1" = origin && test "$2" = "$(git remote get-url origin)" || exit 42\n'
        'echo pre-push >> .git/agent\nexec .git/hooks/pre-push "$@"',
    )
    install(repository)
    run(repository, sys.executable, str(INSTALLER), "verify")
    return setup


def agent_calls(repository: Path) -> list[str]:
    calls = repository / ".git/agent"
    return calls.read_text().split() if calls.exists() else []


@pytest.mark.parametrize("setup_listeners", [False, True])
def test_agent_redirect_runs_session_and_setup_guards(repository, setup_listeners):
    agent_redirect(repository, setup_listeners)
    run(repository, "git", "commit", "--allow-empty", "-m", "Clean")
    run(repository, "git", "push", "origin", "main")
    head = oid(repository)
    assert agent_calls(repository) == ["pre-commit", "pre-push"]
    assert oid(repository.parent / "receiver.git", "main") == head
    if setup_listeners:
        # The outgoing updates reach the original listener through both guards.
        assert (repository / ".git/commits").read_text() == "setup\n"
        assert (repository / ".git/received").read_bytes() == (
            f"refs/heads/main {head} refs/heads/main {'0' * len(head)}\n".encode()
        )


def test_setup_guard_checks_its_own_input_when_an_agent_listener_invokes_it(repository):
    introduction = reverted(repository)
    agent_redirect(repository, setup_listeners=False)
    url = run(repository, "git", "remote", "get-url", "origin").stdout.strip()
    head = oid(repository)
    zero = "0" * len(head)
    clean = f"refs/heads/clean {oid(repository, 'HEAD~2')} refs/heads/clean {zero}\n"
    run(repository, "sh", ".git/hooks/pre-push", "origin", url, stdin=clean)
    update = f"refs/heads/main {head} refs/heads/main {zero}\n"
    result = run(repository, "sh", ".git/hooks/pre-push", "origin", url, stdin=update, expected=1)
    assert "publication_history_contains_private_origin" in result.stderr
    assert introduction in result.stderr
    run(repository, "sh", ".git/hooks/pre-commit")
    (repository / LOCK).write_text(PRIVATE, encoding="utf-8")
    run(repository, "git", "add", str(LOCK))
    result = run(repository, "sh", ".git/hooks/pre-commit", expected=1)
    assert "publication_index_contains_private_origin" in result.stderr
    assert not agent_calls(repository)


def test_agent_redirect_blocks_private_origins_at_both_entry_points(repository):
    introduction = reverted(repository)
    agent_redirect(repository, setup_listeners=False)
    head = oid(repository)
    (repository / LOCK).write_text(PRIVATE, encoding="utf-8")
    run(repository, "git", "add", str(LOCK))
    # The setup guard's diagnostic is redacted with the listener's output, but its failure stops
    # the commit before the session guard's own index check.
    result = run(repository, "git", "commit", "-m", "Blocked", expected=1)
    assert "publication_checks_failed" in result.stderr
    assert oid(repository) == head and agent_calls(repository) == ["pre-commit"]
    run(repository, "git", "reset", "--hard", "--quiet")
    result = run(repository, "git", "push", "origin", "main", expected=1)
    assert "publication_history_contains_private_origin" in result.stderr
    assert introduction in result.stderr
    # The session guard checks every update before the agent listener sees it.
    assert agent_calls(repository) == ["pre-commit"]
    assert not run(repository, "git", "ls-remote", "origin").stdout


@pytest.mark.parametrize("hook", ["pre-commit", "pre-push"])
def test_agent_redirect_propagates_setup_listener_failure(repository, hook):
    setup = agent_redirect(repository, setup_listeners=True)
    listener(setup / f"{hook}.before-publication", "echo registry=hidden >&2\nexit 23")
    url = run(repository, "git", "remote", "get-url", "origin").stdout.strip()
    arguments = ("--", "origin", url) if hook == "pre-push" else ()
    result = run(repository, "git", "hook", "run", hook, *arguments, expected=23)
    diagnostic = "hooks_unavailable" if hook == "pre-push" else "checks_failed"
    assert f"publication_{diagnostic}" in result.stderr
    head = oid(repository)
    if hook == "pre-commit":
        run(repository, "git", "commit", "--allow-empty", "-m", "Blocked", expected=1)
        assert oid(repository) == head
    else:
        run(repository, "git", "push", "origin", "main", expected=1)
        assert not run(repository, "git", "ls-remote", "origin").stdout
    assert agent_calls(repository) == [hook, hook]


@pytest.mark.parametrize("directory", [".git/hooks", AGENT_HOOKS])
def test_earlier_or_broken_guard_in_the_chain_fails_closed(repository, directory):
    agent_redirect(repository, setup_listeners=True)
    wrapper = repository / directory / "pre-commit"
    owner = Path(directory).name
    current = wrapper.read_bytes()
    # Wrappers installed before the guard named their directory.
    earlier = current.replace(f" {owner} chain ".encode(), b" chain ")
    assert earlier != current
    wrapper.write_bytes(earlier)
    result = run(repository, sys.executable, str(INSTALLER), "verify", expected=1)
    assert "publication_hooks_unavailable" in result.stderr
    run(repository, "git", "commit", "--allow-empty", "-m", "Blocked", expected=1)
    install(repository)
    assert wrapper.read_bytes() == current
    run(repository, "git", "commit", "--allow-empty", "-m", "Clean")
    (repository / directory / "pre-push.before-publication").unlink()
    for command in ("install", "verify"):
        result = run(repository, sys.executable, str(INSTALLER), command, expected=1)
        assert "publication_hooks_unavailable" in result.stderr
    run(repository, "git", "push", "origin", "main", expected=1)
    assert not run(repository, "git", "ls-remote", "origin").stdout


def test_partially_guarded_setup_hooks_fail_closed(repository):
    setup = agent_redirect(repository, setup_listeners=False)
    (setup / "pre-push").unlink()
    for command in ("install", "verify"):
        result = run(repository, sys.executable, str(INSTALLER), command, expected=1)
        assert "publication_hooks_unavailable" in result.stderr
    head = oid(repository)
    run(repository, "git", "commit", "--allow-empty", "-m", "Blocked", expected=1)
    assert oid(repository) == head


@pytest.fixture
def installer(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / GUARD.parent))
    import publication_hooks

    return publication_hooks


@pytest.fixture(params=["stale", "listener"])
def hooks(request, installer, tmp_path) -> Path:
    """Hooks that installation must replace: earlier guards, or listeners it must preserve."""
    directory = tmp_path / "hooks"
    for name in ("pre-commit", "pre-push"):
        path = directory / name
        listener(path, f"echo {name} listener")
        if request.param == "stale":
            # Wrappers installed before the guard named their directory are stale.
            path.write_bytes(installer.wrapper(path).replace(b" hooks alone ", b" alone "))
    return directory


def before_replacing(monkeypatch, installer, act):
    """Run act once, immediately before the call that replaces a hook."""
    pending = [act]

    def early(call):
        def wrapped(*args, **kwargs):
            if pending:
                pending.pop()()
            return call(*args, **kwargs)

        return wrapped

    # Path.replace is covered so that a return to checking and then replacing fails here.
    monkeypatch.setattr(Path, "replace", early(Path.replace))
    for name in ("claim", "exchange"):
        call = getattr(installer, name, None)
        monkeypatch.setattr(installer, name, early(call), raising=False)
    return pending


def write_hook(path: Path, content: bytes, in_place: bool = False):
    if in_place:
        path.write_bytes(content)
        return
    staged = path.with_name("staged")
    staged.write_bytes(content)
    staged.chmod(0o755)
    os.replace(staged, path)


@pytest.mark.parametrize("change", ["listener", "copy", "edited", "removed"])
@pytest.mark.parametrize("moment", ["inspected", "replacing"])
def test_install_keeps_a_hook_changed_by_a_concurrent_writer(
    monkeypatch, installer, hooks, moment, change
):
    raced = hooks / "pre-commit"
    untouched = (hooks / "pre-push").read_bytes()
    replacement = raced.read_bytes() if change == "copy" else b"#!/bin/sh\nexit 17\n"

    def write():
        if change == "removed":
            raced.unlink()
        else:
            write_hook(raced, replacement, in_place=change == "edited")

    if moment == "inspected":
        inspect_hook = installer.inspect_hook

        def after_inspection(path):
            result = inspect_hook(path)
            if path == raced:
                write()
            return result

        monkeypatch.setattr(installer, "inspect_hook", after_inspection)
    else:
        pending = before_replacing(monkeypatch, installer, write)
    with pytest.raises((OSError, ValueError)):
        installer.install(hooks)
    assert moment == "inspected" or not pending
    assert (hooks / "pre-push").read_bytes() == untouched
    names = ["pre-commit", "pre-push"]
    if change == "removed":
        names.remove("pre-commit")
    else:
        assert raced.read_bytes() == replacement
    assert sorted(entry.name for entry in hooks.iterdir()) == names


def test_install_keeps_a_write_through_an_open_handle(installer, hooks):
    raced = hooks / "pre-commit"
    with raced.open("ab", buffering=0) as writer:
        try:
            installer.install(hooks)
        except OSError, ValueError:
            assert not installer.listener(raced).exists()
        writer.write(b"exit 17\n")
    # The write lands in the hook itself or, once that is preserved, in the listener that runs.
    prior = installer.listener(raced)
    assert (prior if prior.exists() else raced).read_bytes().endswith(b"exit 17\n")


@pytest.mark.skipif(os.name == "nt", reason="Windows locks other writers out instead")
def test_install_restores_the_newest_of_several_concurrent_hooks(
    monkeypatch, installer, hooks, capsys
):
    raced = hooks / "pre-commit"
    first, newest = b"#!/bin/sh\nexit 17\n", b"#!/bin/sh\nexit 18\n"
    writes = [first, newest]
    exchange = installer.exchange

    def race(*names):
        if writes:
            write_hook(raced, writes.pop(0))
        exchange(*names)

    monkeypatch.setattr(installer, "exchange", race)
    with pytest.raises(ValueError):
        installer.install(hooks)
    assert raced.read_bytes() == newest
    [kept] = hooks.glob("pre-commit.publication-*")
    assert kept.read_bytes() == first and kept.name in capsys.readouterr().err


@pytest.mark.skipif(os.name != "nt", reason="Linux exchanges the hook instead of locking it")
def test_install_locks_other_writers_out_while_rewriting(monkeypatch, installer, hooks):
    raced = hooks / "pre-commit"
    claim = installer.claim
    refused = []

    def claimed(path):
        handle = claim(path)
        for in_place in (True, False):
            with pytest.raises(PermissionError):
                write_hook(path, b"lost", in_place)
            refused.append(path)
        with pytest.raises(PermissionError):
            path.unlink()
        path.with_name("staged").unlink()
        return handle

    monkeypatch.setattr(installer, "claim", claimed)
    installer.install(hooks)
    assert raced in refused and raced.read_bytes() == installer.wrapper(raced)


def test_install_changes_nothing_without_a_safe_primitive(monkeypatch, installer, hooks):
    before = {entry.name: entry.read_bytes() for entry in hooks.iterdir()}

    def unsupported(*args):
        raise OSError("unsupported")

    monkeypatch.setattr(installer, "claim" if os.name == "nt" else "exchange", unsupported)
    with pytest.raises(OSError):
        installer.install(hooks)
    assert {entry.name: entry.read_bytes() for entry in hooks.iterdir()} == before
