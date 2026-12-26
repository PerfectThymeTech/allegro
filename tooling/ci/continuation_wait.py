"""Decide when the triage sweep has something to do, and wait for a paused Copilot session.

`--from-gates` (a read-only step of SDD gates) writes the output `sweep=true` when Copilot's session finished
with work left, when continuation must stop, or when a Copilot review thread waits for triage. While a paused
session still runs, it writes `handoff=<key>`. The `start` job of SDD gates then starts the sweep, or this
script's own workflow, which waits off the sweep lock and then starts the sweep. Only the sweep may relay.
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


def start_sweep(repo: str, pr: int, deadline: float) -> None:
    args = ["workflow", "run", "sdd-triage-sweep.yml", "--repo", repo, "--ref", os.environ["DEFAULT_BRANCH"],
            "-f", f"pr={pr}"]
    if os.environ.get("DRY_RUN") in ("1", "true"):
        print("DRY RUN: gh " + " ".join(args))
    else:
        continuation.gh_text(args, deadline=deadline)


def write_output(line: str) -> None:
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        output.write(line + "\n")


def from_gates(repo: str, number: int) -> str:
    """Request only the run that has something to do now, and say why."""
    pr = json.loads(continuation.gh_text(["api", f"repos/{repo}/pulls/{number}"]))
    if pr["state"] != "open" or not pr["head"]["ref"].startswith("copilot/"):
        return "not an open Copilot pull request"
    sweep = reason = ""
    if os.environ.get("UNTRIAGED", "") not in ("", "0") and not pr["draft"] and not continuation.triage_busy_reason(pr):
        sweep = "a Copilot review thread waits for triage"
    if continuation.enabled(os.environ.get("SDD_AUTO_CONTINUE")):
        trusted = continuation.comment_trust(continuation.write_checker(repo, os.environ.get("BLOCKED_USERS", ""),
                                                                        strict=True))
        decision, _, sessions = continuation.assess(repo, pr, trusted, continuation.run_started(repo))
        reason = decision["reason"]
        if decision["action"] in ("relay", "stop"):
            sweep = sweep or reason
        elif decision["action"] == "wait":
            key = continuation.handoff_key(pr, sessions[-1])
            if waiter_ids(repo, number, key, sessions[-1]["created_at"]):
                reason = "this pause already has a continuation wait"
            else:
                write_output(f"handoff={key}")
                reason += "; starting the continuation wait"
    if sweep:
        write_output("sweep=true")
        return f"starting the sweep: {sweep}"
    return reason or "nothing waits"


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
                return f"couldn't confirm this run owns the handoff; {RECOVERY}"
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
            start_sweep(repo, number, deadline)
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
        except (subprocess.CalledProcessError, KeyError, ValueError) as err:
            print(f"::warning::PR #{number}: couldn't check whether the sweep has something to do "
                  f"({(getattr(err, 'stderr', None) or '').strip() or err}); {RECOVERY}.")
        return 0
    number, key = os.environ.get("PR", ""), os.environ.get("HANDOFF", "")
    if not valid_inputs(number, key):
        print("::error::Expected a positive PR number and a full handoff digest.")
        return 1
    if not continuation.enabled(os.environ.get("SDD_AUTO_CONTINUE")):
        print("Automatic continuation is disabled.")
        return 0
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
