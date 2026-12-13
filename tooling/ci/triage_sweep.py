#!/usr/bin/env python3
"""Triage sweep: starts the SDD review triage after Copilot code reviews.

GitHub holds the workflow runs that Copilot code review's events trigger
(`pull_request_review`, `pull_request_review_comment`) for approval: they end
as `action_required` with no jobs, and the approval API refuses them. So a
Copilot review never starts the review triage by itself. This sweep runs on a
schedule, without AI, and dispatches the triage for each open pull request
with an unresolved Copilot review thread that has no triage reply yet.

It also dispatches the triage when a person's `triage:` reply (a decision
or a `triage: explain` question) in an unresolved thread waits without a
later triage reply. That reply's own review event normally starts triage,
but it can be lost: a pull request behind the default branch runs its own,
older copy of the triage workflow, and an event can be dropped. The sweep
runs from the default branch, so it catches those. It waits while a triage
run for the pull request is still going (a run that a person's event
started sweeps its pull request when it ends; the schedule catches the
rest), and skips when a round already started after the reply or a dispatch
since then is visible.

It skips a pull request that is a draft or comes from a fork, whose triage
round is running or requested (`sdd:review-triage`, `sdd:re-triage`), where a
round already started after the latest Copilot review (the lock label was
added), or where the triage was already dispatched since that review (a
dispatch that failed is retried, up to 3 times). The triage's own guards
(roles, pre-check, lock label, round limit) still apply.

gh-aw runs a dispatched pull request round only on behalf of a person with
write access, named in `aw_context`. The sweep names the first of these with
write access: whoever requested the Copilot review, the pull request's
author, an assignee, or a person whose review was requested. When nobody
qualifies, it comments once and asks for the `sdd:re-triage` label.

The workflow also runs on pull request activity (a person's comment, or a
check or workflow finishing on the head commit, which covers pushes,
`ready_for_review`, and reopening). It then passes PR (the pull request) or
HEAD_SHA (the commit) so that only the pull requests the event concerns are
checked; the schedule checks all of them. The checks above make repeated
events harmless.

When a Copilot review is requested, `--wait-review` polls the pull request's
timeline until Copilot submits a review after its latest request and after this
run (GITHUB_RUN_ID) was created, for up
to WAIT_SECONDS (10 minutes, including timeline reads), and prints `landed=true`
or `landed=false` to GITHUB_OUTPUT. The workflow then sweeps that pull request
as usual either way: after a timeout the sweep still catches a review that
finished before this run started (#59). It decides and writes nothing else.

Some review requests start no waiting run, for example the ruleset's request
after a push that resolves a merge conflict (GitHub doesn't run pull request
workflows while the pull request still counts as conflicted). With
START_WAITER=true (activity and schedule runs, never the waiting runs
themselves), a sweep that finds a Copilot review requested at least
WAITER_GRACE ago, with no review after it and no waiting run created since,
dispatches this workflow with `wait=true` for that pull request. Waiting runs
are recognized by their run name (WAITER_TITLE).

Environment: GITHUB_REPOSITORY, GH_TOKEN, optional PR (check one pull request),
optional HEAD_SHA (check the open pull requests with this head commit),
optional BLOCKED_USERS (gh-aw's GH_AW_GITHUB_BLOCKED_USERS: never acted for),
optional DRY_RUN=1, GITHUB_STEP_SUMMARY, GITHUB_OUTPUT.

With `--resolve` it only prints `prs=[...]` (the pull request numbers the
trigger concerns) to GITHUB_OUTPUT. The workflow then runs one job per number
under a per-pull-request concurrency key; each job re-reads the pull request,
its timeline, threads, and triage runs after the queue. After dispatching
triage, a job keeps its slot until the new run shows in the runs list (up to
DISPATCH_VISIBLE_SECONDS), so the next queued job for the same pull request
sees it and skips. Dedupe stays best-effort if GitHub takes longer than that
to list the run.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from functools import cache
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auto_continue  # noqa: E402  (tooling/ci, next to this script)

# Copilot code review's identity: `Copilot` in REST timelines, the app login in
# GraphQL, and the app's bot login in REST reviews.
COPILOT_REVIEWERS = frozenset({"Copilot", "copilot-pull-request-reviewer", "copilot-pull-request-reviewer[bot]"})
# gh-aw strips HTML comments that agents write (outside code) and adds its own
# footer, which names the workflow. A triage reply is a bot reply whose last
# footer names sdd-review-triage (an earlier one could be quoted in code).
GH_AW_FOOTER = re.compile(r"<!--\s*gh-aw-agentic-workflow:([^>]*?)-->")
TRIAGE_FOOTER = re.compile(r"workflow_id:\s*sdd-review-triage[\s,]")
TRIAGE_AUTHORS = frozenset({"github-actions", "github-actions[bot]"})
MARKER = "<!-- sdd-triage-sweep -->"
LOCK_LABEL = auto_continue.TRIAGE_LOCK_LABEL
WRITE_ROLES = frozenset({"admin", "maintain", "write"})
TRIAGE_WORKFLOW = "sdd-review-triage.lock.yml"
# The triage's run-name ends with "PR #<number>".
RUN_TITLE = re.compile(r"\bPR #(\d+)\s*$")
RUN_LOOKBACK_DAYS = 30
FAILED_CONCLUSIONS = frozenset({"failure", "cancelled", "timed_out", "startup_failure"})
MAX_FAILED_DISPATCHES = 3
# A person's reply that starts with `triage:`; its first word names the kind
# (`triage: explain <question>` asks for more detail).
DECISION = re.compile(r"^\s*triage:", re.I | re.M)
KIND = re.compile(r"^\s*triage:\s*(\w*)", re.I | re.M)
# Triage runs created this long before a pending reply may still be going.
ACTIVE_RUN_WINDOW = timedelta(hours=3)
# --wait-review: how long to wait for a requested Copilot review, and how often to look.
WAIT_SECONDS = 600
POLL_SECONDS = 20
SWEEP_WORKFLOW = "sdd-triage-sweep.yml"
# After a triage dispatch: how long to hold this pull request's sweep slot until the new run is listed, how
# often to look, and how far before the dispatch a listed run may start (runner and GitHub clocks differ).
DISPATCH_VISIBLE_SECONDS = 30
DISPATCH_POLL_SECONDS = 5
DISPATCH_CLOCK_SKEW = timedelta(seconds=10)
# The run name of a sweep run that waits for a pull request's Copilot review (sdd-triage-sweep.yml run-name).
WAITER_TITLE = re.compile(r"\bwait for PR #(\d+)\s*$")
# A review_requested run appears within seconds; give it this long before starting a waiting run instead.
WAITER_GRACE = timedelta(minutes=1)

THREADS_QUERY = """query($owner: String!, $name: String!, $pr: Int!, $after: String) {
  repository(owner: $owner, name: $name) { pullRequest(number: $pr) {
    reviewThreads(first: 50, after: $after) { pageInfo { hasNextPage endCursor }
      nodes { id isResolved resolvedBy { login } comments(first: 100) { pageInfo { hasNextPage endCursor }
        nodes { databaseId createdAt body author { login __typename } } } } } } } }"""
COMMENTS_QUERY = """query($id: ID!, $after: String) { node(id: $id) {
  ... on PullRequestReviewThread { comments(first: 100, after: $after) { pageInfo { hasNextPage endCursor }
    nodes { databaseId createdAt body author { login __typename } } } } } }"""


def _login(user: dict | None) -> str:
    return (user or {}).get("login") or ""


def _is_person(user: dict | None) -> bool:
    return bool(user) and user.get("type") == "User" and bool(user.get("login"))


def precheck(pr: dict) -> str:
    """Why the pull request can be skipped without more API calls; empty if it can't."""
    if pr.get("state", "open") != "open":
        return "not open"
    if pr.get("draft"):
        return "draft"
    head = ((pr.get("head") or {}).get("repo") or {}).get("full_name")
    base = ((pr.get("base") or {}).get("repo") or {}).get("full_name")
    if not head or head != base:
        return "the branch isn't in this repository"
    return auto_continue.triage_busy_reason(pr)


def latest_copilot_review(timeline: list[dict]) -> str:
    """Submission time of the latest Copilot code review, or empty."""
    times = [event.get("submitted_at") or "" for event in timeline
             if event.get("event") == "reviewed" and _login(event.get("user")) in COPILOT_REVIEWERS]
    return max(times, default="")


def latest_copilot_request(timeline: list[dict]) -> str:
    """Time of the latest request for a Copilot code review, or empty."""
    times = [event.get("created_at") or "" for event in timeline
             if event.get("event") == "review_requested" and _login(event.get("requested_reviewer")) in COPILOT_REVIEWERS]
    return max(times, default="")


def review_landed(timeline: list[dict], not_before: str = "") -> bool:
    """Whether Copilot submitted a review at or after its latest review request and at or after
    `not_before`: the creation time of the run that waits. GitHub creates that run within seconds of
    the request and a review takes minutes, so the review the run waits for lands after it, and an
    earlier review (one a stale timeline still shows) lands before it. No request identifier needed."""
    requested = latest_copilot_request(timeline)
    return bool(requested) and latest_copilot_review(timeline) >= max(requested, not_before)


def review_pending(timeline: list[dict]) -> str:
    """The latest Copilot review request when no Copilot review followed it, else empty."""
    requested = latest_copilot_request(timeline)
    return requested if requested and latest_copilot_review(timeline) < requested else ""


def waiter_since(runs: list[dict], number: int, since: str) -> bool:
    """Whether a sweep run that waits for this pull request's Copilot review was created at or after `since`."""
    for run in runs:
        match = WAITER_TITLE.search(run.get("display_title") or "")
        if match and int(match.group(1)) == number and (run.get("created_at") or "") >= since:
            return True
    return False


def needs_waiter(timeline: list[dict], number: int, load_sweep_runs: Callable[[str], list[dict]],
                 now: datetime) -> str:
    """The pending Copilot review request that no waiting run covers, or empty. Requests younger than
    WAITER_GRACE get their own review_requested run, and ones older than ACTIVE_RUN_WINDOW are left to
    the scheduled sweep."""
    requested = review_pending(timeline)
    if not requested:
        return ""
    at = datetime.strptime(requested, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    if not (now - ACTIVE_RUN_WINDOW <= at <= now - WAITER_GRACE):
        return ""
    return "" if waiter_since(load_sweep_runs(requested), number, requested) else requested


def wait_for_review(load_timeline: Callable[[float], list[dict]], sleep: Callable[[float], None],
                    timeout: int = WAIT_SECONDS, interval: int = POLL_SECONDS, not_before: str = "") -> bool:
    """Polls until the requested Copilot review lands (True) or `timeout` seconds pass (False)."""
    deadline = time.monotonic() + timeout
    while (remaining := deadline - time.monotonic()) > 0:
        try:
            landed = review_landed(load_timeline(remaining), not_before)
        except subprocess.TimeoutExpired:
            return False
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        if landed:
            return True
        sleep(min(interval, remaining))
    return False


def wait_until_dispatched(load_runs: Callable[[], list[dict]], number: int, since: str,
                          known_ids: set[int], sleep: Callable[[float], None], timeout: int = DISPATCH_VISIBLE_SECONDS,
                          interval: int = DISPATCH_POLL_SECONDS) -> bool:
    """Polls until a triage run for the pull request created at or after `since` with an ID not
    seen before dispatch is listed (True), or `timeout` seconds pass (False). A failed listing
    counts as not listed yet."""
    deadline = time.monotonic() + timeout
    while True:
        try:
            runs = load_runs()
        except (subprocess.CalledProcessError, json.JSONDecodeError):
            runs = []
        if any((run_id := run.get("id")) is not None and run_id not in known_ids
               and (run.get("created_at") or "") >= since for run in _runs_for(runs, number)):
            return True
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        sleep(min(interval, remaining))


def is_triage_reply(comment: dict) -> bool:
    # Only the workflows' own GITHUB_TOKEN (github-actions[bot]) posts triage
    # replies; another app could copy the footer.
    author = comment.get("author") or {}
    if author.get("__typename") != "Bot" or author.get("login") not in TRIAGE_AUTHORS:
        return False
    footers = GH_AW_FOOTER.findall(comment.get("body") or "")
    return bool(footers) and bool(TRIAGE_FOOTER.search(footers[-1] + " "))


def untriaged_copilot_threads(threads: list[dict]) -> int:
    """Unresolved threads that Copilot started and that have no triage reply."""
    count = 0
    for thread in threads:
        comments = thread.get("comments") or []
        if thread.get("isResolved") or not comments:
            continue
        if _login(comments[0].get("author")) not in COPILOT_REVIEWERS:
            continue
        # Only replies count: Copilot's own comment may quote the footer.
        if not any(is_triage_reply(c) for c in comments[1:]):
            count += 1
    return count


def lock_times(timeline: list[dict]) -> list[str]:
    return [event.get("created_at") or "" for event in timeline
            if event.get("event") == "labeled" and (event.get("label") or {}).get("name") == LOCK_LABEL]


def _kind(comment: dict) -> str:
    """The kind of a `triage:` reply, as the triage workflow's thread snapshot names it: apply, reject,
    explain, or instructions."""
    found = KIND.search(comment.get("body") or "")
    word = found.group(1).lower() if found else ""
    return word if word in ("apply", "reject", "explain") else "instructions"


def _is_explain(comment: dict) -> bool:
    return _kind(comment) == "explain"


def _answered(comments: list[dict], question: dict) -> bool:
    """A `triage: explain` question whose answer, a later triage reply, links it."""
    link = re.compile(rf"discussion_r{question.get('databaseId')}\b")
    return any((c.get("createdAt") or "") > (question.get("createdAt") or "") and is_triage_reply(c)
               and link.search(c.get("body") or "") for c in comments)


def awaited_decision(thread: dict, decides: Callable[[str], bool], locks: list[str]) -> dict | None:
    """The person's `triage:` reply in a thread that triage still has to carry out, or None. One rule for
    the triage workflow's pre-check and thread snapshot, this sweep, and SDD gates:
    - the newest reply by someone who `decides` (write access, not blocked) wins;
    - it counts after the start of the round that wrote the thread's last triage reply (a round reads the
      threads after taking the lock), or at any time when triage hasn't replied yet (#112);
    - an answered `triage: explain` question doesn't count;
    - in a resolved thread it counts too, except `triage: reject`, which the resolution already carried
      out (#109). Triage replies there without resolving it again."""
    comments = thread.get("comments") or []
    # Only replies count as triage output: a reviewer's own comment may quote the footer.
    last = max((i for i, c in enumerate(comments) if i > 0 and is_triage_reply(c)), default=-1)
    since = ""
    if last != -1:
        replied = comments[last].get("createdAt") or ""
        since = max((lock for lock in locks if lock <= replied), default=replied)
    replies = [c for c in comments
               if (c.get("createdAt") or "") > since and DECISION.search(c.get("body") or "")
               and (c.get("author") or {}).get("__typename") == "User" and decides(_login(c.get("author")))]
    if not replies:
        return None
    # max keeps the first match on ties; prefer the later comment, like the workflow does.
    newest = max(reversed(replies), key=lambda c: c.get("createdAt") or "")
    if _is_explain(newest) and _answered(comments, newest):
        return None
    if thread.get("isResolved") and _kind(newest) == "reject":
        return None
    return newest


def pending_decision(threads: list[dict], timeline: list[dict], decides: Callable[[str], bool]) -> tuple[str, str]:
    """The newest person's `triage:` reply that triage still has to carry out (awaited_decision), in any
    thread: (its time, its author), or ("", "")."""
    locks = lock_times(timeline)
    found = ("", "")
    for thread in threads:
        newest = awaited_decision(thread, decides, locks)
        if newest and (newest.get("createdAt") or "") > found[0]:
            found = (newest.get("createdAt") or "", _login(newest.get("author")))
    return found


def _runs_for(runs: list[dict], number: int) -> list[dict]:
    return [run for run in runs if (m := RUN_TITLE.search(run.get("display_title") or "")) and int(m.group(1)) == number]


def round_started_since(timeline: list[dict], since: str) -> bool:
    return any(event.get("event") == "labeled" and (event.get("label") or {}).get("name") == LOCK_LABEL
               and (event.get("created_at") or "") >= since for event in timeline)


def dispatched_since(runs: list[dict], number: int, since: str, what: str = "the latest Copilot review") -> str:
    """Why triage needn't be dispatched again for the pull request; empty if it should be.

    A dispatched run that ended unsuccessfully doesn't count, so a transient
    failure is retried, up to MAX_FAILED_DISPATCHES times per review.
    """
    failed = 0
    for run in runs:
        match = RUN_TITLE.search(run.get("display_title") or "")
        if not match or int(match.group(1)) != number or (run.get("created_at") or "") < since:
            continue
        if run.get("status") == "completed" and run.get("conclusion") in FAILED_CONCLUSIONS:
            failed += 1
        else:
            return f"triage was already started after {what}"
    if failed >= MAX_FAILED_DISPATCHES:
        return f"triage failed {failed} times after {what}; check its runs, then add `sdd:re-triage`"
    return ""


def asked_since(timeline: list[dict], since: str) -> bool:
    return any(event.get("event") == "commented" and MARKER in (event.get("body") or "")
               and (event.get("created_at") or "") >= since for event in timeline)


def candidates(pr: dict, timeline: list[dict]) -> list[str]:
    """People who could start the round, most specific first."""
    requests = sorted((e for e in timeline if e.get("event") == "review_requested"),
                      key=lambda e: e.get("created_at") or "", reverse=True)
    found = [_login(e.get("actor")) for e in requests
             if _login(e.get("requested_reviewer")) in COPILOT_REVIEWERS and _is_person(e.get("actor"))]
    if _is_person(pr.get("user")):
        found.append(_login(pr.get("user")))
    found += [_login(a) for a in pr.get("assignees") or [] if _is_person(a)]
    found += [_login(e.get("requested_reviewer")) for e in requests if _is_person(e.get("requested_reviewer"))]
    return list(dict.fromkeys(found))


def plan(pr: dict, timeline: list[dict], load_threads: Callable[[], list[dict]], load_runs: Callable[[], list[dict]],
         has_write: Callable[[str], bool],
         load_recent_runs: Callable[[str], list[dict]] = lambda since: []) -> tuple[str, str, str]:
    """Decide one pull request: (`skip` | `dispatch` | `ask`, reason, actor). No I/O of its own.
    `load_recent_runs(since)` returns the triage runs of every event created around `since`."""
    reason = precheck(pr)
    if reason:
        return "skip", reason, ""
    number = int(pr["number"])
    decided_at, decider = pending_decision(load_threads(), timeline, has_write)
    held = ""
    if decided_at:
        what = "the latest `triage:` reply"
        if round_started_since(timeline, decided_at):
            held = f"a triage round already started after {what}; add `sdd:re-triage` for another"
        elif any(run.get("status") != "completed" for run in _runs_for(load_recent_runs(decided_at), number)):
            return "skip", f"a triage run for it is still going; the sweep checks {what} again when it ends", ""
        else:
            held = dispatched_since(load_runs(), number, decided_at, what)
        if not held:
            return "dispatch", f"a `triage:` reply waits for triage; started for @{decider}", decider
    action, reason, actor = copilot_plan(pr, timeline, load_threads, load_runs, has_write)
    return ("skip", held, "") if action == "skip" and held else (action, reason, actor)


def copilot_plan(pr: dict, timeline: list[dict], load_threads: Callable[[], list[dict]],
                 load_runs: Callable[[], list[dict]], has_write: Callable[[str], bool]) -> tuple[str, str, str]:
    """The Copilot code review part of `plan`, after the pre-check."""
    since = latest_copilot_review(timeline)
    if not since:
        return "skip", "no Copilot code review", ""
    pending = untriaged_copilot_threads(load_threads())
    if not pending:
        return "skip", "no Copilot thread waits for triage", ""
    if round_started_since(timeline, since):
        return "skip", "a triage round already ran after the latest Copilot review; add `sdd:re-triage` for another", ""
    reason = dispatched_since(load_runs(), int(pr["number"]), since)
    if reason:
        return "skip", reason, ""
    for login in candidates(pr, timeline):
        if has_write(login):
            return "dispatch", f"{pending} Copilot thread(s) wait for triage; started for @{login}", login
    if asked_since(timeline, since):
        return "skip", "nobody with write access to act for; already asked for `sdd:re-triage`", ""
    return "ask", f"{pending} Copilot thread(s) wait for triage; nobody with write access to act for", ""


def dispatch_command(repo: str, ref: str, number: int, head_sha: str, actor: str) -> list[str]:
    # gh-aw reads item_number in aw_context as a string.
    context = {"item_type": "pull_request", "item_number": str(number), "repo": repo, "pr_head_sha": head_sha,
               "trigger_label": "sdd:re-triage", "actor": actor}
    return ["workflow", "run", TRIAGE_WORKFLOW, "--repo", repo, "--ref", ref,
            "-f", f"item_number={number}", "-f", f"aw_context={json.dumps(context, separators=(',', ':'))}"]


def ask_comment(pending: int) -> str:
    return (
        f"{MARKER}\n"
        f"Copilot code review left {pending} thread(s) that review triage hasn't handled. GitHub doesn't start "
        "workflows for Copilot's reviews, so the triage sweep starts the triage on behalf of the person who "
        "requested the review, the author, or an assignee, but none of them has write access.\n\n"
        "**Maintainers:** add the `sdd:re-triage` label to start the triage."
    )


def gh_text(args: list[str], *, timeout: float | None = None) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True, encoding="utf-8",
                          timeout=timeout).stdout


def gh_pages(path: str, *, timeout: float | None = None) -> list:
    return json.loads(gh_text(["api", "--paginate", "--slurp", path], timeout=timeout) or "[]")


def select_prs(repo: str, only: str, head_sha: str) -> list[dict]:
    """The pull requests to check: one by number, the open ones whose head is the commit, or all open ones."""
    if only:
        return [json.loads(gh_text(["api", f"repos/{repo}/pulls/{only}"]))]
    if head_sha:
        return [pr for page in gh_pages(f"repos/{repo}/commits/{head_sha}/pulls?per_page=100") for pr in page
                if pr.get("state") == "open" and (pr.get("head") or {}).get("sha") == head_sha]
    return [pr for page in gh_pages(f"repos/{repo}/pulls?state=open&per_page=100") for pr in page]


def resolve_numbers(repo: str, only: str, head_sha: str) -> list[int]:
    """Every trigger resolved to pull request numbers: the one named, or the open same-repository pull requests
    matching the commit, or all open ones. Reads nothing else, so it stays cheap and decides nothing."""
    if only:
        return [int(only)]
    return [int(pr["number"]) for pr in select_prs(repo, "", head_sha)
            if ((pr.get("head") or {}).get("repo") or {}).get("full_name", repo) == repo]


def fetch_timeline(repo: str, number: int, *, timeout: float | None = None) -> list[dict]:
    pages = gh_pages(f"repos/{repo}/issues/{number}/timeline?per_page=100", timeout=timeout)
    return [event for page in pages for event in page]


# --- Escalated threads that wait on a person ---------------------------------------

# Triage's escalation reply starts with this (review-triager.agent.md, step 6).
ESCALATION = re.compile(r"\s*🙋\s*\*\*Escalated")
NEEDS_INPUT = auto_continue.NEEDS_INPUT_LABEL


def pending_escalation(thread: dict, decides: Callable[[str], bool], locks: list[str]) -> dict | None:
    """The escalation reply a thread waits on a person for, or None. One rule for SDD gates' count and for
    reopening: the newest `triage:` reply by a person who `decides` (write access, not blocked) since the
    round that wrote the thread's latest escalation started is missing, or is a `triage: explain` question
    (a newer question waits on a person again, even after an earlier decision was carried out). Like the
    triage pre-check, a reply posted after that round took its lock counts even if it predates the
    escalation: the round may not have read it. A decision hands the thread to triage."""
    comments = thread.get("comments") or []
    # Only replies count: a reviewer's own comment may quote an escalation.
    escalations = [c for i, c in enumerate(comments)
                   if i > 0 and is_triage_reply(c) and ESCALATION.match(c.get("body") or "")]
    if not escalations:
        return None
    escalation = escalations[-1]
    escalated_at = escalation.get("createdAt") or ""
    since = max((lock for lock in locks if lock <= escalated_at), default=escalated_at)
    newest = next((c for c in reversed(comments)
                   if (c.get("createdAt") or "") > since and DECISION.search(c.get("body") or "")
                   and (c.get("author") or {}).get("__typename") == "User" and decides(_login(c.get("author")))),
                  None)
    return escalation if newest is None or _is_explain(newest) else None


def undecided_resolutions(threads: list[dict], decides: Callable[[str], bool],
                          locks: list[str] = ()) -> list[dict]:
    """Resolved threads that still wait on a person (pending_escalation): Copilot code review resolves its
    own threads once a push makes them outdated, and a person can select Resolve; neither decides.
    (The workflows' GITHUB_TOKEN can't unresolve a thread someone else resolved, so they're flagged
    instead: SDD gates keeps counting them.)"""
    return [t for t in threads if t.get("isResolved") and pending_escalation(t, decides, list(locks))]


def review_thread_counts(threads: list[dict], decides: Callable[[str], bool],
                         locks: list[str] = ()) -> tuple[int, list[str]]:
    """SDD gates' counts: (threads that block the merge, IDs of the escalated ones, which wait on a person).
    An escalation resolved without a decision still counts as both: unresolved and escalated. A resolved
    thread with a decision that triage still has to carry out (awaited_decision) blocks too (#109)."""
    locks = list(locks)
    open_threads = [t for t in threads if not t.get("isResolved")]
    undecided = undecided_resolutions(threads, decides, locks)
    awaiting = [t for t in threads if t.get("isResolved") and t not in undecided
                and awaited_decision(t, decides, locks)]
    escalated = [t["id"] for t in open_threads if pending_escalation(t, decides, locks)] + [t["id"] for t in undecided]
    return len(open_threads) + len(undecided) + len(awaiting), sorted(escalated)


def gates_stale(pr: dict, threads: list[dict], decides: Callable[[str], bool], locks: list[str]) -> bool:
    """Whether SDD gates should run again: a thread waits on a person (also one resolved without a
    decision), but `sdd:needs-input` isn't set, because SDD gates' last run predates it (no event runs it
    when Copilot resolves a thread) or a dispatch was lost. Checked on every sweep."""
    labels = {label.get("name") for label in pr.get("labels") or []}
    return NEEDS_INPUT not in labels and bool(review_thread_counts(threads, decides, locks)[1])


def refresh_gates(repo: str, pr: dict, dry_run: bool) -> None:
    """Refresh stale gates once, using the run-selection policy of triage's finish job."""
    number, head_sha = pr["number"], pr["head"]["sha"]
    pages = gh_pages(f"repos/{repo}/actions/workflows/sdd-gates.yml/runs?head_sha={head_sha}&per_page=100")
    if not pages or any(not isinstance(page, dict) or not isinstance(page.get("workflow_runs"), list)
                        for page in pages):
        print(f"::warning::PR #{number}: couldn't list SDD gates runs; deferring refresh.")
        return
    runs = [run for page in pages for run in page["workflow_runs"]]
    if any(run.get("status") != "completed" for run in runs):
        print(f"PR #{number}: an SDD gates run is already going; deferring refresh.")
        return

    # A dispatch can't repair the merge-box check. Prefer rerunning a failed or cancelled PR event.
    eligible = (
        run for run in runs
        if run.get("event") in ("pull_request", "pull_request_review")
        and run.get("conclusion") in ("failure", "cancelled")
        and (not run.get("pull_requests") or any(link.get("number") == number for link in run["pull_requests"]))
    )
    rerun = min(eligible, key=lambda run: run.get("created_at", ""), default=None)
    # Both actions share the PR's cancel-in-progress group, including with runs on a newer head.
    current = gh_text(["api", f"repos/{repo}/pulls/{number}", "--jq", ".head.sha"]).strip()
    if not current or current != head_sha:
        print(f"PR #{number}: couldn't confirm the head is still {head_sha[:7]}; deferring SDD gates refresh.")
        return
    if rerun:
        print(f"PR #{number}: rerunning SDD gates run {rerun['id']} for the merge box.")
        run_gh(["run", "rerun", str(rerun["id"]), "--repo", repo], dry_run)
    else:
        print(f"PR #{number}: no PR run to rerun; dispatching SDD gates.")
        run_gh(["workflow", "run", "sdd-gates.yml", "--repo", repo, "--ref", pr["head"]["ref"],
                "-f", f"pr={number}"], dry_run)


def fetch_threads(repo: str, number: int) -> list[dict]:
    owner, name = repo.split("/", 1)
    threads, after = [], None
    while True:
        args = ["api", "graphql", "-f", f"query={THREADS_QUERY}", "-f", f"owner={owner}", "-f", f"name={name}",
                "-F", f"pr={number}"]
        if after:
            args += ["-f", f"after={after}"]
        conn = json.loads(gh_text(args))["data"]["repository"]["pullRequest"]["reviewThreads"]
        for node in conn["nodes"]:
            comments, page = list(node["comments"]["nodes"]), node["comments"]["pageInfo"]
            while page["hasNextPage"]:
                more = json.loads(gh_text(["api", "graphql", "-f", f"query={COMMENTS_QUERY}", "-f", f"id={node['id']}",
                                           "-f", f"after={page['endCursor']}"]))["data"]["node"]["comments"]
                comments += more["nodes"]
                page = more["pageInfo"]
            threads.append({"id": node["id"], "isResolved": node["isResolved"], "resolvedBy": node.get("resolvedBy"),
                            "comments": comments})
        if not conn["pageInfo"]["hasNextPage"]:
            return threads
        after = conn["pageInfo"]["endCursor"]


def fetch_triage_runs(repo: str) -> list[dict]:
    since = (datetime.now(timezone.utc) - timedelta(days=RUN_LOOKBACK_DAYS)).strftime("%Y-%m-%d")
    pages = gh_pages(f"repos/{repo}/actions/workflows/{TRIAGE_WORKFLOW}/runs"
                     f"?event=workflow_dispatch&created=%3E%3D{since}&per_page=100")
    return [run for page in pages for run in page.get("workflow_runs", [])]


def fetch_recent_triage_runs(repo: str, since: str) -> list[dict]:
    """Triage runs of every event created from ACTIVE_RUN_WINDOW before `since` on."""
    start = datetime.strptime(since, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) - ACTIVE_RUN_WINDOW
    pages = gh_pages(f"repos/{repo}/actions/workflows/{TRIAGE_WORKFLOW}/runs"
                     f"?created=%3E%3D{start.strftime('%Y-%m-%dT%H:%M:%SZ')}&per_page=100")
    return [run for page in pages for run in page.get("workflow_runs", [])]


def fetch_dispatched_triage_runs(repo: str, since: str) -> list[dict]:
    """Dispatched triage runs created at or after `since`, from the list the next sweep's dedupe reads."""
    pages = gh_pages(f"repos/{repo}/actions/workflows/{TRIAGE_WORKFLOW}/runs"
                     f"?event=workflow_dispatch&created=%3E%3D{since}&per_page=100")
    return [run for page in pages for run in page.get("workflow_runs", [])]


def fetch_sweep_runs(repo: str, since: str) -> list[dict]:
    """This workflow's runs of every event created at or after `since`."""
    pages = gh_pages(f"repos/{repo}/actions/workflows/{SWEEP_WORKFLOW}/runs?created=%3E%3D{since}&per_page=100")
    return [run for page in pages for run in page.get("workflow_runs", [])]


def permission_checker(repo: str) -> Callable[[str], bool]:
    cache: dict[str, bool] = {}

    def has_write(login: str) -> bool:
        if login not in cache:
            try:
                data = json.loads(gh_text(["api", f"repos/{repo}/collaborators/{login}/permission"]))
                cache[login] = data.get("role_name") in WRITE_ROLES or data.get("permission") in WRITE_ROLES
            except subprocess.CalledProcessError:
                cache[login] = False
        return cache[login]

    return has_write


def run_gh(args: list[str], dry_run: bool) -> None:
    if dry_run:
        print("DRY RUN: gh " + " ".join(args))
    else:
        subprocess.run(["gh", *args], check=True)


def run_created(repo: str, run_id: str) -> str:
    """When this workflow run was created (shortly after the review request that started it); empty
    outside Actions."""
    if not run_id:
        return ""
    return gh_text(["api", f"repos/{repo}/actions/runs/{run_id}", "--jq", ".created_at"]).strip()


def write_output(line: str) -> None:
    print(line)
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    repo = os.environ["GITHUB_REPOSITORY"]
    only = os.environ.get("PR", "").strip().lstrip("#")
    if only and not only.isdigit():
        print(f"::error::PR must be a pull request number, not '{only}'.")
        return 1
    head_sha = os.environ.get("HEAD_SHA", "").strip()
    if head_sha and not re.fullmatch(r"[0-9a-f]{40}", head_sha):
        print(f"::error::HEAD_SHA must be a full commit SHA, not '{head_sha}'.")
        return 1
    if "--wait-review" in sys.argv[1:]:
        if not only:
            print("::error::--wait-review needs PR.")
            return 1
        timeout = int(os.environ.get("WAIT_SECONDS") or WAIT_SECONDS)
        floor = run_created(repo, os.environ.get("GITHUB_RUN_ID", ""))
        landed = wait_for_review(lambda remaining: fetch_timeline(repo, int(only), timeout=remaining),
                                 time.sleep, timeout, not_before=floor)
        print(f"PR #{only}: " + ("Copilot's review landed." if landed else
                                 f"Copilot's review didn't land within {timeout} seconds; sweeping anyway, "
                                 "which catches a review that finished before this run started."))
        write_output(f"landed={str(landed).lower()}")
        return 0
    if "--resolve" in sys.argv[1:]:
        numbers = resolve_numbers(repo, only, head_sha)
        write_output(f"prs={json.dumps(sorted(set(numbers)))}")
        return 0
    dry_run = os.environ.get("DRY_RUN", "") in ("1", "true")
    writer = permission_checker(repo)
    # gh-aw's GH_AW_GITHUB_BLOCKED_USERS overrides every other trust.
    blocked = {u.lower().removesuffix("[bot]") for u in re.split(r"[\s,]+", os.environ.get("BLOCKED_USERS", "")) if u}

    def has_write(login: str) -> bool:
        return login.lower().removesuffix("[bot]") not in blocked and writer(login)

    if "--count-review-threads" in sys.argv[1:]:
        # SDD gates: unresolved threads, and the escalated ones that wait on a person. Reads every page of
        # threads and comments, so a plain reply after an escalation doesn't hide it.
        if not only:
            print("::error::--count-review-threads needs PR.")
            return 1
        locks = lock_times(fetch_timeline(repo, int(only)))
        unresolved, escalated = review_thread_counts(fetch_threads(repo, int(only)), has_write, locks)
        write_output(f"unresolved={unresolved}")
        write_output(f"escalated={len(escalated)}")
        write_output(f"escalated_ids={','.join(escalated)}")
        return 0
    prs = select_prs(repo, only, head_sha)

    @cache
    def load_runs() -> list[dict]:
        return fetch_triage_runs(repo)

    ref = None
    start_waiter = os.environ.get("START_WAITER", "") == "true"
    continue_on = auto_continue.enabled(os.environ.get("SDD_AUTO_CONTINUE"))
    relay_token = os.environ.get("RELAY_TOKEN", "")
    rows = []
    for pr in prs:
        number = int(pr["number"])
        threads: list[list[dict]] = []

        def load_threads(n: int = number) -> list[dict]:
            if not threads:
                threads.append(fetch_threads(repo, n))
            return threads[0]

        action, reason, actor = "skip", precheck(pr), ""
        waiting_for_input = False
        if not reason:
            timeline = fetch_timeline(repo, number)
            locks = lock_times(timeline)
            try:
                waiting_for_input = gates_stale(pr, load_threads(), has_write, locks)
                if waiting_for_input:
                    # SDD gates counts the threads, sets sdd:needs-input, and mentions the people it waits on.
                    refresh_gates(repo, pr, dry_run)
            except (subprocess.CalledProcessError, json.JSONDecodeError) as err:
                # Retried on the next sweep; triage dispatch below doesn't depend on it.
                print(f"::warning::PR #{number}: couldn't rerun SDD gates: "
                      f"{(getattr(err, 'stderr', None) or '').strip() or err}")
            action, reason, actor = plan(pr, timeline, load_threads, load_runs, has_write,
                                         lambda since: fetch_recent_triage_runs(repo, since))
            if start_waiter:
                try:
                    requested = needs_waiter(timeline, number, lambda since: fetch_sweep_runs(repo, since),
                                             datetime.now(timezone.utc))
                    if requested:
                        if ref is None:
                            ref = gh_text(["api", f"repos/{repo}", "--jq", ".default_branch"]).strip()
                        print(f"PR #{number}: Copilot's review requested at {requested} has no waiting run; "
                              "starting one.")
                        run_gh(["workflow", "run", SWEEP_WORKFLOW, "--repo", repo, "--ref", ref,
                                "-f", f"pr={number}", "-f", "wait=true"], dry_run)
                        reason += "; started a run that waits for the requested Copilot review"
                except (subprocess.CalledProcessError, json.JSONDecodeError) as err:
                    # The next activity or scheduled sweep tries again.
                    print(f"::warning::PR #{number}: couldn't start a run that waits for Copilot's review: "
                          f"{(getattr(err, 'stderr', None) or '').strip() or err}")
        print(f"PR #{number}: {action}: {reason}.")
        if action == "dispatch":
            if ref is None:
                ref = gh_text(["api", f"repos/{repo}", "--jq", ".default_branch"]).strip()
            since = (datetime.now(timezone.utc) - DISPATCH_CLOCK_SKEW).strftime("%Y-%m-%dT%H:%M:%SZ")
            # A failed run inside the clock-skew window can trigger a retry but isn't the new run. A failed
            # snapshot doesn't block the dispatch; the hold then counts any run listed since `since`.
            known_ids: set[int] = set()
            if not dry_run:
                try:
                    known_ids = {run["id"] for run in _runs_for(fetch_dispatched_triage_runs(repo, since), number)
                                 if "id" in run}
                except (subprocess.CalledProcessError, json.JSONDecodeError) as err:
                    print(f"::warning::PR #{number}: couldn't list triage runs before dispatching: "
                          f"{(getattr(err, 'stderr', None) or '').strip() or err}")
            run_gh(dispatch_command(repo, ref, number, pr["head"]["sha"], actor), dry_run)
            # Hold this pull request's slot until the run is listed: the next queued sweep job for it reads
            # the same list and would otherwise start triage again (#99 got two runs 9 seconds apart).
            if not dry_run and not wait_until_dispatched(lambda: fetch_dispatched_triage_runs(repo, since),
                                                         number, since, known_ids, time.sleep):
                print(f"::warning::PR #{number}: the dispatched triage run wasn't listed within "
                      f"{DISPATCH_VISIBLE_SECONDS} seconds; a sweep right after this one may start it again.")
        elif action == "ask":
            body = ask_comment(untriaged_copilot_threads(load_threads()))
            run_gh(["pr", "comment", str(number), "--repo", repo, "--body", body], dry_run)
        rows.append(f"| #{number} | {action} | {reason} |")
        if continue_on and ((pr.get("head") or {}).get("ref") or "").startswith("copilot/"):
            # Give triage priority; a queued run may not have taken the label lock yet.
            done = "skip"
            try:
                if action == "dispatch":
                    why = "review triage was dispatched in this sweep"
                elif waiting_for_input:
                    why = "an escalated review thread waits for a human decision"
                elif not (why := auto_continue.pr_skip_reason(repo, pr)):
                    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    runs = _runs_for(fetch_recent_triage_runs(repo, now), number)
                    if any(run.get("status") != "completed" for run in runs):
                        why = "a review triage run is queued or active"
                    else:
                        done, why = auto_continue.check_pr(repo, pr, has_write, relay_token, dry_run)
                        if done == "stop" and auto_continue.CONTINUES_MARK in (pr.get("body") or ""):
                            # The status block still says the next session starts by itself: rerun SDD
                            # gates, whose status refresh shows the stop.
                            refresh_gates(repo, pr, dry_run)
            except (subprocess.CalledProcessError, json.JSONDecodeError, KeyError, ValueError) as err:
                done, why = "skip", f"couldn't check: {(getattr(err, 'stderr', None) or '').strip() or err}"
                print(f"::warning::PR #{number}: automatic continuation {why}")
            print(f"PR #{number}: continue: {done}: {why}.")
            rows.append(f"| #{number} | continue: {done} | {why} |")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        table = "| PR | Result | Why |\n| --- | --- | --- |\n" + "\n".join(rows) if rows else "No open pull requests."
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(f"### Triage sweep\n\n{table}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
