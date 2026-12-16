"""Normalize Foundation Actions history without retaining logs, arbitrary labels or URLs."""

import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime

from ci_observe import JOBS, decode

BASELINE = ("native:ubuntu-24.04", "native:windows-2022", "images", "terraform", "e2e")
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
}
EVENTS = {
    "pull_request": "pr",
    "merge_group": "queue",
    "push": "main",
    "workflow_dispatch": "manual",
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


def _steps(rows: list[dict], start: str | None, end: str | None) -> list[Step]:
    counts = Counter()
    steps = []
    for row in rows:
        name = STEPS.get(row.get("name"), "unknown")
        counts[name] += 1
        before, after = _clock(row.get("started_at")), _clock(row.get("completed_at"))
        seconds = _seconds(before, after)
        reason = None
        if (before and start and before < start) or (after and end and after > end):
            seconds = None
            reason = "invalid"
        elif seconds is None:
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
                None if seconds is None else int(seconds * 1000),
                reason,
            )
        )
    return steps


def _job(raw: dict, run_created: str | None) -> Job:
    name, os = JOBS.get(raw.get("name"), ("unknown", "unknown"))
    fields = ("created_at", "started_at", "completed_at")
    created, start, end = clocks = tuple(_clock(raw.get(key)) for key in fields)
    queue, execution = _seconds(created, start), _seconds(start, end)
    known = [clock for clock in (run_created, *clocks) if clock]
    reason = None
    if known != sorted(known) or any(
        raw.get(key) is not None and clock is None
        for key, clock in zip(fields, clocks, strict=True)
    ):
        reason = "invalid"
        if known != sorted(known):
            queue = execution = None
    elif not start:
        reason = "not-started"
    elif not end:
        reason = "interrupted" if _outcome(raw) else "unavailable"
    elif not created:
        reason = "unavailable"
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
        _steps(raw.get("steps") or [], start, end),
        reason,
        reason or "unavailable",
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


def _join(run: Run, rows: dict[int, dict], annotations: Mapping[int, list[dict]]) -> None:
    """Bind via provider check IDs, never fetch a supplied URL or trust a job title alone."""
    prefix = f"https://api.github.com/repos/{run.repository}/check-runs/"
    references = Counter(
        row["check_run_url"] for row in rows.values() if isinstance(row.get("check_run_url"), str)
    )
    matched = []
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
            or (run.tested and notice["tested"] != run.tested)
        ):
            job.observation_reason = "invalid"
            continue
        matched.append((job, notice))
    if not matched:
        return
    identities = {(p["tested"], p["action"], p.get("draft")) for _, p in matched}
    if len(identities) != 1:
        run.candidate_reason = "invalid"
        for job, _ in matched:
            job.observation_reason = "invalid"
        return
    run.tested, run.action, run.draft = identities.pop()
    for job, notice in matched:
        job.cache = notice["cache"]
        job.phases = notice["phases"]
        job.observation_reason = None


def normalize_run(
    raw: dict,
    jobs: Mapping[int, list[dict]],
    *,
    repository: str,
    workflow_sha: str | None = None,
    inventories: Mapping[tuple[str, str], bool] | None = None,
    tested: str | None = None,
    earlier: Sequence[dict] = (),
    annotations: Mapping[int, list[dict]] | None = None,
) -> Run:
    """Read one run, including unavailable pages and partial retries.

    The caller supplies the reviewed (workflow blob, event) → history-required map
    and the blob at the tested revision. An unknown inventory is not a baseline.
    """
    event = raw.get("event")
    latest = raw.get("run_attempt")
    if (
        not all(_positive(raw.get(k)) for k in ("id", "workflow_id", "run_attempt"))
        or latest > 1000
        or event not in EVENTS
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
        attempts[row["run_attempt"]].jobs[job_id] = _job(row, run.created_at)
    if annotations:
        _join(run, rows, annotations)
    if run.tested:
        run.workflow_sha = _sha(workflow_sha)
        history = (inventories or {}).get((run.workflow_sha, event))
        if run.workflow_sha and type(history) is bool:
            run.required = BASELINE + (("history",) if history else ())
    for n, attempt in attempts.items():
        legs = [job.leg for job in attempt.jobs.values() if job.name != "unknown"]
        if len(set(legs)) != len(legs):
            attempt.reason = "invalid"
        elif n not in jobs:
            attempt.reason = attempt.reason or "unavailable"
        elif not attempt.jobs:
            attempt.reason = attempt.reason or "not-started"
        for leg in run.required or ():
            if leg not in legs:
                attempt.missing[leg] = "unavailable" if n not in jobs else "not-started"
    if not run.tested and not run.candidate_reason:
        run.candidate_reason = attempts[latest].reason or "unavailable"
    return run
