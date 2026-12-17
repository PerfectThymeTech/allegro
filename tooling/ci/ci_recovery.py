"""Offline policy for post-convergence SDD CI recovery."""

import base64
import hashlib
import hmac
import json
import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
from enum import Enum
from typing import Literal

import auto_continue
import status_block


@dataclass(frozen=True)
class Settings:
    retries: int
    repairs: int


def _limit(env: Mapping[str, str], name: str, maximum: int) -> int:
    value = env.get(name, "")
    if value == "":
        return maximum
    if value not in tuple(str(i) for i in range(maximum + 1)):
        raise ValueError(f"{name} must be an integer from 0 to {maximum}")
    return int(value)


def parse_settings(env: Mapping[str, str]) -> Settings | None:
    """Return effective limits, or None when the repository hasn't opted in."""
    if env.get("AGENTIC_WORKFLOWS") != "on" or env.get("SDD_AUTO_FIX_CI") != "on":
        return None
    retries = _limit(env, "SDD_CI_RETRIES", 1)
    repairs = _limit(env, "SDD_CI_FIX_ROUNDS", 3)
    return Settings(retries, repairs if retries else 0)


@dataclass(frozen=True)
class Workflow:
    target: Literal["head", "merge"]
    required: dict[str, dict[str, tuple[str, ...]]]


_WORKFLOW_PATH = re.compile(r"\.github/workflows/([A-Za-z0-9_][A-Za-z0-9_. -]*)\.ya?ml")
_FRAMEWORK = {
    "assess-intake", "assess-outcome", "copilot-setup-steps", "sdd-conflicts", "sdd-dashboard",
    "sdd-gates", "sdd-intake", "sdd-review-triage", "sdd-spec-review", "sdd-triage-sweep", "speckit-sync",
}


def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate key in CI recovery policy")
    return result


def _name(value: object) -> str:
    if (not isinstance(value, str) or not value or value != value.strip() or not value.isprintable()
            or any(c in value for c in "*?[]{}")):
        raise ValueError("Expected an exact job or step name in CI recovery policy")
    return value


def _required_jobs(required: object) -> dict[str, dict[str, tuple[str, ...]]]:
    if not isinstance(required, dict) or not required:
        raise ValueError("Expected a nonempty mapping of required CI jobs")
    jobs: dict[str, dict[str, tuple[str, ...]]] = {}
    contributors: set[str] = set()
    for check, mapping in required.items():
        _name(check)
        if not isinstance(mapping, dict) or not mapping:
            raise ValueError("Expected contributing jobs for each required CI check")
        jobs[check] = {}
        for job, steps in mapping.items():
            _name(job)
            # A direct check maps only to itself; a summary cannot also be a contributor.
            if job in contributors or (job in required and (job != check or len(mapping) != 1)):
                raise ValueError("Ambiguous contributor in CI recovery policy")
            contributors.add(job)
            if not isinstance(steps, list) or not steps:
                raise ValueError("Expected a nonempty list of build or test steps")
            names = tuple(_name(step) for step in steps)
            if len(set(names)) != len(names):
                raise ValueError("Duplicate step in CI recovery policy")
            jobs[check][job] = names
    return jobs


def parse_policy(text: str) -> dict[str, Workflow]:
    """Parse the trusted workflow allowlist, rejecting the whole policy on any ambiguity."""
    try:
        document = json.loads(text, object_pairs_hook=_unique_keys)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Invalid CI recovery policy JSON") from exc
    if not isinstance(document, dict) or set(document) != {"workflows"}:
        raise ValueError("Expected only workflows in CI recovery policy")
    entries = document["workflows"]
    if not isinstance(entries, list) or not entries:
        raise ValueError("Expected a nonempty list of CI workflows")
    workflows: dict[str, Workflow] = {}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"path", "target", "required"}:
            raise ValueError("Each CI workflow requires exactly path, target and required")
        path, target = entry["path"], entry["target"]
        match = _WORKFLOW_PATH.fullmatch(path) if isinstance(path, str) else None
        if not match or match[1].lower().removesuffix(".lock") in _FRAMEWORK:
            raise ValueError("Expected a project CI workflow file in .github/workflows")
        if path in workflows:
            raise ValueError("Duplicate workflow path in CI recovery policy")
        if target not in ("head", "merge"):
            raise ValueError("CI workflow target must be head or merge")
        workflows[path] = Workflow(target, _required_jobs(entry["required"]))
    return workflows


class Stop(Enum):
    EVIDENCE = "CI evidence is ambiguous", "Check the workflow mapping and request fresh CI for this revision."
    BUDGET = "Automatic recovery limit reached", "Inspect the last attempt and continue manually."
    RUNNER = "Runner or infrastructure problem", "Restore the runner or service and check CI manually."
    ACCESS = "Recovery access unavailable", "Check workflow permissions, the protected environment and relay access."
    UNCERTAIN = "Request outcome unknown", "Inspect Actions and PR activity before taking any manual action."
    NO_PROGRESS = "Repair made no progress", "Inspect the failing job and corrective changes before retrying manually."
    DESIGN = "Human decision required", "Resolve the open human gates and reapprove any design change."
    NO_START = "No start or evidence within 20 minutes", "Check queued work and missing evidence manually."
    TIMEOUT = "Still running after two hours", "Inspect the active work; do not cancel it or start a duplicate."
    REVIEW = "Independent review needs attention", "Resolve findings or request the missing review on the current head."
    MANUAL = "Automatic action disabled", "Check the configured limits and handle this failure manually."

    def __init__(self, summary: str, remedy: str):
        self.summary = summary
        self.remedy = remedy


class Ineligible(ValueError):
    """No recovery action is authorized by this observation."""

    def __init__(self, message: str, stop: Stop = Stop.EVIDENCE):
        super().__init__(message)
        self.stop = stop


@dataclass(frozen=True)
class Deadline:
    head: str
    stage: str
    since: str
    started_at: str = ""


class Unavailable(Ineligible):
    """GitHub evidence could not be read completely. Not an eligibility decision."""


class Pending(Ineligible):
    """A current run or check has not finished. Reconcile on a later observation."""

    def __init__(self, message: str, stage: str = "evidence", *, started_at: str = "", running: bool = False):
        super().__init__(message)
        self.stage = stage
        self.started_at = started_at
        self.running = running


@dataclass(frozen=True)
class Target:
    repo_id: int
    number: int
    branch: str
    head: str


@dataclass(frozen=True)
class Snapshot(Target):
    base: str
    base_ref: str
    issue: int
    feature: str
    agent_id: int
    approver: str


def feature_directory(files: list[dict], expected_count: int) -> str:
    paths = {item["filename"] for item in files}
    if len(paths) != expected_count:
        raise Unavailable("Incomplete PR file list")
    paths.update(item["previous_filename"] for item in files if "previous_filename" in item)
    features = {path.split("/")[1] for path in paths if path.startswith("specs/") and path.count("/") >= 2}
    if len(features) != 1 or any(path.startswith(".specify/assessments/") for path in paths):
        raise Ineligible("Expected one SDD feature")
    feature = features.pop()
    if not re.fullmatch(r"[0-9]{3,}-[a-z0-9][a-z0-9-]*", feature) or f"specs/{feature}/gates.md" not in paths:
        raise Ineligible("No unique SDD ledger")
    return feature


def _front(text: str) -> dict[str, str]:
    front = auto_continue.FRONT_RE.match(text)
    if not front:
        raise Ineligible("Missing SDD front matter")
    fields = {}
    for line in front[1].splitlines():
        match = auto_continue.LINE_RE.fullmatch(line)
        if not match or match[1] in fields:
            raise Ineligible("Ambiguous SDD front matter")
        fields[match[1]] = match[2]
    return fields


def approved_feature(feature: str, issue: int, body: str, gates: str, tasks: str,
                     questions: str | None) -> tuple[str, bool]:
    """Return the approver and whether this feature still needs to converge."""
    _front(gates)
    if questions is not None and _front(questions).get("status") not in ("answered", "superseded"):
        raise Ineligible("Open or unknown question status", Stop.DESIGN)
    ledger = auto_continue.parse_ledger(gates, tasks, questions or "")
    data = ledger["data"]
    design = {"clarify": "passed", "plan": "done", "tasks": "done", "analyze": "passed", "approval": "approved"}
    if (data.get("awaiting") == "human" or ledger["questions_open"]
            or any(data.get(key) != value for key, value in design.items())):
        raise Ineligible("Feature needs human approval", Stop.DESIGN)
    if (data.get("kind", "sdd") != "sdd" or data.get("awaiting") not in ("agent", "none")
            or data.get("feature") != feature or data.get("issue") != str(issue)
            or not feature.startswith(f"{issue:03d}-") or not status_block.matches_issue(body, {"kind": "sdd", **data})
            or not ledger["tasks_total"] or not data.get("approved_by")):
        raise Ineligible("Invalid SDD feature or approver")
    paused = data.get("implement") in ("done", "in-progress") and data.get("converge") in ("pending", "in-progress")
    if not paused and (data.get("implement") != "done" or data.get("converge") != "converged"
                       or ledger["tasks_done"] != ledger["tasks_total"]):
        raise Ineligible("Feature is not complete and converged")
    return data["approved_by"].removeprefix("@"), paused


def check_pr(repo: str, number: int, pr: dict) -> None:
    head, base = pr.get("head") or {}, pr.get("base") or {}
    source, target = head.get("repo") or {}, base.get("repo") or {}
    if (pr.get("number") != number or pr.get("draft") is not False or not isinstance(pr.get("labels"), list)
            or not isinstance(pr.get("requested_reviewers"), list) or not base.get("ref")
            or target.get("full_name") != repo or source.get("full_name") != repo
            or not source.get("id") or source["id"] != target.get("id")
            or not re.fullmatch(r"copilot/\S+", head.get("ref") or "")
            or not all(re.fullmatch(r"[a-f0-9]{40}", ref.get("sha") or "") for ref in (head, base))
            or pr.get("state") != "open" or auto_continue.triage_busy_reason(pr)):
        raise Ineligible("Not a ready, same-repository Copilot PR free of human and triage gates")
    if any(label["name"] == auto_continue.NEEDS_INPUT_LABEL for label in pr["labels"]):
        raise Ineligible("Human gate has priority", Stop.DESIGN)
    if any(label["name"] in ("sdd:re-review", "sdd:spec-changes-requested") for label in pr["labels"]):
        raise Pending("Spec review has priority", "review")


def _timestamp(value: str) -> datetime:
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        raise Ineligible("Missing or invalid GitHub timestamp") from None


def implementing_agent(pr: dict, sessions: list[dict], comments: list[dict], unique_branch: bool) -> int:
    """Session start SHA can precede the final push. Never use its title or SHA as ownership proof."""
    agents = [run for run in sessions if run.get("path") == auto_continue.AGENT_PATH]
    if not agents:
        raise Ineligible("No attributable implementing agent")
    for run in agents:
        if (run.get("event") != "dynamic"
                or run.get("head_branch") != pr["head"]["ref"]
                or (run.get("head_repository") or {}).get("id") != pr["head"]["repo"]["id"]
                or type(run.get("id")) is not int or run["id"] <= 0):
            raise Ineligible("Active or ambiguous agent session")
        if run.get("status") != "completed":
            active = run.get("status") == "in_progress"
            raise Pending("An implementing agent is active", "repair", running=active,
                          started_at=(run.get("run_started_at") or "") if active else "")

    def session_order(run: dict) -> tuple[datetime, int]:
        try:
            return _timestamp(run.get("created_at")), run["id"]
        except Ineligible:
            links = run["pull_requests"]
            if (not links and unique_branch) or any(link["number"] == pr["number"] for link in links):
                raise Unavailable("Invalid implementing session timestamp") from None
            raise

    latest = max(agents, key=session_order)
    started = _timestamp(latest["created_at"])
    links = [link["number"] for link in latest["pull_requests"]]
    if len(links) > 1 and pr["number"] in links:
        raise Unavailable("Implementing session attribution is ambiguous")
    if links != [pr["number"]] and (links or not unique_branch or started < _timestamp(pr["created_at"])):
        raise Ineligible("Session is not uniquely attributable to this PR")
    for comment in comments:
        if ((comment.get("user") or {}).get("type") == "User"
                and re.search(r"(?i)(?<![\w-])@copilot\b", comment["body"])
                and _timestamp(comment.get("updated_at") or comment["created_at"]) >= started):
            raise Pending("A manual or relayed agent request may still be pending", "repair")
    return latest["id"]


@dataclass(frozen=True)
class Job:
    id: int
    check_id: int
    name: str
    result: str
    runner_id: int
    failed_steps: tuple[str, ...]
    uncertain_steps: bool


@dataclass(frozen=True)
class Evidence:
    workflow_id: int
    run_id: int
    suite_id: int
    revision: str
    attempts: tuple[tuple[Job, ...], ...]
    failed: tuple[Job, ...]
    retried: tuple[Job, ...] = ()

    @property
    def attempt(self) -> int:
        return len(self.attempts)


def current_failures(workflow: Workflow, suite_id: int, jobs: dict[str, Job],
                     head_checks: list[dict], merge_checks: list[dict]) -> tuple[Job, ...]:
    """Match the effective required checks, not just a failed workflow conclusion."""
    failed = []
    for name, contributors in workflow.required.items():
        merge = [c for c in merge_checks if name in (c.get("name"), c.get("context"))]
        if merge and workflow.target == "head":
            raise Ineligible("A merge check shadows the configured head check")
        matches = merge or [c for c in head_checks if name in (c.get("name"), c.get("context"))]
        if len(matches) != 1 or matches[0].get("isRequired") is not True or name not in jobs:
            raise Ineligible("Missing or ambiguous required CI check")
        check, job = matches[0], jobs[name]
        if check.get("status") != "COMPLETED":
            raise Pending("Required check has not completed")
        suite = check["checkSuite"]
        if (suite["app"]["slug"] != "github-actions" or suite["databaseId"] != suite_id
                or check["databaseId"] != job.check_id or check["conclusion"] != job.result.upper()):
            raise Ineligible("Required check does not match the current workflow job")
        roots = [jobs[key] for key in contributors if key in jobs and jobs[key].result == "failure"]
        if job.result == "failure":
            if not roots or any(key not in jobs or jobs[key].result not in ("success", "failure", "skipped")
                                for key in contributors):
                raise Ineligible("Failed summary has no unambiguous underlying job")
            failed.extend(roots)
        elif job.result != "success" or roots:
            raise Ineligible("Required check and contributing jobs do not prove success")
    return tuple(failed)


def previous_failures(workflow: Workflow, attempts: tuple[tuple[Job, ...], ...]) -> set[str]:
    previous = set()
    for attempt in attempts[:-1]:
        jobs = {job.name: job for job in attempt}
        for check, contributors in workflow.required.items():
            if check not in jobs or jobs[check].result != "failure":
                continue
            roots = {name for name in contributors if name in jobs and jobs[name].result == "failure"}
            if not roots:
                raise Ineligible("Cannot attribute a previous failed required check")
            previous.update(roots)
    return previous


def retry_disposition(workflow: Workflow, evidence: Evidence) -> Literal["idle", "retry", "cleared", "persistent"]:
    """Only an actual repeat of the failed work counts, not just a higher attempt number."""
    previous = previous_failures(workflow, evidence.attempts)
    current = {job.name: job for job in evidence.attempts[-1]}
    failed = {job.name for job in evidence.failed}
    if not failed and not previous:
        return "idle"
    for check, contributors in workflow.required.items():
        affected = (failed | previous).intersection(contributors)
        if affected and (check not in current or not affected.issubset(current)):
            raise Ineligible("Latest attempt did not include the affected job and its required check")
    if not failed:
        if any(current[name].result != "success" for name in previous):
            raise Ineligible("Prior failed jobs have not passed")
        return "cleared"
    if any(type(job.runner_id) is not int or job.runner_id <= 0 for job in evidence.failed):
        raise Ineligible("No assigned runner for a failed job", Stop.RUNNER)
    if previous:
        last_failed = {job.name for job in evidence.attempts[-2] if job.result == "failure"}
        if previous != failed or not failed.issubset(last_failed):
            raise Ineligible("Failure changed across CI attempts")
        return "persistent"
    if len(failed) > 1:
        covered = failed | {name for name, jobs in workflow.required.items() if failed.intersection(jobs)}
        effective = {job.name: job for attempt in evidence.attempts for job in attempt}
        if any(job.result not in ("success", "skipped") and (job.name not in covered or job.result != "failure")
               for job in effective.values()):
            raise Ineligible("A failed-jobs retry would include unrelated or uncertain work")
    return "retry"


def actionable_failures(workflow: Workflow, evidence: Evidence) -> tuple[str, ...]:
    """Match exact failed steps across the two attempts, without persisting any job or step text."""
    if retry_disposition(workflow, evidence) != "persistent":
        raise Ineligible("Repair needs a confirmed failed retry")
    names = {job.name for job in evidence.failed}
    allowed = {job: steps for contributors in workflow.required.values() for job, steps in contributors.items()}
    summaries = {name for name, jobs in workflow.required.items() if names.intersection(jobs)}
    effective = {job.name: job for attempt in evidence.attempts for job in attempt}
    if any(job.result not in ("success", "skipped") and job.name not in names | summaries
           for job in effective.values()):
        raise Ineligible("An earlier infrastructure or unrelated failure remains unresolved", Stop.RUNNER)
    signatures = []
    for attempt in evidence.attempts[-2:]:
        failures = {job.name: job for job in attempt if job.result == "failure"}
        if (set(failures) != names | summaries
                or any(job.result not in ("success", "failure", "skipped") for job in attempt)):
            raise Ineligible("Conflicting CI failures; inspect the runner and jobs", Stop.RUNNER)
        current = []
        for name in sorted(names):
            job = failures[name]
            if type(job.runner_id) is not int or job.runner_id <= 0:
                raise Ineligible("No assigned runner for a failed job", Stop.RUNNER)
            if job.uncertain_steps or len(job.failed_steps) != 1 or job.failed_steps[0] not in allowed[name]:
                raise Ineligible("No unambiguous configured build or test failure")
            identity = json.dumps([evidence.workflow_id, name, job.failed_steps[0]]).encode()
            current.append(hashlib.sha256(identity).hexdigest())
        signatures.append(tuple(current))
    if signatures[0] != signatures[1]:
        raise Ineligible("The failed step changed on retry")
    return signatures[1]


def require_repaired_jobs(workflow: Workflow, evidence: Evidence, failures: tuple[str, ...]) -> None:
    """Fresh CI on a repaired revision must rerun and pass every job whose step failed before the repair."""
    names = {}
    for contributors in workflow.required.values():
        for name, steps in contributors.items():
            for step in steps:
                identity = json.dumps([evidence.workflow_id, name, step]).encode()
                names[hashlib.sha256(identity).hexdigest()] = name
    effective = {job.name: job for attempt in evidence.attempts for job in attempt}
    if not failures or any(item not in names for item in failures):
        raise Ineligible("Cannot identify the originally failed job on the repaired revision")
    if any(names[item] not in effective or effective[names[item]].result != "success" for item in failures):
        raise Ineligible("The repaired revision did not rerun and pass the originally failed job")


STATE_MARKER = "<!-- sdd-ci-recovery:v1 "
TRACKED = "sdd:ci-tracked"


@dataclass(frozen=True)
class Action:
    kind: Literal["retry", "repair"]
    workflow_id: int
    revision: str
    head: str
    run_id: int
    attempt: int
    jobs: tuple[int, ...]
    agent_id: int
    requested_at: str
    receipt: int = 0
    failures: tuple[str, ...] = ()
    completed: bool = False
    verified_on: str = ""

    def __post_init__(self):
        ids = (self.workflow_id, self.run_id, self.attempt, self.agent_id, *self.jobs)
        if (self.kind not in ("retry", "repair") or not self.jobs or len(set(self.jobs)) != len(self.jobs)
                or any(type(i) is not int or i <= 0 for i in ids)
                or type(self.receipt) is not int or self.receipt < 0 or type(self.completed) is not bool
                or (self.verified_on and not re.fullmatch(r"[0-9a-f]{40}", self.verified_on))
                or any(not re.fullmatch(r"[0-9a-f]{64}", item) for item in self.failures)
                or not all(re.fullmatch(r"[0-9a-f]{40}", sha) for sha in (self.revision, self.head))):
            raise Ineligible("Invalid recovery action evidence")
        _timestamp(self.requested_at)


def repair_body(repo: str, snapshot: Snapshot, action: Action, round_number: int, limit: int) -> str:
    if (not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo)
            or type(snapshot.issue) is not int or snapshot.issue <= 0 or action.head != snapshot.head
            or action.kind != "repair" or not action.failures or not 1 <= round_number <= limit <= 3):
        raise Ineligible("Invalid repair request identity or budget")
    run = f"https://github.com/{repo}/actions/runs/{action.run_id}"
    jobs = ", ".join(f"[job {job}]({run}/job/{job})" for job in action.jobs)
    return (
        f"@copilot repair CI for #{snapshot.issue}: one in-scope repair ({round_number} of {limit}).\n\n"
        f"Head `{action.head}`, tested `{action.revision}`; workflow {action.workflow_id}, "
        f"[run {action.run_id}, attempt {action.attempt}]({run}/attempts/{action.attempt}): {jobs}.\n\n"
        "Follow Post-convergence CI repair in `.github/copilot-instructions.md`. Recheck this head, latest "
        "attempt and approval. Diagnose the root cause within approved scope, add a regression test, and "
        "never weaken checks or tests. Stop for human gates on design changes or uncertainty. Push the fix, "
        "converge and leave verification to fresh CI and independent reviews. Do not mark ready or merge."
    )


Reviewer = Literal["code", "spec"]


@dataclass(frozen=True)
class ReviewRequest:
    head: str
    kind: Reviewer
    requested_at: str
    confirmed: bool = False

    def __post_init__(self):
        if self.kind not in ("code", "spec") or not re.fullmatch(r"[0-9a-f]{40}", self.head):
            raise Ineligible("Invalid independent review request")
        _timestamp(self.requested_at)


def expected_checks(rules: list[dict], classic: dict) -> dict[str, int | None]:
    expected = {}
    for rule in rules:
        if rule["type"] != "required_status_checks":
            continue
        for check in rule["parameters"]["required_status_checks"]:
            name, app = check["context"], check.get("integration_id")
            if app == -1:
                app = None
            if (not isinstance(name, str) or not name or app is not None and (type(app) is not int or app <= 0)
                    or name in expected and app != expected[name]):
                raise Ineligible("Ambiguous required status check definition")
            expected[name] = app
    # The branch summary may omit the detailed checks array when classic protection is off.
    checks = classic.get("checks", [] if classic.get("contexts") == [] else None)
    if not expected or not isinstance(classic.get("contexts"), list) or not isinstance(checks, list):
        raise Ineligible("Cannot establish the required check inventory")
    if any(name not in expected for name in classic["contexts"]):
        raise Ineligible("Uncovered classic branch protection requirements")
    for check in checks:
        if (check["context"] not in expected or check.get("app_id") not in
                (None, -1, expected[check["context"]])):
            raise Ineligible("Uncovered classic branch protection provider")
    return expected


def effective_checks(expected: dict[str, int | None], head: list[dict], merge: list[dict]) -> list[dict]:
    """Only an equivalent check on the proven merge can supersede a required head result."""
    effective = {}
    for checks in (head, merge):
        seen = set()
        for check in checks:
            if check.get("isRequired") is False:
                continue
            if check.get("isRequired") is not True:
                raise Ineligible("Unknown required check status")
            status = "context" in check
            name = check["context"] if status else check["name"]
            key = (name, status)
            if key in seen:
                raise Ineligible("Duplicate required context on the same revision")
            seen.add(key)
            if status:
                provider = (check.get("creator") or {}).get("login")
                app = None
            else:
                app = ((check.get("checkSuite") or {}).get("app") or {}).get("databaseId")
                provider = app
            if expected.get(name) is not None and expected[name] != app:
                raise Ineligible("Required context provider mismatch")
            if key in effective and (not provider or effective[key][0] != provider):
                raise Ineligible("Cannot establish matching head and merge providers")
            effective[key] = (provider, check)
    if set(expected) - {name for name, _ in effective}:
        raise Pending("A required check has not reported")
    return [check for _, check in effective.values()]


def require_passing_checks(checks: list[dict]) -> None:
    """A repaired head also needs required checks outside the recovery allowlist."""
    for check in checks:
        if check.get("isRequired") is False:
            continue
        if check.get("isRequired") is not True:
            raise Ineligible("Unknown required check status")
        if "context" in check:
            if check.get("state") in ("PENDING", "EXPECTED"):
                raise Pending("A required status is pending")
            if check.get("state") != "SUCCESS":
                raise Ineligible("A required status did not pass")
        elif check.get("status") != "COMPLETED":
            raise Pending("A required CI check is pending")
        elif check.get("conclusion") not in ("SUCCESS", "SKIPPED", "NEUTRAL"):
            raise Ineligible("A required CI check did not pass")


def missing_review(head: str, reviews: list[dict], footer: re.Pattern) -> Reviewer | None:
    # A push or comment cannot supersede a reviewer's outstanding request for changes.
    requested = {}
    for review in reviews:
        if review["state"] in ("CHANGES_REQUESTED", "APPROVED"):
            requested[review["user"]["login"].casefold()] = review["state"] == "CHANGES_REQUESTED"
    if any(requested.values()):
        raise Ineligible("A review requests changes", Stop.REVIEW)
    code = spec = False
    for review in reviews:
        if review["commit_id"] != head or review["state"] in ("DISMISSED", "CHANGES_REQUESTED"):
            continue
        if review["state"] not in ("COMMENTED", "APPROVED"):
            raise Pending("Review is not complete", "review", running=True)
        author = review["user"]
        if author["type"] != "Bot":
            continue
        if author["login"] in ("Copilot", "copilot-pull-request-reviewer[bot]", "copilot-pull-request-reviewer"):
            code = True
        elif author["login"] == "github-actions[bot]":
            markers = footer.findall(review["body"])
            if not markers or not re.search(r"\bworkflow_id:\s*sdd-spec-review(?:[\s,]|$)", markers[-1]):
                continue
            verdicts = re.findall(r"(?m)^\*\*Verdict:\*\*[ \t]*(.+)$", review["body"])
            if len(verdicts) != 1 or not re.fullmatch(r"(?:✅ |⚠️ )?Conforms(?: with notes)?", verdicts[0].strip()):
                raise Ineligible("Spec review does not confirm conformance", Stop.REVIEW)
            spec = True
    if not code:
        return "code"
    return None if spec else "spec"


@dataclass(frozen=True)
class Alert:
    head: str
    reason: str
    receipt: int = 0
    run_id: int = 0
    attempt: int = 0
    revision: str = ""


@dataclass(frozen=True)
class State:
    repo_id: int
    number: int
    comment_id: int
    edits: int
    actions: tuple[Action, ...] = ()
    reviews: tuple[ReviewRequest, ...] = ()
    verified_head: str = ""
    deadline: Deadline | None = None
    alerts: tuple[Alert, ...] = ()
    manual_pass: bool = False

    def require_receipts(self) -> None:
        if any(not a.receipt for a in self.actions) or any(not r.confirmed for r in self.reviews):
            raise Ineligible("Unconfirmed recovery action; reconcile manually", Stop.UNCERTAIN)

    def settled_retries(self, head: str, passed: tuple[Evidence, ...]) -> tuple[Action, ...]:
        completed = {(item.workflow_id, item.revision, item.run_id): item.attempt for item in passed if not item.failed}
        return tuple(replace(a, completed=True) if a.kind == "retry" and a.head == head
                     and completed.get((a.workflow_id, a.revision, a.run_id), 0) > a.attempt else a
                     for a in self.actions)

    def check_repair_progress(self, head: str, agent_id: int) -> None:
        self.require_receipts()
        repair = next((item for item in reversed(self.actions) if item.kind == "repair"), None)
        if repair and repair.head == head and repair.agent_id != agent_id:
            raise Ineligible("Repair completed without a corrective push", Stop.NO_PROGRESS)

    def wait_for(self, head: str, stage: str, now: str, *, started_at: str = "", running: bool = False) -> "State":
        """Keep the first observed clock across sweeps; never extend a wait on duplicate activity."""
        self.require_receipts()
        if not re.fullmatch(r"[0-9a-f]{40}", head) or stage not in ("retry", "repair", "review", "evidence"):
            raise Ineligible("Invalid recovery waiting phase")
        old = self.deadline
        if stage == "evidence" and old and old.head == head and old.stage == "retry":
            stage = old.stage
        # A corrective push can change the head before the same repair has finished converging.
        if old and old.stage == stage and (old.head == head or stage == "repair"):
            since = old.since
            started_at = old.started_at or started_at
        elif stage == "review":
            since = next((r.requested_at for r in reversed(self.reviews) if r.head == head), now)
        else:
            # A completed action still counts against the budget, but a later manual attempt gets a fresh clock.
            since = next((a.requested_at for a in reversed(self.actions)
                          if a.kind == stage and a.head == head and not a.completed), now)
        if running and not started_at:
            started_at = now
        stamp = _timestamp(now)
        if stamp < _timestamp(since) or (started_at and stamp < _timestamp(started_at)):
            raise Ineligible("Recovery clock precedes the observed work")
        if started_at:
            if stamp - _timestamp(started_at) >= timedelta(hours=2):
                raise Ineligible("Recovery work has not completed", Stop.TIMEOUT)
        elif stamp - _timestamp(since) >= timedelta(minutes=20):
            raise Ineligible("Recovery work has not started", Stop.NO_START)
        deadline = Deadline(head, stage, since, started_at)
        return self if deadline == old else replace(self, deadline=deadline, edits=self.edits + 1)

    def reserve(self, action: Action, settings: Settings) -> "State":
        self.require_receipts()
        if any(alert.head == action.head for alert in self.alerts):
            raise Ineligible("Recovery already stopped for this revision", Stop.MANUAL)
        if action.receipt:
            raise Ineligible("Cannot reserve an already confirmed request", Stop.UNCERTAIN)
        if not settings.retries or (action.kind == "repair" and action.attempt < 2):
            raise Ineligible("An enabled retry is required before repair", Stop.MANUAL)
        prior = [item for item in self.actions if item.kind == action.kind]
        limit = 4 if action.kind == "retry" else min(3, settings.repairs)
        if len(prior) >= limit:
            raise Ineligible("PR recovery budget exhausted", Stop.BUDGET)
        if any(item.workflow_id == action.workflow_id and item.revision == action.revision for item in prior):
            raise Ineligible("Already reserved for this workflow and tested revision")
        if action.kind == "repair" and any(not item.completed and set(item.failures).intersection(action.failures)
                                           for item in prior):
            raise Ineligible("The same failing step persisted after an earlier repair", Stop.NO_PROGRESS)
        return replace(self, edits=self.edits + 1, actions=(*self.actions, action), deadline=None,
                       verified_head="" if action.kind == "repair" else self.verified_head)

    def confirm(self, receipt: int) -> "State":
        if not self.actions or self.actions[-1].receipt or not receipt:
            raise Ineligible("No outstanding recovery action or missing receipt")
        confirmed = replace(self.actions[-1], receipt=receipt)
        return replace(self, edits=self.edits + 1, actions=(*self.actions[:-1], confirmed),
                       deadline=Deadline(confirmed.head, confirmed.kind, confirmed.requested_at))

    def render(self, status: str, key: bytes) -> str:
        if not key or STATE_MARKER in status:
            raise Ineligible("Cannot sign recovery status")
        data = json.dumps(asdict(self), sort_keys=True, separators=(",", ":")).encode()
        content = f"{status}\n\n{STATE_MARKER}{base64.b64encode(data).decode()}"
        signature = hmac.digest(key, content.encode(), "sha256").hex()
        body = f"{content}.{signature} -->"
        if len(body.encode()) > 65536:
            raise Ineligible("Recovery state exceeds the comment limit; reconcile manually")
        return body


def read_state(body: str, key: bytes, repo_id: int, number: int, comment_id: int, edits: int) -> State:
    """Authenticate the complete comment before decoding it; history is independent of the body."""
    content, _, signature = body.rpartition(".")
    if (not key or len(body.encode()) > 65536 or content.count(STATE_MARKER) != 1
            or not re.fullmatch(r"[0-9a-f]{64} -->", signature)
            or not hmac.compare_digest(hmac.digest(key, content.encode(), "sha256").hex(), signature[:64])):
        raise Ineligible("Unverified recovery state")
    try:
        payload = json.loads(base64.b64decode(content.split(STATE_MARKER)[1], validate=True))
        actions = tuple(Action(**{**item, "jobs": tuple(item["jobs"]), "failures": tuple(item.get("failures", ()))})
                        for item in payload.pop("actions"))
        reviews = tuple(ReviewRequest(**item) for item in payload.pop("reviews", ()))
        alerts = tuple(Alert(**item) for item in payload.pop("alerts", ()))
        deadline = payload.pop("deadline", None)
        state = State(**payload, actions=actions, reviews=reviews, alerts=alerts,
                      deadline=Deadline(**deadline) if deadline else None)
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError):
        raise Ineligible("Malformed recovery state") from None
    if (state.repo_id, state.number, state.comment_id, state.edits) != (repo_id, number, comment_id, edits):
        raise Ineligible("Recovery identity or edit history changed")
    return state


def mobile_status(repo: str, head: str, state: State, outcome: str, evidence: Evidence | None = None) -> str:
    """Only trusted copy and identifiers enter Markdown. Never interpolate job names or diagnostics."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or not re.fullmatch(r"[a-f0-9]{40}", head):
        raise Ineligible("Invalid status identity")
    retries = sum(a.kind == "retry" for a in state.actions)
    repairs = sum(a.kind == "repair" for a in state.actions)
    details = [f"`{head[:12]}`", f"Retries: {retries}/4", f"Repairs: {repairs}/3"]
    if evidence and (evidence.failed or evidence.retried):
        run_id, attempt = evidence.run_id, evidence.attempt
        jobs = tuple(job.id for job in (evidence.failed or evidence.retried))
    elif state.actions:
        action = state.actions[-1]
        if action.head != head:
            details.append(f"Prior failure `{action.head[:12]}`")
        run_id, attempt, jobs = action.run_id, action.attempt, action.jobs
    else:
        run_id, attempt, jobs = 0, 0, ()
    if jobs:
        if any(type(i) is not int or i <= 0 for i in (run_id, attempt, *jobs)):
            raise Ineligible("Invalid status evidence")
        run = f"https://github.com/{repo}/actions/runs/{run_id}"
        details.append(f"[attempt {attempt}]({run}/attempts/{attempt})")
        details.extend(f"[job {job}]({run}/job/{job})" for job in jobs[:3])
        if len(jobs) > 3:
            details.append(f"+{len(jobs) - 3} more")
    return f"**{outcome}**\n\n" + " · ".join(details)
