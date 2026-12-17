"""CI and development commands: prepare, check, frontend, test, profile, quick and diagnostics.

Each command runs its child processes in order and stops at the first failure with a non-zero exit.
`prepare` builds the three locked environments, `check` runs lint, types, module reachability,
Terraform, secret and publication checks and the tools tests, `test` runs every suite and `quick`
runs only the fast tier. Local mirror settings come from the ignored `code/.local/` files; CI uses
public indexes.
"""

import argparse
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[3]
ProfileKey = tuple[str, int, str]


def build_failure_metadata(log: Path) -> dict[str, int | str | bool]:
    with log.open("rb") as source:
        source.seek(0, os.SEEK_END)
        size = source.tell()
        source.seek(max(0, size - 65536))
        data = source.read(65536)
    diagnostic = re.sub(
        r"\x1b\[[0-?]*[ -/]*[@-~]", "", data.decode("utf-8", errors="replace").lower()
    )
    phase = "before_initialization"
    for label, marker in (
        ("initialization", "initializing"),
        ("compilation", "compiling"),
        ("client_bundle", "building client environment"),
        ("server_bundle", "building ssr environment"),
        ("prerender", "prerender"),
    ):
        if marker in diagnostic:
            phase = label
    node_error = "none"
    for code in (
        "ERR_UNSUPPORTED_ESM_URL_SCHEME",
        "ERR_MODULE_NOT_FOUND",
        "ERR_REQUIRE_ESM",
        "ERR_UNKNOWN_FILE_EXTENSION",
        "ERR_UNSUPPORTED_DIR_IMPORT",
        "EACCES",
        "ENOENT",
        "EADDRINUSE",
        "ECONNREFUSED",
        "SYNTAXERROR",
        "REFERENCEERROR",
        "TYPEERROR",
        "RANGEERROR",
        "ROLLUPERROR",
    ):
        if code.lower() in diagnostic:
            node_error = code
            break
    return {
        "phase": phase,
        "log_bytes": min(size, 16777216),
        "utf16_marker": data.startswith((b"\xff\xfe", b"\xfe\xff")),
        "python_traceback": "traceback (most recent call last)" in diagnostic,
        "replacement_characters": "\ufffd" in diagnostic,
        "node_error": node_error,
    }


def build_failure_category(log: Path) -> str:
    try:
        with log.open("rb") as source:
            source.seek(0, os.SEEK_END)
            source.seek(max(0, source.tell() - 65536))
            diagnostic = source.read(65536).decode("utf-8", errors="replace").lower()
    except OSError:
        return "diagnostic_unavailable"
    diagnostic = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", diagnostic)
    categories = (
        (
            "browser_sandbox_unavailable",
            (
                "no usable sandbox",
                "running as root without --no-sandbox",
                "failed to move to new namespace",
            ),
        ),
        (
            "browser_dependency_unavailable",
            ("cannot open shared object file", "host system is missing dependencies"),
        ),
        (
            "package_fetch_failed",
            ("npm err!", "npm error", "unable to verify", "certificate", "econnreset"),
        ),
        ("diagram_syntax_invalid", ("parse error on line", "syntax error in text")),
        ("frontend_prerender_failed", ("prerender: request failed", "error during prerendering")),
        ("frontend_module_missing", ("cannot find module", "err_module_not_found")),
        ("text_encoding_failed", ("unicodedecodeerror", "unicodeencodeerror")),
        ("build_type_error", ("typeerror:",)),
        ("build_file_missing", ("filenotfounderror:",)),
    )
    for category, markers in categories:
        if any(marker in diagnostic for marker in markers):
            return category
    return "unclassified"


def local_feed_settings(values: dict[str, str]) -> dict[str, str]:
    if any(values.get(name, "").lower() in ("true", "1") for name in ("CI", "GITHUB_ACTIONS")):
        return {}
    path = ROOT / "code/.local/feeds.toml"
    if not path.exists():
        return {}
    try:
        if path.is_symlink() or path.stat().st_size > 4096:
            raise ValueError
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        if set(data) != {"environment"} or not isinstance(data["environment"], dict):
            raise ValueError
        settings = data["environment"]
        allowed = {"UV_DEFAULT_INDEX", "NPM_CONFIG_REGISTRY", "BUN_CONFIG_DEFAULT_REGISTRY"}
        if not settings or not set(settings) <= allowed:
            raise ValueError
        for value in settings.values():
            if not isinstance(value, str) or any(character.isspace() for character in value):
                raise ValueError
            endpoint = urlsplit(value)
            if (
                endpoint.scheme != "https"
                or not endpoint.hostname
                or endpoint.username is not None
                or endpoint.password is not None
                or endpoint.query
                or endpoint.fragment
                or endpoint.port not in (None, 443)
            ):
                raise ValueError
        return settings
    except OSError, ValueError, TypeError:
        raise ValueError("local_feed_settings_invalid") from None


def environment() -> dict[str, str]:
    values = dict(os.environ)
    values.pop("VIRTUAL_ENV", None)
    values.pop("UV_PROJECT_ENVIRONMENT", None)
    settings = local_feed_settings(values)
    for name, value in settings.items():
        values.setdefault(name, value)
    if settings:
        values.setdefault("UV_NO_SYNC", "1")
    values.setdefault("UV_DEFAULT_INDEX", "https://pypi.org/simple")
    values.setdefault("NPM_CONFIG_REGISTRY", "https://registry.npmjs.org/")
    values.setdefault("BUN_CONFIG_DEFAULT_REGISTRY", values["NPM_CONFIG_REGISTRY"])
    return values


def run(*arguments: str, profile_key: ProfileKey | None = None) -> None:
    values = environment()
    values.pop("ALLEGRO_MANAGEMENT_PROFILE", None)
    if profile_key:
        values["ALLEGRO_MANAGEMENT_PROFILE"] = ":".join(map(str, profile_key))
    if arguments[:2] in (("uv", "export"), ("uv", "lock")):
        values["UV_DEFAULT_INDEX"] = "https://pypi.org/simple"
    # Reflex rewrites its saved lock when it installs; falling back to npm it loosens the pins and
    # swaps the Bun lock for npm's. Its commands and the management tests leave the lock as found.
    saved = (
        save_frontend_lock()
        if "reflex" in arguments or ("code/management" in arguments and "pytest" in arguments)
        else None
    )
    try:
        # The management suite alone takes about 15 minutes on the Windows runner.
        subprocess.run(arguments, cwd=ROOT, env=values, check=True, timeout=1800)
    finally:
        if saved is not None:
            restore_frontend_lock(saved)


def save_frontend_lock() -> dict[Path, bytes]:
    directory = ROOT / "code/management/reflex.lock"
    if not directory.is_dir():
        return {}
    return {path: path.read_bytes() for path in directory.iterdir() if path.is_file()}


def restore_frontend_lock(saved: dict[Path, bytes] | None = None) -> None:
    directory = ROOT / "code/management/reflex.lock"
    if saved is not None and directory.is_dir():
        for path in directory.iterdir():
            if path.is_file() and path not in saved:
                path.unlink()
        for path, content in saved.items():
            path.write_bytes(content)
    if not (directory / "bun.lock").is_file():
        return
    subprocess.run(
        [
            "uv",
            "run",
            "--project",
            str(ROOT / "code/tools"),
            "--no-sync",
            "python",
            str(ROOT / "code/tools/scripts/check_publication.py"),
            "frontend",
        ],
        cwd=ROOT,
        env=environment(),
        check=True,
        timeout=30,
    )


def prepare_local() -> None:
    directory = ROOT / "code/.local"
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="prepare-", dir=directory) as temporary:
        for project in ("backend", "management", "tools"):
            path = ROOT / "code" / project
            python = path / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            if not python.is_file():
                version = (path / ".python-version").read_text(encoding="utf-8").strip()
                run("uv", "venv", "--python", version, str(path / ".venv"))
            requirements = Path(temporary) / f"{project}.txt"
            run(
                "uv",
                "export",
                "--locked",
                "--all-groups",
                "--no-emit-project",
                "--quiet",
                "--project",
                str(path),
                "--format",
                "requirements-txt",
                "--output-file",
                str(requirements),
            )
            run("uv", "pip", "sync", "--require-hashes", "--python", str(python), str(requirements))
            if project != "tools":
                run(
                    "uv",
                    "pip",
                    "install",
                    "--no-deps",
                    "--python",
                    str(python),
                    "--editable",
                    str(path),
                )


def prepare() -> None:
    if local_feed_settings(dict(os.environ)):
        prepare_local()
    else:
        for project in ("backend", "management", "tools"):
            arguments = ["uv", "sync", "--locked", "--project", f"code/{project}"]
            if project != "tools":
                arguments.extend(("--group", "dev"))
            run(*arguments)
        run("uv", "sync", "--locked", "--project", "code/e2e")
    run(
        "uv",
        "run",
        "--locked",
        "--project",
        "code/tools",
        "python",
        "code/tools/scripts/verify_terraform.py",
        "prepare",
    )


def collect_editor_diagnostic() -> None:
    from check_publication import check_paths

    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_OS") != "Windows":
        raise RuntimeError("compiler_diagnostic_profile_not_authorized")
    source = ROOT / "code/management/test-results/editor-host.log"
    target = ROOT / "code/tools/test-results/diagnostics/editor-build.log"
    target.unlink(missing_ok=True)
    if source.is_symlink() or not source.is_file() or source.stat().st_size > 262144:
        raise RuntimeError("compiler_diagnostic_source_invalid")
    content = source.read_bytes()
    if b"Creating Production Build failed" not in content:
        raise RuntimeError("compiler_diagnostic_not_failed_build")
    if check_paths([source], ROOT) != 0:
        raise RuntimeError("compiler_diagnostic_private_origin_rejected")
    run(
        "uv",
        "run",
        "--project",
        str(ROOT / "code/tools"),
        "--no-sync",
        "python",
        str(ROOT / "code/tools/scripts/check_secrets.py"),
        str(source),
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    print("compiler_only_diagnostic_retained")


def check() -> None:
    for project in ("backend", "management", "tools", "e2e"):
        run("uv", "lock", "--check", "--offline", "--project", f"code/{project}")
    result = subprocess.run(
        [
            "git",
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
            "--",
            "code",
            "docs",
            "README.md",
            "specs",
            ".github/workflows",
        ],
        cwd=ROOT,
        env=environment(),
        check=True,
        capture_output=True,
        timeout=30,
    )
    files = [
        path
        for path in result.stdout.decode("utf-8").split("\0")
        if path and ((ROOT / path).exists() or (ROOT / path).is_symlink())
    ]
    if not files:
        raise RuntimeError("No source files found; an empty check is not success.")
    pre_commit = (
        "uv",
        "run",
        "--locked",
        "--project",
        "code/tools",
        "pre-commit",
        "run",
        "--config",
        "code/.pre-commit-config.yaml",
        "--files",
    )
    start = 0
    if sys.platform == "win32":
        # Reserve space for uv and its Python launcher under CreateProcess's 32,767 UTF-16 units.
        prefix = len(subprocess.list2cmdline(pre_commit).encode("utf-16-le")) // 2 + 1
        units = prefix
        for index, path in enumerate(files):
            size = 1 + len(subprocess.list2cmdline([path]).encode("utf-16-le")) // 2
            if prefix + size > 32_767:
                raise RuntimeError("A single pre-commit path exceeds the Windows command limit.")
            if index > start and units + size > 30_000:
                run(*pre_commit, *files[start:index])
                start = index
                units = prefix
            units += size
    run(*pre_commit, *files[start:])
    for script in (
        "validate_environment.py",
        "check_terraform_structure.py",
        "check_product_name.py",
    ):
        run(
            "uv",
            "run",
            "--locked",
            "--project",
            "code/tools",
            "python",
            f"code/tools/scripts/{script}",
        )
    run("uv", "run", "--locked", "--project", "code/tools", "pytest", "code/tools/tests", "-q")


def _profile_key(command: str) -> ProfileKey | None:
    if command == "profile":
        return f"local-{uuid4().hex}", 1, "local"
    if os.getenv("GITHUB_ACTIONS") != "true":
        return None
    repository = os.getenv("GITHUB_REPOSITORY")
    workflow, _, ref = os.getenv("GITHUB_WORKFLOW_REF", "").partition("@")
    if not repository or not ref:
        return None
    event = os.getenv("GITHUB_EVENT_NAME")
    identity = os.getenv("GITHUB_WORKFLOW"), os.getenv("GITHUB_JOB"), os.getenv("RUNNER_OS")
    if (
        workflow == f"{repository}/.github/workflows/windows-validation.yml"
        and identity == ("Windows validation", "windows", "Windows")
        and event in ("schedule", "workflow_dispatch")
    ):
        platform = "windows"
    elif (
        workflow == f"{repository}/.github/workflows/ci.yml"
        and identity == ("Foundation CI", "native", "Linux")
        and event in ("pull_request", "merge_group", "push", "workflow_dispatch")
    ):
        platform = "ubuntu"
    else:
        return None

    import management_profile as profile

    try:
        return os.environ["GITHUB_RUN_ID"], int(os.environ["GITHUB_RUN_ATTEMPT"]), platform
    except KeyError, ValueError:
        raise profile.ProfileError("profile_identity_invalid") from None


def _frontend(checkpoint: Path, key: ProfileKey | None) -> None:
    import management_profile as profile

    base = ("uv", "run", "--directory", "code/management", "--locked")
    export: dict[str, str | float | None] = {
        "name": "export",
        "seconds": None,
        "outcome": "not_run",
    }
    if key:
        signals = {"true": True, "false": False}
        snapshot = {
            "run_id": key[0],
            "attempt": key[1],
            "platform": key[2],
            "kind": profile.run_kind(
                signals.get(os.getenv("ALLEGRO_DEPENDENCY_CACHE_HIT", "")),
                signals.get(os.getenv("ALLEGRO_FRONTEND_CACHE_HIT", "")),
            ),
            "outcome": "incomplete",
            "suite_seconds": None,
            "phases": [export],
            "modules": [],
        }
        try:
            checkpoint.with_suffix(".md").unlink(missing_ok=True)
        except OSError:
            raise profile.ProfileError("profile_write_failed") from None
        profile.write_checkpoint(checkpoint, snapshot)
    run(*base, "reflex", "init", "--no-agents")
    if key:
        export["outcome"] = "incomplete"
        profile.write_checkpoint(checkpoint, snapshot)
    start = monotonic()
    try:
        run(*base, "reflex", "export", "--frontend-only", "--no-zip")
    except BaseException as error:
        if key:
            outcome = "failed" if isinstance(error, Exception) else "incomplete"
            if isinstance(error, subprocess.TimeoutExpired):
                outcome = "timeout"
            export.update(seconds=monotonic() - start, outcome=outcome)
            try:
                profile.write_checkpoint(checkpoint, snapshot)
            except profile.ProfileError:
                print("profile_checkpoint_failed", file=sys.stderr)
        raise
    if key:
        export.update(seconds=monotonic() - start, outcome="passed")
        profile.write_checkpoint(checkpoint, snapshot)
    run(*base, "playwright", "install", "chromium")


def _native(command: str) -> None:
    import management_profile as profile

    key = _profile_key(command)
    path = ROOT / "code/management/test-results/management-profile-v1.json"
    elapsed = None
    try:
        if command != "test":
            _frontend(path, key)
            if command == "frontend":
                return
        if key:
            initial = profile.read_profile(path, expected=key)
            if (
                initial["outcome"] != "incomplete"
                or initial["modules"]
                or initial["suite_seconds"] is not None
                or initial["phases"][0]["outcome"] != "passed"
            ):
                raise profile.ProfileError("profile_mismatch")
        args = ("--locked", "python", "-m", "pytest", "-q", "--tb=short")
        run("uv", "run", "--directory", "code/backend", *args)
        management = ("uv", "run", "--directory", "code/management", *args)
        if not key:
            run(*management)
            return
        start = monotonic()
        try:
            run(*management, profile_key=key)
        finally:
            elapsed = monotonic() - start
    except profile.ProfileError:
        raise
    except BaseException:
        if key:
            try:
                partial = profile.read_profile(path, expected=key)
                partial["suite_seconds"] = elapsed
                if partial["outcome"] == "passed":
                    partial["outcome"] = "failed"
                profile.publish(path, partial, os.getenv("GITHUB_STEP_SUMMARY"))
            except profile.ProfileError:
                print("profile_publication_failed", file=sys.stderr)
        raise
    final = profile.read_profile(path, expected=key)
    if final["phases"] != initial["phases"] or final["kind"] != initial["kind"]:
        raise profile.ProfileError("profile_mismatch")
    final["suite_seconds"] = elapsed
    profile.publish(path, final, os.getenv("GITHUB_STEP_SUMMARY"))
    if final["outcome"] != "passed":
        raise profile.ProfileError("profile_not_passed")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=("prepare", "check", "frontend", "test", "profile", "e2e", "quick", "diagnostics"),
    )
    arguments = parser.parse_args()
    if arguments.command == "prepare":
        prepare()
    elif arguments.command == "quick":
        # Fast tier only: unit and contract tests; the full tier (`test`) stays the required gate.
        for project in ("backend", "management"):
            run(
                "uv",
                "run",
                "--directory",
                f"code/{project}",
                "--locked",
                "python",
                "-m",
                "pytest",
                "-q",
                "-m",
                "quick",
            )
    elif arguments.command == "diagnostics":
        collect_editor_diagnostic()
    elif arguments.command == "e2e":
        run(
            "uv",
            "run",
            "--directory",
            "code/e2e",
            "--locked",
            "python",
            "-m",
            "pytest",
            "-q",
            "--tb=short",
        )
    elif arguments.command in ("frontend", "test", "profile"):
        _native(arguments.command)
    else:
        check()


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        if sys.argv[1:] not in (["test"], ["frontend"], ["profile"]):
            raise
        raise SystemExit(error.returncode) from None
