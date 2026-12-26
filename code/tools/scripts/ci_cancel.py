"""Decide supersession from two supplied Foundation snapshots, without performing any action."""

import re
from datetime import datetime

_FIELDS = {
    "trigger",
    "target",
    "pr",
    "commits_complete",
    "commits",
    "comparison",
    "timeline_complete",
    "timeline",
}
_RUN_FIELDS = {
    "id",
    "repository",
    "path",
    "workflow_id",
    "event",
    "run_attempt",
    "status",
    "head_repo",
    "pull_requests",
    "head_sha",
    "created_at",
}


def _positive(value: object) -> bool:
    return type(value) is int and 0 < value < 2**63


def _sha(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{40}", value) is not None


def _utc(value: object) -> bool:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", value):
        return False
    try:
        datetime.fromisoformat(value)
    except ValueError:
        return False
    return True


def _active_run(run: dict, pr: dict) -> bool:
    pulls = run.get("pull_requests")
    return (
        run.keys() == _RUN_FIELDS
        and _positive(run.get("id"))
        and run.get("repository") == "PerfectThymeTech/allegro"
        and run.get("path") == ".github/workflows/ci.yml"
        and _positive(run.get("workflow_id"))
        and run["workflow_id"] == 398048547
        and run.get("event") == "pull_request"
        and _positive(run.get("run_attempt"))
        and run["run_attempt"] == 1
        and run.get("status") in ("queued", "in_progress")
        and run.get("head_repo") == pr["head_repo"]
        and isinstance(pulls, list)
        and len(pulls) == 1
        and _positive(pulls[0])
        and pulls[0] == pr["number"]
        and _sha(run.get("head_sha"))
        and _utc(run.get("created_at"))
    )


def _latest_ready(timeline: object) -> str | None:
    """Only ordered, alternating draft/ready transitions establish a boundary."""
    if not isinstance(timeline, list):
        return None
    previous = time = None
    for transition in timeline:
        if not isinstance(transition, dict) or transition.keys() != {"event", "at"}:
            return None
        event, at = transition.get("event"), transition.get("at")
        if event not in ("ready_for_review", "convert_to_draft") or event == previous:
            return None
        if not _utc(at) or (time is not None and at <= time):
            return None
        previous, time = event, at
    return time if previous == "ready_for_review" else None


def _older(snapshot: object) -> int | None:
    if not isinstance(snapshot, dict) or snapshot.keys() != _FIELDS:
        return None
    trigger, target, pr = snapshot["trigger"], snapshot["target"], snapshot["pr"]
    if not all(isinstance(row, dict) for row in (trigger, target, pr)):
        return None
    if not (
        pr.keys() == {"number", "state", "draft", "head_sha", "head_repo"}
        and pr.get("state") == "open"
        and _positive(pr.get("number"))
        and type(pr.get("draft")) is bool
        and isinstance(pr.get("head_repo"), str)
        and re.fullmatch(r"[\w-]+/[\w.-]+", pr["head_repo"], re.ASCII)
        and _active_run(trigger, pr)
        and _active_run(target, pr)
        and trigger["head_sha"] == pr.get("head_sha")
        and trigger["id"] != target["id"]
        and target["created_at"] < trigger["created_at"]
    ):
        return None
    old, current = target["head_sha"], trigger["head_sha"]
    if old == current:
        if pr["draft"] or snapshot["timeline_complete"] is not True:
            return None
        ready = _latest_ready(snapshot["timeline"])
        if not ready or not target["created_at"] < ready < trigger["created_at"]:
            return None
    else:
        commits = snapshot["commits"]
        if not (
            snapshot["commits_complete"] is True
            and isinstance(commits, list)
            and commits
            and all(_sha(commit) for commit in commits)
            and len(set(commits)) == len(commits)
            and commits[-1] == current
            and old in commits
            and snapshot["comparison"] == {"base": old, "head": current, "status": "ahead"}
        ):
            return None
    return target["id"]


def cancellation_target(first: object, recheck: object) -> int | None:
    """Return only the proven older ID. Unavailable or changed evidence means overlap."""
    target = _older(first)
    if target is None or _older(recheck) != target or first != recheck:
        return None
    return target
