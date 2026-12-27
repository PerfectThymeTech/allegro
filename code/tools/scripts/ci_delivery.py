"""Replay supplied Foundation history offline without retaining logs or arbitrary labels."""

import argparse
import io
import json
import math
import re
import statistics
import time
import zipfile
import zlib
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import asdict, dataclass, field, fields, replace
from datetime import UTC, datetime, timedelta
from itertools import chain
from typing import Any

from ci_observe import ACTIONS, JOBS, PHASES, _unique, _valid_phase, decode

REPOSITORY = "PerfectThymeTech/allegro"
FOUNDATION = "ci.yml"
WINDOWS = "windows-validation.yml"
WORKFLOW_IDS = {FOUNDATION: 398048547, WINDOWS: 457635107}
WORKFLOW_EVENTS = {
    FOUNDATION: ("pull_request", "merge_group", "push", "workflow_dispatch"),
    WINDOWS: ("schedule", "workflow_dispatch"),
}
BASELINE = ("native:ubuntu-24.04", "native:windows-2022", "images", "terraform", "e2e")
CORE = ("native:ubuntu-24.04", "images", "terraform", "e2e")
# Landed file blobs, not the PR head or the latest default-branch revision.
ORIGINAL = "423992ae6682b2de818150d275a6af6ccdc5c008"  # pragma: allowlist secret
UBUNTU = "4b9283f992c5c9a22341caa178baa29e2d121999"  # pragma: allowlist secret
COMBINED = "bed6734a18a7bef2281171e86785a7e43624e5dc"  # pragma: allowlist secret
STREAMLINED = "5fdb8b29beb50e1af665cf7040ab758f40906b0b"  # pragma: allowlist secret
WINDOWS_BLOB = "ef7c7901767b19fbc8a00a702b245f3cffd2d2b7"  # pragma: allowlist secret
INVENTORIES = {
    ORIGINAL: BASELINE,
    UBUNTU: CORE,
    COMBINED: CORE + ("history",),
    STREAMLINED: CORE + ("history",),
}
STEPS = {
    "Set up uv": "uv",
    "Set up pinned frontend and documentation runtime": "runtime",
    "Prepare independent locked environments": "prepare",
    "Prepare locked test environments": "prepare",
    "Prepare locked environments": "prepare",
    "Prepare locked tooling environment and the pinned credential-free Terraform": "prepare",
    "Check source and tooling regressions": "check",
    "Prepare real frontend and Chromium": "frontend",
    "Prepare frontend and browser tools": "frontend",
    "Test both applications and responsive shell": "test",
    "Test the management console and responsive shell": "test",
    "Test the management console without the browser tests": "test",
    "Test the management console in the browser": "test",
    "Test the conversation runtime": "test",
    "Prove starter assertion failure and restoration": "probe",
    "Validate documentation and render Mermaid": "docs",
    "Audit hashed Python and resolved frontend dependencies": "audit",
    "Build and exercise actual images": "images",
    "Audit dependencies and actual runtime/build images": "image-audit",
    "Validate environment files": "environment",
    "Validate the Terraform layout": "structure",
    (
        "Run fmt, validate, native tests and the Trivy configuration scan for every root and module"
    ): "terraform",
    "Run the Pester tests of the identity script": "pester",
    "Run the journey of both live applications with fake ports": "journey",
    "Unit tests (gate ledger, SDD gates, action pins, agent rules)": "harness",
    "Review dependency changes": "dependency-review",
    "Require every application job to pass": "project",
    "Check introduced commits and the full candidate": "history",
    "Summarize delivery": "summary",
}
EVENTS = {
    "pull_request": "pr",
    "merge_group": "queue",
    "push": "main",
    "workflow_dispatch": "manual",
    "schedule": "scheduled",
}
OUTCOMES = (
    "success",
    "failure",
    "cancelled",
    "timed_out",
    "skipped",
    "neutral",
    "action_required",
    "stale",
    "startup_failure",
)
SIGNAL_OUTCOMES = ("success", "failure", "timed_out")
NON_SIGNAL_OUTCOMES = tuple(
    outcome for outcome in (*OUTCOMES, "unknown") if outcome not in SIGNAL_OUTCOMES
)


@dataclass
class Step:
    id: str
    ordinal: int
    started_at: str | None
    completed_at: str | None
    outcome: str | None
    elapsed_ms: int | None
    reason: str | None


@dataclass
class Job:
    id: int
    name: str
    os: str
    created_at: str | None
    started_at: str | None
    completed_at: str | None
    conclusion: str | None
    queue_s: float | None
    execution_s: float | None
    steps: list[Step]
    reason: str | None
    observation_reason: str | None
    cache: str = "unknown"
    phases: list[dict] = field(default_factory=list)
    checkout: str | None = None

    @property
    def leg(self) -> str:
        return f"native:{self.os}" if self.name == "native" else self.name


@dataclass
class Attempt:
    number: int
    conclusion: str | None
    reason: str | None = None
    started_at: str | None = None
    updated_at: str | None = None
    jobs: dict[int, Job] = field(default_factory=dict)
    missing: dict[str, str] = field(default_factory=dict)


@dataclass
class Run:
    repository: str
    workflow_id: int
    id: int
    event: str
    created_at: str | None
    conclusion: str | None
    head: str | None
    pr: int | None
    base: str | None
    tested: str | None
    workflow_sha: str | None
    required: tuple[str, ...] | None
    attempts: dict[int, Attempt]
    action: str | None = None
    draft: bool | None = None
    candidate_reason: str | None = None
    project_s: float | None = None
    required_s: float | None = None
    exclusion: str | None = None
    first_failure_s: float | None = None
    failure_source: str | None = None
    sdd_completed_at: str | None = None
    sdd_conclusion: str | None = None

    @property
    def retries(self) -> int:
        return len(self.attempts) - 1

    @property
    def event_class(self) -> str:
        if self.event == "pull_request" and self.draft is not None:
            return "pr-draft" if self.draft else "pr-ready"
        return EVENTS[self.event]


def _positive(value: object) -> bool:
    return type(value) is int and 0 < value < 2**63


def _sha(value: object) -> str | None:
    return value if isinstance(value, str) and re.fullmatch("[0-9a-f]{40}", value) else None


def _outcome(raw: dict) -> str | None:
    value = raw.get("conclusion")
    return value if value is None or value in OUTCOMES else "unknown"


def _clock(value: object) -> str | None:
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}(-[0-9]{2}){2}T[0-9:]{8}Z", value):
        try:
            datetime.fromisoformat(value)
            return value
        except ValueError:
            pass
    return None


def _seconds(start: str | None, end: str | None) -> float | None:
    if start is None or end is None or end < start:
        return None
    return (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()


def _job_intervals(
    run_created: str | None, created: str | None, start: str | None, end: str | None
) -> tuple[float | None, float | None, bool]:
    """Queue and execution seconds, or neither when the known clocks are out of order."""
    known = [clock for clock in (run_created, created, start, end) if clock]
    if known != sorted(known):
        return None, None, False
    return _seconds(created, start), _seconds(start, end), True


def _step_ms(
    before: str | None, after: str | None, start: str | None, end: str | None
) -> tuple[int | None, bool]:
    """Elapsed milliseconds, and whether the step escapes its job's interval."""
    outside = bool((before and start and before < start) or (after and end and after > end))
    seconds = None if outside else _seconds(before, after)
    return (None if seconds is None else int(seconds * 1000)), outside


def _steps(rows: list[dict], start: str | None, end: str | None) -> list[Step]:
    counts = Counter()
    steps = []
    for row in rows:
        name = STEPS.get(row.get("name"), "unknown")
        counts[name] += 1
        before, after = _clock(row.get("started_at")), _clock(row.get("completed_at"))
        elapsed, outside = _step_ms(before, after, start, end)
        reason = None
        if outside:
            reason = "invalid"
        elif elapsed is None:
            reason = (
                "invalid" if row.get("started_at") and row.get("completed_at") else "unavailable"
            )
        steps.append(
            Step(
                name,
                counts[name],
                before,
                after,
                _outcome(row),
                elapsed,
                reason,
            )
        )
    return steps


def _job(raw: dict, run_created: str | None, workflow: str, repository: str) -> Job:
    label = raw.get("name")
    name, os = JOBS.get(label, ("unknown", "unknown"))
    if workflow == WINDOWS:
        if label != "Windows validation (windows-2022)":
            name, os = "unknown", "unknown"
    elif label == "Candidate package history":
        name, os = "history", "ubuntu-24.04"
    elif label == "Repository package history":
        name, os = "repository-history", "ubuntu-24.04"
    elif label == "Windows validation (windows-2022)" or (
        repository == REPOSITORY and label == "Candidate history"
    ):
        name, os = "unknown", "unknown"
    fields = ("created_at", "started_at", "completed_at")
    created, start, end = clocks = tuple(_clock(raw.get(key)) for key in fields)
    queue, execution, ordered = _job_intervals(run_created, *clocks)
    reason = None
    if not ordered or any(
        raw.get(key) is not None and clock is None
        for key, clock in zip(fields, clocks, strict=True)
    ):
        reason = "invalid"
    elif not start:
        reason = "not-started"
    elif not end:
        reason = "interrupted" if _outcome(raw) else "unavailable"
    elif not created:
        reason = "unavailable"
    steps = _steps(raw.get("steps") or [], start, end)
    emitted = any(s.id == "summary" and s.outcome in ("success", "failure") for s in steps)
    return Job(
        raw["id"],
        name,
        os,
        created,
        start,
        end,
        _outcome(raw),
        queue,
        execution,
        steps,
        reason,
        "missing" if emitted else reason or "unavailable",
    )


def _executions(run: Run, pages: Mapping[int, list[dict]]) -> dict[int, dict]:
    """Index by execution ID, never by the attempt page a carried result appeared on."""
    unique = {}
    conflicts = set()
    for page, rows in pages.items():
        if not _positive(page) or page not in run.attempts:
            raise ValueError("Invalid attempt page")
        for row in rows:
            number, job_id = row.get("run_attempt"), row.get("id")
            if (
                not _positive(job_id)
                or not _positive(number)
                or number > page
                or not _positive(row.get("run_id"))
                or row["run_id"] != run.id
            ):
                run.attempts[page].reason = "invalid"
                continue
            previous = unique.setdefault(job_id, row)
            if previous != row:
                conflicts.add(job_id)
                run.attempts[previous["run_attempt"]].reason = "invalid"
                run.attempts[number].reason = "invalid"
    for job_id in conflicts:
        del unique[job_id]
    return unique


def _phases_fit(job: Job, phases: list[dict]) -> bool:
    """A phase cannot outlast its job; provider clocks have one-second precision."""
    return job.execution_s is None or all(
        p["elapsed_ms"] <= (job.execution_s + 1) * 1000 for p in phases
    )


def _join(run: Run, rows: dict[int, dict], annotations: Mapping[int, list[dict]]) -> None:
    """Bind via provider check IDs, never fetch a supplied URL or trust a job title alone."""
    prefix = f"https://api.github.com/repos/{run.repository}/check-runs/"
    references = Counter(
        row["check_run_url"] for row in rows.values() if isinstance(row.get("check_run_url"), str)
    )
    matched = []
    dispatch = run.event == "workflow_dispatch"
    for row in rows.values():
        url = row.get("check_run_url")
        if not isinstance(url, str) or not url.startswith(prefix):
            continue
        suffix = url[len(prefix) :]
        if not re.fullmatch("[1-9][0-9]{0,18}", suffix):
            continue
        notices = annotations.get(int(suffix))
        if not notices:
            continue
        job = run.attempts[row["run_attempt"]].jobs[row["id"]]
        notice = decode(notices) if references[url] == 1 else None
        # On dispatch only candidate history resolves the PR test merge. Other jobs use HEAD.
        expected = run.head if dispatch and job.name != "history" else run.tested
        if (
            not notice
            or not job.started_at
            or job.reason == "invalid"
            or notice["run"] != run.id
            or notice["attempt"] != row["run_attempt"]
            or (notice["job"], notice["os"]) != (job.name, job.os)
            or notice["event"] != run.event
            or notice["head"] != run.head
            or notice.get("base") != run.base
            or (expected and notice["tested"] != expected)
            or (dispatch and job.name == "history" and notice["tested"] == run.head)
            or not _phases_fit(job, notice["phases"])
        ):
            job.observation_reason = "invalid"
            continue
        matched.append((job, notice))
    if not matched:
        return
    identities = {
        (p["tested"], p["action"], p.get("draft"))
        for job, p in matched
        if not dispatch or job.name == "history"
    }
    if dispatch and not identities:
        identities.add((run.tested or run.head, "workflow_dispatch", None))
    if len(identities) != 1:
        run.candidate_reason = "invalid"
        for job, _ in matched:
            job.observation_reason = "invalid"
        return
    run.tested, run.action, run.draft = identities.pop()
    for job, notice in matched:
        job.checkout = notice["tested"]
        job.cache = notice["cache"]
        job.phases = notice["phases"]
        job.observation_reason = None


def _matches_source(raw: Mapping[str, object], repository: str, workflow: str) -> bool:
    if "repository" in raw and (
        not isinstance(raw["repository"], dict) or raw["repository"].get("full_name") != repository
    ):
        return False
    return (
        workflow in WORKFLOW_IDS
        and raw.get("path") == f".github/workflows/{workflow}"
        and raw.get("event") in WORKFLOW_EVENTS[workflow]
        and (repository != REPOSITORY or raw.get("workflow_id") == WORKFLOW_IDS[workflow])
    )


def normalize_run(
    raw: dict,
    jobs: Mapping[int, list[dict]],
    *,
    repository: str,
    workflow: str = FOUNDATION,
    workflow_sha: str | None = None,
    inventories: Mapping[tuple[str, str], tuple[str, ...] | bool] | None = None,
    tested: str | None = None,
    earlier: Sequence[dict] = (),
    annotations: Mapping[int, list[dict]] | None = None,
) -> Run:
    """Read one run, including unavailable pages and partial retries.

    Allegro uses reviewed landed blobs only. Other repositories can supply
    synthetic inventory maps for offline tests. Unknowns are not baselines.
    """
    event = raw.get("event")
    latest = raw.get("run_attempt")
    if (
        not all(_positive(raw.get(k)) for k in ("id", "workflow_id", "run_attempt"))
        or latest > 1000
        or not _matches_source(raw, repository, workflow)
        or (event == "push" and raw.get("head_branch") != "main")
        or not re.fullmatch(r"[\w.-]+/[\w.-]+", repository, re.ASCII)
    ):
        raise ValueError("Invalid Foundation run identity")
    head = _sha(raw.get("head_sha"))
    pulls = raw.get("pull_requests") or []
    pr = pulls[0] if len(pulls) == 1 and event == "pull_request" else {}
    if event in ("push", "merge_group"):
        tested = head
    details = {latest: raw}
    for detail in earlier:
        n = detail.get("run_attempt")
        if (
            not _positive(n)
            or n >= latest
            or n in details
            or not _matches_source(detail, repository, workflow)
            or any(detail.get(k) != raw.get(k) for k in ("id", "workflow_id", "head_sha", "event"))
        ):
            raise ValueError("Mismatched attempt identity")
        details[n] = detail
    attempts = {}
    for n in range(1, latest + 1):
        if n not in details:
            attempts[n] = Attempt(n, None, "unavailable")
            continue
        detail = details[n]
        attempts[n] = Attempt(
            n,
            _outcome(detail),
            started_at=_clock(detail.get("run_started_at")),
            updated_at=_clock(detail.get("updated_at")),
        )
    run = Run(
        repository,
        raw["workflow_id"],
        raw["id"],
        event,
        _clock(raw.get("created_at")),
        _outcome(raw),
        head,
        pr.get("number") if _positive(pr.get("number")) else None,
        _sha((pr.get("base") or {}).get("sha")),
        _sha(tested),
        None,
        None,
        attempts,
    )
    rows = _executions(run, jobs)
    for job_id, row in rows.items():
        attempts[row["run_attempt"]].jobs[job_id] = _job(row, run.created_at, workflow, repository)
    if annotations:
        _join(run, rows, annotations)
    for n, attempt in attempts.items():
        legs = [job.leg for job in attempt.jobs.values() if job.name != "unknown"]
        if len(set(legs)) != len(legs):
            attempt.reason = "invalid"
        elif n not in jobs:
            attempt.reason = attempt.reason or "unavailable"
        elif not attempt.jobs:
            attempt.reason = attempt.reason or "not-started"
    _inventory(run, workflow_sha, inventories)
    if not run.tested and not run.candidate_reason:
        run.candidate_reason = attempts[latest].reason or "unavailable"
    return run


def _landed_inventory(run):
    if run.workflow_id != WORKFLOW_IDS[FOUNDATION] or run.event not in WORKFLOW_EVENTS[FOUNDATION]:
        return None
    if run.action == "ready_for_review" and run.workflow_sha not in (COMBINED, STREAMLINED):
        return None
    return INVENTORIES.get(run.workflow_sha)


def _inventory(run, workflow_sha, inventories):
    run.workflow_sha = _sha(workflow_sha) if run.tested else None
    inventory = None
    if run.repository == REPOSITORY:
        inventory = _landed_inventory(run)
        if (
            workflow_sha
            and not inventory
            and not (run.workflow_id == WORKFLOW_IDS[WINDOWS] and run.workflow_sha == WINDOWS_BLOB)
        ):
            run.candidate_reason = run.candidate_reason or "unavailable"
    elif inventories is not None and run.workflow_sha:
        inventory = inventories.get((run.workflow_sha, run.event))
    if type(inventory) is bool:
        inventory = BASELINE + (("history",) if inventory else ())
    run.required = inventory
    for attempt in run.attempts.values():
        legs = {job.leg for job in attempt.jobs.values()}
        reason = "unavailable" if attempt.reason == "unavailable" else "not-started"
        attempt.missing = {leg: reason for leg in inventory or () if leg not in legs}


def _stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def previous_week(cutoff: str) -> tuple[str, str]:
    now = datetime.fromisoformat(cutoff)
    end = now.replace(hour=0, minute=0, second=0) - timedelta(days=now.weekday())
    return _stamp(end - timedelta(days=7)), _stamp(end)


class Incomplete(Exception):
    """A bounded read could not complete. Never expose response or exception text."""


class Spanning(Incomplete):
    """Retry `number` is not proven to start after cutoff, so it was running at cutoff."""

    def __init__(self, number: int):
        super().__init__()
        self.number = number


MAX_RESPONSE = 8 * 1024 * 1024


def _response_budget(value: object, remaining: int) -> int:
    """Count compact JSON bytes without serializing an entire decoded value."""
    if remaining < 0:
        raise Incomplete
    if isinstance(value, str):
        remaining -= 2  # Quotes; even an unescaped character takes a byte.
        if len(value) > remaining:
            raise Incomplete
        for offset in range(0, len(value), 4096):
            remaining -= len(json.dumps(value[offset : offset + 4096])) - 2
            if remaining < 0:
                raise Incomplete
    elif isinstance(value, list):
        remaining -= 2 + max(0, len(value) - 1)  # Brackets and commas.
        for item in value:
            remaining = _response_budget(item, remaining)
    elif isinstance(value, dict):
        remaining -= 2 + max(0, len(value) - 1) + len(value)  # Braces, commas and colons.
        for key, item in value.items():
            if not isinstance(key, str):
                raise Incomplete
            remaining = _response_budget(key, remaining)
            remaining = _response_budget(item, remaining)
    elif value is None or isinstance(value, (int, float)):
        remaining -= len(json.dumps(value, allow_nan=False))
    else:
        raise Incomplete
    if remaining < 0:
        raise Incomplete
    return remaining


class Reader:
    """One shared request/time budget for discovery, detail, retries and slice reads."""

    def __init__(
        self, repository, fetch, *, workflow=FOUNDATION, limit=850, seconds=300, reserve=50
    ):
        if not callable(fetch):
            raise TypeError("offline source required")
        if workflow not in (FOUNDATION, WINDOWS):
            raise ValueError("Unknown reporting source")
        self.workflow = workflow
        if not re.fullmatch(r"[\w-]+/[\w.-]+", repository, re.ASCII) or repository.split("/")[
            1
        ] in (".", ".."):
            raise ValueError("Invalid repository")
        self.repository = repository
        self.fetch = fetch
        self.left = limit
        self.reserve = reserve
        self.deadline = time.monotonic() + seconds
        self.cache = {}

    def get(self, path: str, **params: object) -> Any:
        if self.left <= 0 or time.monotonic() >= self.deadline:
            raise Incomplete
        self.left -= 1
        try:
            value, remaining = self.fetch(path, params)
            self.left = min(self.left, remaining - self.reserve)
            _response_budget(value, MAX_RESPONSE)
            return value
        except ValueError, OSError, RecursionError:
            raise Incomplete from None

    def once(self, path, **params):
        key = (path, tuple(params.items()))
        if key not in self.cache:
            self.cache[key] = self.get(path, **params)
        return self.cache[key]

    def pages(self, path, key=None, **params):
        rows = []
        for page in range(1, 11):
            data = self.get(path, page=page, per_page=100, **params)
            batch = data[key] if key else data
            if not isinstance(batch, list) or len(batch) > 100:
                raise Incomplete
            rows.extend(batch)
            if key and len(rows) == data["total_count"] or not key and len(batch) < 100:
                return rows
            if len(batch) < 100:
                break
        raise Incomplete

    def discover(self, start, end, found=None):
        """Split at the Actions search cap. REST date ranges include both endpoints.

        Rows from completed pages stay in ``found`` by ID when a later page fails.
        """
        found = {} if found is None else found
        a, b = map(datetime.fromisoformat, (start, end))
        path = f"actions/workflows/{self.workflow}/runs"
        created = f"{start}..{_stamp(b - timedelta(seconds=1))}"
        first = self.get(path, created=created, page=1, per_page=100)
        total = first["total_count"]
        if total >= 1000:
            try:
                half = int((b - a).total_seconds()) // 2
                if not half:
                    raise Incomplete
                mid = _stamp(a + timedelta(seconds=half))
                self.discover(start, mid, found)
                self.discover(mid, end, found)
            except Exception:
                # The capped probe is only a fallback when its split cannot finish.
                try:
                    for key, row in _discovered(first).items():
                        found.setdefault(key, row)
                except Incomplete, KeyError, TypeError:
                    pass
                raise
            return list(found.values())
        ids = set()
        for page in range(1, (total + 99) // 100 + 1):
            data = first if page == 1 else self.get(path, created=created, page=page, per_page=100)
            batch = _discovered(data)
            found.update(batch)
            ids.update(batch)
        if len(ids) != total:
            raise Incomplete
        return list(found.values())


def _discovered(data):
    """A whole page or nothing: one malformed row must not discard completed pages."""
    rows = data["workflow_runs"]
    if not isinstance(rows, list) or len(rows) > 100:
        raise Incomplete
    for row in rows:
        if not isinstance(row, dict) or type(row.get("id")) is not int:
            raise Incomplete
        if not _clock(row.get("created_at")) or any(
            not isinstance(row.get(key), str | None) for key in ("event", "head_sha")
        ):
            raise Incomplete
    return {row["id"]: row for row in rows}


def _current_job(reader, run_id, attempt, job_id):
    """Check runs carry no attempt: a stale check's job is absent from the current attempt."""
    path = f"actions/runs/{run_id}/attempts/{attempt}/jobs"
    if path not in reader.cache:
        reader.cache[path] = reader.pages(path, "jobs")
    return any(
        job.get("id") == job_id
        and job.get("run_id") == run_id
        and _positive(job.get("run_attempt"))
        and job["run_attempt"] <= attempt
        for job in reader.cache[path]
    )


def _sdd_at_cutoff(reader, source, cutoff):
    """The SDD attempt current at cutoff, and whether it had settled by then.

    A retry started after cutoff cannot replace earlier evidence; one already
    running at cutoff leaves the result unsettled.
    """
    number = source.get("run_attempt")
    if type(number) is not int or not 1 <= number <= 1000:
        return None, False
    current = source
    while True:
        updated = _clock(current.get("updated_at"))
        if not updated:
            raise Incomplete
        if number == 1 or updated <= cutoff:
            return current, True
        started = _clock(current.get("run_started_at"))
        if not started:
            raise Incomplete
        if started <= cutoff:
            return current, False
        number -= 1
        current = reader.once(f"actions/runs/{source['id']}/attempts/{number}")
        if current.get("run_attempt") != number or any(
            current.get(k) != source.get(k)
            for k in ("id", "workflow_id", "path", "event", "head_sha", "created_at")
        ):
            raise Incomplete


def _sdd(reader, run, until, cutoff):
    run.sdd_completed_at = run.sdd_conclusion = None
    if until <= run.created_at or not run.head or (run.event == "pull_request" and not run.pr):
        return
    path = f"commits/{run.head}/check-runs"
    if path not in reader.cache:
        reader.cache[path] = reader.pages(path, "check_runs", check_name="SDD gates", filter="all")
    matches: dict[int, tuple[str | None, str | None]] = {}
    for check in reader.cache[path]:
        match = re.fullmatch(
            rf"https://github.com/{re.escape(run.repository)}/actions/runs/([1-9][0-9]*)/job/([1-9][0-9]*)",
            check.get("details_url") or "",
        )
        if (
            not match
            or not _positive(check.get("id"))
            or check.get("name") != "SDD gates"
            or check.get("app", {}).get("slug") != "github-actions"
            or check["head_sha"] != run.head
            or (run.pr and [pr["number"] for pr in check["pull_requests"]] != [run.pr])
        ):
            continue
        source = reader.once(f"actions/runs/{match[1]}")
        created = _clock(source.get("created_at"))
        if (
            source["id"] != int(match[1])
            or source["path"] != ".github/workflows/sdd-gates.yml"
            or source["event"] != run.event
            or source["head_sha"] != run.head
            or not created
            or not run.created_at <= created < until
            or (run.pr and [pr["number"] for pr in source["pull_requests"]] != [run.pr])
        ):
            continue
        # Status, conclusion and job membership come from the attempt current at cutoff.
        source, settled = _sdd_at_cutoff(reader, source, cutoff)
        if source is None or not _current_job(
            reader, source["id"], source["run_attempt"], int(match[2])
        ):
            continue
        completed = _clock(check.get("completed_at"))
        # A check-run ID is not the Actions job ID in details_url.
        observation = (
            (completed, _outcome(check))
            if (
                settled
                and completed
                and created <= completed <= cutoff
                and check["status"] == "completed"
                and source.get("status") == "completed"
                and source.get("conclusion") == check.get("conclusion")
            )
            else (None, None)
        )
        if matches.setdefault(check["id"], observation) != observation:
            return
    if len(matches) == 1:
        run.sdd_completed_at, run.sdd_conclusion = next(iter(matches.values()))


def _signals(run: Run) -> None:
    run.exclusion = run.required_s = run.project_s = None
    jobs = [j for a in run.attempts.values() for j in a.jobs.values()]
    failures = []
    for job in jobs:
        if job.conclusion not in ("failure", "timed_out"):
            continue
        ends = [
            s.completed_at
            for s in job.steps
            if s.outcome in ("failure", "timed_out") and s.completed_at and not s.reason
        ]
        if ends:
            failures.append((min(ends), "step"))
        elif job.completed_at and job.reason != "invalid":
            failures.append((job.completed_at, "job"))
    if run.sdd_completed_at and run.sdd_conclusion in ("failure", "timed_out"):
        failures.append((run.sdd_completed_at, "job"))
    run.first_failure_s = run.failure_source = None
    if failures:
        earliest, run.failure_source = min(failures)
        run.first_failure_s = _seconds(run.created_at, earliest)
    if run.event in ("workflow_dispatch", "schedule"):
        run.exclusion = "diagnostic"
        return
    if run.conclusion not in SIGNAL_OUTCOMES:
        run.exclusion = run.conclusion or "unfinished"
        return
    signal_ends = []
    latest = run.attempts[len(run.attempts)]
    for name in ("project", "harness", "dependency-review"):
        results = [j for j in latest.jobs.values() if j.name == name]
        if len(results) != 1:
            run.exclusion = name
            return
        job = results[0]
        if (
            not job.completed_at
            or not job.started_at
            or job.reason == "invalid"
            or job.conclusion not in SIGNAL_OUTCOMES
        ):
            run.exclusion = name
            return
        signal_ends.append(job.completed_at)
        if name == "project":
            run.project_s = _seconds(run.created_at, job.completed_at)
    if run.event in ("pull_request", "merge_group"):
        if not run.sdd_completed_at or run.sdd_conclusion not in SIGNAL_OUTCOMES:
            run.exclusion = "sdd"
            return
        signal_ends.append(run.sdd_completed_at)
    run.required_s = _seconds(run.created_at, max(signal_ends))


def _options(reader, raw, inventories):
    options = {
        "repository": reader.repository,
        "workflow": reader.workflow,
        "inventories": inventories,
    }
    if reader.workflow == WINDOWS:
        # The separate native workflow checks out its event SHA, never a PR test merge.
        options["tested"] = raw["head_sha"]
    return options


def _partial(reader, raw, cutoff, inventories):
    """Identity and creation only; nothing the provider changed after cutoff."""
    if not _clock(raw.get("updated_at")) or raw["updated_at"] > cutoff:
        raw = dict(
            raw, run_attempt=1, status=None, conclusion=None, updated_at=None, run_started_at=None
        )
    return normalize_run(raw, {}, **_options(reader, raw, inventories))


def _read_run(reader, raw, result, inventories):
    options = _options(reader, raw, inventories)
    run = normalize_run(raw, {}, **options)
    # Keep the discovered identity, creation time and outcome if detail reads stop.
    result.runs[run.id] = run
    pages, earlier, annotations = {}, [], {}
    for n in run.attempts:
        path = f"actions/runs/{run.id}/attempts/{n}"
        if n < len(run.attempts):
            earlier.append(reader.get(path))
        pages[n] = reader.pages(path + "/jobs", "jobs")
    for record in chain(earlier, chain.from_iterable(pages.values())):
        for item in (record, *(record.get("steps") or [])):
            if any(
                _clock(item.get(key)) and item[key] > result.cutoff
                for key in (
                    "created_at",
                    "started_at",
                    "completed_at",
                    "updated_at",
                    "run_started_at",
                )
            ):
                raise Incomplete
    result.runs[run.id] = normalize_run(raw, pages, earlier=earlier, **options)
    for jobs in pages.values():
        for job in jobs:
            prefix = f"https://api.github.com/repos/{reader.repository}/check-runs/"
            url = job.get("check_run_url") or ""
            check = url.removeprefix(prefix)
            if (
                url.startswith(prefix)
                and re.fullmatch("[1-9][0-9]{0,18}", check)
                and int(check) not in annotations
            ):
                annotations[int(check)] = reader.pages(f"check-runs/{check}/annotations")
    run = normalize_run(raw, pages, earlier=earlier, annotations=annotations, **options)
    result.runs[run.id] = run
    revision = run.head if run.event == "workflow_dispatch" else run.tested
    if revision:
        blob = reader.once(f"contents/.github/workflows/{reader.workflow}", ref=revision)
        if reader.repository == REPOSITORY and blob.get("path") != raw["path"]:
            raise Incomplete
        _inventory(run, blob["sha"], inventories)
    return run


@dataclass
class Slice:
    repository: str
    start: str
    end: str
    cutoff: str
    workflow: str = FOUNDATION
    runs: dict[int, Run] = field(default_factory=dict)
    gaps: list[str] = field(default_factory=list)
    unfinished: list[int] = field(default_factory=list)
    cursor: int | None = None
    schema: int = 1
    pending_signals: list[int] = field(default_factory=list)


def _retry_after_cutoff(raw: dict[str, object], cutoff: str) -> bool:
    started = _clock(raw.get("run_started_at"))
    updated = _clock(raw.get("updated_at"))
    return bool(started and updated and cutoff < started <= updated)


def _settled(run: Run, cutoff: str) -> bool:
    """Every attempt was fully read and had finished by cutoff."""
    return all(
        a.conclusion is not None
        and a.reason != "unavailable"
        and a.updated_at is not None
        and a.updated_at <= cutoff
        for a in run.attempts.values()
    )


def _retained(run: Run, cutoff: str) -> bool:
    """Earlier attempts kept while a later retry spans cutoff; normalize_run never yields this."""
    return run.conclusion is None and _settled(run, cutoff)


def _at_cutoff(reader: Reader, raw: dict[str, object], cutoff: str) -> dict[str, object]:
    """Skip only attempts with a proven start after cutoff."""
    number = raw["run_attempt"]
    if type(number) is not int or not 1 <= number <= 1000 or not _positive(raw["id"]):
        raise Incomplete
    current = raw
    while True:
        updated = _clock(current.get("updated_at"))
        if not updated:
            raise Incomplete
        if updated <= cutoff:
            return current
        if number == 1:
            raise Incomplete
        if not _retry_after_cutoff(current, cutoff):
            raise Spanning(number)
        number -= 1
        current = reader.get(f"actions/runs/{raw['id']}/attempts/{number}")
        if (
            current.get("run_attempt") != number
            or not _matches_source(current, reader.repository, reader.workflow)
            or any(
                current[k] != raw[k]
                for k in ("id", "workflow_id", "event", "head_sha", "created_at")
            )
        ):
            raise Incomplete


def collect(reader, start, end, *, cutoff, previous=(), inventories=None):
    """Rediscover the full creation window, reusing only unchanged, settled observations."""
    _require(
        all(_clock(t) for t in (start, end, cutoff))
        and start < end <= cutoff
        and _seconds(start, end) <= 7 * 86400
    )
    result = Slice(reader.repository, start, end, cutoff, reader.workflow)
    if reader.workflow == WINDOWS:
        inventories = {}
    cache: dict[int, Run] = {}
    resume = None
    frozen: dict[int, Run] = {}
    for old in sorted(previous, key=lambda s: s.cutoff):
        if (
            old.repository == reader.repository
            and old.workflow == reader.workflow
            and old.cutoff <= cutoff
            and _seconds(old.cutoff, cutoff) < 14 * 86400
        ):
            same_window = (old.start, old.end) == (start, end)
            if same_window:
                resume = old.cursor
            gaps = set(old.gaps)
            pending = set(old.pending_signals)
            for key, run in old.runs.items():
                if f"run:{key}" in gaps and key not in pending and not _retained(run, old.cutoff):
                    cache.pop(key, None)
                else:
                    cache[key] = run
                    if same_window and old.cutoff == cutoff and key not in pending:
                        frozen[key] = run
    errors = (Incomplete, ValueError, TypeError, KeyError, AttributeError, IndexError)
    found: dict[object, dict[str, Any]] = {}
    discovered = True
    try:
        reader.discover(start, end, found)
    except errors:
        # Keep runs from completed pages; the window gap marks what is still unknown.
        discovered = False
        result.gaps.append(f"{start}..{end}")
    try:
        records = sorted(found.values(), key=lambda r: (r["created_at"], r["id"]))
    except errors:
        if discovered:
            result.gaps.append(f"{start}..{end}")
        return result
    following = {}
    windows = {}
    for raw in reversed(records):
        key = raw.get("event"), raw.get("head_sha")
        # A later occurrence outside this slice cannot lend its independent check.
        later, next_id = following.get(key, (end, None))
        if later == raw["created_at"] and next_id is not None:
            windows[next_id] = later
        windows[raw["id"]] = later
        following[key] = raw["created_at"], raw["id"]
    if resume is not None:
        index = next((n for n, r in enumerate(records) if r["id"] == resume), 0)
        records = records[index:] + records[:index]
    for raw in sorted(records, key=lambda r: r["id"] in cache):
        i = raw["id"]
        refreshing = False
        try:
            if not start <= raw["created_at"] < end or not _matches_source(
                raw, reader.repository, reader.workflow
            ):
                raise Incomplete
            cached = cache.get(i)
            pulls = raw.get("pull_requests") or []
            pr = pulls[0] if raw["event"] == "pull_request" and len(pulls) == 1 else {}
            if cached is not None and not (
                cached.event == raw["event"]
                and cached.head == raw["head_sha"]
                and cached.workflow_id == raw["workflow_id"]
                and cached.created_at == raw["created_at"]
                and cached.pr == pr.get("number")
                and cached.base == _sha((pr.get("base") or {}).get("sha"))
            ):
                cached = None
            frozen_retry = (
                cached is not None
                and cached.conclusion is not None
                and frozen.get(i) is cached
                # With intervening attempts, check each start before reusing the slice.
                and type(raw["run_attempt"]) is int
                and raw["run_attempt"] == len(cached.attempts) + 1 <= 1000
                and _retry_after_cutoff(raw, cutoff)
            )
            if not frozen_retry:
                result.runs[i] = _partial(reader, raw, cutoff, inventories)
                try:
                    raw = _at_cutoff(reader, raw, cutoff)
                except Spanning as spanning:
                    if (
                        cached is not None
                        and len(cached.attempts) == spanning.number - 1
                        and _settled(cached, cutoff)
                    ):
                        # Keep verified earlier executions for demand and first failure.
                        # The run stays unfinished; its independent check is not rejoined.
                        retained = deepcopy(cached)
                        retained.conclusion = None
                        retained.sdd_completed_at = retained.sdd_conclusion = None
                        _inventory(retained, retained.workflow_sha, inventories)
                        result.runs[i] = retained
                    raise
            unchanged = frozen_retry or (
                cached is not None
                and cached.conclusion is not None
                and len(cached.attempts) == raw["run_attempt"]
                and cached.conclusion == raw["conclusion"]
                and cached.attempts[len(cached.attempts)].updated_at == raw["updated_at"]
            )
            if cached is not None and unchanged:
                run = deepcopy(cached)
                _inventory(run, run.workflow_sha, inventories)
            else:
                run = _read_run(reader, raw, result, inventories)
            result.runs[i] = run
            # During a quota continuation, reuse completed lookups at this exact cutoff.
            # A fresh pass still refreshes independent signals even for unchanged runs.
            resumed = (
                (resume is not None or frozen_retry)
                and unchanged
                and frozen.get(i) is cached
                and (not run.sdd_completed_at or run.sdd_completed_at < windows[i])
            )
            deferred = False
            if run.event in ("pull_request", "merge_group") and run.conclusion != "cancelled":
                if not discovered:
                    # A missing page may hold the next occurrence that bounds this join,
                    # so neither a fresh nor a cached join is evidence yet.
                    run.sdd_completed_at = run.sdd_conclusion = None
                    deferred = True
                elif not resumed:
                    refreshing = True
                    _sdd(reader, run, windows[i], cutoff)
                    refreshing = False
            _signals(run)
            if deferred:
                result.pending_signals.append(i)
            if not run.conclusion or run.exclusion == "sdd" or deferred:
                result.unfinished.append(i)
        except errors:
            if i in result.runs:
                _signals(result.runs[i])
                if refreshing:
                    # Independent checks can be retried without paying for settled jobs again.
                    result.pending_signals.append(i)
            result.gaps.append(f"run:{i}" if _positive(i) else "invalid")
            if _positive(i):
                result.cursor = result.cursor or i
                result.unfinished.append(i)
    result.runs = dict(sorted(result.runs.items(), key=lambda item: (item[1].created_at, item[0])))
    result.unfinished.sort()
    result.pending_signals.sort()
    return result


MAX_SLICE = 32 * 1024 * 1024


def trusted_artifact(artifact, source, repository, cutoff):
    """Source is independently retrieved Actions metadata, not part of the archive."""
    if not isinstance(artifact, dict) or not isinstance(source, dict):
        return False
    workflow_run = artifact.get("workflow_run")
    source_repository = source.get("repository")
    if not isinstance(workflow_run, dict) or not isinstance(source_repository, dict):
        return False

    created = _clock(artifact.get("created_at"))
    return bool(
        created
        and _clock(cutoff)
        and timedelta(0)
        <= datetime.fromisoformat(cutoff) - datetime.fromisoformat(created)
        < timedelta(days=14)
        and artifact.get("expired") is False
        and _positive(artifact.get("size_in_bytes"))
        and artifact["size_in_bytes"] <= MAX_RESPONSE
        and _positive(source.get("id"))
        and source["id"] == workflow_run.get("id")
        and source_repository.get("full_name") == repository
        and source.get("event") == "schedule"
        and source.get("head_branch") == "main"
        and source.get("path") == ".github/workflows/ci-delivery.yml"
        and source.get("status") == "completed"
        and source.get("conclusion") == "success"
    )


def read_artifact(content, artifact, source, repository, cutoff):
    if not trusted_artifact(artifact, source, repository, cutoff) or len(content) > MAX_RESPONSE:
        raise ValueError("Rejected reporting archive")
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            (entry,) = archive.infolist()
            if (
                entry.filename != "delivery.json"
                or entry.file_size > MAX_SLICE
                or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
            ):
                raise ValueError("Invalid reporting archive")
            with archive.open(entry) as stream:
                payload = stream.read(MAX_SLICE + 1)
    except zipfile.BadZipFile, RuntimeError, OSError, EOFError, ValueError, zlib.error:
        raise ValueError("Invalid reporting archive") from None
    return load_slice(payload, repository=repository, cutoff=cutoff)


def dump_slice(data: Slice) -> bytes:
    content = json.dumps(asdict(data), allow_nan=False, separators=(",", ":")).encode()
    if len(content) > MAX_SLICE:
        raise ValueError("Oversized interval")
    return content


def _require(condition: object) -> None:
    if not condition:
        raise ValueError("Invalid reporting slice")


def _record(cls, values):
    _require(values.keys() == {f.name for f in fields(cls)})
    for key, value in values.items():
        if key.endswith("_at") and value is not None:
            _require(_clock(value))
        if key in ("conclusion", "sdd_conclusion", "outcome"):
            _require(value in (*OUTCOMES, None, "unknown"))
        if key.endswith("_s") or key == "elapsed_ms":
            _require(value is None or type(value) in (int, float) and 0 <= value < 2**53)
        if key.endswith("reason"):
            _require(
                value in (None, "invalid", "missing", "unavailable", "not-started", "interrupted")
            )
    return cls(**values)


def _restore_run(values, repository):
    run = _record(Run, values)
    _require(run.repository == repository and _positive(run.id) and _positive(run.workflow_id))
    _require(
        run.event in EVENTS and (run.action is None or run.action in ACTIONS.get(run.event, ()))
    )
    _require(run.draft is None or type(run.draft) is bool)
    _require(run.pr is None or _positive(run.pr))
    _require(all(v is None or _sha(v) for v in (run.head, run.base, run.tested, run.workflow_sha)))
    _require(run.failure_source in (None, "step", "job"))
    _require(
        run.exclusion
        in (
            None,
            "project",
            "harness",
            "dependency-review",
            "sdd",
            "diagnostic",
            "unfinished",
            *NON_SIGNAL_OUTCOMES,
        )
    )
    legs = set(BASELINE) | {"history"}
    if run.required is not None:
        _require(isinstance(run.required, list) and set(run.required) <= legs)
        run.required = tuple(run.required)
    seen = set()
    _require(0 < len(run.attempts) <= 1000)
    attempts = {}
    for n in range(1, len(run.attempts) + 1):
        attempt = _record(Attempt, run.attempts[str(n)])
        _require(_positive(attempt.number) and attempt.number == n)
        _require(
            attempt.missing.keys() <= legs
            and all(reason in ("unavailable", "not-started") for reason in attempt.missing.values())
        )
        jobs = {}
        for key, row in attempt.jobs.items():
            # Older v1 slices predate explicit per-job checkout observations.
            row.setdefault("checkout", None)
            job = _record(Job, row)
            _require(job.checkout is None or _sha(job.checkout))
            _require(_positive(job.id) and str(job.id) == key and job.id not in seen)
            seen.add(job.id)
            _require(
                (job.name, job.os) in JOBS.values()
                or (job.name, job.os)
                in (("unknown", "unknown"), ("repository-history", "ubuntu-24.04"))
            )
            _require(job.cache in ("hit", "miss", "partial", "not-applicable", "unknown"))
            # Durations are derived facts: rederive them so a slice cannot outlast its clocks.
            queue, execution, ordered = _job_intervals(
                run.created_at, job.created_at, job.started_at, job.completed_at
            )
            _require((job.queue_s, job.execution_s) == (queue, execution))
            _require(ordered or job.reason == "invalid")
            _require(
                isinstance(job.phases, list)
                and len(job.phases) <= 32
                and all(_valid_phase(p) and p["id"] in PHASES[job.name] for p in job.phases)
                and len({(p["id"], p["ordinal"]) for p in job.phases}) == len(job.phases)
                and _phases_fit(job, job.phases)
            )
            _require(isinstance(job.steps, list))
            job.steps = [_record(Step, s) for s in job.steps]
            _require(
                all(
                    _positive(s.ordinal) and (s.id == "unknown" or s.id in STEPS.values())
                    for s in job.steps
                )
                and len({(s.id, s.ordinal) for s in job.steps}) == len(job.steps)
            )
            for step in job.steps:
                elapsed, outside = _step_ms(
                    step.started_at, step.completed_at, job.started_at, job.completed_at
                )
                _require(step.elapsed_ms == elapsed)
                if outside or (elapsed is None and step.started_at and step.completed_at):
                    _require(step.reason == "invalid")
                elif elapsed is None:
                    _require(step.reason in ("invalid", "unavailable"))
                else:
                    _require(step.reason is None)
            jobs[job.id] = job
        attempt.jobs = jobs
        attempts[n] = attempt
    run.attempts = attempts
    # Run signals are derived facts too: a slice must agree with a fresh reduction.
    names = ("project_s", "required_s", "first_failure_s", "failure_source", "exclusion")
    stored = [getattr(run, name) for name in names]
    _signals(run)
    _require(stored == [getattr(run, name) for name in names])
    return run


def _clocks(run: Run):
    yield run.created_at
    yield run.sdd_completed_at
    for attempt in run.attempts.values():
        yield attempt.started_at
        yield attempt.updated_at
        for job in attempt.jobs.values():
            yield from (job.created_at, job.started_at, job.completed_at)
            for step in job.steps:
                yield from (step.started_at, step.completed_at)


def load_slice(content: bytes, *, repository: str, cutoff: str) -> Slice:
    """Decode only the closed numeric and enumerated schema; never extract files."""
    _require(len(content) <= MAX_SLICE)
    try:
        values = json.loads(content, object_pairs_hook=_unique)
        values.setdefault("pending_signals", [])
        data = _record(Slice, values)
        _require(data.workflow in (FOUNDATION, WINDOWS))
        _require(data.repository == repository and type(data.schema) is int and data.schema == 1)
        _require(all(_clock(t) for t in (data.start, data.end, data.cutoff, cutoff)))
        _require(data.start < data.end <= data.cutoff <= cutoff)
        _require(
            datetime.fromisoformat(cutoff) - datetime.fromisoformat(data.cutoff)
            < timedelta(days=14)
        )
        _require(data.cursor is None or _positive(data.cursor))
        _require(isinstance(data.unfinished, list) and all(_positive(i) for i in data.unfinished))
        _require(
            isinstance(data.pending_signals, list)
            and all(_positive(i) for i in data.pending_signals)
            and set(data.pending_signals) <= set(data.unfinished)
        )
        _require(
            isinstance(data.gaps, list)
            and all(
                gap in ("invalid", f"{data.start}..{data.end}")
                or re.fullmatch(r"run:[0-9]{1,19}", gap)
                for gap in data.gaps
            )
        )
        runs = {}
        for key, row in data.runs.items():
            run = _restore_run(row, repository)
            _require(run.event in WORKFLOW_EVENTS[data.workflow])
            if repository == REPOSITORY:
                _require(run.workflow_id == WORKFLOW_IDS[data.workflow])
                _require(run.required == _landed_inventory(run))
            if data.workflow == WINDOWS:
                _require(run.event in ("schedule", "workflow_dispatch") and run.required is None)
            _require(str(run.id) == key and data.start <= run.created_at < data.end)
            # A frozen slice never holds what the provider recorded after its cutoff.
            _require(all(clock is None or clock <= data.cutoff for clock in _clocks(run)))
            runs[run.id] = run
        data.runs = runs
        return data
    except ValueError, TypeError, KeyError, AttributeError, RecursionError:
        raise ValueError("Invalid reporting slice") from None


def distribution(values, runs):
    ordered = sorted(values)
    return {
        "observations": len(ordered),
        "runs": runs,
        "median": statistics.median(ordered) if ordered else None,
        "p95": ordered[math.ceil(0.95 * len(ordered)) - 1] if ordered else None,
        "provisional": runs < 30,
    }


def _metric(samples, comparable):
    samples = list(samples)
    known = [(r, value) for r, value in samples if value is not None]
    result = distribution([v for _, v in known], len({r.id for r, _ in known}))
    result["excluded"] = len(samples) - len(known)
    result["completed_runs"] = len({r.id for r, _ in known if r.conclusion in SIGNAL_OUTCOMES})
    result["provisional"] = not comparable or result["completed_runs"] < 30
    return result


def _executed(run):
    for attempt in run.attempts.values():
        for job in attempt.jobs.values():
            if _not_applicable(run, job):
                continue
            yield attempt.number, job


def _not_applicable(run: Run, job: Job) -> bool:
    return (
        job.name == "repository-history"
        and run.event != "workflow_dispatch"
        and job.conclusion == "skipped"
        and job.execution_s in (None, 0)
    )


def _cost(runs):
    minutes = Counter()
    retried = repeated = missing = 0
    for run in runs:
        for attempt, job in _executed(run):
            duration = (job.execution_s or 0) / 60
            minutes[run.conclusion or "unfinished"] += duration
            if job.execution_s is None and job.reason != "not-started":
                missing += 1
            if attempt > 1:
                retried += 1
                repeated += duration
    terminal = sum(v for k, v in minutes.items() if k != "unfinished")
    return dict(
        minutes=dict(minutes),
        total_minutes=sum(minutes.values()),
        cancelled_share=minutes["cancelled"] / terminal if terminal else None,
        missing_intervals=missing,
        retried_jobs=retried,
        repeat_minutes=repeated,
    )


def _summarize(runs, incomplete):
    cohorts, jobs, phases = [], [], []
    groups = defaultdict(list)
    for run in runs:
        cache = tuple(sorted({(job.leg, job.cache) for _, job in _executed(run)}))
        groups[run.event_class, run.workflow_sha, run.required, cache].append(run)
    for (event, blob, inventory, cache), group in groups.items():
        label = dict(event=event, workflow=blob, inventory=inventory, cache_states=cache)
        comparable = (
            bool(inventory) and not incomplete and event not in ("pr", "manual", "scheduled")
        )
        by_job = defaultdict(list)
        by_phase = defaultdict(list)
        for run in group:
            for _, job in _executed(run):
                key = job.name, job.os, job.cache
                by_job[key].append((run, job))
                detail = {p["id"] for p in job.phases}
                for step in job.steps:
                    if step.id != "unknown" and step.id not in detail:
                        by_phase[key, step.id, step.ordinal].append((run, asdict(step)))
                for phase in job.phases:
                    by_phase[key, phase["id"], phase["ordinal"]].append((run, phase))
        signals = {
            name: _metric(((r, getattr(r, name)) for r in group), comparable)
            for name in ("project_s", "required_s", "first_failure_s")
        }
        cost = _cost(group)
        share = cost["cancelled_share"]
        median = signals["required_s"]["median"]
        coverage = sum(
            bool(r.required)
            and set(r.required)
            <= {
                j.leg
                for j in r.attempts[len(r.attempts)].jobs.values()
                if j.conclusion in ("success", "failure", "timed_out")
            }
            for r in group
        )
        cohorts.append(
            dict(
                **label,
                **signals,
                **cost,
                starts=len(group),
                covered=coverage,
                provisional=signals["required_s"]["provisional"],
                outcomes=dict(Counter(r.conclusion or "unfinished" for r in group)),
                exclusions=dict(Counter(r.exclusion for r in group if r.exclusion)),
                retries=sum(r.retries for r in group),
                below_30_minutes=None if median is None else median < 1800,
                below_15_percent=None if share is None else share < 0.15,
            )
        )
        for (name, platform, state), samples in by_job.items():
            timings = {
                metric: _metric(((r, getattr(j, metric)) for r, j in samples), comparable)
                for metric in ("queue_s", "execution_s")
            }
            jobs.append(
                dict(
                    **label,
                    job=name,
                    os=platform,
                    cache=state,
                    **timings,
                    minutes=sum((j.execution_s or 0) for _, j in samples) / 60,
                )
            )
        for ((name, platform, state), phase, ordinal), samples in by_phase.items():
            times = _metric(
                (
                    (r, p["elapsed_ms"] / 1000 if p["elapsed_ms"] is not None else None)
                    for r, p in samples
                ),
                comparable,
            )
            counts = [p for _, p in samples if "passed" in p]
            phases.append(
                dict(
                    **label,
                    job=name,
                    os=platform,
                    cache=state,
                    id=phase,
                    ordinal=ordinal,
                    duration_s=times,
                    counted=len(counts),
                    counts={k: sum(p[k] for p in counts) for k in ("passed", "failed", "skipped")}
                    if counts
                    else None,
                )
            )
    events = defaultdict(list)
    for run in runs:
        events[EVENTS[run.event]].append(run)
    demand = {event: dict(starts=len(group), **_cost(group)) for event, group in events.items()}
    return {"demand": demand, "cohorts": cohorts, "jobs": jobs, "phases": phases}


_VARIABLE = {
    "native": {"quick", "browser", "docs", "integration"},
    "images": {"images"},
    "terraform": {"terraform"},
    "e2e": {"journey"},
}


def _span_problem(job: Job, span: object, last: int) -> str | None:
    """Only disjoint, job-relative leaves are subtractable."""
    if not isinstance(span, dict) or span.keys() != {"bucket", "start_ms", "end_ms", "failures"}:
        return "invalid-span"
    bucket, start, end = span["bucket"], span["start_ms"], span["end_ms"]
    if (
        type(start) is not int
        or type(end) is not int
        or job.execution_s is None
        or not 0 <= start < end <= job.execution_s * 1000
    ):
        return "invalid-span"
    if start < last:
        return "overlap"
    if type(span["failures"]) is not int or not 0 <= span["failures"] < 2**31:
        return "unknown-outcome"
    if not isinstance(bucket, str) or (
        bucket != "fixed" and bucket not in _VARIABLE.get(job.name, ())
    ):
        return "unmatched"
    return None


def _shadow_run(run, observations):
    from ci_impact import BUCKETS, FALLBACKS, VERSION, Selection

    # Re-derive signal eligibility from the matched evidence, not cached report totals.
    run = replace(run)
    _signals(run)
    cost = _cost([run])
    row = dict(
        run=run.id,
        workflow=run.workflow_sha,
        inventory=run.required,
        version=None,
        selected=None,
        reason=None,
        failures=Counter(),
        misses=Counter(),
        actual_minutes=None if cost["missing_intervals"] else cost["total_minutes"],
        actual_first_failure_s=run.first_failure_s,
        projected_minutes=None,
        projected_first_failure_s=None,
        would_miss=None,
        exclusion=None,
    )
    if not run.required or not run.tested or not run.workflow_sha:
        return row | {"exclusion": "unknown-inventory"}
    if run.conclusion not in ("success", "failure", "timed_out"):
        row["exclusion"] = "cancelled" if run.conclusion == "cancelled" else "unknown-outcome"
    actual, projected = [], []
    removed_ms = 0
    seen = set()
    for number, attempt in run.attempts.items():
        evidence = observations.get((run.id, number))
        if evidence is None or (
            isinstance(evidence, dict) and evidence.get("producer_started") is False
        ):
            return row | {"exclusion": "absent-producer"}
        if not isinstance(evidence, dict) or evidence.get("producer_started") is not True:
            return row | {"exclusion": "unknown-producer"}
        if any(
            not getattr(run, field) or evidence.get(field) != getattr(run, field)
            for field in ("head", "base", "tested", "workflow_sha")
        ):
            return row | {"exclusion": "identity"}
        selection = evidence.get("selection")
        if selection is None:
            return row | {"exclusion": "missing-selection"}
        if (
            not isinstance(selection, Selection)
            or selection.version != VERSION
            or not isinstance(selection.reason, str)
            or selection.reason not in (*BUCKETS, *FALLBACKS, "mixed", "incomplete")
            or selection.buckets != BUCKETS.get(selection.reason, ("full",))
            or (row["reason"] is not None and selection.reason != row["reason"])
        ):
            return row | {"exclusion": "invalid-selection"}
        row.update(version=selection.version, selected=selection.buckets, reason=selection.reason)
        spans = evidence.get("spans")
        if (
            not isinstance(spans, dict)
            or not all(_positive(key) for key in spans)
            or not spans.keys() <= attempt.jobs.keys()
        ):
            return row | {"exclusion": "invalid-span"}
        legs = {j.leg for j in attempt.jobs.values()}
        missing = set(run.required) - legs
        if missing:
            row["exclusion"] = "missing-history" if "history" in missing else "missing-job"
        if attempt.reason or attempt.conclusion not in ("success", "failure", "timed_out"):
            row["exclusion"] = row["exclusion"] or "unknown-outcome"
        for job in attempt.jobs.values():
            if _not_applicable(run, job):
                continue
            if job.id in seen or (
                job.name in (*_VARIABLE, "history") and job.leg not in run.required
            ):
                return row | {"exclusion": "identity"}
            seen.add(job.id)
            parts = spans.get(job.id, [])
            offset = _seconds(run.created_at, job.started_at)
            if (
                offset is None
                or job.execution_s is None
                or job.reason
                or job.conclusion not in ("success", "failure", "timed_out")
            ):
                row["exclusion"] = row["exclusion"] or "unknown-outcome"
                if job.conclusion in ("failure", "timed_out") and job.name != "project":
                    row["failures"]["unmatched"] += 1
                continue
            if not isinstance(parts, list) or (not parts and job.name in _VARIABLE):
                row["exclusion"] = row["exclusion"] or "missing-span"
                if job.conclusion != "success":
                    row["failures"]["unmatched"] += 1
                continue
            if any(
                step.id in ("audit", "image-audit", "scan") and step.outcome != "success"
                for step in job.steps
            ):
                row["exclusion"] = row["exclusion"] or "unknown-outcome"
            if not parts and job.conclusion != "success" and job.name != "project":
                # A fixed failure with no phase detail is timed at job completion.
                row["failures"]["fixed"] += 1
                actual.append(offset + job.execution_s)
                projected.append(offset + job.execution_s)
            prior_ms = last = 0
            failed = False
            for part in parts:
                problem = _span_problem(job, part, last)
                if problem:
                    row["exclusion"] = row["exclusion"] or problem
                    if problem == "unmatched":
                        last = part["end_ms"]
                        if part["failures"]:
                            failed = True
                            row["failures"]["unmatched"] += part["failures"]
                    continue
                last = part["end_ms"]
                bucket = part["bucket"]
                omitted = (
                    bucket not in ("fixed", "integration")
                    and "full" not in selection.buckets
                    and bucket not in selection.buckets
                )
                if count := part["failures"]:
                    failed = True
                    row["failures"][bucket] += count
                    actual.append(offset + part["end_ms"] / 1000)
                    if omitted:
                        row["misses"][bucket] += count
                    else:
                        projected.append(offset + (part["end_ms"] - prior_ms) / 1000)
                if omitted:
                    prior_ms += part["end_ms"] - part["start_ms"]
            if parts and failed != (job.conclusion != "success"):
                row["exclusion"] = row["exclusion"] or "unknown-outcome"
                if not failed:
                    row["failures"]["unmatched"] += 1
            removed_ms += prior_ms
    if run.sdd_conclusion in ("failure", "timed_out"):
        failure = _seconds(run.created_at, run.sdd_completed_at)
        if failure is None:
            return row | {"exclusion": "unknown-outcome"}
        actual.append(failure)
        projected.append(failure)
        row["failures"]["fixed"] += 1
    if run.required_s is None:
        row["exclusion"] = row["exclusion"] or run.exclusion or "missing-signal"
    if row["exclusion"]:
        return row
    if run.conclusion != "success" and not actual:
        return row | {"exclusion": "unknown-outcome"}
    row.update(
        actual_first_failure_s=min(actual, default=None),
        projected_minutes=row["actual_minutes"] - removed_ms / 60000,
        projected_first_failure_s=min(projected, default=None),
        would_miss=run.conclusion != "success" and not projected,
    )
    return row


def _shadow_report(runs, observations, gaps):
    drafts = {r.id: r for r in runs if r.event == "pull_request" and r.draft is True}
    rows = [_shadow_run(run, observations) for run in drafts.values()]
    groups = defaultdict(list)
    for row in rows:
        run = drafts[row["run"]]
        if f"run:{run.id}" in gaps:
            row.update(
                exclusion="incomplete",
                projected_minutes=None,
                projected_first_failure_s=None,
                would_miss=None,
            )
        cache = tuple(sorted({(job.leg, job.cache) for _, job in _executed(run)}))
        groups[row["workflow"], row["inventory"], cache].append(row)
    cohorts = []
    for (blob, inventory, cache), group in groups.items():
        known = [row for row in group if not row["exclusion"]]
        summary = dict(
            workflow=blob,
            inventory=inventory,
            cache_states=cache,
            starts=len(group),
            compared=len(known),
            matches=sum(not row["misses"] for row in known),
            excluded=dict(Counter(row["exclusion"] for row in group if row["exclusion"])),
            misses=Counter(),
        )
        for row in group:
            summary["misses"].update(row["misses"])
        for key in ("actual_minutes", "projected_minutes"):
            summary[key] = sum(row[key] for row in known) if known else None
        for key in ("actual_first_failure_s", "projected_first_failure_s"):
            summary[key] = _metric(
                ((drafts[row["run"]], row[key]) for row in known), comparable=not gaps
            )
        cohorts.append(summary)
    return {"runs": rows, "cohorts": cohorts}


def report(data: Slice, *, boundary=None, run_id=None, shadow=None):
    """One reduction for the on-demand reader and the previous complete UTC week."""
    runs = [r for r in data.runs.values() if run_id is None or r.id == run_id]
    gaps = list(data.gaps)
    if run_id is not None and not runs:
        gaps.append(f"run:{run_id}")
    incomplete = bool(
        gaps
        or any(
            j.execution_s is None and j.reason != "not-started"
            for r in runs
            for _, j in _executed(r)
        )
    )
    result = dict(
        schema=data.schema,
        workflow=data.workflow,
        repository=data.repository,
        start=data.start,
        end=data.end,
        cutoff=data.cutoff,
        gaps=gaps,
        unfinished=data.unfinished,
        incomplete=incomplete,
        **_summarize(runs, incomplete),
        runs=[asdict(r) for r in runs],
    )
    if shadow is not None:
        result["shadow"] = _shadow_report(runs if data.workflow == FOUNDATION else [], shadow, gaps)
    if boundary:
        _require(_clock(boundary) and data.start < boundary < data.end)
        result["periods"] = []
        for start, end in ((data.start, boundary), (boundary, data.end)):
            sample = [r for r in runs if start <= r.created_at < end]
            days = _seconds(start, end) / 86400
            pulls = Counter(r.pr for r in sample if r.pr)
            cost = _cost(sample)
            result["periods"].append(
                dict(
                    start=start,
                    end=end,
                    days=days,
                    starts=len(sample),
                    starts_per_day=len(sample) / days,
                    starts_per_pr=dict(pulls),
                    minutes_per_day=cost["total_minutes"] / days,
                    **cost,
                    **_summarize(sample, incomplete),
                )
            )
    return result


def _number(value):
    return "—" if value is None else f"{value:.2f}"


def _display(metric):
    label = " provisional" if metric["provisional"] else ""
    return (
        f"{_number(metric['median'])}/{_number(metric['p95'])} "
        f"({metric['runs']} runs, {metric['observations']} values, "
        f"{metric['excluded']} excluded){label}"
    )


def markdown(data):
    lines = [
        f"## {data['workflow']} delivery: {data['start']} to {data['end']} "
        f"· cutoff {data['cutoff']}",
        "Times: median/p95 seconds. — = unavailable. Provisional figures are not baselines.",
    ]
    if data["incomplete"]:
        lines.append(
            f"**Incomplete history**: {len(data['gaps'])} gaps; missing intervals excluded."
        )

    def section(rows, render, limit=100):
        lines.extend(render(row) for row in rows[:limit])
        if len(rows) > limit:
            lines.append(f"\n{len(rows) - limit} omitted; see JSON or use `--run`.")

    for cohort in data["cohorts"][:100]:
        event = cohort["event"]
        blob = cohort["workflow"] or "unknown revision"
        lines.extend(
            [
                "",
                f"### {event} · {blob} · {cohort['starts']} starts",
                "| Job | Platform | Cache | Queue | Execution | Runner minutes |",
                "|---|---|---|---|---|---|",
            ]
        )
        rows = [
            j
            for j in data["jobs"]
            if all(j[k] == cohort[k] for k in ("event", "workflow", "inventory", "cache_states"))
        ]
        section(
            rows,
            lambda j: (
                f"| {j['job']} | {j['os']} | {j['cache']} | {_display(j['queue_s'])} "
                f"| {_display(j['execution_s'])} | {_number(j['minutes'])} |"
            ),
        )
        share = cohort["cancelled_share"]
        costs = ", ".join(f"{k}: {v:.2f}" for k, v in cohort["minutes"].items())
        lines.extend(
            [
                "",
                f"Last required: {_display(cohort['required_s'])} · Project: "
                f"{_display(cohort['project_s'])} · First failure: "
                f"{_display(cohort['first_failure_s'])}",
                f"Runner minutes by outcome: {costs} "
                f"· Cancelled: {_number(share * 100 if share is not None else None)}% · "
                f"Retried jobs: {cohort['retried_jobs']} ({cohort['repeat_minutes']:.2f} min) · "
                f"Covered: {cohort['covered']}/{cohort['starts']} · "
                f"Exclusions: {cohort['exclusions']}",
            ]
        )
    if len(data["cohorts"]) > 100:
        lines.append(f"\n{len(data['cohorts']) - 100} cohorts omitted; see JSON.")
    for event, summary in data["demand"].items():
        share = summary["cancelled_share"]
        lines.append(
            f"\n{event}: {summary['starts']} starts, {summary['total_minutes']:.2f} "
            f"runner minutes, {_number(share * 100 if share is not None else None)}% cancelled."
        )
    lines.extend(
        [
            "",
            "### Phases",
            "| Event / workflow | Job / OS | Cache | Phase | Seconds | Passed / failed / skipped |",
            "|---|---|---|---|---|---|",
        ]
    )

    def phase_line(p):
        counts = p["counts"]
        totals = (
            "/".join(str(counts[k]) for k in ("passed", "failed", "skipped")) if counts else "—"
        )
        return (
            f"| {p['event']} / {(p['workflow'] or 'unknown')[:12]} | {p['job']} / {p['os']} | "
            f"{p['cache']} | {p['id']} #{p['ordinal']} | {_display(p['duration_s'])} | {totals} |"
        )

    section(data["phases"], phase_line)
    if "shadow" in data:

        def counts(values):
            return ", ".join(f"{k}: {n}" for k, n in sorted(values.items())) or "—"

        lines.extend(["", "### Shadow comparison (offline only)"])
        for group in data["shadow"]["cohorts"]:
            lines.append(
                f"- {group['workflow'] or 'unknown'}: "
                f"{group['compared']}/{group['starts']} compared"
                f" · {group['matches']} without misses · known misses {counts(group['misses'])}"
                f" · actual/projected minutes {_number(group['actual_minutes'])}/"
                f"{_number(group['projected_minutes'])}"
                f" · first failure (s) {_display(group['actual_first_failure_s'])} / "
                f"{_display(group['projected_first_failure_s'])}"
                f" · excluded {counts(group['excluded'])}"
            )
        lines.extend(
            [
                "",
                "| Run | Selected (reason) | Actual/projected min | First failure (s) | "
                "Failures | Misses | Status |",
                "|---|---|---|---|---|---|---|",
            ]
        )
        section(
            data["shadow"]["runs"],
            lambda r: (
                f"| {r['run']} | {', '.join(r['selected'] or ('unavailable',))} "
                f"({r['reason'] or '—'}) | "
                f"{_number(r['actual_minutes'])}/{_number(r['projected_minutes'])} | "
                f"{_number(r['actual_first_failure_s'])}/"
                f"{_number(r['projected_first_failure_s'])} | "
                f"{counts(r['failures'])} | {counts(r['misses'])} | "
                f"{r['exclusion'] or ('would miss' if r['would_miss'] else 'compared')} |"
            ),
        )
    for period in data.get("periods", []):
        lines.append(
            f"\n{period['start']} to {period['end']}: {period['starts']} starts, "
            f"{period['starts_per_day']:.2f}/day, "
            f"{period['minutes_per_day']:.2f} runner minutes/day."
        )
    lines.extend(["", "### Runs"])
    section(
        data["runs"],
        lambda r: (
            f"- [{r['id']}](https://github.com/{data['repository']}/actions/runs/{r['id']}) "
            f"{r['event']} · {r['conclusion'] or 'unfinished'} · "
            f"tested {r['tested'] or 'unknown'} · "
            f"{r['exclusion'] or 'reported'}"
        ),
    )
    section(data["gaps"], lambda gap: f"- Gap: {gap}")
    return "\n".join(lines)


def main(argv=None, *, reader=None, cutoff=None, shadow=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from", dest="start", required=True)
    parser.add_argument("--until", required=True)
    parser.add_argument("--run", type=int)
    parser.add_argument(
        "--windows", action="store_true", help="Read only separate Windows validation history"
    )
    parser.add_argument("--boundary", help="UTC checkpoint adoption timestamp inside the window")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args(argv)
    cutoff = cutoff or _stamp(datetime.now(UTC))
    if not (
        _clock(args.start)
        and _clock(args.until)
        and args.start < args.until <= cutoff
        and _seconds(args.start, args.until) <= 7 * 86400
        and (args.run is None or _positive(args.run))
        and (
            args.boundary is None
            or (_clock(args.boundary) and args.start < args.boundary < args.until)
        )
    ):
        parser.error("Use a completed UTC interval of at most seven days and a positive run ID")
    workflow = WINDOWS if args.windows else FOUNDATION
    if reader is None:
        parser.error("offline source required")
    if reader.workflow != workflow:
        parser.error("Reader does not match requested workflow")
    data = collect(reader, args.start, args.until, cutoff=cutoff)
    output = report(data, boundary=args.boundary, run_id=args.run, shadow=shadow)
    print(json.dumps(output, allow_nan=False) if args.format == "json" else markdown(output))
    return int(bool(output["gaps"]))


if __name__ == "__main__":
    raise SystemExit(main())
