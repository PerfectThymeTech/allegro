"""Wait off the sweep lock for a paused Copilot session. Only a fresh sweep may relay."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from urllib.parse import quote

import auto_continue as continuation

WORKFLOW = "sdd-continuation-wait.yml"
WAIT_SECONDS = 300
POLL_SECONDS = 30


def valid_inputs(pr: str, handoff: str) -> bool:
    return bool(re.fullmatch(r"[1-9][0-9]*", pr) and re.fullmatch(r"[0-9a-f]{64}", handoff))


def waiter_ids(repo: str, pr: int, key: str, since: str, deadline: float | None = None) -> list[int]:
    # Finished runs count too: a timeout must not buy another five minutes.
    title = f"SDD continuation: PR #{pr} {key}"
    branch = os.environ["DEFAULT_BRANCH"]
    pages = continuation.gh_pages(f"repos/{repo}/actions/workflows/{WORKFLOW}/runs?event=workflow_dispatch"
                                  f"&branch={quote(branch, safe='')}&created=%3E%3D{quote(since)}&per_page=100",
                                  deadline=deadline)
    return [run["id"] for page in pages for run in page["workflow_runs"] if run["display_title"] == title]


def dispatch(repo: str, workflow: str, pr: int, key: str, deadline: float | None = None) -> None:
    args = ["workflow", "run", workflow, "--repo", repo, "--ref", os.environ["DEFAULT_BRANCH"],
            "-f", f"pr={pr}", "-f", f"handoff={key}"]
    if os.environ.get("DRY_RUN") in ("1", "true"):
        print("DRY RUN: gh " + " ".join(args))
    else:
        continuation.gh_text(args, deadline=deadline)


def start(pr: dict, session: dict) -> tuple[str, str]:
    repo = os.environ["GITHUB_REPOSITORY"]
    number = pr["number"]
    key = continuation.handoff_key(pr, session)
    if waiter_ids(repo, number, key, session["created_at"]):
        return "skip", "this pause already has a continuation check"
    dispatch(repo, WORKFLOW, number, key)
    return "wait", "requested a bounded continuation check after the active session"


def wait(repo: str, number: int, key: str) -> str:
    deadline = time.monotonic() + WAIT_SECONDS
    trusted = continuation.comment_trust(continuation.write_checker(
        repo, os.environ.get("BLOCKED_USERS", ""), strict=True, deadline=deadline))
    session = None
    while (started := time.monotonic()) < deadline:
        pr = json.loads(continuation.gh_text(["api", f"repos/{repo}/pulls/{number}"], deadline=deadline))
        if reason := continuation.pr_skip_reason(repo, pr):
            return reason
        if session is None:
            sessions = continuation.agent_sessions(continuation.branch_runs(repo, pr["head"]["ref"], deadline=deadline))
            if not sessions or continuation.handoff_key(pr, sessions[-1]) != key:
                return "the paused revision or session changed or is unavailable"
            session = sessions[-1]
            # Two sweeps can dispatch before Actions lists the first run. The workflow
            # serializes duplicates; only the earliest dispatch gets to poll.
            # Require positive proof of ownership: missing history doesn't make this run the first.
            ids = waiter_ids(repo, number, key, session["created_at"], deadline)
            run_id = int(os.environ["GITHUB_RUN_ID"])
            if run_id not in ids:
                return "couldn't confirm this run owns the handoff; use the next sweep or resume manually"
            if min(ids) < run_id:
                return "an earlier run owns this handoff"
        pages = continuation.gh_pages(f"repos/{repo}/issues/{number}/comments?per_page=100"
                                      f"&since={quote(session['created_at'])}", deadline=deadline)
        comments = [c for page in pages for c in page]
        if continuation.manual_resume(comments, trusted, session) or any(
                r.get("after") == str(session["id"]) for r in continuation.relays(comments, trusted)):
            return "continuation already requested"
        # Comment pagination and permission checks can outlast shutdown. Only
        # the first poll needs an earlier session read to establish ownership.
        sessions = continuation.agent_sessions(continuation.branch_runs(repo, pr["head"]["ref"], deadline=deadline))
        if not sessions or continuation.handoff_key(pr, sessions[-1]) != key:
            return "the paused revision or session changed or is unavailable"
        if all(run["status"] == "completed" for run in sessions):
            dispatch(repo, "sdd-triage-sweep.yml", number, key, deadline)
            return "session completed; requested a fresh sweep"
        delay = min(started + POLL_SECONDS, deadline) - time.monotonic()
        if delay > 0:
            time.sleep(delay)
    return "timed out after five minutes; use the next sweep or resume manually"


def main() -> int:
    number, key = os.environ.get("PR", ""), os.environ.get("HANDOFF", "")
    if not valid_inputs(number, key):
        print("::error::Expected a positive PR number and a full handoff digest.")
        return 1
    if not continuation.enabled(os.environ.get("SDD_AUTO_CONTINUE")):
        print("Automatic continuation is disabled.")
        return 0
    if os.environ.get("GITHUB_RUN_ATTEMPT", "1") != "1":
        print("A re-run cannot renew the wait; use the normal sweep or resume manually.")
        return 0
    try:
        reason = wait(os.environ["GITHUB_REPOSITORY"], int(number), key)
    except subprocess.TimeoutExpired:
        reason = "verification timed out; use the next sweep or resume manually"
    except (subprocess.CalledProcessError, KeyError, ValueError) as err:
        print(f"::warning::PR #{number}: couldn't verify or dispatch continuation ({err}); "
              "check the next sweep or resume manually.")
        return 1
    print(f"PR #{number}: {reason}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
