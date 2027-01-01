"""Validates every Markdown document and renders every Mermaid diagram.

Checks that each document has one title, that every local link and heading fragment resolves, and
that each Mermaid block actually renders in a prepared Chromium through the pinned Mermaid CLI.
Prints progress and a final summary, with optional timings. A broken link, fragment or diagram
exits non-zero. It reads `docs/`, `specs/`, `code/contracts/` and the root README. Specs are
history: a link from one to something outside `specs/` that is gone is only printed.
"""

import argparse
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from contextlib import ExitStack, contextmanager, nullcontext
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from urllib.parse import unquote, urlsplit

import psutil
from ci import ROOT, WindowsJob, build_failure_category, environment, log_tail
from markdown_it import MarkdownIt
from smoke import stop

CLI_VERSION = "12.0.0"
POLL_MS = 10
PROCESS_CLEANUP = "renderer_process_cleanup_failed"
PROFILE_CLEANUP = "renderer_profile_cleanup_failed"


def diagnostics_enabled() -> bool:
    return os.environ.get("MERMAID_DIAGNOSTICS") == "1"


def diagnostic_json(value: object) -> str:
    # Legacy Actions commands can occur mid-line, even inside a JSON string.
    return json.dumps(value).replace("##[", r"\u0023\u0023[")


@dataclass(frozen=True)
class DiagramLocation:
    path: Path
    line: int
    index: int

    def fields(self) -> dict[str, str | int]:
        return {
            "document": self.path.as_posix(),
            "line": self.line,
            "diagram_index": self.index,
        }


@dataclass(frozen=True)
class Diagram:
    location: DiagramLocation
    source: str


class RendererError(RuntimeError):
    """A fixed renderer diagnostic safe to include in timing events."""

    def __init__(self, category: str):
        self.category = category
        super().__init__(category)


class DocumentError(ValueError):
    def __init__(
        self, category: str, document: Path | None = None, location: DiagramLocation | None = None
    ):
        self.category = category
        self.document = document
        self.location = location
        detail = ": " + diagnostic_json(document.as_posix())[1:-1] if document else ""
        if location:
            detail += f":{location.line}"
        super().__init__(category + detail)


@dataclass
class Timings:
    started: int
    enabled: bool = field(default_factory=diagnostics_enabled)
    current_diagram: DiagramLocation | None = None
    failure_context: dict[str, str | int] | None = None

    def failure_details(self, error: BaseException, phase: str) -> dict[str, str | int]:
        fields: dict[str, str | int] = {}
        if isinstance(error, DocumentError | RendererError):
            category = error.category
        elif isinstance(error, KeyboardInterrupt | SystemExit):
            category = (
                "diagram_renderer_cancelled" if self.current_diagram else "validation_cancelled"
            )
        elif self.current_diagram:
            category = "diagram_renderer_failed:unclassified"
        else:
            category = f"{phase}_failed"
        fields["category"] = category
        if self.current_diagram:
            fields.update(self.current_diagram.fields())
        elif isinstance(error, DocumentError):
            if error.location:
                fields.update(error.location.fields())
            elif error.document:
                fields["document"] = error.document.as_posix()
        return fields

    @contextmanager
    def phase(self, name: str, location: DiagramLocation | None = None):
        if not self.enabled:
            yield
            return
        start = self.started if name == "total" else time.monotonic_ns()
        failure = None
        try:
            yield
        except BaseException as error:
            failure = error
            raise
        finally:
            self.report(name, start, time.monotonic_ns(), location, failure)

    def report(
        self,
        name: str,
        start: int | None,
        end: int | None,
        location: DiagramLocation | None,
        failure: BaseException | None,
    ) -> None:
        elapsed = None if start is None or end is None else (end - start) / 1_000_000
        event = {
            "event": "documentation_timing",
            "run": self.started,
            "phase": name,
            "elapsed_ms": elapsed,
            "outcome": "unavailable" if elapsed is None else "passed",
        }
        if location:
            event.update(location.fields())
        if name == "browser_startup":
            event["poll_ms"] = POLL_MS
        if failure is not None:
            if self.failure_context is None:
                self.failure_context = self.failure_details(failure, name)
            event.update(outcome="failed", category=self.failure_context["category"])
        print(diagnostic_json(event), flush=True)
        if name == "total" and self.failure_context is not None:
            terminal: dict[str, object] = {"event": "documentation_failed", **self.failure_context}
            notes = getattr(failure, "__notes__", ())
            cleanup = [code for code in (PROCESS_CLEANUP, PROFILE_CLEANUP) if code in notes]
            if cleanup:
                terminal["cleanup_failures"] = cleanup
            print(diagnostic_json(terminal), flush=True)


@dataclass
class BrowserObservation:
    timings: Timings
    location: DiagramLocation
    profile: Path
    launched: int | None = None
    ready: int | None = None
    finished: int | None = None
    owned: list[psutil.Process] = field(default_factory=list)

    @contextmanager
    def measure(self):
        self.started = time.monotonic_ns()
        failure = None
        try:
            yield
        except BaseException as error:
            failure = error
            raise
        finally:
            finished = self.finished if self.finished is not None else time.monotonic_ns()
            for phase, start, end in (
                ("launcher", self.started, self.launched),
                ("browser_startup", self.launched, self.ready),
                ("render", self.ready, finished),
            ):
                # A failure ends the current interval. A successful but unobserved
                # boundary leaves both adjacent intervals unavailable.
                if failure is not None and (end is None or phase == "render"):
                    self.timings.report(phase, start, finished, self.location, failure)
                    break
                self.timings.report(phase, start, end, self.location, None)

    def browser_started(self, process: psutil.Popen) -> bool:
        profile_arg = f"--user-data-dir={self.profile}"
        try:
            children = process.children(recursive=True)
        except psutil.Error:
            return False
        # The launcher can exit before Chromium. Keep the observed process identities,
        # not just PIDs, so cleanup still works after a child has been reparented.
        for child in children:
            if child not in self.owned:
                self.owned.append(child)
        for child in children:
            try:
                args = child.cmdline()
            except psutil.Error:
                continue
            if profile_arg in args and not any(a.startswith("--type=") for a in args):
                return True
        return False

    def wait(self, process: psutil.Popen, timeout: float) -> int:
        timeout = min(timeout, 300)
        deadline = self.started + int(timeout * 1_000_000_000)
        marker = self.profile / "DevToolsActivePort"
        try:
            while (result := process.poll()) is None:
                if time.monotonic_ns() >= deadline:
                    raise subprocess.TimeoutExpired("renderer", timeout)
                if self.launched is None and self.browser_started(process):
                    self.launched = time.monotonic_ns()
                if self.launched is not None and marker.is_file():
                    self.ready = time.monotonic_ns()
                    result = process.wait(timeout=max(0, (deadline - self.ready) / 1_000_000_000))
                    break
                time.sleep(POLL_MS / 1000)
            if time.monotonic_ns() >= deadline:
                raise subprocess.TimeoutExpired("renderer", timeout)
            return result
        finally:
            self.finished = time.monotonic_ns()


def renderer_launcher() -> list[str]:
    windows = sys.platform == "win32"
    launcher = shutil.which("npx.cmd" if windows else "npx")
    if not launcher:
        raise RuntimeError("node_npx_required_for_mermaid_validation")
    if not windows:
        return [launcher]
    node = shutil.which("node.exe")
    if not node:
        raise RuntimeError("node_npx_required_for_mermaid_validation")
    script = Path(launcher).parent / "node_modules/npm/bin/npx-cli.js"
    if not script.is_file():
        raise RuntimeError("node_npx_script_unavailable")
    return [node, str(script)]


def renderer_browser(prepared: str, values: dict[str, str]) -> tuple[str, str]:
    if sys.platform not in ("linux", "win32") or values.get("GITHUB_ACTIONS") != "true":
        return prepared, "prepared"
    windows = sys.platform == "win32"
    browser = (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        if windows
        else "/opt/google/chrome/chrome"
    )
    if not Path(browser).is_file():
        raise RuntimeError("ci_sandboxed_browser_unavailable")
    command = [browser, "--version"]
    if windows:
        probe = (
            "import sys; from playwright.sync_api import sync_playwright; "
            "runtime=sync_playwright().start(); "
            "browser=runtime.chromium.launch(executable_path=sys.argv[1],chromium_sandbox=True); "
            "print(browser.version); browser.close(); runtime.stop()"
        )
        command = [
            "uv",
            "run",
            "--directory",
            "code/management",
            "--locked",
            "python",
            "-c",
            probe,
            browser,
        ]
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=values,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30 if windows else 10,
    )
    pattern = r"(\d+\.\d+\.\d+\.\d+)" if windows else r"Google Chrome (\d+\.\d+\.\d+\.\d+)"
    match = re.fullmatch(pattern, result.stdout.strip())
    if match is None:
        raise RuntimeError("ci_sandboxed_browser_version_invalid")
    return browser, match[1]


@contextmanager
def cleanup_on_exit(category: str, cleanup: Callable[[], None]):
    """Keep a primary exception (including cancellation) and only attach fixed codes."""
    primary = None
    try:
        yield
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            cleanup()
        except OSError, RuntimeError, psutil.Error, subprocess.TimeoutExpired:
            if primary is None:
                raise RendererError(category) from None
            primary.add_note(category)


def release_profile(directory: tempfile.TemporaryDirectory) -> None:
    # Windows may briefly retain file handles after the owned browser tree exits.
    deadline = time.monotonic() + 1
    while True:
        try:
            directory.cleanup()
            return
        except PermissionError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.05)


def run_renderer(
    arguments: list[str],
    values: dict[str, str],
    log: Path,
    observation: BrowserObservation | None = None,
    *,
    timeout: float = 300,
) -> None:
    with (
        log.open("w", encoding="utf-8") as output,
        observation.measure() if observation else nullcontext(),
        ExitStack() as handles,
    ):
        job = WindowsJob() if os.name == "nt" else None
        if job:
            handles.callback(job.kernel.CloseHandle, job.handle)
        try:
            process = psutil.Popen(
                arguments,
                cwd=ROOT,
                env=values,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=output,
                creationflags=0x00000004 if job else 0,  # CREATE_SUSPENDED until job attachment.
            )
        except OSError, psutil.Error:
            raise RendererError("diagram_renderer_unavailable") from None

        def stop_renderer() -> None:
            if not job:
                stop([process, *observation.owned] if observation else [process])
                return
            try:
                job.terminate()
            finally:
                # The suspended launcher may not have joined the job if attach failed.
                if process.poll() is None:
                    try:
                        process.kill()
                    except ProcessLookupError, psutil.NoSuchProcess:
                        pass  # Job termination can finish between the poll and the kill.
                process.wait(timeout=5)

        with cleanup_on_exit(PROCESS_CLEANUP, stop_renderer):
            if job:
                job.attach(process)
            try:
                result = (
                    observation.wait(process, timeout)
                    if observation
                    else process.wait(timeout=timeout)
                )
            except subprocess.TimeoutExpired, psutil.TimeoutExpired:
                output.flush()
                tail = log_tail(log)[1][-16384:]
                phase = (
                    "mermaid_started"
                    if b"Generating single mermaid chart" in tail
                    else "launcher_or_package"
                )
                raise RendererError("diagram_renderer_timeout:" + phase) from None
            output.flush()
            tail = log_tail(log)[1].lower()
            if (
                b"net::err_proxy_connection_failed" in tail
                or b"net::err_tunnel_connection_failed" in tail
            ):
                raise RendererError("diagram_network_blocked")
            if result != 0:
                category = build_failure_category(log)
                if b"lexical error on line" in tail or b"no diagram type detected" in tail:
                    category = "diagram_syntax_invalid"
                raise RendererError("diagram_renderer_failed:" + category)


def discover_documents(root: Path) -> list[Path]:
    old = root / "code/docs"
    if old.exists() and any(path.is_file() for path in old.rglob("*")):
        raise DocumentError("duplicate_maintained_documentation")
    maintained = root / "docs"
    if not maintained.is_dir():
        raise DocumentError("root_documentation_required")
    paths = set(maintained.rglob("*.md"))
    paths.update((root / "code/contracts").rglob("*.md"))
    paths.update((root / "specs").rglob("*.md"))
    if (root / "README.md").is_file():
        paths.add(root / "README.md")
    return sorted(paths)


def heading_fragments(path: Path) -> set[str]:
    tokens = MarkdownIt().parse(path.read_text(encoding="utf-8"))
    fragments: set[str] = set()
    for index, token in enumerate(tokens):
        if token.type != "heading_open":
            continue
        heading = tokens[index + 1]
        text = "".join(
            child.content
            for child in heading.children or []
            if child.type in {"text", "code_inline", "image"}
        )
        base = re.sub(r"[^\w\-\s]", "", text.lower()).replace(" ", "-")
        candidate, count = base, 0
        while candidate in fragments:
            count += 1
            candidate = base + "-" + str(count)
        fragments.add(candidate)
    return fragments


def validate_documents(paths: list[Path], root: Path) -> list[Diagram]:
    parser = MarkdownIt()
    fragments: dict[Path, set[str]] = {}
    diagrams: list[Diagram] = []
    resolved_root = root.resolve()
    for path in paths:
        relative = path.relative_to(root)
        try:
            tokens = parser.parse(path.read_text(encoding="utf-8"))
        except OSError, UnicodeError:
            raise DocumentError("document_unreadable", relative) from None
        if sum(token.type == "heading_open" and token.tag == "h1" for token in tokens) != 1:
            raise DocumentError("document_requires_one_title", relative)
        for token in tokens:
            if token.type == "fence" and token.info.strip() == "mermaid":
                if token.map is None:
                    raise DocumentError("missing_diagram_location", relative)
                location = DiagramLocation(relative, token.map[0] + 1, len(diagrams))
                if not token.content.strip():
                    raise DocumentError("empty_mermaid_diagram", relative, location)
                diagrams.append(Diagram(location, token.content))
            for child in token.children or []:
                if child.type not in {"link_open", "image"}:
                    continue
                reference = child.attrGet("src" if child.type == "image" else "href") or ""
                if not isinstance(reference, str):
                    raise DocumentError("invalid_local_document_link", relative)
                try:
                    target = urlsplit(reference)
                    if target.scheme or target.netloc or not (target.path or target.fragment):
                        continue
                    resolved = (
                        (path.parent / unquote(target.path)).resolve()
                        if target.path
                        else path.resolve()
                    )
                except OSError, ValueError:
                    raise DocumentError("invalid_local_document_link", relative) from None
                # A link can also open a folder, an image can't.
                found = resolved.is_file() or (child.type == "link_open" and resolved.is_dir())
                problem = None
                if not resolved.is_relative_to(resolved_root) or not found:
                    problem = "invalid_local_document_link"
                elif target.fragment and resolved.suffix.lower() == ".md":
                    if resolved not in fragments:
                        try:
                            fragments[resolved] = heading_fragments(resolved)
                        except OSError, UnicodeError:
                            raise DocumentError("document_unreadable", relative) from None
                    if unquote(target.fragment) not in fragments[resolved]:
                        problem = "invalid_local_document_fragment"
                if problem:
                    specs = resolved_root / "specs"
                    if (
                        relative.parts[0] != "specs"
                        or resolved.is_relative_to(specs)
                        or not resolved.is_relative_to(resolved_root)
                    ):
                        raise DocumentError(problem, relative)
                    note = {
                        "event": "spec_link_gone",
                        "document": relative.as_posix(),
                        "link": reference,
                    }
                    print(json.dumps(note), flush=True)
    return diagrams


def prepared_browser(values: dict[str, str]) -> tuple[str, str]:
    browser = subprocess.run(
        [
            "uv",
            "run",
            "--directory",
            "code/management",
            "--locked",
            "python",
            "-c",
            "from playwright.sync_api import sync_playwright; "
            "context=sync_playwright().start(); "
            "print(context.chromium.executable_path); context.stop()",
        ],
        cwd=ROOT,
        env=values,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    ).stdout.strip()
    if not Path(browser).is_file():
        raise RuntimeError("prepared_chromium_required_for_mermaid_validation")
    return renderer_browser(browser, values)


def renderer_command(values: dict[str, str], *, offline: bool) -> list[str]:
    return [
        *renderer_launcher(),
        *(["--offline", "--yes=false"] if offline else ["--yes"]),
        "--registry",
        values["NPM_CONFIG_REGISTRY"],
        "--package",
        f"@mermaid-js/mermaid-cli@{CLI_VERSION}",
        "--",
        "mmdc",
    ]


def prepare(values: dict[str, str], output: Path) -> None:
    values.update(
        PUPPETEER_SKIP_DOWNLOAD="true",
        NPM_CONFIG_FETCH_TIMEOUT="30000",
        NPM_CONFIG_FETCH_RETRIES="0",
    )
    preparation_log = output / "renderer-prepare.log"
    print(json.dumps({"event": "diagram_renderer_prepare_started"}), flush=True)
    run_renderer([*renderer_command(values, offline=False), "--version"], values, preparation_log)
    with preparation_log.open("rb") as diagnostic:
        prepared_version = diagnostic.read(65536).decode("utf-8", errors="replace")
    if CLI_VERSION not in prepared_version.splitlines():
        raise RendererError("mermaid_cli_version_invalid")
    print(json.dumps({"event": "diagram_renderer_prepared", "version": CLI_VERSION}), flush=True)


def validate_svg(path: Path) -> None:
    try:
        if path.is_symlink() or not path.is_file():
            raise ValueError
        svg = ET.parse(path).getroot()
        view_box = [float(value) for value in svg.get("viewBox", "").split()]
        if (
            svg.tag not in {"svg", "{http://www.w3.org/2000/svg}svg"}
            or len(view_box) != 4
            or not all(map(math.isfinite, view_box))
            or min(view_box[2:]) <= 0
            or len(list(svg.iter())) < 5
        ):
            raise ValueError
    except ET.ParseError, OSError, ValueError, LookupError:
        raise RendererError("rendered_diagram_empty_or_invalid") from None


def render(
    diagrams: list[Diagram],
    values: dict[str, str],
    output: Path,
    timings: Timings,
    browser: str,
):
    values = {**values, "NPM_CONFIG_OFFLINE": "true", "UV_OFFLINE": "1", "UV_NO_SYNC": "1"}
    renderer = renderer_command(values, offline=True)
    for item in diagrams:
        index = item.location.index
        timings.current_diagram = item.location
        print(json.dumps({"event": "diagram_render_started", "diagram_index": index}), flush=True)
        temporary = tempfile.TemporaryDirectory(prefix="caller-diagrams-")
        with cleanup_on_exit(PROFILE_CLEANUP, partial(release_profile, temporary)):
            directory = Path(temporary.name)
            configuration = directory / "browser.json"
            profile = directory / f"profile-{index}"
            profile.mkdir()
            # The CLI serves its bundled modules via Puppeteer interception. Force all
            # other requests, including IP literals and loopback, through an unresolvable proxy.
            config = {
                "executablePath": browser,
                "userDataDir": str(profile),
                "args": [
                    "--disable-background-networking",
                    "--disable-quic",
                    "--proxy-server=http://offline.invalid",
                    "--proxy-bypass-list=<-loopback>",
                    "--host-resolver-rules=MAP * ~NOTFOUND",
                ],
            }
            configuration.write_text(json.dumps(config), encoding="utf-8")
            diagram = directory / f"diagram-{index}.mmd"
            rendered = diagram.with_suffix(".svg")
            stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", item.location.path.stem)
            artifact = output / f"{stem}-{index}.svg"
            artifact.unlink(missing_ok=True)
            diagram.write_text(item.source, encoding="utf-8")
            run_renderer(
                [
                    *renderer,
                    "-i",
                    str(diagram),
                    "-o",
                    str(rendered),
                    "-p",
                    str(configuration),
                ],
                values,
                output / f"renderer-{index}.log",
                BrowserObservation(timings, item.location, profile) if timings.enabled else None,
            )
            with timings.phase("svg", item.location):
                validate_svg(rendered)
                shutil.copyfile(rendered, artifact)
        print(json.dumps({"event": "diagram_render_passed", "diagram_index": index}), flush=True)
        timings.current_diagram = None


def main(argv: list[str] | None = None) -> None:
    timings = Timings(time.monotonic_ns())
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.parse_args(argv or [])
    with timings.phase("total"):
        values = environment()
        with timings.phase("documents"):
            paths = discover_documents(ROOT)
            diagrams = validate_documents(paths, ROOT)
            if not diagrams:
                raise RendererError("no_architecture_diagrams_found")
        with timings.phase("preparation"):
            browser, browser_version = prepared_browser(values)
            output = ROOT / "code/tools/test-results/diagrams"
            output.mkdir(parents=True, exist_ok=True)
            prepare(values, output)
        with timings.phase("rendering"):
            render(diagrams, values, output, timings, browser)
    print(
        json.dumps(
            {
                "result": "documentation_verified",
                "documents": len(paths),
                "rendered_mermaid_diagrams": len(diagrams),
                "browser_version": browser_version,
            }
        )
    )


def cli(argv: list[str]) -> int:
    try:
        main(argv)
    except (
        KeyboardInterrupt,
        OSError,
        ValueError,
        RuntimeError,
        subprocess.SubprocessError,
        psutil.Error,
    ) as error:
        if not diagnostics_enabled():
            raise
        # The failure event is the CLI diagnostic. A traceback may expose child arguments.
        return 130 if isinstance(error, KeyboardInterrupt) else 1
    return 0


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    sys.exit(cli(sys.argv[1:]))
