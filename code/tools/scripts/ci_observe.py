"""Collect optional Foundation timings and exchange only bounded delivery-v1 notices."""

import json
import os
import re
import time
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from uuid import uuid4

TITLE = "delivery-v1"
MAX_BYTES = 4096
MAX_PHASES = 32
JOBS = {
    "Native checks (ubuntu-24.04)": ("native", "ubuntu-24.04"),
    "Native checks (windows-2022)": ("native", "windows-2022"),
    "Windows validation (windows-2022)": ("native", "windows-2022"),
    "Linux image health and browser smoke": ("images", "ubuntu-24.04"),
    "Terraform tests, structure and security scan": ("terraform", "ubuntu-24.04"),
    "In-process end-to-end journey": ("e2e", "ubuntu-24.04"),
    "Candidate history": ("history", "ubuntu-24.04"),
    "Project checks": ("project", "ubuntu-24.04"),
    "Harness checks": ("harness", "ubuntu-latest"),
    "Dependency review": ("dependency-review", "ubuntu-latest"),
}
ACTIONS = {
    "pull_request": ("opened", "reopened", "synchronize", "ready_for_review"),
    "merge_group": ("checks_requested",),
    "push": ("push",),
    "workflow_dispatch": ("workflow_dispatch",),
    "schedule": ("schedule",),
}
FIELDS = {"run", "attempt", "job", "os", "event", "action", "head", "tested", "cache", "phases"}
PHASE_FIELDS = {"id", "ordinal", "elapsed_ms", "outcome"}
COUNTERS = {"passed", "failed", "skipped"}
PHASES = {
    "native": (
        "prepare",
        "check",
        "frontend",
        "test",
        "tools",
        "backend",
        "management",
        "browser",
        "probe",
        "docs",
        "audit",
    ),
    "images": ("prepare", "frontend", "build", "smoke", "scan", "audit"),
    "terraform": ("prepare", "environment", "structure", "terraform", "scan", "pester"),
    "e2e": ("prepare", "journey"),
    "history": ("history",),
    "harness": ("harness",),
    "dependency-review": ("dependency-review",),
    "project": ("project",),
}


def _integer(value: object, low: int, high: int) -> bool:
    return type(value) is int and low <= value <= high


def _valid_phase(phase: dict) -> bool:
    if not isinstance(phase, dict) or phase.keys() not in (PHASE_FIELDS, PHASE_FIELDS | COUNTERS):
        return False
    return (
        _integer(phase["ordinal"], 1, MAX_PHASES)
        and _integer(phase["elapsed_ms"], 0, 6 * 3600 * 1000)
        and phase["outcome"] in ("success", "failure", "cancelled", "skipped", "timed_out")
        and all(_integer(phase[k], 0, 2**31 - 1) for k in COUNTERS & phase.keys())
    )


def _valid(payload: dict) -> bool:
    if not isinstance(payload, dict) or not FIELDS <= payload.keys():
        return False
    event = payload["event"]
    if not isinstance(event, str) or payload["action"] not in ACTIONS.get(event, ()):
        return False
    if event == "pull_request":
        if payload.keys() != FIELDS | {"base", "draft"} or type(payload["draft"]) is not bool:
            return False
        if payload["head"] == payload["tested"]:
            return False
        if payload["action"] == "ready_for_review" and payload["draft"]:
            return False
    elif payload.keys() != FIELDS:
        return False
    if event in ("push", "merge_group", "schedule") and payload["head"] != payload["tested"]:
        return False
    for k in {"head", "base", "tested"} & payload.keys():
        if not isinstance(payload[k], str) or not re.fullmatch("[0-9a-f]{40}", payload[k]):
            return False
    phases = payload["phases"]
    if (
        not _integer(payload["run"], 1, 2**63 - 1)
        or not _integer(payload["attempt"], 1, 1000)
        or (payload["job"], payload["os"]) not in JOBS.values()
        or payload["cache"] not in ("hit", "partial", "miss", "unknown", "not-applicable")
        or not isinstance(phases, list)
        or len(phases) > MAX_PHASES
    ):
        return False
    seen = set()
    for phase in phases:
        if not _valid_phase(phase) or phase["id"] not in PHASES[payload["job"]]:
            return False
        key = phase["id"], phase["ordinal"]
        if key in seen:
            return False
        seen.add(key)
    return True


def encode(payload: dict) -> str:
    """Return a single ASCII line or raise without including the rejected data."""
    if not _valid(payload):
        raise ValueError("Invalid delivery notice")
    text = json.dumps(payload, separators=(",", ":"), allow_nan=False)
    if len(text) > MAX_BYTES:
        raise ValueError("Oversized delivery notice")
    return text


def _unique(pairs: list[tuple]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate field")
    return result


def decode(annotations: list[dict]) -> dict | None:
    """Accept exactly one matching notice from a single provider check."""
    if not isinstance(annotations, list):
        return None
    matches = (a for a in annotations if isinstance(a, dict) and a.get("title") == TITLE)
    match = next(matches, None)
    if not match or match.get("annotation_level") != "notice" or next(matches, None):
        return None
    text = match.get("message")
    if (
        not isinstance(text, str)
        or len(text) > MAX_BYTES
        or not text.isascii()
        or not text.isprintable()
    ):
        return None
    try:
        payload = json.loads(text, object_pairs_hook=_unique)
    except ValueError, RecursionError:
        return None
    return payload if _valid(payload) else None


def emit(payload: dict, write: Callable[[str], object] = print) -> bool:
    """Best effort only: a failed observation must not replace the command's result."""
    try:
        write(f"::notice title={TITLE}::{encode(payload)}")
    except Exception:
        return False
    return True


class Recorder:
    """Time bounded subphases. Callers may supply aggregate counts, never raw test results."""

    def __init__(self, clock: Callable[[], int] = time.monotonic_ns):
        self.clock = clock
        self.phases: list[dict] = []

    @contextmanager
    def phase(self, name: str) -> Iterator[dict]:
        counts = {}
        try:
            start = self.clock()
        except Exception:
            start = None
        if start is None:
            yield counts
            return
        outcome = "failure"
        try:
            yield counts
            outcome = "success"
        finally:
            try:
                elapsed = (self.clock() - start) // 1_000_000
                ordinal = 1 + sum(p["id"] == name for p in self.phases)
                phase = {"id": name, "ordinal": ordinal, "elapsed_ms": elapsed, "outcome": outcome}
                if (
                    len(self.phases) < MAX_PHASES
                    and any(name in ids for ids in PHASES.values())
                    and counts.keys() <= COUNTERS
                    and _valid_phase(phase | counts)
                ):
                    self.phases.append(phase | counts)
            except Exception:
                # Catch recording failures only, never the exception from the measured work.
                pass


def cache_state(evidence: str | None, *, enabled=True) -> str:
    if not enabled:
        return "not-applicable"
    return {"true": "hit", "false": "miss", "partial": "partial"}.get(evidence, "unknown")


def read_phases(directory: Path) -> list[dict]:
    """Read only this job's sequential, bounded delivery records, never browser profiles."""
    phases = []
    ordinals = Counter()
    for index in range(MAX_PHASES):
        path = directory / f"delivery-{index}.json"
        if not path.is_file() or path.is_symlink():
            break
        with path.open("rb") as stream:
            phase = json.loads(stream.read(MAX_BYTES + 1), object_pairs_hook=_unique)
        if not _valid_phase(phase) or not any(phase["id"] in ids for ids in PHASES.values()):
            raise ValueError("Invalid local phase")
        ordinals[phase["id"]] += 1
        if phase["ordinal"] != ordinals[phase["id"]]:
            raise ValueError("Invalid local ordinal")
        phases.append(phase)
    return phases


@contextmanager
def local_phase(name: str):
    """Opt in with an empty, private job directory. Never intercept the command exception."""
    directory = os.environ.get("CI_DELIVERY_DIR")
    if not directory:
        yield {}
        return
    recorder = Recorder()
    try:
        with recorder.phase(name) as counts:
            yield counts
    finally:
        with suppress(Exception):
            (phase,) = recorder.phases
            root = Path(directory)
            previous = read_phases(root)
            if len(previous) < MAX_PHASES:
                phase["ordinal"] = 1 + sum(p["id"] == name for p in previous)
                with (root / f"delivery-{len(previous)}.json").open(
                    "x", encoding="ascii"
                ) as stream:
                    json.dump(phase, stream, separators=(",", ":"))


class TestCounts:
    """One result per pytest item. A teardown error supersedes the call outcome."""

    def __init__(self):
        self.items = {}

    def pytest_runtest_logreport(self, report):
        with suppress(Exception):
            if report.outcome == "failed":
                self.items[report.nodeid] = "failed"
            elif report.outcome == "skipped" or report.when == "call":
                self.items.setdefault(report.nodeid, report.outcome)

    def totals(self):
        counts = Counter(self.items.values())
        return {key: counts[key] for key in COUNTERS}


def pytest_configure(config):
    """Invoked as a plugin only for the observed pytest child, not its subprocesses."""
    with suppress(Exception):
        path = os.environ.pop("CI_DELIVERY_COUNTS", None)
        if not path:
            return
        counts = TestCounts()
        config.pluginmanager.register(counts)

        def finish():
            with suppress(Exception), Path(path).open("x", encoding="ascii") as stream:
                json.dump(counts.totals(), stream)

        config.add_cleanup(finish)


def observe_pytest(name: str, env: dict[str, str]):
    """Collect only three integers from the existing invocation, with no pytest flags."""
    return observe_counts(name, env, pytest=True)


@contextmanager
def observe_counts(name: str, env: dict[str, str], *, pytest=False):
    """Read aggregate counts from one child; a missing result leaves counts unknown."""
    path = None
    with suppress(Exception):
        directory = os.environ.get("CI_DELIVERY_DIR")
        if directory and (root := Path(directory).resolve()).is_dir():
            path = root / f"counts-{uuid4().hex}.json"
            env["CI_DELIVERY_COUNTS"] = str(path)
            if pytest:
                env.update(
                    PYTEST_PLUGINS=",".join(
                        filter(None, [env.get("PYTEST_PLUGINS"), "ci_observe"])
                    ),
                    PYTHONPATH=os.pathsep.join(
                        filter(None, [env.get("PYTHONPATH"), str(Path(__file__).parent)])
                    ),
                )
            env.pop("CI_DELIVERY_DIR", None)
    with local_phase(name) as counts:
        try:
            yield path is not None
        finally:
            if path is not None:
                with suppress(Exception):
                    if path.is_file() and not path.is_symlink() and path.stat().st_size <= 256:
                        with path.open("rb") as stream:
                            values = json.loads(stream.read(256), object_pairs_hook=_unique)
                        if values.keys() == COUNTERS and all(
                            _integer(v, 0, 2**31 - 1) for v in values.values()
                        ):
                            counts.update(values)
                with suppress(OSError):
                    path.unlink(missing_ok=True)
