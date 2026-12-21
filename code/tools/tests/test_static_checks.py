"""Regression tests for portable, offline repository checks."""

import json
import os
import re
import secrets
import shlex
import shutil
import string
import subprocess
import sys
import tomllib
from contextlib import contextmanager
from pathlib import Path
from textwrap import dedent, indent

import httpx
import json5
import pytest
import yaml
from markdown_it import MarkdownIt
from packaging.requirements import Requirement
from packaging.version import Version

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


@pytest.fixture
def approved_mirror_gap(monkeypatch, tmp_path):
    from datetime import UTC, datetime

    monkeypatch.syspath_prepend(str(SCRIPTS))
    import audit_dependencies

    instant = datetime(2026, 11, 3, 12, tzinfo=UTC)

    class FrozenClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant if tz is None else instant.astimezone(tz)

    monkeypatch.setattr(audit_dependencies, "datetime", FrozenClock)
    policy = {
        "schema_version": 1,
        "exceptions": [
            {
                "ecosystem": "npm",
                "package": "minimatch",
                "version": "10.2.6",
                "advisory": "GHSA-g3hv-75wg-m249",
                "fixed_version": "11.0.1",
                "owner": "project-owner",
                "reason": "Approved mirror does not yet carry the fixed release.",
                "verified_at": "2026-11-03T00:00:00Z",
                "expires_at": "2026-11-10T00:00:00Z",
            }
        ],
    }
    path = tmp_path / "mirror-gaps.yaml"
    path.write_text(yaml.safe_dump(policy), encoding="utf-8")
    return audit_dependencies, path, policy, instant


def test_approved_mirror_gap_preserves_finding_and_reports_exception(approved_mirror_gap):
    audits, path, _, now = approved_mirror_gap
    gaps = audits.load_mirror_gaps(path, now=now)
    lock = path.parent / "bun.lock"
    lock.write_text('{"packages":{"minimatch":["minimatch@10.2.6","",{},""]}}')
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json=(
                    {"results": [{"vulns": [{"id": "GHSA-g3hv-75wg-m249"}]}]}
                    if request.method == "POST"
                    else {
                        "id": "GHSA-g3hv-75wg-m249",
                        "database_specific": {"severity": "MODERATE"},
                    }
                ),
            )
        )
    ) as client:
        result = audits.audit_frontend(lock, client, gaps=gaps)
    assert result == {"packages": 1, "vulnerabilities": 1, "approved_mirror_gaps": 1}


@pytest.mark.parametrize("field,value", [("version", "10.2.7"), ("advisory", "CVE-2026-1")])
def test_approved_mirror_gap_does_not_cover_other_findings(approved_mirror_gap, field, value):
    audits, path, policy, now = approved_mirror_gap
    policy["exceptions"][0][field] = value
    path.write_text(yaml.safe_dump(policy), encoding="utf-8")
    gaps = audits.load_mirror_gaps(path, now=now)
    lock = path.parent / "bun.lock"
    lock.write_text('{"packages":{"minimatch":["minimatch@10.2.6","",{},""]}}')
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200, json={"results": [{"vulns": [{"id": "GHSA-g3hv-75wg-m249"}]}]}
            )
        )
    ) as client:
        with pytest.raises(RuntimeError, match="frontend_vulnerabilities_detected"):
            audits.audit_frontend(lock, client, gaps=gaps)


@pytest.mark.parametrize(
    "field,value",
    [
        ("expires_at", "2026-11-03T12:00:00Z"),
        ("expires_at", "2026-12-03T00:00:00Z"),
        ("verified_at", "2026-11-04T00:00:00Z"),
        ("owner", ""),
        ("package", "*"),
        ("unexpected", True),
    ],
)
def test_approved_mirror_gap_rejects_invalid_or_expired_policy(approved_mirror_gap, field, value):
    audits, path, policy, now = approved_mirror_gap
    policy["exceptions"][0][field] = value
    path.write_text(yaml.safe_dump(policy), encoding="utf-8")
    with pytest.raises(RuntimeError, match="mirror_gap_policy_invalid"):
        audits.load_mirror_gaps(path, now=now)


@pytest.mark.parametrize("status,available", [(200, True), (404, False)])
def test_approved_mirror_gap_revalidation_detects_fixed_artifact(
    approved_mirror_gap, status, available
):
    audits, path, _, now = approved_mirror_gap
    gaps = audits.load_mirror_gaps(path, now=now)
    seen = []

    def respond(request):
        seen.append(request)
        return httpx.Response(status, json={"versions": {"11.0.1": {}}} if available else {})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = audits.revalidate_mirror_gaps(
            gaps, client, {"NPM_CONFIG_REGISTRY": "https://mirror.example.invalid/npm/"}
        )
    assert result == [
        {"package": "minimatch", "fixed_version": "11.0.1", "gap_confirmed": not available}
    ]
    assert len(seen) == 1
    assert seen[0].url.host == "mirror.example.invalid"


@pytest.mark.parametrize("severity", ["HIGH", "CRITICAL", "unknown"])
def test_approved_mirror_gap_does_not_allow_high_or_unknown_severity(approved_mirror_gap, severity):
    audits, path, _, now = approved_mirror_gap
    gaps = audits.load_mirror_gaps(path, now=now)
    lock = path.parent / "bun.lock"
    lock.write_text('{"packages":{"minimatch":["minimatch@10.2.6","",{},""]}}')

    def respond(request):
        if request.method == "POST":
            return httpx.Response(200, json={"results": [{"vulns": [{"id": gaps[0].advisory}]}]})
        return httpx.Response(
            200, json={"id": gaps[0].advisory, "database_specific": {"severity": severity}}
        )

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(RuntimeError, match="mirror_gap_advisory_not_eligible"):
            audits.audit_frontend(lock, client, gaps=gaps)


@pytest.mark.parametrize(
    "content",
    [
        "schema_version: 1\nschema_version: 1\nexceptions: []\n",
        "schema_version: 1\nexceptions: &items [*items]\n",
        "schema_version: true\nexceptions: []\n",
    ],
)
def test_approved_mirror_gap_rejects_duplicate_keys_and_aliases(approved_mirror_gap, content):
    audits, path, _, now = approved_mirror_gap
    path.write_text(content, encoding="utf-8")
    with pytest.raises(RuntimeError, match="mirror_gap_policy_invalid"):
        audits.load_mirror_gaps(path, now=now)


@pytest.mark.parametrize("status", [302, 401, 403, 429, 503])
def test_approved_mirror_gap_lookup_errors_are_not_absence(approved_mirror_gap, status):
    audits, path, _, now = approved_mirror_gap
    gaps = audits.load_mirror_gaps(path, now=now)
    with httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(status))
    ) as client:
        with pytest.raises(RuntimeError, match="mirror_gap_revalidation_failed"):
            audits.revalidate_mirror_gaps(
                gaps, client, {"NPM_CONFIG_REGISTRY": "https://mirror.example.invalid/npm/"}
            )


def test_approved_mirror_gap_python_findings_remain_visible(approved_mirror_gap, monkeypatch):
    import json
    from types import SimpleNamespace

    audits, path, policy, now = approved_mirror_gap
    policy["exceptions"][0].update(
        ecosystem="PyPI", package="fixture", version="1.0", fixed_version="1.1"
    )
    path.write_text(yaml.safe_dump(policy), encoding="utf-8")
    gaps = audits.load_mirror_gaps(path, now=now)
    monkeypatch.setattr(audits, "run", lambda *arguments: None)

    def execute(arguments, **keywords):
        report = Path(arguments[arguments.index("--output") + 1])
        report.write_text(
            json.dumps(
                {
                    "dependencies": [
                        {
                            "name": "fixture",
                            "version": "1.0",
                            "vulns": [{"id": gaps[0].advisory, "fix_versions": ["1.1"]}],
                        }
                    ]
                }
            )
        )
        return SimpleNamespace(returncode=1)

    monkeypatch.setattr(audits.subprocess, "run", execute)
    original = httpx.Client
    monkeypatch.setattr(
        audits.httpx,
        "Client",
        lambda **keywords: original(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(
                    200,
                    json={"id": gaps[0].advisory, "database_specific": {"severity": "MODERATE"}},
                )
            )
        ),
    )
    result = audits.audit_python("tools", path.parent, gaps=gaps)
    assert result == {
        "project": "tools",
        "packages": 1,
        "vulnerabilities": 1,
        "approved_mirror_gaps": 1,
    }


def test_ci_registry_defaults_are_public_and_local_overrides_are_not_hardcoded(
    monkeypatch, tmp_path
):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import ci
    from ci import environment

    monkeypatch.setattr(ci, "ROOT", tmp_path)
    for name in ("UV_DEFAULT_INDEX", "NPM_CONFIG_REGISTRY", "BUN_CONFIG_DEFAULT_REGISTRY"):
        monkeypatch.delenv(name, raising=False)
    values = environment()
    assert values["UV_DEFAULT_INDEX"] == "https://pypi.org/simple"
    assert values["NPM_CONFIG_REGISTRY"] == "https://registry.npmjs.org/"
    monkeypatch.setenv("UV_DEFAULT_INDEX", "https://mirror.example.invalid/simple")
    monkeypatch.setenv("NPM_CONFIG_REGISTRY", "https://mirror.example.invalid/npm/")
    values = environment()
    assert values["UV_DEFAULT_INDEX"] == "https://mirror.example.invalid/simple"
    assert values["NPM_CONFIG_REGISTRY"] == "https://mirror.example.invalid/npm/"
    assert values["BUN_CONFIG_DEFAULT_REGISTRY"] == values["NPM_CONFIG_REGISTRY"]
    monkeypatch.setenv("BUN_CONFIG_DEFAULT_REGISTRY", "https://explicit.example.invalid/bun/")
    assert environment()["BUN_CONFIG_DEFAULT_REGISTRY"] == "https://explicit.example.invalid/bun/"


@pytest.mark.parametrize("continuous_integration", [False, True])
def test_local_feed_settings_load_automatically_except_in_ci(
    monkeypatch, tmp_path, continuous_integration
):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import ci

    monkeypatch.setattr(ci, "ROOT", tmp_path)
    for key in (
        "UV_DEFAULT_INDEX",
        "NPM_CONFIG_REGISTRY",
        "BUN_CONFIG_DEFAULT_REGISTRY",
        "CI",
        "GITHUB_ACTIONS",
    ):
        monkeypatch.delenv(key, raising=False)
    if continuous_integration:
        monkeypatch.setenv("GITHUB_ACTIONS", "true")
    settings = tmp_path / "code/.local/feeds.toml"
    settings.parent.mkdir(parents=True)
    settings.write_text(
        '[environment]\nUV_DEFAULT_INDEX = "https://mirror.example.invalid/simple"\n'
        'NPM_CONFIG_REGISTRY = "https://mirror.example.invalid/npm/"\n'
    )
    values = ci.environment()
    assert values["UV_DEFAULT_INDEX"] == (
        "https://pypi.org/simple"
        if continuous_integration
        else "https://mirror.example.invalid/simple"
    )
    assert values["NPM_CONFIG_REGISTRY"] == (
        "https://registry.npmjs.org/"
        if continuous_integration
        else "https://mirror.example.invalid/npm/"
    )
    assert values["BUN_CONFIG_DEFAULT_REGISTRY"] == values["NPM_CONFIG_REGISTRY"]
    monkeypatch.setenv("UV_DEFAULT_INDEX", "https://explicit.example.invalid/simple")
    assert ci.environment()["UV_DEFAULT_INDEX"] == "https://explicit.example.invalid/simple"


def test_malformed_local_feed_settings_fail_without_value_disclosure(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import ci

    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    settings = tmp_path / "code/.local/feeds.toml"
    settings.parent.mkdir(parents=True)
    candidate = "not-a-url-fixture"
    settings.write_text('[environment]\nUV_DEFAULT_INDEX = "' + candidate + '"\n')
    with pytest.raises(ValueError, match="local_feed_settings_invalid") as rejected:
        ci.environment()
    assert candidate not in str(rejected.value)


def test_local_prepare_uses_hashed_mirror_install_without_rewriting_locks(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import ci

    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.setattr(
        ci,
        "local_feed_settings",
        lambda values: {"UV_DEFAULT_INDEX": "https://mirror.example.invalid/simple"},
    )
    commands = []
    monkeypatch.setattr(ci, "run", lambda *arguments: commands.append(arguments))
    for name in ("backend", "management", "tools"):
        project = tmp_path / "code" / name
        project.mkdir(parents=True)
        (project / ".python-version").write_text("3.15.2\n")
        (project / "uv.lock").write_text("unchanged-lock\n")
    ci.prepare()
    assert not any(command[:2] == ("uv", "sync") for command in commands)
    exports = [command for command in commands if command[:2] == ("uv", "export")]
    installs = [command for command in commands if command[:3] == ("uv", "pip", "sync")]
    assert len(exports) == len(installs) == 3
    assert all("--locked" in command and "--no-emit-project" in command for command in exports)
    assert all("--require-hashes" in command and "--python" in command for command in installs)
    assert all(
        (tmp_path / "code" / name / "uv.lock").read_text() == "unchanged-lock\n"
        for name in ("backend", "management", "tools")
    )
    assert len([command for command in commands if "--editable" in command]) == 2


@pytest.fixture
def publication(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import check_publication

    return check_publication


def test_publication_rejects_private_feed_without_echoing_url(publication, tmp_path, capsys):
    candidate = "https://" + "feedproxy" + ".example.invalid/npm/"
    source = tmp_path / "settings.txt"
    source.write_text(candidate)
    assert publication.check_paths([source], tmp_path) == 1
    output = capsys.readouterr()
    assert candidate not in output.out + output.err
    assert "settings.txt" in output.err


@pytest.mark.parametrize("indexed_private", [False, True])
def test_publication_move_ignores_missing_worktree_paths_but_keeps_index_gate(
    publication, monkeypatch, tmp_path, capsys, indexed_private
):
    from types import SimpleNamespace

    document = tmp_path / "docs/setup.md"
    document.parent.mkdir()
    document.write_text("# Setup\n")
    seen = []
    monkeypatch.setattr(publication, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["check_publication.py", "check"])
    monkeypatch.setattr(
        publication.subprocess,
        "run",
        lambda *arguments, **keywords: SimpleNamespace(
            stdout=b"code/docs/setup.md\0docs/setup.md\0"
        ),
    )
    monkeypatch.setattr(
        publication,
        "check_git",
        lambda root: seen.append("legacy-index-and-history") or 0,
    )

    def index(root):
        seen.append("exact-index")
        if indexed_private:
            raise publication.PublicationError("publication_index_contains_private_origin")

    monkeypatch.setattr(publication, "check_index", index)
    original = publication.check_paths

    def paths(values, root):
        assert values == [document]
        return original(values, root)

    monkeypatch.setattr(publication, "check_paths", paths)
    assert publication.main() == int(indexed_private)
    assert seen == ["legacy-index-and-history", "exact-index"]
    error = capsys.readouterr().err
    assert ("publication_index_contains_private_origin" in error) == indexed_private


def test_publication_accepts_public_package_origins(publication, tmp_path):
    source = tmp_path / "settings.txt"
    source.write_text("https://pypi.org/simple https://registry.npmjs.org/")
    assert publication.check_paths([source], tmp_path) == 0


def test_publication_accepts_literal_url_validation_regex(publication, tmp_path):
    source = tmp_path / "policy.txt"
    source.write_text('regex("^https://[A-Za-z0-9.-]+/allowed$", value)')
    assert publication.check_paths([source], tmp_path) == 0


@pytest.mark.parametrize("surface", ["clean", "index", "history"])
def test_publication_checks_index_and_history_without_url_output(
    publication, monkeypatch, tmp_path, capsys, surface
):
    from types import SimpleNamespace

    def execute(command, **options):
        history = command[1] == "log"
        matched = surface == ("history" if history else "index")
        return SimpleNamespace(
            returncode=0 if matched or history else 1,
            stdout=b"object-reference\n" if matched else b"",
        )

    monkeypatch.setattr(publication.subprocess, "run", execute)
    assert publication.check_git(tmp_path) == (0 if surface == "clean" else 1)
    output = capsys.readouterr()
    assert "https://" not in output.out + output.err


def test_frontend_lock_relocation_preserves_version_and_integrity(publication):
    import base64
    import json

    integrity = "sha512-" + base64.b64encode(b"x" * 64).decode()
    original = {
        "packages": {
            "fixture": [
                "fixture@1.0.0",
                "https://mirror.example.invalid/fixture-1.0.0.tgz",
                {},
                integrity,
            ]
        }
    }
    result = json.loads(publication.relocate_frontend(json.dumps(original)))
    assert result["packages"]["fixture"] == ["fixture@1.0.0", "", {}, integrity]


def test_frontend_cleanup_command_needs_no_metadata(publication, monkeypatch, tmp_path):
    import base64
    import json

    monkeypatch.setattr(publication, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["check_publication.py", "frontend"])
    lock = tmp_path / "code/management/reflex.lock/bun.lock"
    lock.parent.mkdir(parents=True)
    integrity = "sha512-" + base64.b64encode(b"x" * 64).decode()
    lock.write_text(
        json.dumps(
            {
                "packages": {
                    "fixture": [
                        "fixture@1.0.0",
                        "https://mirror.example.invalid/fixture-1.0.0.tgz",
                        {},
                        integrity,
                    ]
                }
            }
        )
    )
    assert publication.main() == 0
    assert json.loads(lock.read_text())["packages"]["fixture"] == [
        "fixture@1.0.0",
        "",
        {},
        integrity,
    ]


@pytest.fixture
def generation(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import ci

    monkeypatch.setattr(ci, "ROOT", tmp_path)
    for key in list(os.environ):
        if key.startswith("GIT_") or key in ("CI", "GITHUB_ACTIONS", "NPM_CONFIG_REGISTRY"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    subprocess.run(["git", "init", "-q", "--template="], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text(".local/\n.web/\n.venv/\n.env\n")
    project = tmp_path / "code/management"
    lock = project / "reflex.lock"
    lock.mkdir(parents=True)
    (lock / "bun.lock").write_bytes(b"sha512-reviewed\n")
    (lock / "package.json").write_bytes(b'{"devDependencies":{"vite":"8.3.4"}}')
    subprocess.run(["git", "add", "code"], cwd=tmp_path, check=True)
    (project / "new.py").write_text("working input")
    (project / ".env").write_text("ignored")
    local = tmp_path / "code/.local"
    local.mkdir()
    (local / "feeds.toml").write_text(
        '[environment]\nNPM_CONFIG_REGISTRY = "https://mirror.example.invalid/npm/"\n'
    )
    monkeypatch.setenv("BUN_CONFIG_DEFAULT_REGISTRY", "https://explicit.example.invalid/")
    return ci, lock


@pytest.mark.parametrize("action", ["frontend", "test", "quick"])
def test_generation_keeps_worktree_and_index_portable_during_writes(
    generation, monkeypatch, action, capsys
):
    from threading import Event, Thread
    from types import SimpleNamespace

    ci, lock = generation
    roots = set()
    commands = []
    writing, resume = Event(), Event()
    errors = []

    @contextmanager
    def spawn(command, *, cwd, env):
        output = ci.ChildOutput()
        roots.add(cwd)
        commands.append(command)
        assert cwd.is_relative_to(ci.ROOT / "code/.local")
        assert Path(command[0]).is_relative_to(lock.parent / ".venv")
        assert (cwd / "new.py").read_text() == "working input"
        assert not (cwd / ".env").exists()
        assert not (cwd.parent / ".local/feeds.toml").exists()
        if not (
            env["NPM_CONFIG_REGISTRY"].startswith("https://mirror.example.invalid/")
            and env["BUN_CONFIG_DEFAULT_REGISTRY"].startswith("https://explicit.example.invalid/")
        ):
            raise RuntimeError("mirror_precedence_changed")
        if "export" in command or "pytest" in command:
            copy = cwd / "reflex.lock"
            assert (copy / "bun.lock").read_bytes() == b"sha512-reviewed\n"
            (copy / "bun.lock").unlink()
            (copy / "package.json").write_text('{"devDependencies":{"vite":"^8.3.4"}}')
            private = "https://" + "feedproxy" + ".example.invalid"
            (copy / "package-lock.json").write_text(private)
            output.feed(("registry=" + private).encode())
            writing.set()
            assert resume.wait(10)
        yield SimpleNamespace(wait=lambda **options: 0), output

    def generate():
        try:
            ci.main()
        except BaseException as exc:
            errors.append(exc)
        finally:
            writing.set()

    monkeypatch.setattr(sys, "argv", ["ci.py", action])
    monkeypatch.setattr(ci, "run", lambda *args: None)
    monkeypatch.setattr(ci, "owned_process", spawn)
    thread = Thread(target=generate)
    thread.start()
    try:
        assert writing.wait(10)
        assert sorted(p.name for p in lock.iterdir()) == ["bun.lock", "package.json"]
        subprocess.run(["git", "add", "code/management/reflex.lock"], cwd=ci.ROOT, check=True)
        for path, reviewed in (
            ("bun.lock", b"sha512-reviewed\n"),
            ("package.json", b'{"devDependencies":{"vite":"8.3.4"}}'),
        ):
            staged = subprocess.check_output(
                ["git", "show", f":code/management/reflex.lock/{path}"], cwd=ci.ROOT
            )
            if staged != reviewed or (lock / path).read_bytes() != reviewed:
                pytest.fail("tracked_lock_changed", pytrace=False)
    finally:
        resume.set()
        thread.join(10)
    if errors:
        raise errors[0]
    assert len(roots) == 1 and not roots.pop().exists()
    assert [cmd[2] if cmd[1] == "-m" else "skeleton" for cmd in commands] == {
        "frontend": ["reflex", "reflex", "playwright"],
        "test": ["reflex", "pytest"],
        "quick": ["skeleton", "pytest"],
    }[action]
    assert (lock / "bun.lock").read_bytes() == b"sha512-reviewed\n"
    if any("feedproxy" in stream or "registry=" in stream for stream in capsys.readouterr()):
        pytest.fail("generation_output_disclosed", pytrace=False)


@pytest.mark.parametrize("change", ["edit", "add", "delete"])
def test_overlapping_generation_preserves_contributor_changes(generation, change):
    ci, lock = generation
    with pytest.raises(RuntimeError, match="^frontend_lock_conflict$"):
        with ci.management_workspace() as first:
            with pytest.raises(RuntimeError, match="^frontend_lock_conflict$"):
                with ci.management_workspace() as second:
                    assert first != second and first.exists()
                    target = lock / ("new.lock" if change == "add" else "bun.lock")
                    if change == "delete":
                        target.unlink()
                    else:
                        target.write_bytes(b"contributor")
            assert not second.exists() and first.exists()
    assert not first.exists()
    if change == "delete":
        assert not target.exists()
    else:
        assert target.read_bytes() == b"contributor"


@pytest.mark.parametrize("exception", [KeyboardInterrupt, RuntimeError])
def test_generation_disposes_only_owned_writes(generation, exception):
    ci, lock = generation
    with pytest.raises(exception):
        with ci.management_workspace() as work:
            (work / "code/management/reflex.lock/bun.lock").unlink()
            raise exception
    assert not work.exists()
    assert (lock / "bun.lock").read_bytes() == b"sha512-reviewed\n"


@pytest.mark.parametrize("interrupted", [True, False])
def test_generation_failure_never_prints_child_settings(
    generation, monkeypatch, capsys, interrupted
):
    ci, lock = generation
    stopped = []
    monkeypatch.setattr(ci, "run", lambda *args: None)

    class Child:
        def wait(self, **options):
            if interrupted:
                raise KeyboardInterrupt
            return 1

    @contextmanager
    def spawn(*args, cwd, **options):
        (cwd / "reflex.lock/bun.lock").unlink()
        output = ci.ChildOutput()
        output.feed(b"registry=https://" + b"feedproxy" + b".example.invalid\n")
        try:
            yield Child(), output
        finally:
            stopped.append(cwd)

    monkeypatch.setattr(ci, "owned_process", spawn)
    with pytest.raises(KeyboardInterrupt if interrupted else RuntimeError) as failure:
        ci.management(("-m", "reflex", "export"))
    output = str(failure.value) + "".join(capsys.readouterr())
    if "feedproxy" in output or "registry=" in output:
        pytest.fail("generation_output_disclosed", pytrace=False)
    assert len(stopped) == 1 and not stopped[0].exists()
    assert (lock / "bun.lock").read_bytes() == b"sha512-reviewed\n"


def test_management_pytest_summary_excludes_parameter_ids_and_failure_text(generation, monkeypatch):
    ci, _ = generation
    tests = ci.ROOT / "code/management/tests"
    tests.mkdir()
    test = tests / "test_private.py"
    test.write_text(
        "import os, pytest\n"
        "value = os.environ['SYNTHETIC_SETTING']\n"
        "@pytest.mark.parametrize('setting', [value], ids=[value])\n"
        "def test_hidden(setting):\n"
        "    print(setting)\n"
        "    assert False, setting\n"
        "def test_unknown():\n"
        "    raise type('PrivateValue', (Exception,), {})(value)\n"
    )
    subprocess.run(["git", "add", "code/management/tests"], cwd=ci.ROOT, check=True)
    monkeypatch.setenv("SYNTHETIC_SETTING", "registry=https://" + "feedproxy" + ".example.invalid")
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys,pathlib; sys.path.insert(0,sys.argv[1]); import ci; "
            "ci.ROOT=pathlib.Path.cwd(); ci.run=lambda *args: None; "
            "ci.project_python=lambda project: pathlib.Path(sys.executable); "
            "ci.management(('-m','pytest','-q','--tb=short'))",
            str(SCRIPTS),
        ],
        cwd=ci.ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    if any(
        marker in stream
        for stream in (result.stdout, result.stderr)
        for marker in (
            "registry=",
            "feedproxy",
            "PrivateValue",
            str(ci.ROOT),
            "assert False",
            "Traceback",
        )
    ):
        pytest.fail("pytest_summary_disclosed_private_output", pytrace=False)
    assert result.returncode == 1 and not result.stdout
    message = result.stderr.strip()
    prefix = "management_pytest_failed:"
    assert message.startswith(prefix)
    path = "code/management/tests/test_private.py"
    assert json.loads(message.removeprefix(prefix)) == [
        {
            "path": path,
            "function": "test_hidden",
            "outcome": "failed",
            "exception": "AssertionError",
        },
        {"path": path, "function": "test_unknown", "outcome": "failed"},
    ]


def test_pytest_summary_validates_indexed_definitions_and_bounds_rows(generation):
    ci, _ = generation
    path = "code/management/tests/test_examples.py"
    test = ci.ROOT / path
    test.parent.mkdir()
    test.write_text("async def test_example(): pass\n")
    subprocess.run(["git", "add", path], cwd=ci.ROOT, check=True)
    test.write_text("def test_unindexed(): pass\n")
    valid = {"path": path, "function": "test_example", "outcome": "failed"}
    output = ci.ChildOutput()
    for invalid in (
        {"path": str(test)},
        {"path": "code/management/tests/../test_examples.py"},
        {"path": "code/management/tests/test_untracked.py"},
        {"function": "test_example[sensitive]"},
        {"function": "test_unindexed"},
        {"outcome": "failed: sensitive"},
    ):
        output.feed(json.dumps({"pytest_failure": valid | invalid}).encode() + b"\n")
    assert ci.pytest_summary(output) == "unclassified"
    output = ci.ChildOutput()
    row = valid | {"exception": "Error: sensitive", "extra": "sensitive"}
    output.feed((json.dumps({"pytest_failure": row}).encode() + b"\n") * 20)
    assert json.loads(ci.pytest_summary(output)) == [valid] * 8


def test_nested_generation_uses_the_outer_fallback_lock(generation, monkeypatch):
    ci, lock = generation
    with ci.management_workspace() as outer:
        relative = lock.relative_to(ci.ROOT)
        (outer / relative / "bun.lock").unlink()
        (outer / relative / "package-lock.json").write_bytes(b"fallback")
        with monkeypatch.context() as patch:
            patch.setattr(ci, "ROOT", outer)
            with ci.management_workspace() as inner:
                assert (inner / relative / "package-lock.json").read_bytes() == b"fallback"
                assert not (inner / relative / "bun.lock").exists()
    assert (lock / "bun.lock").read_bytes() == b"sha512-reviewed\n"


@pytest.mark.parametrize("link", ["local", "input"])
def test_generation_rejects_linked_paths(generation, link):
    ci, lock = generation
    try:
        if link == "local":
            local = ci.ROOT / "code/.local"
            local.rename(ci.ROOT / "outside")
            local.symlink_to(ci.ROOT / "outside", target_is_directory=True)
        else:
            (lock.parent / "linked").symlink_to(lock / "bun.lock")
    except OSError:
        pytest.skip("symbolic links unavailable")
    with pytest.raises(RuntimeError, match="^frontend_workspace_invalid$"):
        with ci.management_workspace():
            pytest.fail("linked input accepted")


@pytest.mark.parametrize("digest", ["a" * 64, "b" * 64])
def test_python_lock_relocation_requires_matching_public_hash(publication, digest):
    original = (
        'version = 1\n[[package]]\nname = "fixture"\nversion = "1.0"\n'
        'source = { registry = "https://mirror.example.invalid/simple" }\n'
        'wheels = [{ url = "https://mirror.example.invalid/fixture.whl", '
        'hash = "sha256:' + "a" * 64 + '", size = 10 }]\n'
    )
    metadata = {
        "fixture==1.0": {
            "urls": [
                {
                    "filename": "fixture.whl",
                    "url": "https://files.pythonhosted.org/fixture.whl",
                    "digests": {"sha256": digest},
                    "size": 10,
                }
            ]
        }
    }
    if digest != "a" * 64:
        with pytest.raises(ValueError, match="public_artifact_mismatch"):
            publication.relocate_python(original, metadata)
    else:
        result = tomllib.loads(publication.relocate_python(original, metadata))
        package = result["package"][0]
        assert package["version"] == "1.0"
        assert package["source"]["registry"] == "https://pypi.org/simple"
        assert package["wheels"][0]["hash"] == "sha256:" + "a" * 64
        assert package["wheels"][0]["url"] == "https://files.pythonhosted.org/fixture.whl"


def invoke(script: str, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *arguments],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )


def test_whitespace_failure_and_explicit_recovery(tmp_path: Path) -> None:
    source = tmp_path / "source.py"
    source.write_bytes(b"name = 1  \r\nother = 2")
    assert invoke("check_whitespace.py", str(source)).returncode == 1
    assert source.read_bytes() == b"name = 1  \r\nother = 2"
    assert invoke("check_whitespace.py", "--fix", str(source)).returncode == 0
    assert source.read_bytes() == b"name = 1\r\nother = 2\r\n"
    assert invoke("check_whitespace.py", str(source)).returncode == 0


def test_empty_text_is_valid(tmp_path: Path) -> None:
    source = tmp_path / "empty.txt"
    source.touch()
    assert invoke("check_whitespace.py", str(source)).returncode == 0


def commands_by_stage(dockerfile: str) -> list[list[list[str]]]:
    source = (SCRIPTS.parents[1] / dockerfile).read_text(encoding="utf-8")
    stages: list[list[list[str]]] = []
    for line in source.splitlines():
        if line.startswith("FROM "):
            stages.append([])
        elif line.startswith("RUN ") and stages:
            stages[-1].append(shlex.split(line.removeprefix("RUN ")))
    return stages


def apk_installs_by_stage(dockerfile: str) -> list[list[list[str]]]:
    return [
        [command for command in stage if command[:3] == ["apk", "add", "--no-cache"]]
        for stage in commands_by_stage(dockerfile)
    ]


def test_management_build_stage_requires_patched_curl_and_libcurl() -> None:
    installs = apk_installs_by_stage("management/Dockerfile")[2]
    assert any(
        {"curl>=8.23.0-r0", "libcurl>=8.23.0-r0"} <= set(command[3:]) for command in installs
    )


@pytest.mark.parametrize(
    "dockerfile,stage",
    [("backend/Dockerfile", -1), ("management/Dockerfile", 2), ("management/Dockerfile", -1)],
)
def test_python_alpine_stages_upgrade_patched_krb5_libs(dockerfile: str, stage: int) -> None:
    # The pinned Python base ships krb5-libs with HIGH CVEs; the image scan fails without this.
    installs = apk_installs_by_stage(dockerfile)[stage]
    assert ["apk", "add", "--no-cache", "--upgrade", "krb5-libs>=1.22.3-r0"] in installs


@pytest.mark.parametrize(
    "dockerfile,stage",
    [("backend/Dockerfile", -1), ("management/Dockerfile", 2), ("management/Dockerfile", -1)],
)
def test_python_alpine_stages_upgrade_patched_busybox(dockerfile: str, stage: int) -> None:
    # The pinned Python base ships busybox 1.37.0-r31 (CVE-2026-140044, HIGH).
    installs = apk_installs_by_stage(dockerfile)[stage]
    patched = {f"{name}>=1.37.0-r32" for name in ("busybox", "busybox-binsh", "ssl_client")}
    assert any(command[3] == "--upgrade" and patched <= set(command[4:]) for command in installs)


@pytest.mark.parametrize(
    "dockerfile,stage",
    [("backend/Dockerfile", -1), ("management/Dockerfile", 2), ("management/Dockerfile", -1)],
)
def test_python_alpine_stages_upgrade_patched_sqlite_libs(dockerfile: str, stage: int) -> None:
    # The pinned Python base ships sqlite-libs 3.53.4-r0 (CVE-2026-119373, -119374, -119379, HIGH).
    installs = apk_installs_by_stage(dockerfile)[stage]
    assert ["apk", "add", "--no-cache", "--upgrade", "sqlite-libs>=3.54.1-r0"] in installs


@pytest.mark.parametrize(
    "dockerfile,stage",
    [("backend/Dockerfile", -1), ("management/Dockerfile", 2), ("management/Dockerfile", -1)],
)
def test_python_alpine_stages_document_sqlite_upgrade_removal(dockerfile: str, stage: int) -> None:
    source = (SCRIPTS.parents[1] / dockerfile).read_text(encoding="utf-8")
    stages: list[list[str]] = []
    for line in source.splitlines():
        if line.startswith("FROM "):
            stages.append([])
        if stages:
            stages[-1].append(line)
    assert (
        "# Remove the sqlite-libs upgrade only after verifying that a newly pinned base already\n"
        "# contains sqlite-libs 3.54.1-r0 or later.\n"
        "RUN apk add --no-cache --upgrade 'sqlite-libs>=3.54.1-r0'"
    ) in "\n".join(stages[stage])


@pytest.mark.parametrize(
    "dockerfile,stage",
    [("backend/Dockerfile", -1), ("management/Dockerfile", 2), ("management/Dockerfile", -1)],
)
def test_python_alpine_stages_explain_sqlite_upgrade(dockerfile: str, stage: int) -> None:
    source = (SCRIPTS.parents[1] / dockerfile).read_text(encoding="utf-8")
    stages = re.split(r"(?m)^FROM ", source)[1:]
    lines = stages[stage].splitlines()
    upgrade = lines.index("RUN apk add --no-cache --upgrade 'sqlite-libs>=3.54.1-r0'")
    comments = []
    for line in reversed(lines[:upgrade]):
        if not line.startswith("#"):
            break
        comments.append(line)
    explanation = " ".join(reversed(comments))
    assert re.search(r"base.*ships.*sqlite-libs 3\.53\.4-r0.*CVE-.*HIGH", explanation)


@pytest.mark.parametrize("document", ["containers.md", "security.md"])
@pytest.mark.parametrize(
    "fact",
    [
        r"base\b.{0,120}ships.{0,100}sqlite-libs.{0,160}3\.53\.4-r0.{0,160}HIGH",
        r"upgrades?\b.{0,100}sqlite-libs.{0,30}3\.54\.1-r0",
        r"Remove (?:the `?sqlite-libs`?|that) upgrade only after verifying"
        r".{0,80}newly pinned base already contains.{0,30}sqlite-libs.{0,30}3\.54\.1-r0 or later",
    ],
    ids=["vulnerable-base", "upgrade", "verified-base-removal"],
)
def test_container_docs_document_sqlite_upgrade(document: str, fact: str) -> None:
    source = (SCRIPTS.parents[2] / "docs" / document).read_text(encoding="utf-8")
    paragraphs = (" ".join(paragraph.split()) for paragraph in source.split("\n\n"))
    assert any(re.search(fact, paragraph) for paragraph in paragraphs)


@pytest.fixture
def int_copy_section() -> str:
    runbook = SCRIPTS.parents[2] / "docs/runbooks/image-publishing.md"
    source = runbook.read_text(encoding="utf-8")
    return source.split("\n## One-time copy of the int tags\n", 1)[1].split("\n## ", 1)[0]


@pytest.fixture
def int_copy_commands(int_copy_section: str) -> list[str]:
    return [
        line.strip()
        for token in MarkdownIt().parse(int_copy_section)
        if token.type == "fence"
        for line in token.content.splitlines()
    ]


COPY_COMMAND = "uv run --project code/tools {} python code/tools/scripts/copy_int_images.py"
MIRROR_PREVIEW = COPY_COMMAND.format("--no-sync")
PUBLIC_PREVIEW = COPY_COMMAND.format("--locked")


def test_int_copy_prepares_mirror_before_no_sync_preview(int_copy_commands: list[str]) -> None:
    version = (SCRIPTS.parent / ".python-version").read_text(encoding="utf-8").strip()
    prepare = f"uv run --no-project --python {version} python code/tools/scripts/ci.py prepare"
    assert MIRROR_PREVIEW in int_copy_commands
    assert prepare in int_copy_commands[: int_copy_commands.index(MIRROR_PREVIEW)]
    tools = {
        line
        for line in int_copy_commands
        if line.startswith(("uv ", "pip ", "python -m pip ")) or "copy_int_images.py" in line
    }
    assert tools == {
        prepare,
        MIRROR_PREVIEW,
        PUBLIC_PREVIEW,
        f"{MIRROR_PREVIEW} --apply",
        f"{PUBLIC_PREVIEW} --apply",
    }
    for preview in (MIRROR_PREVIEW, PUBLIC_PREVIEW):
        assert int_copy_commands.index(preview) < int_copy_commands.index(f"{preview} --apply")


def test_int_copy_qualifies_tools_environments(int_copy_section: str) -> None:
    section = " ".join(int_copy_section.split())
    before_prepare = section.split("ci.py prepare", 1)[0]
    assert re.search(r"ignored.{0,40}code/\.local/feeds\.toml", before_prepare)
    assert "../development-setup.md#public-and-local-feeds" in before_prepare
    assert "UV_DEFAULT_INDEX" in before_prepare
    assert re.search(r"CI.{0,20}public (?:index|registry).{0,80}`--locked`", section)
    assert not re.search(r"--with\b|\b[\w.-]+==\d", section)


@pytest.fixture(scope="module")
def int_copy_usage() -> str:
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "copy_int_images.py"), "--help"],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    return " ".join(result.stdout.split())


def test_int_copy_help_matches_runbook(int_copy_usage: str) -> None:
    usage = int_copy_usage
    assert "docs/runbooks/image-publishing.md#one-time-copy-of-the-int-tags" in usage
    assert "ci.py prepare" in usage
    assert MIRROR_PREVIEW in usage
    assert PUBLIC_PREVIEW in usage
    assert "--apply" in usage


def test_int_copy_checks_buildx_in_temporary_config_before_preview(
    int_copy_commands: list[str],
) -> None:
    previews = [
        i
        for i, line in enumerate(int_copy_commands)
        if line.endswith(" python code/tools/scripts/copy_int_images.py")
    ]
    assert previews
    setup = int_copy_commands[: previews[0]]
    for shell, switch in (
        ("bash", "export DOCKER_CONFIG="),
        ("powershell", "$env:DOCKER_CONFIG ="),
    ):
        probe = SIGNED_PROBE[shell].splitlines()[0]
        assert probe in setup
        assert any(line.startswith(switch) for line in setup[: setup.index(probe)])


def int_copy_recipe(int_copy_section: str, shell: str) -> str:
    before_preview = int_copy_section.split(MIRROR_PREVIEW, 1)[0].split(PUBLIC_PREVIEW, 1)[0]
    recipes = [
        token.content
        for token in MarkdownIt().parse(before_preview)
        if token.type == "fence" and token.info == shell and "docker login ghcr.io" in token.content
    ]
    assert len(recipes) == 1
    return recipes[0]


# Only these reviewed fixtures run, never commands extracted from the runbook.
CHECKED_CLI = {
    "bash": """\
checked_docker() {
    if ! FAKE_CLI "$@" 2>"$tmp/stderr" || [[ -s $tmp/stderr ]]; then
        printf '%s\\n' 'Docker failed or wrote to stderr' >&2
        return 1
    fi
}""",
    "powershell": """\
function Invoke-CheckedDocker {
    $diagnostics = Join-Path $tmp 'stderr'
    FAKE_CLI @args 2> $diagnostics
    if ($LASTEXITCODE -or (Get-Item -LiteralPath $diagnostics).Length) {
        throw 'Docker failed or wrote to stderr'
    }
}""",
}

SIGNED_PROBE = {
    "bash": """\
version=$(checked_docker buildx version) || exit 1
[[ $version =~ [^[:space:]] ]] || { printf '%s\\n' 'Missing Buildx version' >&2; exit 1; }
printf '%s\\n' "$version"
""",
    "powershell": """\
$version = (Invoke-CheckedDocker buildx version) -join "`n"
if ([string]::IsNullOrWhiteSpace($version)) { throw 'Missing Buildx version' }
$version
""",
}


@pytest.mark.parametrize("shell", ["powershell", "bash"])
def test_int_copy_checks_stderr_before_each_context_lookup(
    int_copy_section: str, shell: str
) -> None:
    recipe = int_copy_recipe(int_copy_section, shell)
    guard = CHECKED_CLI[shell].replace("FAKE_CLI", "docker")
    assert indent(guard, "    ") in recipe
    check = "checked_docker" if shell == "bash" else "Invoke-CheckedDocker"
    lookups = [line for line in recipe.splitlines() if f"{check} context " in line]
    assert len(lookups) == 4
    if shell == "bash":
        assert all(line.endswith(") || exit 1") for line in lookups)
    cleanup = "trap cleanup EXIT" if shell == "bash" else "try {"
    assert recipe.index(cleanup) < recipe.index(f"{check} context show")


def run_checked_cli_fixture(
    shell: str, tmp_path: Path, warning: str = "", *, probe_case: str = ""
) -> subprocess.CompletedProcess[str]:
    (tmp_path / "fake.py").write_text(
        "import os, sys\n"
        "if sys.argv[1:] == ['buildx', 'version']:\n"
        "    case = os.environ['PROBE_CASE']\n"
        "    if case == 'warning': sys.stderr.write('synthetic warning')\n"
        "    outputs = {'empty': '', 'whitespace': ' \\t\\n  \\n'}\n"
        "    sys.stdout.write(outputs.get(case, 'Buildx v1\\n'))\n"
        "    sys.exit(2 if case == 'nonzero' else 0)\n"
        "step = sys.argv[-1]\n"
        "checks = {'context': 'Default', 'endpoint': 'local'}\n"
        "assert sys.argv[1:-1] == ([] if step in checks else ['pull', '--'])\n"
        "print(checks.get(step, 'Digest: ' + step))\n"
        "if step == os.environ['WARN_AT']: sys.stderr.write('synthetic warning')\n",
        encoding="utf-8",
    )
    if shell == "bash":
        bash = shutil.which("bash")
        assert bash
        launcher = [bash, "--noprofile", "--norc", "-c"]
        setup = "set -eu\ntmp=.\n"
        cli = '"$PYTHON_EXE" -I fake.py'
        work = """
context=$(checked_docker context) || exit 1
endpoint=$(checked_docker endpoint) || exit 1
[[ $context == Default && $endpoint == local ]] || exit 1
echo work
checked_docker pull -- runtime || exit 1
checked_docker pull -- management || exit 1
"""
    else:
        launcher = ["pwsh", "-NoProfile", "-NonInteractive", "-Command"]
        setup = """
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$tmp = '.'
"""
        cli = "& $env:PYTHON_EXE -I fake.py"
        work = """
if ((Invoke-CheckedDocker context) -cne 'Default' -or
    (Invoke-CheckedDocker endpoint) -cne 'local') { exit 1 }
'work'
Invoke-CheckedDocker pull '--' runtime
Invoke-CheckedDocker pull '--' management
"""
    if probe_case:
        work = f"\n{SIGNED_PROBE[shell]}echo prompt\necho login\n"
    return subprocess.run(
        [*launcher, setup + CHECKED_CLI[shell].replace("FAKE_CLI", cli) + work],
        env={
            **os.environ,
            "PYTHON_EXE": sys.executable,
            "WARN_AT": warning,
            "PROBE_CASE": probe_case,
            "BASH_ENV": "",
        },
        cwd=tmp_path,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
    )


@pytest.mark.parametrize(
    ("warning", "expected"),
    [
        ("context", []),
        ("endpoint", []),
        ("runtime", ["work", "Digest: runtime"]),
        ("management", ["work", "Digest: runtime", "Digest: management"]),
        ("", ["work", "Digest: runtime", "Digest: management"]),
    ],
)
def test_int_copy_stops_on_zero_exit_warning(
    tmp_path: Path, warning: str, expected: list[str]
) -> None:
    shell = "powershell" if sys.platform == "win32" else "bash"
    result = run_checked_cli_fixture(shell, tmp_path, warning)
    assert result.stdout.splitlines() == expected
    assert result.returncode == (1 if warning else 0)
    assert ("Docker failed or wrote to stderr" in result.stderr) == bool(warning)
    assert "synthetic warning" not in result.stderr


@pytest.mark.parametrize("case", ["nonzero", "warning", "empty", "whitespace", "valid"])
def test_int_copy_requires_clean_buildx_version_before_prompt(tmp_path: Path, case: str) -> None:
    shell = "powershell" if sys.platform == "win32" else "bash"
    result = run_checked_cli_fixture(shell, tmp_path, probe_case=case)
    assert "synthetic warning" not in result.stderr
    if case == "valid":
        assert result.returncode == 0
        assert result.stdout.splitlines() == ["Buildx v1", "prompt", "login"]
    else:
        assert result.returncode != 0
        assert result.stdout == ""
        if case in ("empty", "whitespace"):
            assert "Missing Buildx version" in result.stderr
        elif case == "warning":
            assert "Docker failed or wrote to stderr" in result.stderr


@pytest.mark.parametrize("shell", ["powershell", "bash"])
def test_int_copy_only_named_contexts_require_a_profile(int_copy_section: str, shell: str) -> None:
    recipe = int_copy_recipe(int_copy_section, shell)
    capture = recipe.split("context show", 1)[0]
    if shell == "powershell":
        assert "GetUnresolvedProviderPathFromPSPath($base)" in capture
        _, condition, body = recipe.partition("if ($context -cne 'default') {")
        assert condition, "Only the exact built-in name 'default' may skip the context store"
        named = body.split("\n        }", 1)[0]
        guard, _ = named.split("New-Item -ItemType Junction", 1)
        assert "if (!(Test-Path -LiteralPath $store -PathType Container))" in guard
        assert "throw" in guard
    else:
        assert "cd " not in capture
        assert 'original=${DOCKER_CONFIG:-"$HOME/.docker"}' in capture
        assert 'if [[ $original != /* ]]; then original="$PWD/$original"; fi' in capture
        named = recipe.split("if [[ $context != default ]]; then", 1)[1].split("\n    fi", 1)[0]
        assert named.index("[[ -d $original/contexts ]] || exit 1") < named.index("ln -s")


def test_int_copy_bash_matches_context_and_endpoint_exactly(int_copy_section: str) -> None:
    recipe = int_copy_recipe(int_copy_section, "bash").strip()
    assert recipe.startswith("int_docker() (\n") and recipe.endswith("\n)")
    setup, checks = recipe.split("[[", 1)
    assert "shopt -u nocasematch" in {line.strip() for line in setup.splitlines()}, (
        "A caller with nocasematch enabled must still link the named context 'Default'"
    )
    assert "nocasematch" not in checks
    assert '[[ $actual == "$context" && $address == "$endpoint" ]] || exit 1' in checks


@pytest.mark.parametrize("shell", ["powershell", "bash"])
def test_int_copy_temporary_sign_in(int_copy_section: str, shell: str) -> None:
    recipe = int_copy_recipe(int_copy_section, shell)
    switch = "export DOCKER_CONFIG=" if shell == "bash" else "$env:DOCKER_CONFIG ="
    original, isolated = recipe.split(switch, 1)
    checked, login = isolated.split("docker login ghcr.io", 1)
    guard = "checked_docker" if shell == "bash" else "Invoke-CheckedDocker"
    for command in (f"{guard} context show", f"{guard} context inspect", ".Endpoints.docker"):
        assert command in original and command in checked
    for setting in ("currentContext", "cliPluginsExtraDirs", "cli-plugins", "contexts"):
        assert setting in recipe
    for override in ("DOCKER_AUTH_CONFIG", "BUILDX_CONFIG", "BUILDX_BUILDER"):
        assert override in original + checked
    prompt = "Read-Host" if shell == "powershell" else "read -r -p"
    assert checked.index(f"{guard} buildx version") < checked.index(prompt)
    assert "--username" in login and "--password" not in login
    assert "docker logout ghcr.io" in recipe
    if shell == "powershell":
        assert "docker-credential-wincred list" in original
        assert re.search(r"""credsStore\s*=\s*['"]wincred['"]""", original)
        assert "Junction" in original and "ConvertTo-Json" in original
        assert "$LASTEXITCODE" in original and "$LASTEXITCODE" in login
        cleanup = login.split("finally", 1)[1]
        assert cleanup.index("docker logout") < cleanup.index("[IO.Directory]::Delete($link)")
        assert cleanup.index("[IO.Directory]::Delete($link)") < cleanup.index("-Recurse")
        assert "SetEnvironmentVariable" in cleanup
    else:
        assert "docker-credential-osxkeychain list" in original
        assert '"credsStore": "osxkeychain"' in original
        assert "tmpfs" in original and "mktemp -d /dev/shm/" in original
        assert '"credHelpers"' in original and '"ghcr.io": ""' in original
        assert "ln -s" in original and "umask 077" in original
        assert "trap cleanup EXIT" in original and re.search(r"trap .*?\bINT\b", original)
        assert original.index("docker logout") < original.index("unlink") < original.index("rm -rf")


def test_int_copy_warns_before_shared_login_and_explains_recovery(int_copy_section: str) -> None:
    warning = " ".join(int_copy_section.split("docker login ghcr.io", 1)[0].split())
    assert re.search(r"shared.{0,80}replace.{0,80}usual `ghcr.io` sign-in.{0,60}remove", warning)
    assert "revoke" in warning and "logout" in warning
    assert re.search(r"(?i)stop.{0,100}plugin.{0,80}repeat.{0,60}check", warning)


def test_int_copy_and_rollback_share_anonymous_pulls(int_copy_section: str) -> None:
    runbook = SCRIPTS.parents[2] / "docs/runbooks/image-publishing.md"
    source = runbook.read_text(encoding="utf-8")
    rollback = source.split("\n## Roll back\n", 1)[1].split("\n## ", 1)[0]
    preview = int_copy_section.split("### Preview and copy", 1)[1]
    final = " ".join(preview.partition("### Anonymous pulls")[0].split())
    for section in (final, rollback):
        assert "(#anonymous-pulls)" in section
        assert "both" in section and "digest" in section
    assert "int.tfvars.json" in final and "no cached image layers" in final
    assert "source digests" in final and "both match" in final
    assert "buildx_unavailable" in final and "inspection_inconclusive" in final
    assert "last known-good" in rollback and "independently" in rollback
    assert "deployment record" in rollback and "Stop if a pull fails" in rollback


@pytest.mark.parametrize("shell", ["powershell", "bash"])
def test_int_copy_anonymous_mode_isolates_both_pulls(int_copy_section: str, shell: str) -> None:
    recipe = int_copy_recipe(int_copy_section, shell)
    pulls = int_copy_section.partition("### Anonymous pulls\n")[2]
    assert pulls, "Missing shared anonymous pull instructions"
    commands = "\n".join(
        token.content
        for token in MarkdownIt().parse(pulls)
        if token.type == "fence" and token.info == shell
    )
    assert "docker login" not in commands and "docker logout" not in commands
    for app in ("runtime", "management"):
        if shell == "powershell":
            assert f"Invoke-CheckedDocker pull '--' \"${app}\"" in commands
        else:
            assert f'checked_docker pull -- "${app}" </dev/null || return 1' in commands
    assert "buildx" not in commands.lower()
    if shell == "powershell":
        assert "Invoke-IntDocker -Anonymous" in commands
        assert "$config.auths = @{}" in recipe
        assert "$config.credHelpers = @{ 'ghcr.io' = '' }" in recipe
        signed = "if (!$Anonymous) {"
        end = "}"
        comparisons = ("-cne $context", "-cne $endpoint")
        run = "& $Work"
        assert "if ($attempted) { docker logout" in recipe
    else:
        assert "int_docker --anonymous" in commands
        assert '"auths": {}' in recipe and '"credHelpers": {"ghcr.io": ""}' in recipe
        signed = "if [[ $mode == signed ]]; then"
        end = "fi"
        comparisons = ('== "$context"', '== "$endpoint"')
        run = '"$@"'
        assert "if [[ $attempted == yes ]]; then docker logout" in recipe
    common, login = recipe.rsplit(signed, 1)
    assert common.count("context show") == common.count("context inspect") == 2
    assert all(comparison in common for comparison in comparisons)
    login, work = re.split(rf"(?m)^\s*{end}\s*$", login, maxsplit=1)
    assert "buildx version" not in (common + work).lower()
    assert dedent(login).lstrip().startswith(SIGNED_PROBE[shell])
    assert "docker login ghcr.io" in login
    assert work.lstrip().startswith(run)


def test_int_copy_only_signed_linux_needs_tmpfs(int_copy_section: str) -> None:
    recipe = int_copy_recipe(int_copy_section, "bash")
    linux = recipe.split("Linux)", 1)[1].split(";;", 1)[0].strip()
    signed, anonymous = linux.split("else", 1)
    assert signed.startswith("if [[ $mode == signed ]]; then")
    assert (
        signed.index("findmnt")
        < signed.index("== tmpfs ]] || exit 1")
        < signed.index("mktemp -d /dev/shm/")
    )
    assert "mktemp -d" in anonymous
    for prerequisite in ("findmnt", "/dev/shm"):
        assert recipe.count(prerequisite) == signed.count(prerequisite)


def test_int_copy_delivery_row_matches_cli_guidance(int_copy_usage: str) -> None:
    delivery = SCRIPTS.parents[2] / "docs/runbooks/terraform-delivery.md"
    rows = delivery.read_text(encoding="utf-8").splitlines()
    (row,) = [line for line in rows if line.startswith("|") and "`copy_int_images.py`" in line]
    step, when, owner, link = row.strip("|").split("|")
    assert "image-publishing.md#one-time-copy-of-the-int-tags" in link
    assert "first successful public publication" in when and "before the next int deploy" in when
    assert "Maintainer" in owner and "read access" in owner and "write access" in owner
    assert "preview" in owner and "--apply" in owner
    for term in ("ci.py prepare", "--no-sync", "--locked", "temporary Docker", "Buildx"):
        assert term in step and term in int_copy_usage


@pytest.mark.parametrize(
    "dockerfile,stage",
    [("backend/Dockerfile", -1), ("management/Dockerfile", 2), ("management/Dockerfile", -1)],
)
def test_scanned_python_stages_remove_the_unused_base_pip(dockerfile: str, stage: int) -> None:
    # The base pip vendors urllib3 and msgpack with HIGH CVEs; the image scan fails while it stays.
    assert ["python", "-m", "pip", "uninstall", "--yes", "pip"] in commands_by_stage(dockerfile)[
        stage
    ]


@pytest.mark.parametrize(
    "package,vulnerable,fixed",
    [
        ("virtualenv", "21.14.11", "21.14.13"),
        ("filelock", "4.2.0", "4.2.1"),
    ],
)
def test_tools_security_floors_and_locked_versions_do_not_regress(package, vulnerable, fixed):
    project = SCRIPTS.parent
    metadata = tomllib.loads((project / "pyproject.toml").read_text(encoding="utf-8"))
    constraints = {
        value.name: value.specifier
        for value in (
            Requirement(entry) for entry in metadata["tool"]["uv"]["constraint-dependencies"]
        )
    }
    assert Version(vulnerable) not in constraints[package]
    assert Version(fixed) in constraints[package]
    locked = tomllib.loads((project / "uv.lock").read_text(encoding="utf-8"))
    selected = [entry for entry in locked["package"] if entry["name"] == package]
    assert len(selected) == 1 and Version(selected[0]["version"]) in constraints[package]
    assert selected[0]["source"]["registry"] == "https://pypi.org/simple"


def test_frontend_pins_patched_vite_directly_and_overrides_no_direct_dependency() -> None:
    # npm rejects an override of a direct dependency (EOVERRIDE) on the Windows check.
    persisted = json.loads(
        (SCRIPTS.parents[1] / "management/reflex.lock/package.json").read_text(encoding="utf-8")
    )
    direct = persisted["dependencies"] | persisted["devDependencies"]
    # GHSA-p4f5-76q4-ffq7 is fixed in Vite 8.3.7.
    assert Version(direct["vite"]) >= Version("8.3.7")
    assert not set(persisted.get("overrides", {})) & set(direct)


def test_frontend_pins_react_router_past_the_high_advisories() -> None:
    # GHSA-2rq8-3rm6-2w8f and GHSA-qhgm-jj2j-75wj (HIGH) affect react-router below 8.5.1.
    persisted = json.loads(
        (SCRIPTS.parents[1] / "management/reflex.lock/package.json").read_text(encoding="utf-8")
    )
    direct = persisted["dependencies"] | persisted["devDependencies"]
    names = ("react-router", "@react-router/node", "@react-router/dev", "@react-router/fs-routes")
    assert {direct[name] for name in names} == {direct["react-router"]}
    assert Version(direct["react-router"]) >= Version("8.5.1")


def test_frontend_lock_resolves_ws_past_the_high_advisory() -> None:
    # GHSA-37g9-w4hg-h9qr (HIGH) affects ws 8 below 8.23.0; engine.io-client requires ~8.21.0.
    lock = SCRIPTS.parents[1] / "management/reflex.lock"
    persisted = json.loads((lock / "package.json").read_text(encoding="utf-8"))
    assert Version(persisted["overrides"]["ws"]) >= Version("8.23.0")
    packages = json5.loads((lock / "bun.lock").read_text(encoding="utf-8"))["packages"]
    versions = [
        entry[0].rpartition("@")[2] for entry in packages.values() if entry[0].startswith("ws@")
    ]
    assert versions and all(Version(version) >= Version("8.23.0") for version in versions)


def test_secret_rejected_without_value_disclosure(tmp_path: Path) -> None:
    source = tmp_path / "fixture.py"
    candidate = "AKIA" + "".join(
        secrets.choice(string.ascii_uppercase + string.digits) for _ in range(16)
    )
    source.write_text(f"aws_access_key_id = {candidate!r}\n", encoding="utf-8")
    result = invoke("check_secrets.py", str(source))
    assert result.returncode == 1
    assert candidate not in result.stdout + result.stderr
    assert str(source) in result.stderr


def test_safe_file_passes_and_missing_file_fails(tmp_path: Path) -> None:
    source = tmp_path / "safe.py"
    source.write_text("safe_name = 1\n", encoding="utf-8")
    assert invoke("check_secrets.py", str(source)).returncode == 0
    assert invoke("check_secrets.py", str(tmp_path / "missing.py")).returncode == 1


def test_only_the_reviewed_fingerprint_digest_is_exempt(tmp_path: Path) -> None:
    digest = secrets.token_hex(32)
    reviewed = tmp_path / "reviewed.json"
    reviewed.write_text(
        f'{{\n  "reviewed_fingerprint": "{digest}",\n  "x": 1\n}}\n', encoding="utf-8"
    )
    assert invoke("check_secrets.py", str(reviewed)).returncode == 0
    other = tmp_path / "other.json"
    other.write_text(f'{{\n  "signing_value": "{digest}",\n  "x": 1\n}}\n', encoding="utf-8")
    result = invoke("check_secrets.py", str(other))
    assert result.returncode == 1 and digest not in result.stdout + result.stderr


def test_only_compiled_workflow_secret_names_and_check_are_exempt(tmp_path: Path) -> None:
    # Built from parts so this test file doesn't trip the scan it tests.
    names, check = "GH_AW_" + "SEC" + "RET_NAMES", "sec" + "ret_verification_result"
    compiled = tmp_path / "compiled.lock.yml"
    compiled.write_text(
        "jobs:\n  conclusion:\n    if: >\n      always() && (needs.agent.result != 'skipped' ||\n"
        f"      needs.activation.outputs.{check} == 'failed')\n"
        f"    env:\n      {names}: 'COPILOT_GITHUB_TOKEN,GH_AW_GITHUB_TOKEN'\n",
        encoding="utf-8",
    )
    assert invoke("check_secrets.py", str(compiled)).returncode == 0
    key_id = "AKIA" + "".join(
        secrets.choice(string.ascii_uppercase + string.digits) for _ in range(16)
    )
    digest = secrets.token_hex(32)
    for name, content in (
        ("hex", f"env:\n  {names}: '{digest}'\n"),
        ("key_id", f"env:\n  {names}: '{key_id}'\n"),
        ("comment", f"signing_value: '{digest}'  # needs.activation.outputs.{check} == 'failed'\n"),
    ):
        other = tmp_path / f"{name}.lock.yml"
        other.write_text(content, encoding="utf-8")
        result = invoke("check_secrets.py", str(other))
        assert result.returncode == 1, name
        assert digest not in result.stdout + result.stderr
        assert key_id not in result.stdout + result.stderr


def test_workflow_has_unprivileged_native_jobs() -> None:
    import re

    root = SCRIPTS.parents[2]
    source = (root / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    workflow = yaml.load(source, Loader=yaml.BaseLoader)
    assert workflow["permissions"] == {"contents": "read"}
    assert workflow["on"] == {
        "pull_request": {"types": ["opened", "synchronize", "reopened", "ready_for_review"]},
        "merge_group": {"types": ["checks_requested"]},
        "push": {"branches": ["main"]},
        "workflow_dispatch": "",
    }
    application = ("native", "images", "terraform", "e2e")
    jobs = workflow["jobs"]
    assert jobs["harness"]["name"] == "Harness checks"
    assert jobs["dependency-review"]["name"] == "Dependency review"
    for name in ("harness", "dependency-review", *application):
        assert "if" not in jobs[name] and "needs" not in jobs[name]
    assert "benchmark-mermaid" not in jobs
    for job in jobs.values():
        assert job["runs-on"].startswith("ubuntu-")
        assert "continue-on-error" not in job
    # The harness requires `Project checks`; it passes only when every application job passed.
    project = workflow["jobs"]["project"]
    assert project["name"] == "Project checks" and project["if"] == "always()"
    assert set(project["needs"]) == {*application, "candidate-history"}
    gate = project["steps"][0]
    assert gate["env"]["RESULTS"] == "${{ join(needs.*.result, ' ') }}"
    assert "if" not in gate and "continue-on-error" not in gate
    assert 'if [ "${result}" != "success" ]; then' in gate["run"] and "exit 1" in gate["run"]
    native = workflow["jobs"]["native"]
    assert native["runs-on"] == "ubuntu-24.04"
    assert native["name"] == "Native checks (ubuntu-24.04)"
    for step in native["steps"]:
        if "uses" in step:
            assert re.fullmatch(r"[a-zA-Z0-9_/-]+@[0-9a-f]{40}", step["uses"])
        if "run" in step:
            assert step["run"].startswith(
                "uv run --project code/tools --locked python code/tools/scripts/"
            )
    assert native["steps"][0]["with"]["persist-credentials"] == "false"
    native_commands = [step["run"] for step in native["steps"] if "run" in step]
    assert (
        "uv run --project code/tools --locked python code/tools/scripts/ci.py frontend"
        in native_commands
    )
    assert (
        "uv run --project code/tools --locked python code/tools/scripts/ci.py test"
        in native_commands
    )
    images = workflow["jobs"]["images"]
    assert images["runs-on"] == "ubuntu-24.04"
    assert any(
        step.get("run")
        == "uv run --project code/tools --locked python code/tools/scripts/test_images.py"
        for step in images["steps"]
    )
    for name in application:
        job = jobs[name]
        if name != "e2e":
            node = next(
                step
                for step in job["steps"]
                if step.get("uses", "").startswith("actions/setup-node@")
            )
            assert node["with"]["node-version"] == "24.22.3"
        for step in job["steps"]:
            if "uses" in step:
                assert re.fullmatch(r"[a-zA-Z0-9_/-]+@[0-9a-f]{40}", step["uses"])
            if "run" in step:
                assert step["run"].startswith(
                    "uv run --project code/tools --locked python code/tools/scripts/"
                )
            assert not step.get("uses", "").startswith("actions/setup-python@")
    assert "secrets." not in source
    assert "id-token" not in source


@pytest.fixture
def synthetic_jobs(monkeypatch):
    """Resolved job inputs and ordered operations, not an executable Actions workflow."""
    from synthetic_fixtures import github_responses, synthetic_environment

    monkeypatch.syspath_prepend(str(SCRIPTS.parent))
    monkeypatch.syspath_prepend(str(SCRIPTS))
    monkeypatch.syspath_prepend(str(SCRIPTS.parents[2] / "tooling/ci"))
    from scripts import synthetic_control as caller

    record = synthetic_environment()
    release = record["release"]
    github = github_responses()
    github["pull"]["merged"] = False
    github["prepare"] = {
        **github["dispatch"],
        "id": release["run_id"],
        "head_sha": release["control_sha"],
        "conclusion": "success",
    }
    trusted = {
        "runs-on": "ubuntu-24.04",
        "timeout-minutes": 30,
        "uses": "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1",
        "ref": github["prepare"]["head_sha"],
        "persist-credentials": False,
    }
    jobs = {
        "build": {
            **trusted,
            "permissions": {"contents": "read"},
            "ref": github["pull"]["head"]["sha"],
            "steps": ["verify-head", "build-oci", "upload-artifact"],
        },
        "publish": {
            **trusted,
            "needs": "build",
            "permissions": {"actions": "read", "packages": "write"},
            "steps": [
                "verify-artifact",
                "scan-secrets",
                "scan-high-critical",
                "push",
                "verify-pull",
            ],
            "image": f"{release['image']}@{release['digest']}",
        },
        "run": {
            **trusted,
            "ref": github["dispatch"]["head_sha"],
            "approval": caller.approval_key(github["dispatch"], record),
            "permissions": {
                "contents": "read",
                "actions": "read",
                "pull-requests": "read",
                "id-token": "write",
            },
            "environment": "int-evaluation",
            "steps": ["POST /v1/runs", "GET /v1/runs/{ref}", "POST /v1/runs/{ref}/confirm"],
        },
    }
    return record, github, jobs


def _check_synthetic_jobs(record, github, jobs):
    import check_action_pins
    import synthetic_publication as publication
    from synthetic_fixtures import RUN_CONTROL_SHA, fixed_clock

    from scripts import synthetic_control as caller

    release, dispatch = record["release"], github["dispatch"]
    publication.review(release, github)
    assert set(jobs) == {"build", "publish", "run"}
    for job in jobs.values():
        assert job["runs-on"] == "ubuntu-24.04" and 0 < job["timeout-minutes"] <= 30
        assert job["uses"].startswith("actions/checkout@")
        assert not check_action_pins.problems_in("uses: " + job["uses"])
        assert job["persist-credentials"] is False
        assert not ({"env", "secrets", "container", "services"} & job.keys())
    build, publish, run = jobs["build"], jobs["publish"], jobs["run"]
    publication.check_permissions("build", build["permissions"])
    assert "environment" not in build and build["ref"] == release["source_sha"]
    assert build["steps"] == ["verify-head", "build-oci", "upload-artifact"]
    publication.check_permissions("publish", publish["permissions"])
    publication.artifact_binding(release, github["artifact"])
    assert publish["needs"] == "build" and "environment" not in publish
    assert publish["ref"] == release["control_sha"]
    assert publish["image"] == f"{release['image']}@{release['digest']}"
    first, *scans, push, last = publish["steps"]
    assert (first, push, last) == ("verify-artifact", "push", "verify-pull")
    assert sorted(scans) == ["scan-high-critical", "scan-secrets"]
    binding = caller.digest(release)
    verified = {
        "name": f"verified-{binding}",
        "head_sha": publish["ref"],
        "labels": [publish["runs-on"]],
        "conclusion": "success",
    }

    def fetch_jobs(path):
        assert path == f"actions/runs/{release['run_id']}/attempts/1/jobs?per_page=100"
        return {"total_count": 1, "jobs": [verified]}

    publication.publisher(
        fetch_jobs,
        github["prepare"],
        release["control_sha"],
        release["workflow"],
        binding,
    )
    assert run["environment"] == caller.ENVIRONMENT and run["ref"] == dispatch["head_sha"]
    assert run["permissions"] == {
        "contents": "read",
        "actions": "read",
        "pull-requests": "read",
        "id-token": "write",
    }
    inputs = {"operation": "run", "pr": release["pr"], "sha": release["source_sha"]}
    now = fixed_clock(120).timestamp()
    grant = caller.grant(dispatch, inputs, record, run["approval"], now, RUN_CONTROL_SHA)
    ref = grant["execution_ref"]
    projection = caller.summary(grant, "pass")
    calls = []

    def controller(method, path, body):
        assert len(calls) < 3
        calls.append(f"{method} {path}")
        if path == "/v1/runs":
            assert body == grant
            return {"status": "pending", "execution_ref": ref}
        if path == f"/v1/runs/{ref}":
            return {"status": "pending", "projection": projection}
        assert path == f"/v1/runs/{ref}/confirm"
        assert body == {"projection": caller.digest(projection)}
        return projection

    assert caller.observe(grant, controller, lambda: now, lambda _: None) == projection
    assert calls == [step.format(ref=ref) for step in run["steps"]]


def test_synthetic_jobs_accept_reviewed_unmerged_head(synthetic_jobs):
    record, github, jobs = synthetic_jobs
    assert not github["pull"]["merged"]
    assert jobs["build"]["ref"] != jobs["publish"]["ref"]
    assert jobs["run"]["ref"] != jobs["publish"]["ref"]
    _check_synthetic_jobs(record, github, jobs)


def test_synthetic_jobs_reject_later_unreviewed_main_even_with_matching_approval(synthetic_jobs):
    from scripts import synthetic_control as caller

    record, github, jobs = synthetic_jobs
    github["dispatch"]["head_sha"] = jobs["run"]["ref"] = "1" * 40
    jobs["run"]["approval"] = caller.approval_key(github["dispatch"], record)
    with pytest.raises(ValueError, match="synthetic_request_refused"):
        _check_synthetic_jobs(record, github, jobs)


@pytest.mark.parametrize(
    "job, changes",
    [
        ("build", {"runs-on": "self-hosted"}),
        ("build", {"uses": "actions/checkout@main"}),
        ("build", {"ref": "refs/pull/101/merge"}),
        ("build", {"persist-credentials": True}),
        ("build", {"permissions": {"contents": "read", "id-token": "write"}}),
        ("build", {"permissions": {"contents": "read", "packages": "write"}}),
        ("build", {"env": {"AZURE_CLIENT_ID": "unexpected"}}),
        ("publish", {"ref": "a" * 40}),
        ("publish", {"image": "ghcr.io/perfectthymetech/allegro/synthetic-evaluation:latest"}),
        ("publish", {"steps": ["verify-artifact", "push", "verify-pull"]}),
        ("publish", {"steps": ["verify-artifact", "scan-secrets", "push", "verify-pull"]}),
        ("publish", {"steps": ["verify-artifact", "scan-high-critical", "push", "verify-pull"]}),
        ("publish", {"permissions": {"actions": "read", "packages": "write", "id-token": "write"}}),
        ("run", {"environment": "int"}),
        ("run", {"approval": ""}),
        ("run", {"ref": "a" * 40}),
        ("run", {"permissions": {"contents": "write", "id-token": "write"}}),
        ("run", {"steps": ["POST /v1/runs", "GET /v1/runs/{ref}"]}),
        ("run", {"steps": ["az containerapp job start"]}),
    ],
)
def test_synthetic_jobs_reject_unsafe_handoffs(synthetic_jobs, job, changes):
    record, github, jobs = synthetic_jobs
    jobs[job].update(changes)
    with pytest.raises((AssertionError, ValueError)):
        _check_synthetic_jobs(record, github, jobs)


def test_synthetic_jobs_reject_another_prepare_run(synthetic_jobs):
    record, github, jobs = synthetic_jobs
    github["prepare"]["id"] += 1
    with pytest.raises(AssertionError):
        _check_synthetic_jobs(record, github, jobs)


@pytest.mark.parametrize(
    "stage, changes",
    [
        ("prepare", {"event": "pull_request_target"}),
        ("prepare", {"head_branch": "feature"}),
        ("dispatch", {"event": "pull_request"}),
        ("dispatch", {"event": "push"}),
        ("dispatch", {"head_branch": "feature"}),
        ("dispatch", {"repository": {"id": 42, "full_name": "fork/allegro"}}),
        ("dispatch", {"id": 106}),
    ],
)
def test_synthetic_jobs_require_trusted_manual_dispatch(synthetic_jobs, stage, changes):
    record, github, jobs = synthetic_jobs
    github[stage].update(changes)
    with pytest.raises(ValueError):
        _check_synthetic_jobs(record, github, jobs)


def test_synthetic_caller_keeps_existing_delivery_paths_separate():
    workflows = SCRIPTS.parents[2] / ".github/workflows"

    def load(name):
        source = (workflows / name).read_text(encoding="utf-8")
        assert "synthetic-evaluation" not in source and "synthetic-control" not in source
        assert "synthetic_control.py" not in source and "containerapp job start" not in source
        return yaml.load(source, Loader=yaml.BaseLoader)

    caller = load("terraform-app-environment.yml")
    permissions = {"contents": "read", "actions": "read", "id-token": "write"}
    assert set(caller["on"]) == {"workflow_dispatch"}
    assert caller["permissions"] == permissions
    deploy = caller["jobs"]["deploy"]
    assert deploy["uses"] == "./.github/workflows/terraform-deploy.yml"
    assert deploy["with"]["root"] == "app_environment"
    assert '["ubuntu-24.04"]' in deploy["with"]["runner_labels"]
    delivery = load("terraform-deploy.yml")
    assert set(delivery["on"]) == {"workflow_call"}
    assert set(delivery["jobs"]) == {"plan", "apply"}
    assert all(job["permissions"] == permissions for job in delivery["jobs"].values())
    assert "pull_request" in load("ci.yml")["on"]
    images = load("images.yml")
    assert set(images["on"]) == {"push", "workflow_dispatch"}
    assert images["jobs"]["publish"]["permissions"] == {"contents": "read", "packages": "write"}
    assert images["on"]["push"] == {"branches": ["main"], "tags": ["v*"]}
    assert images["jobs"]["publish"]["strategy"]["matrix"]["include"] == [
        {"image": "runtime", "context": "code/backend"},
        {"image": "management", "context": "code/management"},
    ]


def test_synthetic_runbook_opens_with_deployment_map_then_run_sequence(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from verify_docs import validate_documents

    root = SCRIPTS.parents[2]
    path = root / "docs/runbooks/synthetic-evaluation.md"
    opening = path.read_text(encoding="utf-8").split("\n## ", 1)[0]
    topology, sequence = (diagram.source for diagram in validate_documents([path], root)[:2])
    assert topology in opening and sequence in opening
    assert topology.startswith("flowchart LR")
    assert (
        topology.index("GitHub")
        < topology.index("Azure control plane")
        < topology.index("Private workload")
    )
    for edge in ("authenticated Blob", "private endpoint", "inference only", "named GET"):
        assert edge in topology
    assert sequence.startswith("sequenceDiagram")
    offset = 0
    for event in ("Approve", "apply", "Dispatch", "Start", "Observe", "Confirm", "Final status"):
        offset = sequence.index(event, offset) + len(event)
    assert "Stop exact execution" in sequence


def test_synthetic_runbook_covers_operation_and_recovery():
    path = SCRIPTS.parents[2] / "docs/runbooks/synthetic-evaluation.md"
    body = " ".join(path.read_text(encoding="utf-8").partition("\n## ")[2].split())
    for control in (
        "default-off",
        "independent controller review",
        "platform owner",
        "FR-023",
        "saved plan",
        "GHCR",
        "anonymous pull",
        "private DNS",
        "network-policy refusal",
        "int-evaluation",
        "1,800 seconds",
        "500 model requests",
        "zero retries",
        "/v1/runs/{ref}/cancel",
        "terminal state",
        "end time",
        "expected exits",
        "pending calls",
        "residual",
        "alert",
        "escalate",
        "rollback",
        "retire",
        "T046",
    ):
        assert control.casefold() in body.casefold()
    for field in (
        "status",
        "commit_sha",
        "image_digest",
        "model_version",
        "execution_ref",
        "counts",
    ):
        assert f"`{field}`" in body
    assert "No live result" in body
    assert not re.search(r"(?i)\b(?:deployment|smoke|T033) (?:has )?(?:passed|succeeded)\b", body)


@pytest.fixture(scope="module")
def handoff_artifacts():
    root = SCRIPTS.parents[2]
    feature = root / "specs/192-azure-synthetic-evaluation"
    paths = {
        "spec": feature / "spec.md",
        "plan": feature / "plan.md",
        "tasks": feature / "tasks.md",
        "contract": feature / "contracts/evaluation.md",
        "quickstart": feature / "quickstart.md",
        "runbook": root / "docs/runbooks/synthetic-evaluation.md",
        "testing": root / "docs/testing.md",
    }
    return {name: path.read_text(encoding="utf-8") for name, path in paths.items()}


def _assert_synthetic_handoff(bodies):
    active = {}
    for name, body in bodies.items():
        # Only the marked historical answers, not the requirements following them,
        # may retain the superseded consumer and sequencing.
        if name == "spec":
            body = re.sub(r"(?ms)^\*\*Historical answers\.\*\*.*?(?=^## )", "", body)
        if name == "testing":
            body = body.partition("## Protected synthetic evaluation")[2].split("\n## ", 1)[0]
        text = " ".join(body.split())
        active[name] = text
        assert "#250" in text and "#251" in text, name
        assert not re.search(
            r"(?i)#183(?:'s)?(?: foundation)? (?:must |shall )?"
            r"(?:owns|depends on|requires?|needs?|waits for|pass|consumes?) "
            r"(?!no\b|neither\b)(?:live |the |AI |evaluation )*(?:AI|T033|grants|outputs|#192|#252)"
            r"|before #183 merge|T033 (?:is |has )?(?:passed|complete|unblocked|waived)\b",
            text,
        ), name

    spec = active["spec"]
    # Each ownership clause is bound to its own section, so retargeting either fails.
    smoke = spec.partition("**FR-022**:")[2].partition("**FR-023**")[0]
    assert "#252 owns real suite execution and its separate review" in smoke
    assumptions = spec.partition("## Assumptions ")[2].partition(" ## ")[0]
    assert "#252 owns its separate design approval and live evidence" in assumptions
    reuse = spec.partition("**FR-002**:")[2].partition("**FR-003**")[0]
    assert "#252 MUST reuse their outputs" in reuse
    handover = spec.partition("**FR-024**:")[2].partition("##")[0]
    assert "identify #252 as the consumer of #119 and #192" in handover
    assert "never make #183 depend on AI or live T033" in handover
    assert (
        "T033 MUST pass on #252's actual transformation and reviewed fixtures, bound to the "
        "exact independently reviewed SHA and immutable digest, before model integration "
        "and before #252 merges" in handover
    )
    assert "FR-033, SC-014, privacy, deletion and release gates" in handover
    assert "**SC-007**: A mock #252 consumer" in spec
    assert "**SC-008**: The #252 maintainer" in spec
    assert "0 dependencies of #183 on AI services or qualification" in spec

    plan = active["plan"]
    assert "#252 depends on both #119 and #192" in plan
    assert "#183 foundation needs no AI outputs, grants, workflow or live T033" in plan
    assert "Live T033 on the exact reviewed SHA and digest precedes" in plan
    assert "before model integration and before #252 merges" in plan
    assert "Both #250 and #251 must have accepted implementation and evidence" in plan
    assert "FR-033/SC-014, privacy and release gates" in plan
    tasks = active["tasks"]
    assert "#119/#183 foundation and #192 are independent. #252 consumes both" in tasks
    task28 = tasks.partition("] T028 ")[2].partition("## Phase")[0]
    assert (
        "live T033 on the exact reviewed transformation, fixtures, SHA and digest "
        "before #252 model integration and merge" in task28
    )
    assert "FR-033/SC-014, release and privacy gates" in task28
    task30 = tasks.partition("] T030 ")[2].partition("(SC-001")[0]
    assert "smoke and #252's actual suite" in task30
    assert "Neither smoke nor offline checks qualify the model or gate the foundation" in task30
    assert "application and [#252]" in active["contract"]
    assert "Compose #252 in the same root" in active["contract"]
    quick = active["quickstart"]
    assert "#183 requires no AI grants, evaluation outputs or live T033" in quick
    assert "fresh review of #252's actual suite SHA and digest" in quick
    assert "Live T033 still precedes that integration and #252 merge" in quick
    assert "FR-033, SC-014, privacy and release gates" in quick
    runbook = active["runbook"]
    assert "No live result" in runbook and "Keep T033 blocked" in runbook
    assert "moves live T033 and the AI consumer portion of T046 to [#252]" in runbook
    assert "exact suite SHA and digest" in runbook
    assert (
        "reviewed fixtures before integrating the model consumer and before #252 merges" in runbook
    )
    assert "requires separate approval, privacy and jurisdictional review" in runbook

    handoff = active["testing"]
    for required in (
        "runbooks/synthetic-evaluation.md",
        "pull/193",
        "pull/183",
        "issues/250",
        "issues/251",
        "issues/252",
        "#183 foundation",
        "no evaluation outputs, AI grants or live T033",
        "T033 remains blocked",
        "Plan",
        "Dependencies",
        "Implementation question",
        "FR-023",
        "joint sizing",
        "plan and apply",
        "private connectivity",
        "SHA",
        "digest",
        "actual transformation",
        "reviewed fixtures",
        "exact unmerged head SHA",
        "immutable image digest",
        "Require accepted implementation and evidence for both",
        "application stores",
        "FR-033",
        "SC-014",
        "release and privacy gates",
        "evaluation_services",
        "model_account_id",
        "model_endpoint",
        "deployment",
        "model_version",
        "language_account_id",
        "language_endpoint",
    ):
        assert required in handoff
    assert re.search(r"only .{0,60}T044.{0,100}after T031", handoff, re.I)
    assert "#252 depends on both #119 and #192" in handoff
    assert (
        "Live T033 must pass before the model integration formerly in T046 and before #252 merges"
        in handoff
    )
    assert "Smoke does not replace T033" in handoff


def test_synthetic_handoff_keeps_the_live_suite_on_the_reviewed_revision(handoff_artifacts):
    _assert_synthetic_handoff(handoff_artifacts)
    history = "**Historical answers.**"
    spec = handoff_artifacts["spec"]
    assert history in spec
    historical = spec.replace(history, history + " #183 depends on live T033.", 1)
    _assert_synthetic_handoff({**handoff_artifacts, "spec": historical})
    with pytest.raises(AssertionError):
        _assert_synthetic_handoff(
            {**handoff_artifacts, "spec": spec + "\n#183 depends on live T033."}
        )


@pytest.mark.parametrize(
    "name,old,new",
    [
        ("spec", "#252 MUST reuse", "#183 MUST reuse"),
        ("spec", "identify #252 as the consumer", "identify #183 as the consumer"),
        ("spec", "exact independently", "previously"),
        ("spec", "A mock #252 consumer", "A mock #183 consumer"),
        ("spec", "**SC-008**: The #252", "**SC-008**: The #183"),
        ("spec", "#252 owns real suite", "#183 owns real suite"),
        (
            "spec",
            "#252 owns its separate design approval",
            "#183 owns its separate design approval",
        ),
        ("plan", "#252 depends on both #119 and #192", "#183 depends on live T033"),
        ("plan", "Both #250 and #251", "Only #251"),
        ("plan", "Both #250 and #251", "Only #250"),
        ("tasks", "exact reviewed transformation", "unreviewed transformation"),
        ("tasks", "smoke and #252's actual suite", "smoke and #183's actual suite"),
        ("contract", "Compose #252", "Compose #183"),
        ("quickstart", "Live T033 still precedes", "Live T033 is waived before"),
        ("quickstart", "privacy and release gates unchanged", "release gates unchanged"),
        ("runbook", "No live result", "Live T033 passed"),
        ("runbook", "exact\nsuite SHA and digest", "latest suite"),
        ("testing", "T033 remains blocked", "T033 has passed"),
        ("testing", "exact unmerged head SHA", "any commit"),
        ("testing", "and all release and privacy gates", "and all privacy gates"),
    ],
)
def test_synthetic_handoff_mutations_reject_obsolete_dependencies(
    handoff_artifacts, name, old, new
):
    body = handoff_artifacts[name]
    assert old in body
    with pytest.raises(AssertionError):
        _assert_synthetic_handoff({**handoff_artifacts, name: body.replace(old, new, 1)})


def test_synthetic_disabled_increment_proof_inventory():
    root = SCRIPTS.parents[2]
    stages = [p for p in (root / "code/infra/environments").iterdir() if p.is_dir()]
    assert stages
    for stage in stages:
        variables = stage / f"{stage.name}.tfvars.json"
        assert set(stage.glob("*.tfvars*")) == {variables}
        app = json.loads(variables.read_text(encoding="utf-8"))["app_environment"]
        assert app.get("synthetic_evaluation", {"mode": "off"}) == {"mode": "off"}
        assert "synthetic_controller" not in app
    for context in ("backend", "management"):
        directory = root / "code" / context
        assert "tests" in (directory / ".dockerignore").read_text().splitlines()
        assert "synthetic" not in (directory / "Dockerfile").read_text().lower()
    quickstart = (root / "specs/192-azure-synthetic-evaluation/quickstart.md").read_text(
        encoding="utf-8"
    )
    gates = (root / "specs/192-azure-synthetic-evaluation/gates.md").read_text(encoding="utf-8")

    for required in (
        "Missing, explicit off and invalid input",
        "Upgrade and rollback",
        "Effective workflows and publication",
        "Privacy and cost",
        "No synthetic resources or grants",
        "no evaluation publication",
        "provider call",
    ):
        assert required in quickstart
    assert "T069" in gates
    assert "#250" in gates and "#251" in gates


def test_journey_runs_only_the_locked_suite_after_checkout_and_uv():
    source = (SCRIPTS.parents[2] / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    job = yaml.load(source, Loader=yaml.BaseLoader)["jobs"]["e2e"]
    assert job["name"] == "In-process end-to-end journey"
    assert len(job["steps"]) == 3
    checkout, uv, journey = job["steps"]
    assert checkout["uses"].startswith("actions/checkout@")
    assert checkout["with"]["persist-credentials"] == "false"
    assert uv["uses"].startswith("astral-sh/setup-uv@")
    assert re.fullmatch(r"\d+\.\d+\.\d+", uv["with"]["version"])
    assert (
        journey["run"] == "uv run --project code/tools --locked python code/tools/scripts/ci.py e2e"
    )
    for step in job["steps"]:
        assert "if" not in step and "continue-on-error" not in step


@pytest.mark.parametrize("contents", [None, "malformed = ["])
def test_journey_rejects_missing_or_invalid_lock(monkeypatch, tmp_path, capfd, contents):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import ci

    project = tmp_path / "code/e2e"
    project.mkdir(parents=True)
    (project / "pyproject.toml").write_text(
        '[project]\nname = "journey"\nversion = "0.1.0"\nrequires-python = ">=3.14"\n'
    )
    lock = project / "uv.lock"
    if contents is not None:
        lock.write_text(contents)
    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["ci.py", "e2e"])
    monkeypatch.setenv("UV_OFFLINE", "1")
    monkeypatch.delenv("UV_NO_SYNC", raising=False)
    with pytest.raises(subprocess.CalledProcessError):
        ci.main()
    assert "uv.lock" in capfd.readouterr().err
    assert (lock.read_text() if lock.exists() else None) == contents


def test_journey_propagates_failure_of_full_locked_pytest_command(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import ci

    def fail(command, **options):
        assert command == tuple(
            "uv run --directory code/e2e --locked python -m pytest -q --tb=short".split()
        )
        assert options["check"] is True
        raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(sys, "argv", ["ci.py", "e2e"])
    monkeypatch.setattr(ci.subprocess, "run", fail)
    with pytest.raises(subprocess.CalledProcessError):
        ci.main()


def test_native_documentation_steps_are_full_and_sequential() -> None:
    source = (SCRIPTS.parents[2] / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    workflow = yaml.load(source, Loader=yaml.BaseLoader)
    native = workflow["jobs"]["native"]
    assert set(workflow["on"]) == {"pull_request", "merge_group", "push", "workflow_dispatch"}
    assert "native" in workflow["jobs"]["project"]["needs"]
    assert native["runs-on"] == "ubuntu-24.04"
    assert native["timeout-minutes"] == "45"
    assert "if" not in native and "continue-on-error" not in native
    steps = native["steps"]
    commands = [step.get("run", "") for step in steps]
    prefix = "uv run --project code/tools --locked python code/tools/scripts/"
    docs = [i for i, command in enumerate(commands) if "verify_docs.py" in command]
    assert [commands[i] for i in docs] == [prefix + "verify_docs.py"]
    (verify,) = docs
    assert commands.index(prefix + "ci.py test") < verify
    assert "if" not in steps[verify] and "continue-on-error" not in steps[verify]


def test_candidate_history_is_required_even_for_drafts_and_dispatch():
    workflow = yaml.load(
        (SCRIPTS.parents[2] / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader
    )
    events = workflow["on"]
    assert {"opened", "synchronize", "reopened", "ready_for_review"} <= set(
        events["pull_request"]["types"]
    )
    assert events["merge_group"]["types"] == ["checks_requested"]
    assert events["push"]["branches"] == ["main"]
    jobs = workflow["jobs"]
    job = jobs["candidate-history"]
    assert not {"if", "needs", "continue-on-error"} & job.keys()
    assert job["permissions"] == {"contents": "read", "pull-requests": "read"}
    assert all("continue-on-error" not in step for step in job["steps"])
    resolve = next(step for step in job["steps"] if step.get("id") == "candidate")
    checkout = next(s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout@"))
    scan = next(s for s in job["steps"] if "check_publication.py" in s.get("run", ""))
    assert job["steps"].index(resolve) < job["steps"].index(checkout) < job["steps"].index(scan)
    assert "if" not in resolve
    for fragment in (
        "workflow_dispatch",
        "commits/${GITHUB_SHA}/pulls",
        "--paginate",
        '.state == "open"',
        ".head.sha == $sha",
        "length == 1",
        ".merge_commit_sha",
        ".base.sha",
        "exit 1",
    ):
        assert fragment in resolve["run"]
    assert "if" not in checkout and "if" not in scan
    assert checkout["with"]["ref"] == "${{ steps.candidate.outputs.merge }}"
    assert scan["run"].endswith("code/tools/scripts/check_publication.py candidate")
    for key, field in (("BASE", "base"), ("HEAD", "head")):
        value = scan["env"]["PUBLICATION_" + key]
        assert f"github.event.pull_request.{field}.sha" in value
        assert f"github.event.merge_group.{field}_sha" in value
        assert f"steps.candidate.outputs.{field}" in value
    assert scan["env"]["PUBLICATION_MERGE"] == checkout["with"]["ref"]
    assert "GH_TOKEN" not in scan["env"]

    project = jobs["project"]
    assert "candidate-history" in project["needs"] and "repository-history" not in project["needs"]
    assert not jobs["harness"].get("needs") and not jobs["dependency-review"].get("needs")
    aggregate = project["steps"][0]
    assert "needs.*.result" in aggregate["env"]["RESULTS"]
    # Require a positive success for every job, not just the absence of failures.
    assert f"${{#outcomes[@]}} != {len(project['needs'])}" in aggregate["run"]
    assert 'for result in "${outcomes[@]}"' in aggregate["run"]
    assert 'if [ "${result}" != "success" ]' in aggregate["run"]
    assert "exit 1" in aggregate["run"]


def test_repository_history_is_an_independent_complete_dispatch_report():
    jobs = yaml.load(
        (SCRIPTS.parents[2] / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader
    )["jobs"]
    report = jobs["repository-history"]
    assert report["if"] == "github.event_name == 'workflow_dispatch'"
    assert "needs" not in report and "continue-on-error" not in report
    assert report["permissions"] == {"contents": "read"}
    scan = report["steps"][-1]
    assert scan["run"].endswith("code/tools/scripts/check_publication.py check --require-complete")
    assert "if" not in scan
    for job, depth, tags in (
        (jobs["candidate-history"], "2147483647", "false"),
        (report, "0", "true"),
    ):
        assert int(job["timeout-minutes"]) > 0
        assert all("continue-on-error" not in step for step in job["steps"])
        [checkout] = [s for s in job["steps"] if s.get("uses", "").startswith("actions/checkout@")]
        assert checkout["with"]["persist-credentials"] == "false"
        assert checkout["with"]["fetch-depth"] == depth
        assert checkout["with"]["fetch-tags"] == tags
        assert "filter" not in checkout["with"]
        setup, guard = job["steps"][-2:]
        assert setup["uses"].startswith("actions/setup-python@")
        assert setup["with"] == {"python-version": "3.14.10"}
        assert "if" not in setup
        assert guard["run"].startswith("python -I -S code/tools/scripts/check_publication.py ")
        assert [s for s in job["steps"] if s is not checkout and s.get("id") != "candidate"] == [
            setup,
            guard,
        ]
        for step in job["steps"]:
            if "uses" in step:
                assert re.fullmatch(r"[\w/-]+@[0-9a-f]{40}", step["uses"])


def test_windows_validation_is_independent_and_runs_the_full_native_suite() -> None:
    workflows = SCRIPTS.parents[2] / ".github/workflows"
    ci = yaml.load((workflows / "ci.yml").read_text(), Loader=yaml.BaseLoader)
    source = (workflows / "windows-validation.yml").read_text(encoding="utf-8")
    windows = yaml.load(source, Loader=yaml.BaseLoader)
    assert windows["on"] == {"schedule": [{"cron": "17 2 * * *"}], "workflow_dispatch": ""}
    assert windows["name"] != ci["name"]
    assert windows["concurrency"]["group"].startswith("windows-validation-")
    assert ci["concurrency"]["group"].startswith("ci-")
    assert windows["permissions"] == {"contents": "read"}
    assert "secrets." not in source and "id-token" not in source
    assert set(windows["jobs"]) == {"windows"}
    job = windows["jobs"]["windows"]
    assert job["runs-on"] == "windows-2022" and job["timeout-minutes"] == "55"
    assert job["name"] == "Windows validation (windows-2022)"
    assert not {"permissions", "if", "needs", "continue-on-error"} & job.keys()
    assert all("if" not in step and "continue-on-error" not in step for step in job["steps"])
    prefix = "uv run --project code/tools --locked python code/tools/scripts/"
    assert [step["run"].removeprefix(prefix) for step in job["steps"] if "run" in step] == [
        "ci.py prepare",
        "ci.py check",
        "ci.py frontend",
        "ci.py test",
        "verify_failure_gate.py",
        "verify_docs.py",
        "audit_dependencies.py",
    ]


def test_default_ci_no_longer_uploads_temporary_compiler_diagnostic() -> None:
    root = SCRIPTS.parents[2]
    workflow = yaml.load((root / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)
    steps = workflow["jobs"]["native"]["steps"]
    assert not any(step.get("uses", "").startswith("actions/upload-artifact@") for step in steps)
    assert not any(step.get("id") == "compiler_diagnostic" for step in steps)
    assert not any(step.get("run", "").endswith("ci.py diagnostics") for step in steps)


@pytest.mark.parametrize("scanner_fails", [False, True])
def test_compiler_artifact_requires_scanners_and_contains_only_compiler_output(
    monkeypatch, tmp_path, scanner_fails
):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import ci

    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("RUNNER_OS", "Windows")
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    output = ci.ChildOutput()
    output.feed(b"Creating Production Build failed with exit code 1\nsynthetic diagnostic\n")
    ci.save_editor_diagnostic(output)
    source, target = ci.editor_paths()
    expected = source.read_bytes()
    calls = []

    def scan(*arguments):
        calls.append(arguments)
        if scanner_fails:
            raise subprocess.CalledProcessError(1, arguments)

    monkeypatch.setattr(ci, "run", scan)
    if scanner_fails:
        with pytest.raises(subprocess.CalledProcessError):
            ci.collect_editor_diagnostic()
        assert not target.exists()
    else:
        ci.collect_editor_diagnostic()
        assert target.read_bytes() == expected and not source.exists()
    assert len(calls) == 1 and "check_secrets.py" in str(calls[0])


@pytest.mark.parametrize(
    "rejection",
    [
        "profile",
        "oversized",
        "runtime_log",
        "private_origin",
        "stale_run",
        "stale_attempt",
        "raw_setting",
        "wrong_marker",
        "no_run",
        "extra_field",
        "legacy",
    ],
)
def test_compiler_artifact_rejects_unapproved_inputs(monkeypatch, tmp_path, rejection):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import ci

    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("RUNNER_OS", "Windows")
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    source, target = ci.editor_paths()
    output = ci.ChildOutput()
    output.feed(b"Creating Production Build failed with exit code 1\n")
    ci.save_editor_diagnostic(output)
    record = json.loads(source.read_bytes())
    if rejection == "profile":
        monkeypatch.delenv("GITHUB_ACTIONS")
    elif rejection == "no_run":
        monkeypatch.delenv("GITHUB_RUN_ID")
    elif rejection == "oversized":
        record["phase"] = "x" * 262145
    elif rejection == "runtime_log":
        record = {"event": "test.session", "outcome": "failure"}
    elif rejection == "stale_run":
        monkeypatch.setenv("GITHUB_RUN_ID", "124")
    elif rejection == "stale_attempt":
        monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "3")
    elif rejection == "raw_setting":
        record["phase"] = "registry=synthetic-value"
    elif rejection == "extra_field":
        record["extra"] = "unapproved"
    elif rejection == "wrong_marker":
        record["marker"] = "success"
    elif rejection == "legacy":
        source.unlink()
        source = tmp_path / "code/management/test-results/editor-host.log"
        source.parent.mkdir(parents=True)
    else:
        record["phase"] = "https://" + "feedproxy" + ".example.invalid/npm/"
    source.write_bytes(json.dumps(record).encode())
    error = "private_origin_rejected" if rejection == "private_origin" else ""
    with pytest.raises(RuntimeError, match="compiler_diagnostic_" + error):
        ci.collect_editor_diagnostic()
    assert not target.exists()


def test_publication_full_guard_remains_unconditional():
    config = yaml.safe_load((SCRIPTS.parents[1] / ".pre-commit-config.yaml").read_text())
    hooks = {hook["id"]: hook for hook in config["repos"][0]["hooks"]}
    guard = hooks["publication-origins"]
    assert guard["always_run"] is True and guard["pass_filenames"] is False
    assert shlex.split(guard["entry"])[-2:] == ["code/tools/scripts/check_publication.py", "check"]
    assert not {"files", "exclude", "stages"} & guard.keys()


def test_publication_cloud_setup_and_redirected_session():
    github = SCRIPTS.parents[2] / ".github"
    setup = yaml.safe_load((github / "workflows/copilot-setup-steps.yml").read_text())
    steps = setup["jobs"]["copilot-setup-steps"]["steps"]
    prepare = next(i for i, step in enumerate(steps) if "ci.py prepare" in step.get("run", ""))
    script = "code/tools/scripts/publication_hooks.py"
    installed = next(
        step for step in steps[prepare + 1 :] if f"{script} install" in step.get("run", "")
    )
    assert not installed.get("continue-on-error")
    assert f"{script} verify" in installed["run"]

    hooks = json.loads((github / "hooks/publication.json").read_text())
    assert hooks["version"] == 1
    [start] = hooks["hooks"]["sessionStart"]
    assert start["type"] == "command"
    command = start["bash"]
    assert command.index(f"{script} install") < command.index(f"{script} verify")
    assert "&&" in command and "|| true" not in command
    assert "core.hooksPath" not in command and "prepare-commit-msg" not in command
    existing = json.loads((github / "hooks/speckit.json").read_text())["hooks"]
    assert any("agentic.budget" in hook["bash"] for hook in existing["postToolUse"])
    assert any("agentic.context" in hook["bash"] for hook in existing["sessionStart"])


def test_whitespace_exception_is_limited_to_framework_manifest() -> None:
    import re

    configuration = yaml.safe_load((SCRIPTS.parents[1] / ".pre-commit-config.yaml").read_text())
    hooks = {hook["id"]: hook for hook in configuration["repos"][0]["hooks"]}
    exception = hooks["whitespace"]["exclude"]
    assert re.fullmatch(exception, "code/management/reflex.lock/package.json")
    assert not re.fullmatch(exception, "code/management/management_app/health.py")
    assert not re.fullmatch(exception, "code/management/reflex.lock/bun.lock")
    assert "exclude" not in hooks["secrets"]


@pytest.fixture
def audits(monkeypatch: pytest.MonkeyPatch):
    import importlib.util

    monkeypatch.syspath_prepend(str(SCRIPTS))
    specification = importlib.util.spec_from_file_location(
        "caller_audits",
        SCRIPTS / "audit_dependencies.py",
    )
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def test_frontend_audit_uses_resolved_override(audits, tmp_path: Path) -> None:
    import json

    lock = tmp_path / "bun.lock"
    lock.write_text(
        '{"workspaces":{"":{"devDependencies":{"vite":"8.3.2"}}},'
        '"packages":{"vite":["vite@8.3.3","https://registry.npmjs.org/vite/-/vite-8.3.3.tgz",{},"sha512-fixture"],},}'
    )

    def response(request: httpx.Request) -> httpx.Response:
        queries = json.loads(request.content)["queries"]
        assert queries == [{"package": {"name": "vite", "ecosystem": "npm"}, "version": "8.3.3"}]
        return httpx.Response(200, json={"results": [{}]})

    with httpx.Client(transport=httpx.MockTransport(response)) as client:
        assert audits.audit_frontend(lock, client)["packages"] == 1


@pytest.mark.parametrize(
    "status,payload,error",
    [
        (503, {}, httpx.HTTPStatusError),
        (200, {"results": []}, RuntimeError),
        (200, {"results": [{"vulns": [{"id": "GHSA-test-fixture"}]}]}, RuntimeError),
    ],
)
def test_advisory_failures_and_findings_are_not_clean(
    audits, tmp_path: Path, status, payload, error
) -> None:
    lock = tmp_path / "bun.lock"
    lock.write_text('{"packages":{"vite":["vite@8.3.3","https://example.invalid",{},"hash"]}}')
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(status, json=payload),
        )
    ) as client:
        with pytest.raises(error):
            audits.audit_frontend(lock, client)


def test_python_audit_failure_reports_safe_identifiers(
    audits, tmp_path: Path, monkeypatch, capsys
) -> None:
    import json
    from types import SimpleNamespace

    monkeypatch.setattr(audits, "run", lambda *arguments: None)

    def execute(arguments, **keywords):
        report = Path(arguments[arguments.index("--output") + 1])
        report.write_text(
            json.dumps(
                {
                    "dependencies": [
                        {
                            "name": "vulnerable-fixture",
                            "version": "1.0",
                            "vulns": [
                                {
                                    "id": "GHSA-fixture",
                                    "fix_versions": ["1.1"],
                                    "description": "must-not-be-reported",
                                }
                            ],
                        }
                    ]
                }
            )
        )
        return SimpleNamespace(returncode=1)

    monkeypatch.setattr(audits.subprocess, "run", execute)
    with pytest.raises(RuntimeError):
        audits.audit_python("tools", tmp_path)
    output = capsys.readouterr().out
    assert "vulnerable-fixture" in output and "GHSA-fixture" in output
    assert "must-not-be-reported" not in output


def test_failure_gate_detects_and_restores_real_health_assertion() -> None:
    import json

    source = SCRIPTS.parents[1] / "backend/tests/contract/test_health.py"
    before = source.read_bytes()
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / "verify_failure_gate.py")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    report = json.loads(result.stdout)
    assert report["baseline_exit"] == 0
    assert report["broken_exit"] == 1
    assert report["restored_exit"] == 0
    assert report["fixture_cleaned"] is True
    assert source.read_bytes() == before


@pytest.mark.parametrize(
    "text,valid",
    [
        ("# Valid\n\n[local](target.md)\n```mermaid\nflowchart LR\n A --> B\n```\n", True),
        ("# Invalid\n\n[missing](absent.md)\n", False),
        ("No document title\n", False),
    ],
)
def test_documentation_structure_and_links(tmp_path: Path, monkeypatch, text, valid) -> None:
    import importlib.util

    monkeypatch.syspath_prepend(str(SCRIPTS))
    specification = importlib.util.spec_from_file_location(
        "caller_docs", SCRIPTS / "verify_docs.py"
    )
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    document = tmp_path / "document.md"
    document.write_text(text)
    (tmp_path / "target.md").write_text("# Target\n")
    if valid:
        diagrams = module.validate_documents([document], tmp_path)
        assert len(diagrams) == 1 and "A --> B" in diagrams[0].source
    else:
        with pytest.raises(ValueError):
            module.validate_documents([document], tmp_path)


@pytest.mark.parametrize(
    "broken", [None, "link", "image", "asset", "fragment", "local-fragment", "escape"]
)
def test_root_document_links_assets_and_fragments_are_verified(tmp_path, monkeypatch, broken):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import verify_docs

    docs = tmp_path / "docs"
    docs.mkdir()
    target = docs / "target file.md"
    target.write_text("# Target\n\n## Exact Heading `Name`\n\n## Repeated\n\n## Repeated\n")
    (docs / "asset.png").write_bytes(b"synthetic-image")
    (docs / "data.json").write_text("{}")
    reference = {
        None: "[target](target%20file.md#exact-heading-name) ![image](asset.png) "
        "[asset](data.json) [duplicate](target%20file.md#repeated-1) [self](#local-heading)",
        "link": "[missing](missing.md)",
        "image": "![missing](missing.png)",
        "asset": "[missing](missing.json)",
        "fragment": "[missing](target%20file.md#absent)",
        "local-fragment": "[missing](#absent)",
        "escape": "![escape](../../outside.png)",
    }[broken]
    document = docs / "index.md"
    document.write_text(
        "# Root Docs\n\n## Local Heading\n\n"
        + reference
        + "\nHistorical literal code/docs/acceptance/result.md is not a navigable link.\n"
    )
    if broken is None:
        assert verify_docs.validate_documents([document], tmp_path) == []
        assert "Historical literal code/docs" in document.read_text()
    else:
        with pytest.raises(ValueError):
            verify_docs.validate_documents([document], tmp_path)


def test_ci_file_scan_covers_root_docs_navigation_and_feature_artifacts(monkeypatch, tmp_path):
    from types import SimpleNamespace

    monkeypatch.syspath_prepend(str(SCRIPTS))
    import ci

    commands, scans = [], []
    monkeypatch.setattr(ci, "ROOT", tmp_path)
    for name in ("docs/setup.md", "README.md", "specs/002-feature/spec.md"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# Synthetic\n")
    monkeypatch.setattr(ci, "run", lambda *arguments: commands.append(arguments))
    monkeypatch.setattr(ci, "environment", lambda: {})

    def scan(command, **options):
        scans.append(command)
        return SimpleNamespace(stdout=b"docs/setup.md\0README.md\0specs/002-feature/spec.md\0")

    monkeypatch.setattr(ci.subprocess, "run", scan)
    ci.check()
    assert len(scans) == 1 and {"code", "docs", "README.md", "specs", ".github/workflows"} <= set(
        scans[0]
    )
    checked = next(command for command in commands if "pre-commit" in command)
    assert {"docs/setup.md", "README.md", "specs/002-feature/spec.md"} <= set(checked)
    # Feature 008 (SC-007): the product name guard runs with every check.
    assert any(command[-1] == "code/tools/scripts/check_product_name.py" for command in commands)


@pytest.mark.parametrize("platform", ["win32", "linux"])
def test_pre_commit_preserves_large_file_list(monkeypatch, tmp_path, platform):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import ci

    subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
    files = [f"docs/{i:03} shared controls {'🎵' * 40}.md" for i in range(400)]
    (tmp_path / "docs").mkdir()
    for name in files:
        (tmp_path / name).touch()
    commands = []
    monkeypatch.setattr(ci, "ROOT", tmp_path)
    monkeypatch.setattr(ci, "run", lambda *args: commands.append(args))
    monkeypatch.setattr(sys, "platform", platform)
    ci.check()

    checks = [command for command in commands if "pre-commit" in command]
    assert [name for cmd in checks for name in cmd[cmd.index("--files") + 1 :]] == files
    if platform == "win32":
        for command in checks:
            units = len(subprocess.list2cmdline(command).encode("utf-16-le")) // 2 + 1
            assert units <= 30_000
    else:
        assert len(checks) == 1


@pytest.fixture
def product_name(monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import check_product_name

    return check_product_name


def test_the_old_product_name_fails_outside_the_historical_records(product_name, tmp_path):
    # Built from parts, so this file never holds the old name.
    old = "Caller" + " AI"
    files = {
        "README.md": f"# {old}\n",
        "docs/setup.md": "Allegro setup.\nSee the " + old.upper() + " notes.\n",
        "code/app.py": f'TITLE = "{old.lower()} runtime"\n',
        "specs/008-feature/spec.md": f"Renamed from {old}.\n",
        "docs/acceptance/int.md": f"Accepted as {old}.\n",
        "docs/clean.md": "Allegro, the caller-ai repository and the caller's AI agent.\n",
    }
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    found = product_name.findings([*files, "missing.md"], tmp_path)
    assert found == [("README.md", 1), ("docs/setup.md", 2), ("code/app.py", 1)]


def test_the_product_name_guard_reports_lines_without_their_text(product_name, monkeypatch, capsys):
    old = "Caller" + " AI"
    monkeypatch.setattr(product_name, "tracked", lambda: ["README.md"])
    monkeypatch.setattr(product_name, "findings", lambda paths: [("README.md", 1)])
    assert product_name.main() == 1
    output = capsys.readouterr().out
    assert "README.md:1: old product name" in output and old not in output
    assert json.loads(output.splitlines()[-1]) == {"result": "product_name_found", "lines": 1}
    monkeypatch.setattr(product_name, "findings", lambda paths: [])
    assert product_name.main() == 0


def test_the_repository_holds_the_old_product_name_only_in_historical_records(product_name):
    assert product_name.findings(product_name.tracked()) == []


def test_native_ci_collects_complete_apps_docs_and_no_live_endurance(monkeypatch, generation):
    from types import SimpleNamespace

    ci, lock = generation
    commands = []
    monkeypatch.setattr(ci, "run", lambda *arguments: commands.append(arguments))

    @contextmanager
    def spawn(command, **options):
        commands.append(tuple(command))
        yield SimpleNamespace(wait=lambda **kwargs: 0), ci.ChildOutput()

    monkeypatch.setattr(ci, "owned_process", spawn)
    monkeypatch.setattr(sys, "argv", ["ci.py", "test"])
    ci.main()
    backend, locked, init, management = commands
    assert backend[:7] == ("uv", "run", "--directory", "code/backend", "--locked", "python", "-m")
    assert locked == ("uv", "lock", "--check", "--offline", "--project", "code/management")
    assert init[1:] == ("-m", "reflex", "init", "--no-agents")
    assert Path(management[0]).is_relative_to(lock.parent / ".venv")
    assert management[1] == "-m"
    assert backend[7:] == management[2:] == ("pytest", "-q", "--tb=short")
    assert all(
        not {"-k", "--ignore", "--live-endurance", "--execute"} & set(command)
        for command in commands
    )
    workflow = yaml.load(
        (SCRIPTS.parents[2] / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader
    )
    native = workflow["jobs"]["native"]
    assert native["runs-on"] == "ubuntu-24.04"
    windows = yaml.load(
        (SCRIPTS.parents[2] / ".github/workflows/windows-validation.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    assert windows["jobs"]["windows"]["steps"] == native["steps"]
    executed = [step["run"] for step in native["steps"] if "run" in step]
    assert any("verify_docs.py" in command for command in executed)
    assert any("audit_dependencies.py" in command for command in executed)
    assert workflow["permissions"] == {"contents": "read"}
    assert not any("paths" in value for value in workflow["on"].values() if isinstance(value, dict))


def test_root_document_discovery_covers_contracts_specs_and_rejects_old_tree(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import verify_docs

    expected = [
        "docs/setup.md",
        "docs/runbooks/check.md",
        "code/contracts/README.md",
        "specs/002-feature/spec.md",
        "README.md",
    ]
    for name in expected:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# Synthetic\n")
    assert {
        str(path.relative_to(tmp_path)).replace("\\", "/")
        for path in verify_docs.discover_documents(tmp_path)
    } == set(expected)
    old = tmp_path / "code/docs/setup.md"
    old.parent.mkdir(parents=True)
    old.write_text("# Duplicate Maintained Docs\n")
    with pytest.raises(ValueError, match="duplicate_maintained_documentation"):
        verify_docs.discover_documents(tmp_path)


@pytest.mark.parametrize(
    "diagnostic,category",
    [
        ("No usable sandbox!", "browser_sandbox_unavailable"),
        ("libnss3.so: cannot open shared object file", "browser_dependency_unavailable"),
        ("npm ERR! code E404", "package_fetch_failed"),
        ("Parse error on line 3", "diagram_syntax_invalid"),
        ("Prerender:" + chr(27) + "[0m Request failed for /", "frontend_prerender_failed"),
        ("UnicodeDecodeError: synthetic process output", "text_encoding_failed"),
        ("TypeError: synthetic Python build failure", "build_type_error"),
        ("FileNotFoundError: synthetic build path", "build_file_missing"),
        ("unexpected external diagnostic", "unclassified"),
    ],
)
def test_diagram_renderer_reports_only_safe_failure_category(
    tmp_path: Path, monkeypatch, diagnostic, category
):
    import importlib.util
    from types import SimpleNamespace

    monkeypatch.syspath_prepend(str(SCRIPTS))
    specification = importlib.util.spec_from_file_location(
        "caller_docs", SCRIPTS / "verify_docs.py"
    )
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    child = SimpleNamespace(wait=lambda **options: 1)
    stopped = []
    candidate = "sensitive-fixture-must-not-leak"

    def spawn(*arguments, **options):
        options["stdout"].write(diagnostic + "\n" + candidate)
        return child

    monkeypatch.setattr(module.psutil, "Popen", spawn)
    monkeypatch.setattr(module, "WindowsJob", lambda: None)
    monkeypatch.setattr(module, "stop", lambda processes: stopped.extend(processes))
    with pytest.raises(RuntimeError, match="diagram_renderer_failed:" + category) as rejected:
        module.run_renderer(["renderer"], {}, tmp_path / "renderer.log")
    assert candidate not in str(rejected.value)
    assert diagnostic not in str(rejected.value)
    assert stopped == [child]


@pytest.mark.parametrize(
    "github,platform,available,reported,error",
    [
        (False, "linux", False, "unused", None),
        (False, "win32", False, "unused", None),
        (True, "win32", True, "143.0.7499.10\n", None),
        (True, "win32", False, "unused", "ci_sandboxed_browser_unavailable"),
        (True, "win32", True, "unexpected-version-output", "ci_sandboxed_browser_version_invalid"),
        (True, "linux", True, "Google Chrome 143.0.7499.10\n", None),
        (True, "linux", False, "unused", "ci_sandboxed_browser_unavailable"),
        (True, "linux", True, "unexpected-version-output", "ci_sandboxed_browser_version_invalid"),
    ],
)
def test_renderer_selects_sandboxed_ci_chrome_and_records_version(
    monkeypatch, github, platform, available, reported, error
):
    import importlib.util
    from types import SimpleNamespace

    monkeypatch.syspath_prepend(str(SCRIPTS))
    specification = importlib.util.spec_from_file_location(
        "caller_docs", SCRIPTS / "verify_docs.py"
    )
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    monkeypatch.setattr(module.sys, "platform", platform)
    monkeypatch.setattr(module, "Path", lambda path: SimpleNamespace(is_file=lambda: available))
    commands = []

    def execute(command, **options):
        commands.append(command)
        assert options["timeout"] == (30 if platform == "win32" else 10)
        return SimpleNamespace(stdout=reported, returncode=0)

    monkeypatch.setattr(module.subprocess, "run", execute)
    if error:
        with pytest.raises(RuntimeError, match=error):
            module.renderer_browser("prepared-chromium", {"GITHUB_ACTIONS": "true"})
        assert len(commands) == int(available)
        return
    selected, version = module.renderer_browser(
        "prepared-chromium", {"GITHUB_ACTIONS": "true" if github else "false"}
    )
    if github:
        assert version == "143.0.7499.10"
        if platform == "linux":
            assert selected == "/opt/google/chrome/chrome"
            assert commands == [[selected, "--version"]]
        else:
            assert selected == r"C:\Program Files\Google\Chrome\Application\chrome.exe"
            assert len(commands) == 1 and commands[0][-1] == selected
            assert "chromium_sandbox=True" in commands[0][-2]
            assert "--no-sandbox" not in str(commands[0])
    else:
        assert (selected, version) == ("prepared-chromium", "prepared")
        assert commands == []


def test_build_failure_category_reads_bounded_log_tail(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from ci import build_failure_category

    log = tmp_path / "build.log"
    log.write_text("compile progress\n" * 10000 + "Prerender: Request failed for /: timeout\n")
    assert build_failure_category(log) == "frontend_prerender_failed"


def test_build_metadata_exposes_only_allowlisted_node_error(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from ci import build_failure_metadata

    log = tmp_path / "build.log"
    log.write_text("Error [ERR_UNSUPPORTED_ESM_URL_SCHEME]: sensitive-fixture-value\n")
    metadata = build_failure_metadata(log)
    assert metadata["node_error"] == "ERR_UNSUPPORTED_ESM_URL_SCHEME"
    assert "sensitive-fixture-value" not in str(metadata)


@pytest.mark.parametrize(
    "diagnostic,phase",
    [
        ("", "launcher_or_package"),
        ("Generating single mermaid chart", "mermaid_started"),
    ],
)
@pytest.mark.parametrize("timeout_kind", ["subprocess", "psutil"])
def test_diagram_renderer_timeout_cleans_owned_process(
    tmp_path: Path, monkeypatch, diagnostic, phase, timeout_kind
) -> None:
    import importlib.util

    monkeypatch.syspath_prepend(str(SCRIPTS))
    specification = importlib.util.spec_from_file_location(
        "caller_docs", SCRIPTS / "verify_docs.py"
    )
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)

    class Process:
        def wait(self, timeout):
            assert timeout == 300
            if timeout_kind == "psutil":
                raise module.psutil.TimeoutExpired(seconds=timeout, pid=123)
            raise subprocess.TimeoutExpired("renderer", timeout)

    process = Process()
    stopped = []

    def spawn(*arguments, **keywords):
        assert keywords["stdin"] == subprocess.DEVNULL
        keywords["stdout"].write(diagnostic + "\nsensitive-fixture-must-not-leak")
        return process

    monkeypatch.setattr(module.psutil, "Popen", spawn)
    monkeypatch.setattr(module, "WindowsJob", lambda: None)
    monkeypatch.setattr(module, "stop", lambda processes: stopped.extend(processes))
    with pytest.raises(RuntimeError, match="diagram_renderer_timeout:" + phase) as rejected:
        module.run_renderer(["renderer"], {}, tmp_path / "renderer.log")
    assert "sensitive-fixture-must-not-leak" not in str(rejected.value)
    assert stopped == [process]


@pytest.mark.parametrize(
    "failure,category,cleanup_fails",
    [
        ("exit", "diagram_renderer_failed:unclassified", False),
        ("spawn", "diagram_renderer_unavailable", False),
        ("launcher_timeout", "diagram_renderer_timeout:launcher_or_package", False),
        ("browser_timeout", "diagram_renderer_timeout:mermaid_started", False),
        ("browser_timeout", "diagram_renderer_timeout:mermaid_started", True),
        ("cancel_before", "diagram_renderer_cancelled", False),
        ("cancel_after", "diagram_renderer_cancelled", False),
        ("cancel_after", "diagram_renderer_cancelled", True),
    ],
)
def test_diagram_failure_is_located_and_stops_only_owned_processes(
    tmp_path, monkeypatch, capsys, failure, category, cleanup_fails
):
    from types import SimpleNamespace

    monkeypatch.syspath_prepend(str(SCRIPTS))
    import verify_docs as docs

    name = 'docs/-%! & $(echo) "\n::error::##[error]name.md' if failure == "exit" else "docs/a.md"
    location = docs.DiagramLocation(Path(name), 47, 6)
    diagrams = [docs.Diagram(location, "private-source")]
    stopped = []
    now = 1_000_000_000
    browser = SimpleNamespace(pid=123)

    class Process:
        pid = 122

        def poll(self):
            if failure == "launcher_timeout":
                return None
            return None if not hasattr(self, "observed") else 1

        def children(self, recursive):
            assert recursive
            self.observed = True
            return [browser]

        def wait(self, timeout):
            assert 0 < timeout < 300
            if failure == "cancel_after":
                raise KeyboardInterrupt
            if failure == "browser_timeout":
                raise docs.psutil.TimeoutExpired(seconds=timeout, pid=self.pid)
            return 1

    process = Process()

    def spawn(arguments, **options):
        nonlocal now
        assert not options.get("shell")
        assert all("$(echo)" not in arg and "private-source" not in arg for arg in arguments)
        if failure == "cancel_before":
            raise KeyboardInterrupt
        if failure == "spawn":
            raise OSError("private-source")
        now += (300 if failure == "launcher_timeout" else 2) * 1_000_000_000
        config = json.loads(Path(arguments[arguments.index("-p") + 1]).read_text())
        profile = Path(config["userDataDir"])
        (profile / "DevToolsActivePort").touch()
        browser.cmdline = lambda: ["browser", f"--user-data-dir={profile}"]
        options["stdout"].write("Parse error on line 2\n" + "x" * 70000 + "private-source")
        if failure == "browser_timeout":
            options["stdout"].write("Generating single mermaid chart")
        return process

    def stop_owned(processes):
        stopped.extend(processes)
        if cleanup_fails:
            raise RuntimeError(f"private-source: {tmp_path}")

    monkeypatch.setattr(docs.time, "monotonic_ns", lambda: now)
    monkeypatch.setattr(docs.psutil, "Popen", spawn)
    monkeypatch.setattr(docs, "WindowsJob", lambda: None)
    monkeypatch.setattr(docs, "stop", stop_owned)
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    monkeypatch.setattr(docs, "renderer_launcher", lambda: ["npx"])
    values = {"NPM_CONFIG_REGISTRY": "https://registry.example.invalid/"}
    monkeypatch.setattr(docs, "ROOT", tmp_path)
    monkeypatch.setattr(docs, "environment", lambda: values)
    monkeypatch.setattr(docs, "discover_documents", lambda root: [root / name])
    monkeypatch.setattr(docs, "validate_documents", lambda paths, root: diagrams)
    monkeypatch.setattr(docs, "prepared_browser", lambda values: ("browser", "prepared"))
    monkeypatch.setattr(docs, "prepare", lambda values, output: None)
    error = KeyboardInterrupt if failure.startswith("cancel") else docs.RendererError
    with pytest.raises(error) as caught:
        docs.main()
    output = capsys.readouterr()
    assert "private-source" not in output.out + output.err + str(caught.value)
    assert "##[error]" not in output.out
    records = [json.loads(line) for line in output.out.splitlines()]
    expected = {
        "event": "documentation_failed",
        "diagram_index": 6,
        "document": location.path.as_posix(),
        "line": 47,
        "category": category,
    }
    if cleanup_fails:
        expected["cleanup_failures"] = ["renderer_process_cleanup_failed"]
        assert caught.value.__notes__ == ["renderer_process_cleanup_failed"]
    assert records[-1] == expected
    assert sum(r.get("event") == "documentation_failed" for r in records) == 1
    assert not any("result" in r for r in records)
    assert not any(r["event"] == "diagram_render_passed" for r in records)
    if failure in {"spawn", "cancel_before"}:
        assert not stopped
    else:
        assert process in stopped
        if failure != "launcher_timeout":
            assert browser in stopped


def test_real_renderer_deadline_reaps_hanging_launcher_and_child(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import verify_docs as docs

    location = docs.DiagramLocation(Path("docs/hang.md"), 3, 0)
    observation = docs.BrowserObservation(docs.Timings(1), location, tmp_path)
    # Only the child should match, not the Windows venv launcher's Python delegate.
    command = [
        sys.executable,
        "-c",
        "import subprocess, sys, time; "
        "profile = '--user-data-dir=' + sys.argv[1]; "
        "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)', profile]); "
        "print(p.pid, flush=True); time.sleep(30)",
        str(tmp_path),
    ]
    log = tmp_path / "hang.log"
    with pytest.raises(docs.RendererError, match="diagram_renderer_timeout"):
        docs.run_renderer(command, docs.environment(), log, observation, timeout=2)
    assert observation.launched is not None and observation.ready is None
    assert int(log.read_text().strip()) in {child.pid for child in observation.owned}
    assert not any(child.is_running() for child in observation.owned)


def test_hung_renderer_releases_its_profile_before_reporting(tmp_path, monkeypatch, capsys):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import verify_docs as docs

    marker = tmp_path / "child.json"
    worker = (
        "import json,os,pathlib,sys,time; "
        "profile=pathlib.Path(sys.argv[1]); lock=(profile/'lockfile').open('w'); "
        "pathlib.Path(sys.argv[2]).write_text(json.dumps([os.getpid(),str(profile)])); "
        "time.sleep(30)"
    )
    launcher = (
        "import json,pathlib,subprocess,sys,time; "
        "config=json.loads(pathlib.Path(sys.argv[sys.argv.index('-p')+1]).read_text()); "
        f"subprocess.Popen([sys.executable,'-c',{worker!r},config['userDataDir'],sys.argv[1]]); "
        "print('Generating single mermaid chart',flush=True); time.sleep(30)"
    )
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/hang.md").write_text("# Title\n\n```mermaid\nflowchart LR\n```\n")
    monkeypatch.setattr(docs, "ROOT", tmp_path)
    monkeypatch.setenv("MERMAID_DIAGNOSTICS", "1")
    monkeypatch.setattr(docs, "prepared_browser", lambda values: ("browser", "prepared"))
    monkeypatch.setattr(docs, "prepare", lambda values, output: None)
    monkeypatch.setattr(
        docs, "renderer_command", lambda *a, **kw: [sys.executable, "-c", launcher, str(marker)]
    )
    run = docs.run_renderer
    monkeypatch.setattr(docs, "run_renderer", lambda *args: run(*args, timeout=5))
    assert docs.cli([]) == 1
    pid, profile = json.loads(marker.read_text())
    assert not docs.psutil.pid_exists(pid)
    assert not Path(profile).parent.exists()
    output = capsys.readouterr()
    assert not output.err and str(tmp_path) not in output.out
    records = [json.loads(line) for line in output.out.splitlines()]
    assert not any("result" in r for r in records)
    assert [r for r in records if r["event"] == "documentation_failed"] == [
        {
            "event": "documentation_failed",
            "category": "diagram_renderer_timeout:mermaid_started",
            "document": "docs/hang.md",
            "line": 3,
            "diagram_index": 0,
        }
    ]


@pytest.mark.parametrize(
    "platform,node_available,script_available,error",
    [
        ("win32", True, True, None),
        ("win32", False, True, "node_npx_required_for_mermaid_validation"),
        ("win32", True, False, "node_npx_script_unavailable"),
        ("linux", True, False, None),
    ],
)
def test_renderer_launcher_bypasses_windows_batch_wrapper(
    tmp_path: Path, monkeypatch, platform, node_available, script_available, error
) -> None:
    import importlib.util

    monkeypatch.syspath_prepend(str(SCRIPTS))
    specification = importlib.util.spec_from_file_location(
        "caller_docs", SCRIPTS / "verify_docs.py"
    )
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    installation = tmp_path / "Node installation with spaces"
    installation.mkdir()
    wrapper = installation / "npx.cmd"
    node = installation / "node.exe"
    script = installation / "node_modules/npm/bin/npx-cli.js"
    if script_available:
        script.parent.mkdir(parents=True)
        script.touch()
    monkeypatch.setattr(module.sys, "platform", platform)
    commands = {
        "npx.cmd": str(wrapper),
        "node.exe": str(node) if node_available else None,
        "npx": "/usr/bin/npx",
    }
    monkeypatch.setattr(module.shutil, "which", commands.get)
    if error:
        with pytest.raises(RuntimeError, match=error):
            module.renderer_launcher()
    else:
        selected = module.renderer_launcher()
        assert selected == ([str(node), str(script)] if platform == "win32" else ["/usr/bin/npx"])
        assert not any(argument.endswith(".cmd") for argument in selected)


@pytest.mark.parametrize("reported", ["12.0.0", "12.0.1", ""])
def test_diagram_rendering_prepares_once_then_forbids_package_network(
    tmp_path: Path, monkeypatch, reported
) -> None:
    import importlib.util
    from types import SimpleNamespace

    monkeypatch.syspath_prepend(str(SCRIPTS))
    specification = importlib.util.spec_from_file_location(
        "caller_docs", SCRIPTS / "verify_docs.py"
    )
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    browser = tmp_path / "prepared-browser"
    browser.touch()
    (tmp_path / "docs").mkdir()
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(
        module, "environment", lambda: {"NPM_CONFIG_REGISTRY": "https://registry.example.invalid/"}
    )
    monkeypatch.setattr(module, "renderer_launcher", lambda: ["test-node", "test-npx.js"])
    monkeypatch.setattr(
        module.subprocess,
        "run",
        lambda *arguments, **keywords: SimpleNamespace(stdout=str(browser)),
    )
    monkeypatch.setattr(module, "renderer_browser", lambda prepared, values: (prepared, "prepared"))
    for name, edge in (("first", "A --> B"), ("second", "B --> C")):
        (tmp_path / "docs" / f"{name}.md").write_text(
            f"# {name}\n\n```mermaid\nflowchart LR\n {edge}\n```\n", encoding="utf-8"
        )
    commands = []

    def execute(arguments, values, log, observation=None):
        commands.append(arguments)
        assert arguments[:2] == ["test-node", "test-npx.js"]
        if arguments[-1] == "--version":
            assert "--offline" not in arguments
            assert values["NPM_CONFIG_FETCH_TIMEOUT"] == "30000"
            assert values["NPM_CONFIG_FETCH_RETRIES"] == "0"
            log.write_text(reported + "\n", encoding="utf-8")
            return
        assert "--offline" in arguments
        rendered = Path(arguments[arguments.index("-o") + 1])
        rendered.write_text(
            '<svg viewBox="0 0 10 10"><g><path/><path/><path/></g></svg>', encoding="utf-8"
        )

    monkeypatch.setattr(module, "run_renderer", execute)
    if reported != "12.0.0":
        with pytest.raises(RuntimeError, match="mermaid_cli_version_invalid"):
            module.main()
        assert len(commands) == 1
    else:
        module.main()
        assert len(commands) == 3
        assert commands[0][-1] == "--version"
        assert all("@mermaid-js/mermaid-cli@12.0.0" in command for command in commands)


@pytest.fixture
def terraform_checks(monkeypatch):
    import importlib.util

    monkeypatch.syspath_prepend(str(SCRIPTS))
    specification = importlib.util.spec_from_file_location(
        "caller_terraform", SCRIPTS / "verify_terraform.py"
    )
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def test_terraform_verification_removes_cloud_and_argument_injection(
    terraform_checks, monkeypatch, tmp_path
):
    for name in (
        "ARM_CLIENT_SECRET",
        "AZURE_CLIENT_ID",
        "TF_VAR_subscription_id",
        "TF_CLI_ARGS",
        "TF_CLI_ARGS_test",
        "ACTIONS_ID_TOKEN_REQUEST_TOKEN",
    ):
        monkeypatch.setenv(name, "synthetic-untrusted-inherited-value")
    values = terraform_checks.verification_environment(tmp_path)
    assert not any(
        key.startswith(("ARM_", "AZURE_", "TF_VAR_", "TF_CLI_ARGS"))
        for key in values
        if key != "AZURE_CONFIG_DIR"
    )
    assert "ACTIONS_ID_TOKEN_REQUEST_TOKEN" not in values
    assert values["AZURE_CONFIG_DIR"] == str(tmp_path / "azure")
    assert values["TF_INPUT"] == "0"


def test_terraform_archive_mismatch_fails_before_extraction(terraform_checks):
    import hashlib

    content = b"synthetic-tool-archive"
    filename = "terraform_1.17.0_windows_amd64.zip"
    valid = hashlib.sha256(content).hexdigest() + "  " + filename
    terraform_checks.verify_archive(content, filename, valid)
    with pytest.raises(ValueError, match="terraform_checksum_mismatch"):
        terraform_checks.verify_archive(content + b"changed", filename, valid)


def test_terraform_check_propagates_child_failure_without_retry(terraform_checks, monkeypatch):
    from types import SimpleNamespace

    calls = []
    monkeypatch.setattr(terraform_checks, "require_toolchain", lambda: Path("synthetic-terraform"))

    def execute(binary, arguments, *, directory, values):
        calls.append(arguments)
        if arguments[0] == "validate":
            raise subprocess.CalledProcessError(1, "terraform")
        return SimpleNamespace(stdout="")

    monkeypatch.setattr(terraform_checks, "execute", execute)
    with pytest.raises(subprocess.CalledProcessError):
        terraform_checks.check()
    assert calls[0][0] == "fmt" and calls[-1][0] == "validate"
    assert not any(
        arguments[0] in {"apply", "plan", "destroy", "force-unlock"} for arguments in calls
    )


def test_terraform_check_uses_validate_and_mocked_tests_only(terraform_checks, monkeypatch):
    import json
    from types import SimpleNamespace

    calls = []
    summary = json.dumps(
        {
            "type": "test_summary",
            "test_summary": {
                "status": "pass",
                "passed": 1,
                "failed": 0,
                "errored": 0,
                "skipped": 0,
            },
        }
    )
    monkeypatch.setattr(terraform_checks, "require_toolchain", lambda: Path("synthetic-terraform"))
    monkeypatch.setattr(
        terraform_checks,
        "execute",
        lambda binary, arguments, **keywords: (
            calls.append(arguments) or SimpleNamespace(stdout=summary)
        ),
    )
    monkeypatch.setattr(terraform_checks, "environment_findings", lambda: [])
    monkeypatch.setattr(terraform_checks, "scan_configuration", lambda: 1)
    terraform_checks.check()
    names = [arguments[0] for arguments in calls]
    assert names[0] == "fmt"
    assert names[1:] == ["validate", "test"] * (len(terraform_checks.ROOTS) + 14)
    assert terraform_checks.ROOTS[-1] == terraform_checks.BASE / "app_environment"


def test_terraform_preparation_is_explicit_and_missing_tool_does_not_fall_back(
    terraform_checks, monkeypatch, tmp_path
):
    monkeypatch.setattr(terraform_checks, "tool_path", lambda: tmp_path / "absent-terraform")
    with pytest.raises(RuntimeError, match="terraform_preparation_required"):
        terraform_checks.require_toolchain()


def test_terraform_check_rejects_successful_but_empty_native_suite(terraform_checks, monkeypatch):
    import json
    from types import SimpleNamespace

    monkeypatch.setattr(terraform_checks, "require_toolchain", lambda: Path("synthetic-terraform"))
    summary = json.dumps(
        {
            "type": "test_summary",
            "test_summary": {"status": "pass", "passed": 0, "failed": 0, "skipped": 0},
        }
    )
    monkeypatch.setattr(
        terraform_checks, "execute", lambda *arguments, **keywords: SimpleNamespace(stdout=summary)
    )
    with pytest.raises(RuntimeError, match="terraform_native_tests_incomplete"):
        terraform_checks.check()


RETIRED_PATHS = (
    "/v1/internal/test-sessions",
    "/v1/calls/",
    "/v1/provider/callbacks",
    "/v1/operations/drain",
    "/v1/dev/transport",
    "caller.test.v1",
)
# Tests that assert absence, this file, this feature's documents and historical records.
RETIRED_PATH_ALLOWED = (
    "specs/",
    "docs/acceptance/",
    "code/tools/tests/test_static_checks.py",
    "code/backend/tests/contract/test_route_inventory.py",
    "code/backend/tests/contract/test_voice_endpoint.py",
    "docs/conversation-endpoints.md",
    "code/backend/tests/unit/test_metrics.py",
)


def test_active_files_name_no_retired_endpoint_path():
    root = Path(__file__).resolve().parents[3]
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    offenders = []
    for name in listed:
        path = root / name
        if name.startswith(RETIRED_PATH_ALLOWED) or not path.is_file():
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError, OSError:
            continue
        if any(retired in content for retired in RETIRED_PATHS):
            offenders.append(name)

    assert offenders == []


def test_identity_hand_over_directory_is_ignored_by_git():
    root = Path(__file__).resolve().parents[3]
    result = subprocess.run(
        ["git", "check-ignore", "code/.local/identity/int/management-signin-secret"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
