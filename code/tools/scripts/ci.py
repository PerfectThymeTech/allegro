"""The commands CI and developers run, plus explicit local management profiling.

Each command runs its child processes in order and stops at the first failure with a non-zero exit.
`prepare` builds the three locked environments, `check` runs lint, types, module reachability,
Terraform, secret and publication checks and the tools tests, `check-specs` runs only the part of
them that reads specs/, `test` runs every suite and `quick` runs only the fast tier. Local mirror
settings come from the ignored `code/.local/` files; CI uses public indexes.
"""

import argparse
import ast
import hashlib
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import tomllib
import warnings
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path
from threading import Thread
from typing import TYPE_CHECKING, BinaryIO
from urllib.parse import urlsplit
from uuid import uuid4

if TYPE_CHECKING:
    import psutil

ROOT = Path(__file__).resolve().parents[3]
# The tooling tests that read specs/. test_ci_policy.py fails if one is missing here.
SPECS_TESTS = (
    "code/tools/tests/test_application_settings_contract.py",
    "code/tools/tests/test_check_terraform_structure.py",
)
BUILD_FAILED = b"Creating Production Build failed"
PHASES = {
    "initialization": "initializing",
    "compilation": "compiling",
    "client_bundle": "building client environment",
    "server_bundle": "building ssr environment",
    "prerender": "prerender",
}
NODE_ERRORS = (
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
)


class ChildOutput:
    """Drain pipes without spooling. Only fixed classifications leave the reader."""

    def __init__(self, marker: bytes = b""):
        self.marker = marker
        self.marker_seen = self.failed_build = self.complete = False
        self.tail = self.pending = b""
        self.oversized = False
        self.size = 0
        self.rows: deque[dict[str, str]] = deque(maxlen=64)
        self.failures: list[dict[str, str | int]] = []

    def drain(self, stream: BinaryIO) -> None:
        with stream:
            while chunk := stream.read1(8192):
                self.feed(chunk)
        self.complete = True

    def feed(self, chunk: bytes) -> None:
        self.size += len(chunk)
        window = self.tail[-max(len(self.marker), len(BUILD_FAILED)) :] + chunk
        self.failed_build |= BUILD_FAILED in window
        self.marker_seen |= bool(self.marker) and self.marker in window
        self.tail = (self.tail + chunk)[-65536:]
        while chunk:
            part, newline, chunk = chunk.partition(b"\n")
            self.oversized |= len(self.pending) + len(part) > 8192
            if not self.oversized:
                self.pending += part
            if newline:
                if not self.oversized and self.pending.startswith(b"{"):
                    self.record(self.pending)
                self.pending = b""
                self.oversized = False

    def record(self, line: bytes) -> None:
        try:
            row = json.loads(line)
        except ValueError, RecursionError:
            return
        if not isinstance(row, dict):
            return
        if set(row) == {"pytest_failure"} and len(self.failures) < 8:
            failure = row["pytest_failure"]
            if isinstance(failure, dict) and failure.get("outcome") == "failed":
                self.failures.append(failure)
            return
        if row.get("outcome") not in ("success", "failure"):
            return
        if row.get("event") not in (
            "test.admission",
            "test.relay",
            "test.work",
            "test.session",
            "test.cleanup",
            "test.alert",
            "test.latency",
            "test.admission.failure",
            "test.live.failure",
            "test.model.failure",
            "test.relay.failure",
            "test.work.failure",
            "test.session.failure",
        ):
            return
        safe = {"event": row["event"], "outcome": row["outcome"]}
        if row.get("reason_code") in (
            "denied",
            "unavailable",
            "deadline",
            "cleanup_pending",
            "protocol_error",
            "invalid_input",
            "quota",
            "stopped",
            "completed",
            "failed",
            "revoked",
        ):
            safe["reason_code"] = row["reason_code"]
        self.rows.append(safe)

    def events(self) -> list[dict[str, str]]:
        return list(self.rows.copy())

    def check_privacy(self) -> None:
        if self.marker_seen:
            raise RuntimeError("editor_private_marker_detected")


def log_tail(log: Path | ChildOutput) -> tuple[int, bytes]:
    if isinstance(log, ChildOutput):
        return log.size, log.tail
    with log.open("rb") as source:
        size = source.seek(0, os.SEEK_END)
        source.seek(max(0, size - 65536))
        return size, source.read(65536)


def build_failure_metadata(log: Path | ChildOutput) -> dict[str, int | str | bool]:
    size, data = log_tail(log)
    diagnostic = re.sub(
        r"\x1b\[[0-?]*[ -/]*[@-~]", "", data.decode("utf-8", errors="replace").lower()
    )
    phase = "before_initialization"
    for label, marker in PHASES.items():
        if marker in diagnostic:
            phase = label
    node_error = "none"
    for code in NODE_ERRORS:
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


def build_failure_category(log: Path | ChildOutput) -> str:
    try:
        diagnostic = log_tail(log)[1].decode("utf-8", errors="replace").lower()
    except OSError:
        return "diagnostic_unavailable"
    diagnostic = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", diagnostic)
    # Reflex wraps its console output, so its messages can span lines.
    joined = " ".join(diagnostic.split())
    if "failed to download bun" in joined:
        status = re.search(r"(?:(?:client|server) error '|returned error: )([1-5]\d\d)\b", joined)
        return "bun_download_failed:" + (f"http_{status[1]}" if status else "no_http_status")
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
    values.pop("ALLEGRO_MANAGEMENT_PROFILE", None)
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
    # Management tests load smoke.py from the outer disposable project.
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
            "code/infra/terraform/modules/monitoring/main.tf",  # Read by alert_query.py.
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
        # A killed outer pytest cannot run the inner workspace's finalizer.
        parent = local if ROOT == checkout_root() else ROOT
        temporary = tempfile.TemporaryDirectory(dir=parent, prefix="g")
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


class WindowsJob:
    """Assign the suspended primary thread's process before any child code runs."""

    def __init__(self):
        import ctypes
        from ctypes.wintypes import HANDLE

        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        for function in ("CreateJobObjectW", "OpenProcess", "OpenThread"):
            getattr(self.kernel, function).restype = HANDLE
        self.handle = HANDLE(self.kernel.CreateJobObjectW(None, None))
        if not self.handle:
            raise RuntimeError("process_ownership_failed")

    def attach(self, process: psutil.Popen) -> None:
        from ctypes.wintypes import HANDLE

        # PROCESS_SET_QUOTA | PROCESS_TERMINATE, then THREAD_SUSPEND_RESUME.
        target = HANDLE(self.kernel.OpenProcess(0x0101, False, process.pid))
        try:
            if not target or not self.kernel.AssignProcessToJobObject(self.handle, target):
                raise RuntimeError("process_ownership_failed")
            (primary,) = process.threads()
            thread = HANDLE(self.kernel.OpenThread(0x0002, False, primary.id))
            try:
                if not thread or self.kernel.ResumeThread(thread) != 1:
                    raise RuntimeError("process_ownership_failed")
            finally:
                if thread:
                    self.kernel.CloseHandle(thread)
        finally:
            if target:
                self.kernel.CloseHandle(target)

    def terminate(self) -> None:
        import ctypes
        from ctypes.wintypes import DWORD

        class Accounting(ctypes.Structure):
            _fields_ = [
                ("times", ctypes.c_int64 * 4),
                ("page_faults", DWORD),
                ("total", DWORD),
                ("active", DWORD),
                ("terminated", DWORD),
            ]

        info = Accounting()
        deadline = time.monotonic() + 5
        if not self.kernel.TerminateJobObject(self.handle, 1):
            raise RuntimeError("process_cleanup_failed")
        while self.kernel.QueryInformationJobObject(
            self.handle, 1, ctypes.byref(info), ctypes.sizeof(info), None
        ):
            if not info.active:
                return
            if time.monotonic() >= deadline:
                break
            time.sleep(0.02)
        raise RuntimeError("process_cleanup_failed")


def terminate_group(process: psutil.Popen, *, session: bool) -> None:
    import psutil

    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass  # The leader's group may be gone while nested groups are still running.
    process.wait(timeout=5)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        groups = set()
        # Orphan zombies can remain until init reaps them; they own no resources.
        for member in psutil.process_iter():
            try:
                group = os.getpgid(member.pid)
                owner = os.getsid(member.pid) if session else group
                if owner == process.pid and member.status() != psutil.STATUS_ZOMBIE:
                    groups.add(group)
            except ProcessLookupError, psutil.NoSuchProcess:
                continue
        if not groups:
            return
        for group in groups:
            try:
                os.killpg(group, signal.SIGKILL)
            except ProcessLookupError:
                continue
        time.sleep(0.02)
    raise RuntimeError("process_cleanup_failed")


@contextmanager
def owned_process(
    command: list[str], *, cwd: Path, env: dict[str, str], marker: bytes = b""
) -> Iterator[tuple[psutil.Popen, ChildOutput]]:
    import psutil

    output = ChildOutput(marker)
    job = WindowsJob() if os.name == "nt" else None
    # Each inner host can stop its own group without escaping the outer command's session.
    session = job is None and ROOT == checkout_root()
    try:
        process = psutil.Popen(
            command,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=session,
            process_group=0 if job is None and not session else None,
            creationflags=0x00000004 if job else 0,  # CREATE_SUSPENDED
        )
        reader = Thread(target=output.drain, args=(process.stdout,), daemon=True)
        try:
            if job:
                job.attach(process)
            reader.start()
            yield process, output
        finally:
            try:
                if job:
                    job.terminate()
                else:
                    terminate_group(process, session=session)
            finally:
                if process.poll() is None:
                    try:
                        process.kill()
                    except ProcessLookupError, psutil.NoSuchProcess:
                        pass  # Job termination can finish between the poll and the kill.
                process.wait(timeout=5)
                if reader.ident is None:
                    process.stdout.close()
                else:
                    reader.join(timeout=5)
                    if not output.complete:
                        raise RuntimeError("process_output_incomplete")
                    output.check_privacy()
    finally:
        if job:
            job.kernel.CloseHandle(job.handle)


def indexed_tests(path: str) -> set[str]:
    """Resolve a bounded, regular stage-zero blob without trusting the generated copy."""

    def read(*args: str) -> bytes:
        return subprocess.run(
            ["git", *args],
            cwd=checkout_root(),
            capture_output=True,
            timeout=5,
            check=True,
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"},
        ).stdout

    try:
        entry = read(
            "ls-files",
            "-z",
            "--format=%(objectmode) %(objectname) %(objectsize) %(stage) %(path)",
            "--",
            path,
        )
        mode, oid, size, stage, name = entry.split(b" ", 4)
        if (
            mode not in (b"100644", b"100755")
            or stage != b"0"
            or name != path.encode() + b"\0"
            or not 0 < int(size) <= 1024 * 1024
        ):
            return set()
        source = read("cat-file", "blob", oid.decode("ascii"))
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            tree = ast.parse(source.decode("utf-8"))
    except OSError, subprocess.SubprocessError, SyntaxError, ValueError, RecursionError, Warning:
        return set()
    return {
        node.name
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }


def pytest_summary(output: ChildOutput) -> str:
    """Rebuild each row from tracked test definitions, not untrusted subprocess text."""
    rows = []
    definitions = {}
    for failure in output.failures:
        path = failure.get("path")
        function = failure.get("function")
        if (
            not isinstance(path, str)
            or len(path) > 200
            or not re.fullmatch(r"code/management/tests/(?:[a-z0-9_]+/)*test_[a-z0-9_]+\.py", path)
            or not isinstance(function, str)
            or not re.fullmatch(r"test_[a-zA-Z0-9_]{1,120}", function)
        ):
            continue
        if path not in definitions:
            definitions[path] = indexed_tests(path)
        if function not in definitions[path]:
            continue
        safe: dict[str, str | int] = {"path": path, "function": function, "outcome": "failed"}
        if failure.get("exception") in (
            "AssertionError",
            "ValueError",
            "RuntimeError",
            "TypeError",
            "TimeoutError",
            "KeyError",
            "IndexError",
            "AttributeError",
            "OSError",
            "Failed",
        ):
            safe["exception"] = failure["exception"]
        line = failure.get("line")
        if type(line) is int and 1 <= line <= 99999:
            safe["line"] = line
        rows.append(safe)
    return json.dumps(rows, separators=(",", ":")) if rows else "unclassified"


@contextmanager
def _record_phase(snapshot: dict, project: Path, command: tuple[str, ...]) -> Iterator[None]:
    """Exchange only a validated v1 checkpoint before the disposable project is removed."""
    import management_profile as profile
    import psutil

    export = snapshot["phases"][0]
    testing = command[:2] == ("-m", "pytest")
    if testing:
        child = project / "test-results/management-profile-v1.json"
        _check_profile_path(child)
        profile.write_checkpoint(child, snapshot)
    elif command[:3] == ("-m", "reflex", "export"):
        export["outcome"] = "incomplete"
    else:
        yield
        return
    start = time.monotonic()
    try:
        yield
    finally:
        error = sys.exception()
        elapsed = time.monotonic() - start
        if testing:
            snapshot["suite_seconds"] = elapsed
            try:
                _check_profile_path(child)
                current = profile.read_profile(child, expected=(snapshot["run_id"], 1, "local"))
                if current["phases"] != [export] or current["kind"] != snapshot["kind"]:
                    raise profile.ProfileError("profile_mismatch")
                snapshot.update(modules=current["modules"], outcome=current["outcome"])
            except profile.ProfileError:
                if error is None:
                    raise
                print("profile_checkpoint_failed", file=sys.stderr)
        else:
            outcome = "passed" if error is None else "failed"
            if isinstance(error, (subprocess.TimeoutExpired, TimeoutError, psutil.TimeoutExpired)):
                outcome = "timeout"
            export.update(seconds=elapsed, outcome=outcome)


def _check_profile_path(path: Path) -> None:
    import management_profile as profile

    try:
        for entry in (path.parents[2], path.parents[1], path.parent, path):
            if entry.exists() or entry.is_symlink() or entry.is_junction():
                check_entry(entry)
                if entry.is_dir() == (entry == path):
                    raise ValueError
    except OSError, ValueError:
        raise profile.ProfileError("profile_path_invalid") from None


def management(
    *commands: tuple[str, ...],
    ui_url: str | None = None,
    timeout: int = 1800,
    snapshot: dict | None = None,
) -> None:
    run("uv", "lock", "--check", "--offline", "--project", "code/management")
    with management_workspace() as work:
        values = project_environment(work, "management")
        if ui_url is not None:
            values["CALLER_UI_URL"] = ui_url
        for command in commands:
            env = values
            if command[:2] == ("-m", "pytest"):
                env = {
                    **values,
                    "PYTHONPATH": values["PYTHONPATH"] + os.pathsep + str(Path(__file__).parent),
                    "PYTEST_ADDOPTS": values.get("PYTEST_ADDOPTS", "")
                    + " -p no:cacheprovider -p pytest_summary",
                }
                if snapshot is not None:
                    env["ALLEGRO_MANAGEMENT_PROFILE"] = snapshot["run_id"] + ":1:local"
                    command = (*command, "--output=test-results/playwright")
            project = work / "code/management"
            with (
                _record_phase(snapshot, project, command) if snapshot is not None else nullcontext()
            ):
                with owned_process(
                    [str(project_python("management")), *command], cwd=project, env=env
                ) as (process, log):
                    result = process.wait(timeout=timeout)
                if result:
                    phase = command[1] if command[0] == "-m" else "initialization"
                    if phase == "pytest":
                        raise SystemExit(f"management_pytest_failed:{pytest_summary(log)}")
                    category = build_failure_category(log)
                    if category == "unclassified":
                        metadata = json.dumps(build_failure_metadata(log), separators=(",", ":"))
                        category += f":{metadata}"
                    raise RuntimeError(f"management_{phase}_failed:{category}")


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


def editor_profile() -> str | None:
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_OS") != "Windows":
        return None
    run_id = os.environ.get("GITHUB_RUN_ID", "")
    attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    if not all(re.fullmatch(r"[1-9][0-9]{0,19}", part) for part in (run_id, attempt)):
        return None
    return f"{run_id}-{attempt}"


def editor_paths() -> tuple[Path, Path]:
    directory = checkout_root()
    for part in ("code", "tools", "test-results", "diagnostics"):
        directory /= part
        directory.mkdir(exist_ok=True)
        check_entry(directory)
    return directory.parent / "editor-build.json", directory / "editor-build.log"


def clear_editor_diagnostic() -> None:
    if editor_profile():
        for path in editor_paths():
            path.unlink(missing_ok=True)


def save_editor_diagnostic(output: ChildOutput) -> None:
    profile = editor_profile()
    if profile and output.failed_build:
        source, _ = editor_paths()
        record = {
            "run": profile,
            "marker": BUILD_FAILED.decode(),
            **build_failure_metadata(output),
        }
        with tempfile.TemporaryDirectory(dir=source.parent) as directory:
            temporary = Path(directory) / "record"
            temporary.write_bytes(json.dumps(record).encode())
            os.replace(temporary, source)


def collect_editor_diagnostic() -> None:
    from check_publication import check_paths

    profile = editor_profile()
    if not profile:
        raise RuntimeError("compiler_diagnostic_profile_not_authorized")
    try:
        source, target = editor_paths()
        target.unlink(missing_ok=True)
        check_entry(source)
        if not source.is_file() or source.stat().st_size > 262144:
            raise ValueError
        with source.open("rb") as stream:
            content = stream.read(262145)
        if len(content) > 262144:
            raise ValueError
        record = json.loads(content)
        if not isinstance(record, dict) or record.get("run") != profile:
            raise ValueError
    except OSError, ValueError, RecursionError:
        raise RuntimeError("compiler_diagnostic_source_invalid") from None
    if record.get("marker") != BUILD_FAILED.decode():
        raise RuntimeError("compiler_diagnostic_not_failed_build")
    if check_paths([source], ROOT) != 0:
        raise RuntimeError("compiler_diagnostic_private_origin_rejected")
    flags = ("utf16_marker", "python_traceback", "replacement_characters")
    if (
        set(record) != {"run", "marker", "phase", "node_error", "log_bytes", *flags}
        or record["phase"] not in ("before_initialization", *PHASES)
        or record["node_error"] not in ("none", *NODE_ERRORS)
        or type(record["log_bytes"]) is not int
        or not 0 < record["log_bytes"] <= 16777216
        or not all(type(record[key]) is bool for key in flags)
        or json.dumps(record).encode() != content
    ):
        raise RuntimeError("compiler_diagnostic_source_invalid")
    run(
        sys.executable,
        str(ROOT / "code/tools/scripts/check_secrets.py"),
        str(source),
    )
    if source.read_bytes() != content:
        raise RuntimeError("compiler_diagnostic_source_invalid")
    with target.open("xb") as stream:
        stream.write(content)
    source.unlink()
    print("compiler_only_diagnostic_retained")


def _pre_commit(*paths: str) -> None:
    result = subprocess.run(
        [
            "git",
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
            "--",
            *paths,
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


def check() -> None:
    for project in ("backend", "management", "tools", "e2e"):
        run("uv", "lock", "--check", "--offline", "--project", f"code/{project}")
    _pre_commit("code", "docs", "README.md", "specs", ".github/workflows")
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


def check_specs() -> None:
    """Run the part of `check` that reads specs/, for a pull request that changes nothing else."""
    _pre_commit("specs")
    run("uv", "run", "--locked", "--project", "code/tools", "pytest", *SPECS_TESTS, "-q")


def _profile_key(command: str) -> tuple[str, int, str] | None:
    """Recognize validation identities for compatibility, never as recording consent."""
    if command not in ("frontend", "test") or os.getenv("GITHUB_ACTIONS") != "true":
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


def _frontend(snapshot: dict | None = None) -> None:
    management(
        ("-m", "reflex", "init", "--no-agents"),
        ("-m", "reflex", "export", "--frontend-only", "--no-zip"),
        ("-m", "playwright", "install", "chromium"),
        snapshot=snapshot,
    )


def _browser_half(number: int) -> tuple[str, ...]:
    """The browser test files of the first or the second half, for two jobs side by side.

    The size of a file stands in for its duration, so a new file needs no entry here.
    """
    project = ROOT / "code/management"
    halves: tuple[list[Path], list[Path]] = ([], [])
    files = project.glob("tests/browser/test_*.py")
    for path in sorted(files, key=lambda path: (-path.stat().st_size, path.name)):
        min(halves, key=lambda half: sum(item.stat().st_size for item in half)).append(path)
    return tuple(path.relative_to(project).as_posix() for path in halves[number - 1])


def _tests(*, quick: bool, snapshot: dict | None = None, only: str | None = None) -> None:
    clear_editor_diagnostic()
    options = ("-m", "quick") if quick else ("--tb=short",)
    tests = ("pytest", "-q", *options)
    if only in (None, "backend"):
        run("uv", "run", "--directory", "code/backend", "--locked", "python", "-m", *tests)
    if only == "backend":
        return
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
    part: tuple[str, ...] = ()
    if only == "management-core":
        part = ("-m", "not browser")
    elif only is not None and only.startswith("management-browser"):
        part = ("-m", "browser")
        if only != "management-browser":
            part += _browser_half(int(only[-1]))
    management(init, ("-m", *tests, *part), snapshot=snapshot)


def _local_profile() -> None:
    import management_profile as profile

    if any(os.getenv(key, "").lower() in ("true", "1") for key in ("CI", "GITHUB_ACTIONS")):
        raise profile.ProfileError("profile_local_only")
    path = ROOT / "code/management/test-results/management-profile-v1.json"
    markdown = path.with_suffix(".md")
    _check_profile_path(path)
    _check_profile_path(markdown)
    signals = {"true": True, "false": False}
    snapshot = {
        "run_id": f"local-{uuid4().hex}",
        "attempt": 1,
        "platform": "local",
        "kind": profile.run_kind(
            signals.get(os.getenv("ALLEGRO_DEPENDENCY_CACHE_HIT", "")),
            signals.get(os.getenv("ALLEGRO_FRONTEND_CACHE_HIT", "")),
        ),
        "outcome": "incomplete",
        "suite_seconds": None,
        "phases": [{"name": "export", "seconds": None, "outcome": "not_run"}],
        "modules": [],
    }
    profile.publish(path, snapshot, None)

    def output_state() -> tuple[bytes, bytes]:
        _check_profile_path(path)
        _check_profile_path(markdown)
        try:
            return path.read_bytes(), markdown.read_bytes()
        except OSError:
            raise profile.ProfileError("profile_output_conflict") from None

    initial = output_state()
    try:
        _frontend(snapshot)
        _tests(quick=False, snapshot=snapshot)
    finally:
        primary = sys.exception()
        if primary and snapshot["outcome"] == "passed":
            snapshot["outcome"] = "failed"
        try:
            if output_state() != initial:
                raise profile.ProfileError("profile_output_conflict")
            profile.publish(path, snapshot, None)
        except profile.ProfileError:
            if primary is None:
                raise
            print("profile_publication_failed", file=sys.stderr)
    if snapshot["outcome"] != "passed":
        raise profile.ProfileError("profile_not_passed")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=(
            "prepare",
            "check",
            "check-specs",
            "frontend",
            "test",
            "profile",
            "e2e",
            "quick",
            "diagnostics",
        ),
    )
    parser.add_argument(
        "--only",
        choices=(
            "backend",
            "management",
            "management-core",
            "management-browser",
            "management-browser-1",
            "management-browser-2",
        ),
        help="run one suite of the test command, or the management suite without its browser "
        "tests, with only them, or with one half of them",
    )
    arguments = parser.parse_args()
    if arguments.only and arguments.command != "test":
        parser.error("--only applies to the test command")
    if arguments.command == "prepare":
        prepare()
    elif arguments.command in ("quick", "test"):
        _tests(quick=arguments.command == "quick", only=arguments.only)
    elif arguments.command == "profile":
        _local_profile()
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
        _frontend()
    elif arguments.command == "check-specs":
        check_specs()
    else:
        check()


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        if sys.argv[1:] != ["profile"]:
            raise
        raise SystemExit(error.returncode) from None
