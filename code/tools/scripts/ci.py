"""The commands CI and developers run: prepare, check, frontend, test, quick and diagnostics.

Each command runs its child processes in order and stops at the first failure with a non-zero exit.
`prepare` builds the three locked environments, `check` runs lint, types, module reachability,
Terraform, secret and publication checks and the tools tests, `test` runs every suite and `quick`
runs only the fast tier. Local mirror settings come from the ignored `code/.local/` files; CI uses
public indexes.
"""

import argparse
import hashlib
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[3]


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


def run(*arguments: str) -> None:
    values = environment()
    if arguments[:2] in (("uv", "export"), ("uv", "lock")):
        values["UV_DEFAULT_INDEX"] = "https://pypi.org/simple"
    subprocess.run(arguments, cwd=ROOT, env=values, check=True, timeout=1800)


def checkout_root() -> Path:
    # Management tests load the copy of smoke.py in a sibling disposable project.
    if ROOT.parent.name == ".local" and ROOT.parent.parent.name == "code":
        return ROOT.parents[2]
    return ROOT


def project_python(project: str) -> Path:
    venv = checkout_root() / "code" / project / ".venv"
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def project_environment(work: Path, project: str) -> dict[str, str]:
    values = environment()
    venv = project_python(project).parent.parent
    directory = work / "code" / project
    values.update(
        UV_PROJECT_ENVIRONMENT=str(venv),
        UV_NO_SYNC="1",
        PATH=str(project_python(project).parent) + os.pathsep + values.get("PATH", ""),
        PYTHONPATH=str(directory / "src" if project == "backend" else directory),
        REFLEX_WEB_WORKDIR=str(directory / ".web"),
        REFLEX_STATES_WORKDIR=str(directory / ".states"),
    )
    return values


def check_entry(path: Path) -> None:
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or (
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise ValueError
    if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
        raise ValueError


def lock_snapshot(root: Path) -> dict[str, bytes]:
    directory = root / "code/management/reflex.lock"
    for path in (root / "code", directory.parent, directory):
        check_entry(path)
    result = {}
    for path in directory.iterdir():
        check_entry(path)
        result[path.name] = hashlib.sha256(path.read_bytes()).digest()
    return result


def copy_inputs(work: Path, locks: dict[str, bytes]) -> None:
    # Select paths with Git's ignore rules, but copy current bytes, not HEAD or the index.
    listing = subprocess.run(
        [
            "git",
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
            "--",
            "code/management",
            "code/contracts",
            "code/tools/scripts",
            "code/backend",
        ],
        cwd=checkout_root(),
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout
    if not listing.endswith(b"\0"):
        raise ValueError
    # An outer Reflex run may have switched from Bun to npm in its disposable project.
    lock = Path("code/management/reflex.lock")
    inputs = [Path(os.fsdecode(name)) for name in listing[:-1].split(b"\0")]
    inputs = [path for path in inputs if not path.is_relative_to(lock)]
    inputs.extend(lock / name for name in locks)
    for relative in inputs:
        source = ROOT / relative
        if not source.exists() and not source.is_symlink():
            continue  # Tracked file deleted in the working tree.
        for path in relative.parents:
            check_entry(ROOT / path)
        check_entry(source)
        target = work / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)


@contextmanager
def management_workspace() -> Iterator[Path]:
    """Give every lock writer its own project. Never restore or remove original files."""
    local = checkout_root() / "code/.local"
    try:
        check_entry(local.parent)
        local.mkdir(exist_ok=True)
        check_entry(local)
        subprocess.run(
            ["git", "check-ignore", "-q", "code/.local/"],
            cwd=checkout_root(),
            capture_output=True,
            check=True,
            timeout=30,
        )
        before = lock_snapshot(ROOT)
        temporary = tempfile.TemporaryDirectory(dir=local, prefix="g")
    except OSError, ValueError, subprocess.SubprocessError:
        raise RuntimeError("frontend_workspace_invalid") from None
    try:
        with temporary as directory:
            work = Path(directory).resolve()
            try:
                copy_inputs(work, before)
                if lock_snapshot(work) != before:
                    raise ValueError
            except OSError, ValueError, subprocess.SubprocessError:
                raise RuntimeError("frontend_workspace_invalid") from None
            yield work
    finally:
        try:
            unchanged = lock_snapshot(ROOT) == before
        except OSError, ValueError:
            unchanged = False
        if not unchanged:
            raise RuntimeError("frontend_lock_conflict") from None


def management(*commands: tuple[str, ...], ui_url: str | None = None, timeout: int = 1800) -> None:
    import psutil
    from smoke import stop

    run("uv", "lock", "--check", "--offline", "--project", "code/management")
    with management_workspace() as work:
        values = project_environment(work, "management")
        if ui_url is not None:
            values["CALLER_UI_URL"] = ui_url
        for command in commands:
            log = work / "process.log"
            with log.open("w", encoding="utf-8") as output:
                process = psutil.Popen(
                    [str(project_python("management")), *command],
                    cwd=work / "code/management",
                    env=values,
                    stdin=subprocess.DEVNULL,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                )
                try:
                    # The management suite alone takes about 15 minutes on the Windows runner.
                    result = process.wait(timeout=timeout)
                except BaseException:
                    stop([process])
                    raise
            if result:
                phase = command[1] if command[0] == "-m" else "initialization"
                raise RuntimeError(f"management_{phase}_failed:{build_failure_category(log)}")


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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=("prepare", "check", "frontend", "test", "e2e", "quick", "diagnostics")
    )
    arguments = parser.parse_args()
    if arguments.command == "prepare":
        prepare()
    elif arguments.command in ("quick", "test"):
        # Fast tier only: unit and contract tests; the full tier (`test`) stays the required gate.
        quick = arguments.command == "quick"
        options = ("-m", "quick") if quick else ("--tb=short",)
        tests = ("pytest", "-q", *options)
        run("uv", "run", "--directory", "code/backend", "--locked", "python", "-m", *tests)
        # Quick tests need the PostCSS skeleton but never install packages or export a UI.
        init = (
            (
                "-c",
                "from reflex.utils.frontend_skeleton import initialize_web_directory; "
                "initialize_web_directory()",
            )
            if quick
            else ("-m", "reflex", "init", "--no-agents")
        )
        management(init, ("-m", *tests))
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
    elif arguments.command == "frontend":
        management(
            ("-m", "reflex", "init", "--no-agents"),
            ("-m", "reflex", "export", "--frontend-only", "--no-zip"),
            ("-m", "playwright", "install", "chromium"),
        )
    else:
        check()


if __name__ == "__main__":
    main()
