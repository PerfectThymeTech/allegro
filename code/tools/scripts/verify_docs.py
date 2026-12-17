"""Validates every Markdown document and renders every Mermaid diagram.

Checks that each document has one title, that every local link and heading fragment resolves, and
that each Mermaid block actually renders in a prepared Chromium through the pinned Mermaid CLI.
Prints JSON timing events and a final summary; any broken link, fragment or diagram exits
non-zero. It reads `docs/`, `specs/`, `code/contracts/` and the root README.
"""

import argparse
import base64
import hashlib
import json
import math
import platform
import re
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from contextlib import ExitStack, contextmanager, nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from threading import Event, Thread
from urllib.parse import unquote, urlsplit

import psutil
from audit_dependencies import CLI_VERSION, MERMAID, MERMAID_CLI, NPM_ORIGIN, mermaid_packages
from ci import ROOT, build_failure_category, environment
from markdown_it import MarkdownIt
from markdown_it.token import Token
from smoke import stop

POLL_MS = 10


@dataclass(frozen=True)
class Document:
    title: str
    fragments: set[str]
    references: dict[Path, set[str]]


@dataclass(frozen=True)
class DiagramLocation:
    path: Path
    line: int
    index: int

    def report_failure(self, category: str) -> None:
        event = {
            "event": "diagram_render_failed",
            "document": self.path.as_posix(),
            "line": self.line,
            "diagram_index": self.index,
            "category": category,
        }
        print(json.dumps(event), flush=True)


@dataclass(frozen=True)
class Diagram:
    location: DiagramLocation
    source: str


@dataclass(frozen=True)
class Corpus:
    documents: dict[Path, Document]
    diagrams: list[Diagram]


class RendererError(RuntimeError):
    """A fixed renderer diagnostic safe to include in timing events."""


@dataclass
class Timings:
    started: int
    observations: list[dict] | None = None

    @contextmanager
    def phase(self, name: str, location: DiagramLocation | None = None):
        start = time.monotonic_ns()
        failure = None
        try:
            yield
        except BaseException as error:
            failure = error
            raise
        finally:
            self.report(name, self.started if name == "total" else start, location, failure)

    def report(
        self,
        name: str,
        start: int | None,
        location: DiagramLocation | None,
        failure: BaseException | None,
        end: int | None = None,
    ) -> None:
        elapsed = None if start is None else ((end or time.monotonic_ns()) - start) / 1_000_000
        event = {
            "event": "documentation_timing",
            "run": self.started,
            "phase": name,
            "elapsed_ms": elapsed,
            "outcome": "unavailable" if elapsed is None else "passed",
        }
        if location:
            event.update(
                document=location.path.as_posix(), line=location.line, diagram_index=location.index
            )
        if name == "browser_startup":
            event["poll_ms"] = POLL_MS
        if failure is not None:
            category = (
                str(failure) if isinstance(failure, RendererError) else type(failure).__name__
            )
            event.update(outcome="failed", category=category)
        if self.observations is not None:
            self.observations.append(event)
        else:
            print(json.dumps(event), flush=True)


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
            finished = self.finished or time.monotonic_ns()
            self.timings.report(
                "launcher",
                self.started if self.launched or failure else None,
                self.location,
                failure if self.launched is None else None,
                self.launched or finished,
            )
            self.timings.report(
                "browser_startup",
                self.launched if self.ready or failure else None,
                self.location,
                failure if self.launched and not self.ready else None,
                self.ready or finished,
            )
            self.timings.report(
                "render", self.ready, self.location, failure if self.ready else None, finished
            )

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


def renderer_launcher(tool: str = "npx") -> list[str]:
    windows = sys.platform == "win32"
    launcher = shutil.which(f"{tool}.cmd" if windows else tool)
    if not launcher:
        raise RuntimeError(f"node_{tool}_required_for_mermaid_validation")
    if not windows:
        return [launcher]
    node = shutil.which("node.exe")
    if not node:
        raise RuntimeError(f"node_{tool}_required_for_mermaid_validation")
    script = Path(launcher).parent / f"node_modules/npm/bin/{tool}-cli.js"
    if not script.is_file():
        raise RuntimeError(f"node_{tool}_script_unavailable")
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


def diagnostic_tail(log: Path, size: int) -> bytes:
    with log.open("rb") as diagnostic:
        diagnostic.seek(max(0, log.stat().st_size - size))
        return diagnostic.read(size)


def run_renderer(
    arguments: list[str],
    values: dict[str, str],
    log: Path,
    observation: BrowserObservation | None = None,
    *,
    cwd: Path | None = None,
    timeout: float = 300,
) -> None:
    with (
        log.open("w", encoding="utf-8") as output,
        observation.measure() if observation else nullcontext(),
    ):
        try:
            process = psutil.Popen(
                arguments,
                cwd=cwd or ROOT,
                env=values,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=output,
            )
        except OSError, psutil.Error:
            raise RendererError("diagram_renderer_unavailable") from None
        try:
            try:
                result = (
                    observation.wait(process, timeout)
                    if observation
                    else process.wait(timeout=timeout)
                )
            except subprocess.TimeoutExpired, psutil.TimeoutExpired:
                output.flush()
                tail = diagnostic_tail(log, 16384)
                phase = (
                    "mermaid_started"
                    if b"Generating single mermaid chart" in tail
                    else "launcher_or_package"
                )
                raise RendererError("diagram_renderer_timeout:" + phase) from None
            output.flush()
            tail = diagnostic_tail(log, 65536).lower() if observation else b""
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
        finally:
            stop([process, *observation.owned] if observation else [process])


def discover_documents(root: Path) -> list[Path]:
    old = root / "code/docs"
    if old.exists() and any(path.is_file() for path in old.rglob("*")):
        raise ValueError("duplicate_maintained_documentation")
    maintained = root / "docs"
    if not maintained.is_dir():
        raise ValueError("root_documentation_required")
    paths = set(maintained.rglob("*.md"))
    paths.update((root / "code/contracts").rglob("*.md"))
    paths.update((root / "specs").rglob("*.md"))
    if (root / "README.md").is_file():
        paths.add(root / "README.md")
    return sorted(paths)


def heading_fragments(tokens: list[Token]) -> set[str]:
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


def validate_documents(paths: list[Path], root: Path) -> Corpus:
    parser = MarkdownIt()
    documents: dict[Path, Document] = {}
    diagrams: list[Diagram] = []
    resolved_root = root.resolve()
    for path in paths:
        relative = path.relative_to(root)
        display = json.dumps(relative.as_posix())[1:-1]
        tokens = parser.parse(path.read_text(encoding="utf-8"))
        titles = [
            tokens[i + 1].content
            for i, token in enumerate(tokens)
            if token.type == "heading_open" and token.tag == "h1"
        ]
        if len(titles) != 1:
            raise ValueError(f"document_requires_one_title: {display}")
        references: dict[Path, set[str]] = {}
        for token in tokens:
            if token.type == "fence" and token.info.strip() == "mermaid":
                if token.map is None:
                    raise ValueError(f"missing_diagram_location: {display}")
                location = DiagramLocation(relative, token.map[0] + 1, len(diagrams))
                if not token.content.strip():
                    location.report_failure("empty_mermaid_diagram")
                    raise ValueError(f"empty_mermaid_diagram: {display}:{location.line}")
                diagrams.append(Diagram(location, token.content))
            for child in token.children or []:
                if child.type not in {"link_open", "image"}:
                    continue
                reference = child.attrGet("src" if child.type == "image" else "href") or ""
                if not isinstance(reference, str):
                    raise ValueError(f"invalid_local_document_link: {display}")
                target = urlsplit(reference)
                if not target.scheme and not target.netloc and (target.path or target.fragment):
                    resolved = (
                        (path.parent / unquote(target.path)).resolve()
                        if target.path
                        else path.resolve()
                    )
                    if not resolved.is_relative_to(resolved_root) or not resolved.is_file():
                        raise ValueError(f"invalid_local_document_link: {display}")
                    anchors = references.setdefault(resolved.relative_to(resolved_root), set())
                    if target.fragment:
                        anchors.add(unquote(target.fragment))
        documents[relative] = Document(titles[0], heading_fragments(tokens), references)

    # Resolve forward references after collecting headings, including links outside discovery.
    fragments = {path: document.fragments for path, document in documents.items()}
    for source, document in documents.items():
        for target_path, anchors in document.references.items():
            if not anchors or target_path.suffix.lower() != ".md":
                continue
            if target_path not in fragments:
                text = (root / target_path).read_text(encoding="utf-8")
                fragments[target_path] = heading_fragments(parser.parse(text))
            if not anchors.issubset(fragments[target_path]):
                display = json.dumps(source.as_posix())[1:-1]
                raise ValueError(f"invalid_local_document_fragment: {display}")
    return Corpus(documents, diagrams)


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
    preparation_log = output / "renderer-prepare.log"
    print(json.dumps({"event": "diagram_renderer_prepare_started"}), flush=True)
    run_renderer([*renderer_command(values, offline=False), "--version"], values, preparation_log)
    with preparation_log.open("rb") as diagnostic:
        prepared_version = diagnostic.read(65536).decode("utf-8", errors="replace")
    if CLI_VERSION not in prepared_version.splitlines():
        raise RendererError("mermaid_cli_version_invalid")
    print(json.dumps({"event": "diagram_renderer_prepared", "version": CLI_VERSION}), flush=True)


def renderer_identity(directory: Path, values: dict[str, str]) -> dict:
    # Rediscover the sole npx installation; never execute a path supplied by the handoff.
    installs = list((directory / "_npx").glob("*/package-lock.json"))
    if len(installs) != 1:
        raise RendererError("renderer_handoff_invalid")
    lock = installs[0]
    entry = lock.parent / "node_modules/@mermaid-js/mermaid-cli/src/cli.js"
    if any(p.resolve() != p or not p.is_file() for p in (entry, lock)):
        raise RendererError("renderer_handoff_invalid")
    shim = lock.parent / "node_modules/.bin/mmdc"
    if sys.platform == "win32":
        shim = shim.with_suffix(".cmd")
        if shim.resolve() != shim or not shim.is_file():
            raise RendererError("renderer_handoff_invalid")
    elif shim.resolve() != entry:
        raise RendererError("renderer_handoff_invalid")
    return {
        "job": [
            values.get(k)
            for k in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_JOB", "GITHUB_SHA")
        ],
        "version": CLI_VERSION,
        "directory": str(directory),
        "entry": str(entry),
        "entry_hash": hashlib.sha256(entry.read_bytes()).hexdigest(),
        "shim_hash": hashlib.sha256(shim.read_bytes()).hexdigest(),
        "lock_hash": hashlib.sha256(lock.read_bytes()).hexdigest(),
    }


@contextmanager
def handoff(values: dict[str, str], timings: Timings, preparing: bool):
    temp = Path(values.get("RUNNER_TEMP", ""))
    if not temp.is_absolute() or not temp.is_dir():
        raise RendererError("renderer_handoff_requires_runner_temp")
    directory = temp.resolve() / "allegro-mermaid"
    manifest = directory / "renderer.json"
    values["NPM_CONFIG_CACHE"] = str(directory)
    if preparing:
        directory.mkdir(mode=0o700)
    elif not manifest.is_file() or manifest.resolve() != manifest:
        raise RendererError("renderer_handoff_missing")
    keep = not preparing
    try:
        if not preparing:
            try:
                data = json.loads(manifest.read_text(encoding="utf-8"))
                if data["identity"] != renderer_identity(directory, values):
                    raise ValueError
                start = data["started"]
                if type(start) is not int or not 0 < start <= timings.started:
                    raise ValueError
                manifest.unlink()
                keep = False
                timings.started = start
            except OSError, ValueError, KeyError, TypeError:
                raise RendererError("renderer_handoff_invalid") from None
        yield
        if preparing:
            data = {"identity": renderer_identity(directory, values), "started": timings.started}
            manifest.write_text(json.dumps(data), encoding="utf-8")
            keep = True
    finally:
        if not keep:
            shutil.rmtree(directory)


@dataclass(frozen=True)
class Candidate:
    command: list[str]
    key: str
    hit: bool


def node_runtime(values: dict[str, str]) -> tuple[str, str, str, str]:
    node = shutil.which("node")
    if not node:
        raise RendererError("node_required_for_mermaid_validation")
    probe = "JSON.stringify([process.platform,process.arch,process.versions.node])"
    result = subprocess.run(
        [node, "-p", probe], env=values, capture_output=True, check=True, text=True, timeout=10
    )
    system, arch, version = json.loads(result.stdout)
    return node, system, arch, version


def download_key(system: str, arch: str, version: str, lock: bytes) -> str:
    return f"mermaid-v1-{system}-{arch}-{version}-{hashlib.sha256(lock).hexdigest()}"


def verified_blob(path: Path, digest: str) -> bool:
    if not path.is_file() or path.is_symlink() or path.stat().st_nlink != 1:
        return False
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha512").hexdigest() == digest


def restore_downloads(directory: Path, blobs: dict[str, Path]) -> bool:
    # The transfer directory is flat. Never restore npm indexes, logs or installed files.
    try:
        if directory.is_symlink() or directory.is_junction():
            return False
        if {p.name for p in directory.iterdir()} != blobs.keys():
            return False
        for digest, target in blobs.items():
            source = directory / digest
            if not verified_blob(source, digest):
                return False
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        return True
    except OSError:
        return False


def discard_downloads(directory: Path) -> None:
    if directory.is_symlink() or directory.is_file():
        directory.unlink()
    elif directory.is_junction():
        directory.rmdir()
    elif directory.exists():
        shutil.rmtree(directory)


@contextmanager
def candidate_renderer(
    downloads: Path, matched_key: str | None = None, *, prefix: str = "", require_hit: bool = False
):
    """Install into a fresh workspace and expose only the verified Node command for this run."""
    deadline = time.monotonic() + 300

    def remaining() -> float:
        seconds = deadline - time.monotonic()
        if seconds <= 0:
            raise RendererError("mermaid_preparation_timeout")
        return seconds

    values = environment()
    node, system, arch, version = node_runtime(values)
    registry = values["NPM_CONFIG_REGISTRY"].rstrip("/") + "/"
    origin = urlsplit(registry)
    if (
        origin.scheme != "https"
        or not origin.hostname
        or origin.username is not None
        or origin.port not in (None, 443)
        or origin.query
        or origin.fragment
    ):
        raise RendererError("mermaid_registry_invalid")
    with tempfile.TemporaryDirectory(prefix="mermaid-", dir=values.get("RUNNER_TEMP")) as temp:
        work = Path(temp).resolve()
        for name in ("package.json", "package-lock.json"):
            shutil.copyfile(MERMAID / name, work / name)
        packages = mermaid_packages(work)
        lock = work / "package-lock.json"
        raw = lock.read_bytes()
        key = prefix + download_key(system, arch, version, raw)
        # npm's default registry substitution loses the path prefix of a mirror.
        data = json.loads(raw)
        cache = work / "cache"
        content = cache / "_cacache/content-v2/sha512"
        blobs = {}
        libc = platform.libc_ver()[0] or "musl"
        for path, package in packages.items():
            data["packages"][path]["resolved"] = registry + package["resolved"].removeprefix(
                NPM_ORIGIN
            )
            if (
                system not in package.get("os", [system])
                or arch not in package.get("cpu", [arch])
                or libc not in package.get("libc", [libc])
            ):
                continue
            digest = base64.b64decode(package["integrity"][7:]).hex()
            blobs[digest] = content / digest[:2] / digest[2:4] / digest[4:]
        lock.write_text(json.dumps(data), encoding="utf-8")
        hit = matched_key == key and restore_downloads(downloads, blobs)
        if not hit:
            if require_hit:
                raise RendererError("benchmark_restore_invalid")
            discard_downloads(downloads)
            if cache.exists():
                shutil.rmtree(cache)
        values.update(
            PUPPETEER_SKIP_DOWNLOAD="true",
            NPM_CONFIG_CACHE=str(cache),
            NPM_CONFIG_FETCH_TIMEOUT="30000",
            NPM_CONFIG_FETCH_RETRIES="0",
        )
        install = [
            *renderer_launcher("npm"),
            "ci",
            "--ignore-scripts",
            "--no-audit",
            "--no-fund",
            "--replace-registry-host=never",
            "--include=optional",
            "--include=peer",
        ]
        if hit:
            install.append("--offline")
        run_renderer(install, values, work / "install.log", cwd=work, timeout=remaining())
        if not all(verified_blob(blob, digest) for digest, blob in blobs.items()):
            raise RendererError("mermaid_integrity_invalid")
        entry = work / "node_modules" / MERMAID_CLI / "src/cli.js"
        if not entry.is_file() or entry.resolve() != entry:
            raise RendererError("mermaid_entry_invalid")
        command = [node, str(entry)]
        log = work / "version.log"
        run_renderer([*command, "--version"], values, log, cwd=work, timeout=remaining())
        if log.read_text(encoding="utf-8").strip() != CLI_VERSION:
            raise RendererError("mermaid_cli_version_invalid")
        if not hit:
            downloads.mkdir(parents=True)
            for digest, blob in blobs.items():
                shutil.copyfile(blob, downloads / digest)
        remaining()
        yield Candidate(command, key, hit)


@contextmanager
def diagram_events(location: DiagramLocation):
    index = location.index
    print(json.dumps({"event": "diagram_render_started", "diagram_index": index}), flush=True)
    try:
        yield
    except RendererError as error:
        location.report_failure(str(error))
        raise
    except KeyboardInterrupt, SystemExit:
        location.report_failure("diagram_renderer_cancelled")
        raise
    except Exception:
        category = "diagram_renderer_failed:unclassified"
        location.report_failure(category)
        raise RendererError(category) from None
    print(json.dumps({"event": "diagram_render_passed", "diagram_index": index}), flush=True)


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
    corpus: Corpus,
    values: dict[str, str],
    output: Path,
    timings: Timings,
    browser: str,
    candidate: Candidate | None = None,
):
    values = {**values, "NPM_CONFIG_OFFLINE": "true", "UV_OFFLINE": "1", "UV_NO_SYNC": "1"}
    renderer = candidate.command if candidate else None
    for item in corpus.diagrams:
        with (
            diagram_events(item.location),
            tempfile.TemporaryDirectory(prefix="caller-diagrams-") as temporary,
        ):
            if renderer is None:
                renderer = renderer_command(values, offline=True)
            directory = Path(temporary)
            configuration = directory / "browser.json"
            index = item.location.index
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
            artifact = output / rendered.name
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
                directory / "renderer.log",
                BrowserObservation(timings, item.location, profile),
            )
            with timings.phase("svg", item.location):
                validate_svg(rendered)
                shutil.copyfile(rendered, artifact)


DIAGRAM_PHASES = ("launcher", "browser_startup", "render", "svg")
BENCHMARK_PHASES = ("preparation", "documents", "rendering", *DIAGRAM_PHASES, "total")
SAVINGS_MS = {"win32": (155_000, 265_000), "linux": (35_000, 75_000)}
SAMPLE_MS = 100


def valid_duration(value) -> bool:
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def complete_leg(run: dict) -> bool:
    if run.get("scope") != "full" or run.get("result") != "documentation_verified":
        return False
    if not all(
        type(run.get(key)) is int and run[key] > 0
        for key in ("documents", "diagrams", "peak_bytes", "sample_ms", "cache_bytes")
    ):
        return False
    locations = run.get("locations", [])
    if len(locations) != run["diagrams"] or not all(
        item.get("index") == i
        and item.get("svg") == "passed"
        and item.get("line", 0) > 0
        and re.fullmatch("[0-9a-f]{64}", item.get("document", ""))
        for i, item in enumerate(locations)
    ):
        return False
    phases = run.get("phases_ms", {})
    if not all(valid_duration(phases.get(key)) for key in BENCHMARK_PHASES):
        return False
    candidate = run["path"] == "candidate"
    cold = run["state"] == "cold"
    expected = {
        "restore": ("miss" if cold else "hit") if candidate else None,
        "save": "saved" if candidate and cold else None,
    }
    transfers = 0
    for name, outcome in expected.items():
        if outcome is None:
            if name not in run or run[name] is not None:
                return False
            continue
        transfer = run.get(name) or {}
        if (
            transfer.get("outcome") != outcome
            or not valid_duration(transfer.get("ms"))
            or transfer.get("bytes") != (0 if outcome == "miss" else run["cache_bytes"])
        ):
            return False
        transfers += transfer["ms"]
    measured = phases["preparation"] + phases["documents"] + phases["rendering"]
    return phases["total"] >= measured + transfers


def paired(legs: list[dict]) -> bool:
    if len(legs) != 2 or {leg.get("path") for leg in legs} != {"existing", "candidate"}:
        return False
    first, second = legs
    slot = first.get("slot")
    if slot not in (1, 2) or not all(
        leg.get("order") == (slot if leg["path"] == "existing" else 3 - slot) and complete_leg(leg)
        for leg in legs
    ):
        return False
    return all(
        first.get(key) and first[key] == second.get(key)
        for key in ("arch", "node", "cli", "browser", "documents", "diagrams", "locations")
    )


def path_statistics(runs: list[dict]) -> dict:
    samples = {name: [run["phases_ms"][name] for run in runs] for name in BENCHMARK_PHASES}
    for name in ("restore", "save"):
        if runs[0][name] is not None:
            samples[name] = [run[name]["ms"] for run in runs]
    result = {}
    for name, values in samples.items():
        values.sort()
        result[name] = {
            "median": statistics.median(values),
            "p95": values[math.ceil(0.95 * len(values)) - 1],
        }
    result.update(
        runner_minutes=math.fsum(samples["total"]) / 60_000,
        peak_bytes=max(run["peak_bytes"] for run in runs),
        sample_ms=max(run["sample_ms"] for run in runs),
        cache_bytes=sum(run["cache_bytes"] for run in runs),
    )
    return result


def benchmark_comparison(runs: list[dict]) -> dict:
    """Compare independent distributions; an invalid pair blocks its entire group."""
    groups = defaultdict(lambda: defaultdict(list))
    for run in runs:
        if run.get("system") not in SAVINGS_MS or run.get("state") not in ("cold", "warm"):
            raise RendererError("benchmark_identity_invalid")
        identity = tuple(run.get(k) for k in ("revision", "run", "attempt", "slot"))
        groups[run["system"], run["state"]][identity].append(run)
    report = {}
    revisions = set()
    for system, (low, high) in SAVINGS_MS.items():
        platform_result = report[system] = {}
        qualified = True
        for state in ("cold", "warm"):
            pairs = groups[system, state]
            valid = {key: legs for key, legs in pairs.items() if all(key) and paired(legs)}
            group = platform_result[state] = {
                "pairs": len(valid),
                "invalid_pairs": len(pairs) - len(valid),
            }
            if not valid:
                qualified = False
                continue
            revisions.add(frozenset(key[0] for key in valid))
            for path in ("existing", "candidate"):
                group[path] = path_statistics(
                    [leg for legs in valid.values() for leg in legs if leg["path"] == path]
                )
            group["savings"] = {
                phase: {
                    metric: group["existing"][phase][metric] - group["candidate"][phase][metric]
                    for metric in ("median", "p95")
                }
                for phase in BENCHMARK_PHASES
            }
            total = group["savings"]["total"]
            median = total["median"]
            group["hypothesis"] = (
                "below" if median < low else "above" if median > high else "within"
            )
            # Both slots of each batch are needed to balance path order.
            balanced = all((*key[:3], 3 - key[3]) in valid for key in valid)
            qualified &= (
                len(valid) >= 20
                and not group["invalid_pairs"]
                and balanced
                and median > 0
                and total["p95"] > 0
            )
        platform_result["qualified"] = qualified and (
            groups[system, "cold"].keys() == groups[system, "warm"].keys()
        )
    if len(revisions) != 1 or not all(any(groups[s, c] for c in ("cold", "warm")) for s in report):
        for platform_result in report.values():
            platform_result["qualified"] = False
    return report


@contextmanager
def sample_memory(record: dict):
    """Sample RSS of this validator and its descendants, never unrelated host processes."""
    root = psutil.Process()
    done = Event()
    record.update(sample_ms=SAMPLE_MS, peak_bytes=0)

    def sample():
        while True:
            try:
                rss = root.memory_info().rss
                for child in root.children(recursive=True):
                    try:
                        rss += child.memory_info().rss
                    except psutil.NoSuchProcess:
                        continue
            except psutil.Error:
                record["peak_bytes"] = None
                return
            record["peak_bytes"] = max(record["peak_bytes"], rss)
            if done.wait(SAMPLE_MS / 1000):
                return

    thread = Thread(target=sample)
    thread.start()
    try:
        yield
    finally:
        done.set()
        thread.join()


def benchmark_timings(record: dict, events: list[dict]) -> None:
    # Construct evidence from measured fields only. Hash paths, not diagram contents.
    phases = record["phases_ms"] = {}
    record["poll_ms"] = POLL_MS
    locations = record["locations"] = []
    for name in BENCHMARK_PHASES:
        observations = [event for event in events if event["phase"] == name]
        count = record.get("diagrams") if name in DIAGRAM_PHASES else 1
        if len(observations) == count and all(e["outcome"] == "passed" for e in observations):
            phases[name] = math.fsum(e["elapsed_ms"] for e in observations)
    for event in events:
        if "document" not in event:
            continue
        if event["diagram_index"] == len(locations):
            locations.append(
                {
                    "document": hashlib.sha256(event["document"].encode()).hexdigest(),
                    "line": event["line"],
                    "index": event["diagram_index"],
                    "svg": "incomplete",
                }
            )
        if event["phase"] == "svg":
            locations[-1]["svg"] = event["outcome"]
        if event["outcome"] == "failed":
            locations[-1]["failed_phase"] = event["phase"]


def benchmark_leg(record: dict, values: dict, temp: Path) -> None:
    cold = record["state"] == "cold"
    direct = record["path"] == "candidate"
    downloads = temp / "mermaid-downloads"
    seed = temp / "mermaid-seed"
    events = []
    with tempfile.TemporaryDirectory(dir=temp) as directory, sample_memory(record):
        output = Path(directory)
        cache = output / "npm"
        content = cache / "_cacache"
        if not direct:
            values["NPM_CONFIG_CACHE"] = str(cache)
            if not cold:
                # Seed only npm downloads, never the previous _npx installation.
                cache.mkdir()
                seed.rename(content)
                values["NPM_CONFIG_OFFLINE"] = "true"
        timings = Timings(time.monotonic_ns(), events)
        try:
            with ExitStack() as stack, timings.phase("total"):
                candidate = None
                with timings.phase("preparation"):
                    if direct:
                        prefix = (
                            f"benchmark-mermaid-{record['run']}-{record['attempt']}-"
                            f"{record['slot']}-"
                        )
                        candidate = stack.enter_context(
                            candidate_renderer(
                                downloads,
                                None if cold else values["MERMAID_KEY"],
                                prefix=prefix,
                                require_hit=not cold,
                            )
                        )
                        if candidate.key != values["MERMAID_KEY"] or candidate.hit == cold:
                            raise RendererError("benchmark_restore_invalid")
                    else:
                        prepare(values, output)
                values.update(UV_OFFLINE="1", UV_NO_SYNC="1", NPM_CONFIG_OFFLINE="true")
                with timings.phase("documents"):
                    corpus = validate_documents(discover_documents(ROOT), ROOT)
                    record.update(documents=len(corpus.documents), diagrams=len(corpus.diagrams))
                    if not corpus.diagrams:
                        raise RendererError("no_architecture_diagrams_found")
                browser, record["browser"] = renderer_browser("", values)
                with timings.phase("rendering"):
                    render(corpus, values, output, timings, browser, candidate)
        finally:
            benchmark_timings(record, events)
        store = downloads if direct else content
        record["cache_bytes"] = sum(p.stat().st_size for p in store.rglob("*") if p.is_file())
        if not direct and cold:
            content.rename(seed)
        record["result"] = "documentation_verified"


def benchmark(action: str, values: dict, ended: int) -> None:
    """Coordinate one runner's four serial legs across explicit Actions cache steps."""
    if values.get("GITHUB_JOB") != "benchmark-mermaid" or values.get("GITHUB_ACTIONS") != "true":
        raise RendererError("benchmark_job_required")
    temp = Path(values["RUNNER_TEMP"]).resolve()
    state_file = temp / "mermaid-measurements.json"
    state = json.loads(state_file.read_text()) if state_file.exists() else {"legs": {}}
    legs = state["legs"]

    def stamp(name: str):
        state[name] = time.monotonic_ns()
        state_file.write_text(json.dumps(state))

    def elapsed(name: str, end: int) -> float:
        if name not in state or not 0 < state[name] < end:
            raise RendererError("benchmark_transfer_missing")
        return (end - state[name]) / 1_000_000

    if action in ("start-cold", "start-warm"):
        stamp(action)
        return
    if action == "finish-save":
        duration = elapsed("start-save", ended)
        cold = legs["candidate-cold"]
        outcome = "unconfirmed" if values.get("MERMAID_SAVE") == "success" else "failed"
        cold["save"] = {"outcome": outcome, "ms": duration, "bytes": cold["cache_bytes"]}
        cold["phases_ms"]["total"] = elapsed("start-cold", ended)
        state_file.write_text(json.dumps(state))
        return

    slot = int(values["MERMAID_SLOT"])
    _, system, arch, node = node_runtime(values)
    identity = {
        "revision": values["GITHUB_SHA"],
        "run": values["GITHUB_RUN_ID"],
        "attempt": values["GITHUB_RUN_ATTEMPT"],
        "slot": slot,
        "system": system,
        "arch": arch,
        "node": node,
        "cli": CLI_VERSION,
        "scope": "full",
    }
    if action == "report":
        for path in ("existing", "candidate"):
            for cache in ("cold", "warm"):
                legs.setdefault(
                    f"{path}-{cache}",
                    {**identity, "state": cache, "path": path, "result": "incomplete"},
                )
        evidence = list(legs.values())
        (temp / "mermaid-evidence.json").write_text(json.dumps(evidence), encoding="utf-8")
        summary = benchmark_comparison(evidence)[system]
        print(json.dumps(summary))
        if any(summary[cache]["pairs"] != 1 for cache in ("cold", "warm")):
            raise RendererError("benchmark_incomplete_or_mismatched")
        return

    path, cache = action.split("-")
    record = legs[action] = {
        **identity,
        "path": path,
        "state": cache,
        "order": sum(leg["state"] == cache for leg in legs.values()) + 1,
        "result": "failed",
        "restore": None,
        "save": None,
    }
    try:
        if path == "candidate":
            expected = "miss" if cache == "cold" else "hit"
            transfer = record["restore"] = {
                "outcome": "failed",
                "ms": elapsed(f"start-{cache}", ended),
                "bytes": 0,
            }
            if values.get("MERMAID_RESTORE") != expected:
                raise RendererError("benchmark_restore_invalid")
            transfer["outcome"] = expected
        benchmark_leg(record, values, temp)
        if path == "candidate":
            record["phases_ms"]["total"] = elapsed(f"start-{cache}", time.monotonic_ns())
            if cache == "warm":
                transfer["bytes"] = record["cache_bytes"]
                # The save action can succeed with only a warning. Require proof from
                # the exact, verified warm restore after local downloads were removed.
                saved = legs["candidate-cold"]["save"]
                if (
                    saved
                    and saved["outcome"] == "unconfirmed"
                    and saved["bytes"] == transfer["bytes"]
                ):
                    saved["outcome"] = "saved"
    except Exception as error:
        record["result"] = "failed"
        record["category"] = "benchmark_validation_failed"
        if isinstance(error, RendererError):
            record["category"] = str(error)
        raise RendererError(record["category"]) from None
    finally:
        state_file.write_text(json.dumps(state))
    if action == "candidate-cold":
        stamp("start-save")


def main(argv: list[str] | None = None) -> None:
    timings = Timings(time.monotonic_ns())
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--verify-prepared", action="store_true")
    mode.add_argument(
        "--benchmark",
        choices=(
            "existing-cold",
            "existing-warm",
            "start-cold",
            "candidate-cold",
            "finish-save",
            "start-warm",
            "candidate-warm",
            "report",
        ),
    )
    mode.add_argument("--compare", nargs="+", type=Path, help="Compare benchmark evidence files")
    args = parser.parse_args(argv or [])
    if args.compare:
        runs = [
            leg for path in args.compare for leg in json.loads(path.read_text(encoding="utf-8"))
        ]
        print(json.dumps(benchmark_comparison(runs)))
        return
    values = environment()
    values.update(
        PUPPETEER_SKIP_DOWNLOAD="true",
        NPM_CONFIG_FETCH_TIMEOUT="30000",
        NPM_CONFIG_FETCH_RETRIES="0",
    )
    if args.benchmark:
        benchmark(args.benchmark, values, timings.started)
        return
    output = ROOT / "code/tools/test-results/diagrams"
    output.mkdir(parents=True, exist_ok=True)
    if args.prepare:
        with timings.phase("preparation"), handoff(values, timings, preparing=True):
            prepare(values, output)
        return

    prepared = handoff(values, timings, preparing=False) if args.verify_prepared else nullcontext()
    with timings.phase("total"), prepared:
        with timings.phase("documents"):
            corpus = validate_documents(discover_documents(ROOT), ROOT)
            if not corpus.diagrams:
                raise RuntimeError("no_architecture_diagrams_found")
        if not args.verify_prepared:
            with timings.phase("preparation"):
                prepare(values, output)
        else:
            values.update(UV_OFFLINE="1", UV_NO_SYNC="1", NPM_CONFIG_OFFLINE="true")
        browser, browser_version = prepared_browser(values)
        with timings.phase("rendering"):
            render(corpus, values, output, timings, browser)
    print(
        json.dumps(
            {
                "result": "documentation_verified",
                "documents": len(corpus.documents),
                "rendered_mermaid_diagrams": len(corpus.diagrams),
                "browser_version": browser_version,
            }
        )
    )


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    main(sys.argv[1:])
