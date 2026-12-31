"""Decide when the triage sweep has something to do, and wait for a running Copilot session.

`--from-gates` (a read-only step of SDD gates) writes the output `sweep=true` when Copilot's session finished
with work left, when continuation must stop, when a Copilot review thread waits for triage, when the gates failed
on a triage round that is over, or when the next review is due (code_review.py). While a paused session still
runs, or one is running when a review is due, it writes `handoff=<key>`. The `start` job of SDD gates then starts
the sweep, or this script's own workflow, which waits off the sweep lock and then starts the sweep. Only the sweep
may relay or start a review. `person=<text>` says what only a person can do about the reviews; SDD gates puts it
into the notice.

GitHub starts no SDD gates during a merge conflict. There the conflict scan (notify.py conflict) asks
`during_conflict` instead, and a wait that ends during a conflict starts that scan again.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from urllib.parse import quote

import auto_continue as continuation
import code_review

WORKFLOW = "sdd-continuation-wait.yml"
WAIT_SECONDS = 1200  # A session can run for minutes after its last push.
POLL_SECONDS = 30
RECOVERY = "run SDD triage sweep with this PR number or comment `@copilot continue`"


def valid_inputs(pr: str, handoff: str) -> bool:
    return bool(re.fullmatch(r"[1-9][0-9]*", pr) and re.fullmatch(r"[0-9a-f]{64}", handoff))


def waiter_ids(repo: str, pr: int, key: str, since: str, deadline: float | None = None) -> list[int]:
    # Finished runs count too: a timeout must not buy another wait.
    title = f"SDD continuation: PR #{pr} {key}"
    branch = os.environ["DEFAULT_BRANCH"]
    pages = continuation.gh_pages(f"repos/{repo}/actions/workflows/{WORKFLOW}/runs?event=workflow_dispatch"
                                  f"&branch={quote(branch, safe='')}&created=%3E%3D{quote(since)}&per_page=100",
                                  deadline=deadline)
    return [run["id"] for page in pages for run in page["workflow_runs"] if run["display_title"] == title]


def start(repo: str, workflow: str, deadline: float, *inputs: str) -> None:
    args = ["workflow", "run", workflow, "--repo", repo, "--ref", os.environ["DEFAULT_BRANCH"], *inputs]
    if os.environ.get("DRY_RUN") in ("1", "true"):
        print("DRY RUN: gh " + " ".join(args))
    else:
        continuation.gh_text(args, deadline=deadline)


def write_output(line: str) -> None:
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        output.write(line + "\n")


def assess(repo: str, pr: dict, *, deadline: float | None = None) -> tuple[dict, dict, list[dict]]:
    trusted = continuation.comment_trust(continuation.write_checker(
        repo, os.environ.get("BLOCKED_USERS", ""), strict=True, deadline=deadline))
    return continuation.assess(repo, pr, trusted, continuation.run_started(repo, deadline=deadline), deadline=deadline)


def during_conflict(repo: str, pr: dict, deadline: float) -> str | None:
    """What moves a pull request with a merge conflict on: a handoff key while a Copilot session runs, `sweep`
    to continue paused work, '' when the next session is about to start, or None when only a person can."""
    sessions = continuation.agent_sessions(continuation.branch_runs(repo, pr["head"]["ref"], deadline=deadline))
    if any(run["status"] != "completed" for run in sessions):
        return continuation.handoff_key(pr, sessions[-1])
    if continuation.enabled(os.environ.get("SDD_AUTO_CONTINUE")):
        decision, *_ = assess(repo, pr, deadline=deadline)
        if decision.get("expected"):
            return "sweep" if decision["action"] == "relay" else ""
    return None


def from_gates(repo: str, number: int) -> str:
    """Request only the run that has something to do now, and say why."""
    pr = json.loads(continuation.gh_text(["api", f"repos/{repo}/pulls/{number}"]))
    if pr["state"] != "open":
        return "not open"
    copilot = pr["head"]["ref"].startswith("copilot/")
    sweep = reason = ""
    sessions, waiting = [], False
    if (copilot and os.environ.get("UNTRIAGED", "") not in ("", "0") and not pr["draft"]
            and not continuation.triage_on_request() and not continuation.triage_busy_reason(pr)):
        sweep = "a Copilot review thread waits for triage"
    # A round that ends reruns only the gates that have ended by then. The others start the sweep, which does it.
    judged = os.environ.get("TRIAGE_RUNNING") == "true"
    locked = continuation.TRIAGE_LOCK_LABEL in {label["name"] for label in pr.get("labels") or []}
    if (judged and not locked) or code_review.sweep.stale_lock(repo, pr):
        sweep = "the triage round that the gates saw is over"
    if copilot and continuation.enabled(os.environ.get("SDD_AUTO_CONTINUE")):
        decision, _, sessions = assess(repo, pr)
        reason = decision["reason"]
        if decision["action"] in ("relay", "stop"):
            sweep = sweep or reason
        waiting = decision["action"] == "wait"
    # Every sweep also starts the review that is due, so look only when none follows yet.
    if not sweep and not waiting:
        steps, person, *_ = code_review.due(code_review.GitHub(repo, code_review.sweep.gh_text), number)
        if person:
            write_output(f"person={person}")
        if steps:
            sessions = continuation.agent_sessions(continuation.branch_runs(repo, pr["head"]["ref"]))
            waiting = any(run["status"] != "completed" for run in sessions)
            reason = "the next review waits for the running Copilot session"
            sweep = "" if waiting else f"the next review is due ({', '.join(steps)})"
    if waiting:
        key = continuation.handoff_key(pr, sessions[-1])
        if waiter_ids(repo, number, key, sessions[-1]["created_at"]):
            return "this session already has a wait"
        write_output(f"handoff={key}")
        return f"{reason}; starting the wait"
    if sweep:
        write_output("sweep=true")
        return f"starting the sweep: {sweep}"
    return reason or "nothing waits"


def wait(repo: str, number: int, key: str) -> str:
    deadline = time.monotonic() + WAIT_SECONDS
    session = None
    while (started := time.monotonic()) < deadline:
        pr = json.loads(continuation.gh_text(["api", f"repos/{repo}/pulls/{number}"], deadline=deadline))
        if pr["state"] != "open":
            return "the pull request isn't open"
        sessions = continuation.agent_sessions(continuation.branch_runs(repo, pr["head"]["ref"], deadline=deadline))
        if not sessions or continuation.handoff_key(pr, sessions[-1]) != key:
            return "the revision or session changed or is unavailable"
        if session is None:
            session = sessions[-1]
            # Two sweeps can dispatch before Actions lists the first run. The workflow
            # serializes duplicates; only the earliest dispatch gets to poll.
            # Require positive proof of ownership: missing history doesn't make this run the first.
            ids = waiter_ids(repo, number, key, session["created_at"], deadline)
            run_id = int(os.environ["GITHUB_RUN_ID"])
            if run_id not in ids:
                return f"couldn't confirm this run owns the handoff; {RECOVERY}"
            if min(ids) < run_id:
                return "an earlier run owns this handoff"
        if all(run["status"] == "completed" for run in sessions):
            if pr.get("mergeable") is False:
                start(repo, "sdd-conflicts.yml", deadline)
                return "session completed during a merge conflict; requested a conflict scan"
            start(repo, "sdd-triage-sweep.yml", deadline, "-f", f"pr={number}")
            return "session completed; requested a fresh sweep"
        delay = min(started + POLL_SECONDS, deadline) - time.monotonic()
        if delay > 0:
            time.sleep(delay)
    return f"timed out after {WAIT_SECONDS // 60} minutes; {RECOVERY}"


def main() -> int:
    if sys.argv[1:] == ["--from-gates"]:
        number = os.environ["PR"]
        try:
            print(f"PR #{number}: {from_gates(os.environ['GITHUB_REPOSITORY'], int(number))}.")
        except code_review.UNREADABLE as err:
            print(f"::warning::PR #{number}: couldn't check whether the sweep has something to do "
                  f"({(getattr(err, 'stderr', None) or '').strip() or err}); {RECOVERY}.")
        return 0
    number, key = os.environ.get("PR", ""), os.environ.get("HANDOFF", "")
    if not valid_inputs(number, key):
        print("::error::Expected a positive PR number and a full handoff digest.")
        return 1
    if os.environ.get("GITHUB_RUN_ATTEMPT", "1") != "1":
        print(f"A re-run cannot renew the wait; {RECOVERY}.")
        return 0
    try:
        reason = wait(os.environ["GITHUB_REPOSITORY"], int(number), key)
    except subprocess.TimeoutExpired:
        reason = f"verification timed out; {RECOVERY}"
    except (subprocess.CalledProcessError, KeyError, ValueError) as err:
        print(f"::warning::PR #{number}: couldn't verify or dispatch continuation ({err}); {RECOVERY}.")
        return 1
    print(f"PR #{number}: {reason}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
