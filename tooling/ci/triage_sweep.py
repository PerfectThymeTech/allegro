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
run (GITHUB_RUN_ID) was created. A recovered request can also finish early
when the timeline and current reviewers confirm it already landed. The job
waits up to WAIT_SECONDS (10 minutes, including reads), and prints `landed=true`
or `landed=false` to GITHUB_OUTPUT. The workflow then sweeps that pull request
as usual either way: after a timeout the sweep still catches a review that
finished before this run started (#59). It decides and writes nothing else.

Some review requests start no waiting run, for example the ruleset's request
after a push that resolves a merge conflict (GitHub doesn't run pull request
workflows while the pull request still counts as conflicted). With
START_WAITER=true (activity and schedule runs, never the waiting runs
themselves), a sweep that finds a Copilot review requested at least
WAITER_GRACE ago, with no review after it and no waiting run created since,
dispatches this workflow with `wait=true` and the observed `requested_at`
time for that pull request. Waiting runs are recognized by their run name
(WAITER_TITLE).

Environment: GITHUB_REPOSITORY, GH_TOKEN, optional PR (check one pull request),
optional HEAD_SHA (check the open pull requests with this head commit),
optional BLOCKED_USERS (gh-aw's GH_AW_GITHUB_BLOCKED_USERS: never acted for),
optional DRY_RUN=1, GITHUB_STEP_SUMMARY, GITHUB_OUTPUT.

With `--resolve` it only prints `prs=[...]` (the pull request numbers the
trigger concerns) to GITHUB_OUTPUT. Known PRs bypass that job. In either
case the workflow runs `--sweep-one` with a canonical number in each job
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
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auto_continue  # noqa: E402  (tooling/ci, next to this script)
import continuation_wait  # noqa: E402
import triage_decisions  # noqa: E402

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
NON_WRITE_ROLES = frozenset({"read", "triage", "none"})
TRIAGE_WORKFLOW = "sdd-review-triage.lock.yml"
# The triage's run-name ends with "PR #<number>".
RUN_TITLE = re.compile(r"\bPR #(\d+)\s*$")
RUN_LOOKBACK_DAYS = 30
FAILED_CONCLUSIONS = frozenset({"failure", "cancelled", "timed_out", "startup_failure"})
MAX_FAILED_DISPATCHES = 3
# A person's reply that starts with `triage:`; its first word names the kind
# (`triage: explain <question>` asks for more detail).
# Reserve ID lists even with a malformed or missing code. Capture the verb on the same
# eligible line so a pasted group cannot change a later explanation into an apply.
DECISION = re.compile(r"^[ \t]*triage:(?![ \t]*(?:apply|resolve|reject)[ \t]+(?:E[0-9]+\b|all\b|\*)"
                      r"(?:[^\r\n]*@|[ \t]*(?:[-,;.*]|E[0-9]+\b|\r?$)))[ \t]*(\w*)", re.I | re.M)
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
TIMELINE_PAGE_SIZE = 100
# The run name of a sweep run that waits for a pull request's Copilot review (sdd-triage-sweep.yml run-name).
WAITER_TITLE = re.compile(r"\bwait for PR #(\d+)(?: requested (\S+))?\s*$")
# A review_requested run appears within seconds; give it this long before starting a waiting run instead.
WAITER_GRACE = timedelta(minutes=1)

THREADS_QUERY = """query($owner: String!, $name: String!, $pr: Int!, $after: String) {
  repository(owner: $owner, name: $name) { pullRequest(number: $pr) {
    reviewThreads(first: 50, after: $after) { pageInfo { hasNextPage endCursor }
      nodes { id path isResolved isOutdated resolvedBy { login } comments(first: 100) { pageInfo { hasNextPage endCursor }
        nodes { databaseId url createdAt lastEditedAt isMinimized body author { login __typename } } } } } } } }"""
COMMENTS_QUERY = """query($id: ID!, $after: String) { node(id: $id) {
  ... on PullRequestReviewThread { comments(first: 100, after: $after) { pageInfo { hasNextPage endCursor }
    nodes { databaseId url createdAt lastEditedAt isMinimized body author { login __typename } } } } } }"""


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
        if (match and int(match.group(1)) == number and (run.get("created_at") or "") >= since
                and match.group(2) in (None, since)):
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


def recovered_review_landed(timeline: list[dict], live: dict, requested_at: str, not_before: str) -> bool:
    """A stale timeline alone cannot prove there isn't a newer outstanding request."""
    reviewers = live.get("requested_reviewers")
    return bool(requested_at and requested_at == latest_copilot_request(timeline)
                and requested_at < latest_copilot_review(timeline) < not_before
                and live.get("state") == "open" and live.get("draft") is False
                and isinstance(reviewers, list)
                and all(isinstance(r, dict) and _login(r) and _login(r) not in COPILOT_REVIEWERS for r in reviewers))


def wait_for_review(load_timeline: Callable[[float], list[dict]], sleep: Callable[[float], None],
                    timeout: float = WAIT_SECONDS, interval: int = POLL_SECONDS, not_before: str = "", *,
                    requested_at: str = "", load_pr: Callable[[float], dict] | None = None) -> bool | None:
    """True on completion, False on timeout, None when the PR is no longer reviewable."""
    deadline = time.monotonic() + timeout
    previous = None
    while (started := time.monotonic()) < deadline:
        try:
            timeline = load_timeline(deadline - started)
            if time.monotonic() >= deadline:
                return False
            if review_landed(timeline, not_before):
                return True
            # Check eligibility on entry and when the timeline changes. Do not
            # double every poll's API traffic while a review is still pending.
            early = requested_at and requested_at < latest_copilot_review(timeline) < not_before
            if load_pr and (early or timeline != previous) and (remaining := deadline - time.monotonic()) > 0:
                try:
                    live = load_pr(remaining)
                except (subprocess.CalledProcessError, json.JSONDecodeError) as err:
                    print(f"::warning::Couldn't verify current reviewers; keeping the run creation floor: {err}")
                else:
                    previous = timeline
                    if time.monotonic() >= deadline:
                        return False
                    if live.get("state") == "closed" or live.get("draft") is True:
                        return None
                    if recovered_review_landed(timeline, live, requested_at, not_before):
                        return True
        except subprocess.TimeoutExpired:
            return False
        delay = min(started + interval, deadline) - time.monotonic()
        if delay > 0:
            sleep(delay)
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
    found = DECISION.search(comment.get("body") or "")
    word = found.group(1).lower() if found else ""
    return word if word in ("apply", "reject", "explain") else "instructions"


def _is_explain(comment: dict) -> bool:
    return _kind(comment) == "explain"


def _answered(comments: list[dict], question: dict) -> bool:
    """A `triage: explain` question whose answer, a later triage reply, links it."""
    link = re.compile(rf"discussion_r{question.get('databaseId')}\b")
    return any((c.get("createdAt") or "") > (question.get("createdAt") or "") and is_triage_reply(c)
               and link.search(c.get("body") or "") for c in comments)


def blocked_fix(thread: dict, escalation: dict, decides: Callable[[str], bool]) -> triage_decisions.Handoff | None:
    """Only the linked decision is spent, even when it arrived after the round took its lock."""
    receipt = triage_decisions.handoff(escalation)
    comments = thread["comments"]
    if not receipt or receipt.entry != f"E{comments[0].get('databaseId')}":
        return None
    if thread.get("grouped_handoff") and thread["grouped_handoff"] == escalation.get("databaseId"):
        return receipt
    for c in comments:
        if (c.get("url") == receipt.source and c["createdAt"] < escalation["createdAt"]
                and (c.get("author") or {}).get("__typename") == "User" and decides(_login(c["author"]))
                and DECISION.search(c.get("body") or "") and _kind(c) in ("apply", "instructions")):
            return receipt
    return None


def verified_recheck(comments: list[dict], decision: dict) -> dict | None:
    if not decision.get("url") or _kind(decision) not in ("apply", "instructions"):
        return None
    root = comments[0].get("databaseId")
    line = triage_decisions.recheck_line(root, decision["url"])
    replies = [c for c in comments[1:] if is_triage_reply(c)]
    prior = next((c for c in reversed(replies) if ESCALATION.match(c.get("body") or "")), None)
    receipt = triage_decisions.handoff(prior) if prior else None
    if not receipt or receipt.entry != f"E{root}":
        return None
    reply = replies[-1]
    body = reply.get("body") or ""
    if (prior["createdAt"] < decision["createdAt"] < reply["createdAt"]
            and not reply.get("lastEditedAt") and not reply.get("isMinimized")
            and line in body.splitlines() and triage_decisions.completed(body, "apply")):
        return reply
    return None


def decision_cutoff(comments: list[dict], locks: list[str]) -> tuple[int, str]:
    """(index of the thread's last triage reply or -1, the time after which a person's decision counts):
    the start of the round that wrote that reply, or "" when triage hasn't replied."""
    # Only replies count as triage output: a reviewer's own comment may quote the footer.
    last = max((i for i, c in enumerate(comments) if i > 0 and is_triage_reply(c)), default=-1)
    if last == -1:
        return last, ""
    replied = comments[last].get("createdAt") or ""
    return last, max((lock for lock in locks if lock <= replied), default=replied)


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
    last, since = decision_cutoff(comments, locks)
    replies = [c for c in comments
               if (c.get("createdAt") or "") > since and DECISION.search(c.get("body") or "")
               and (c.get("author") or {}).get("__typename") == "User" and decides(_login(c.get("author")))]
    if not replies:
        return None
    # max keeps the first match on ties; prefer the later comment, like the workflow does.
    newest = max(reversed(replies), key=lambda c: c.get("createdAt") or "")
    if last != -1 and (receipt := blocked_fix(thread, comments[last], decides)) and receipt.source == newest.get("url"):
        return None
    if verified_recheck(comments, newest):
        return None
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


def dispatch_command(repo: str, ref: str, number: int, head_sha: str, actor: str, decision_id: int | None = None) -> list[str]:
    # gh-aw reads item_number in aw_context as a string.
    context = {"item_type": "pull_request", "item_number": str(number), "repo": repo, "pr_head_sha": head_sha,
               "trigger_label": "sdd:re-triage", "actor": actor}
    command = ["workflow", "run", TRIAGE_WORKFLOW, "--repo", repo, "--ref", ref,
               "-f", f"item_number={number}", "-f", f"aw_context={json.dumps(context, separators=(',', ':'))}"]
    if decision_id:
        command += ["-f", f"decision_id={decision_id}"]
    return command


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


def publication_blocker(repo: str, pr: dict, snapshot: list[dict]) -> str:
    """The sweep lock excludes other sweeps, not pushes or event-triggered triage."""
    number = pr["number"]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if (any(run.get("status") != "completed" for run in snapshot)
            or any(run.get("status") != "completed" for run in _runs_for(fetch_recent_triage_runs(repo, now), number))):
        return "a review triage run is queued or active"
    return target_blocker(repo, pr)


def target_blocker(repo: str, pr: dict) -> str:
    number = pr["number"]
    live, = select_prs(repo, str(number), "")
    if reason := precheck(live):
        return reason
    head = live["head"]
    if (live.get("number") != number or live.get("state") != "open" or head["repo"]["full_name"] != repo
            or not head.get("ref") or not head.get("sha")
            or any(head[key] != pr["head"].get(key) for key in ("ref", "sha"))):
        return "the pull request changed while checking triage"
    return ""


def fetch_timeline_pages(repo: str, number: int, *, timeout: float | None = None) -> list[list[dict]]:
    return gh_pages(f"repos/{repo}/issues/{number}/timeline?per_page={TIMELINE_PAGE_SIZE}", timeout=timeout)


def fetch_timeline(repo: str, number: int, *, timeout: float | None = None) -> list[dict]:
    return [event for page in fetch_timeline_pages(repo, number, timeout=timeout) for event in page]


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
    if (thread.get("grouped_completed", "") > escalated_at
            and (not newest or newest["createdAt"] < thread["grouped_completed"])):
        return None
    receipt = blocked_fix(thread, escalation, decides)
    if receipt and newest and _kind(newest) not in ("reject", "explain"):
        if newest.get("url") == receipt.source:
            return escalation
        # Manual resolution and an unsupported "Applied" reply cannot retire a blocked fix.
        if not awaited_decision(thread, decides, locks) and not verified_recheck(comments, newest):
            return escalation
    return escalation if newest is None or _is_explain(newest) else None


def with_group_history(repo: str, number: int, threads: list[dict], timeline: list[dict],
                       decides: Callable[[str], bool], *, graphql: Callable[..., dict] | None = None) -> list[dict]:
    """A completed grouped decision needs both the live source and triage's own reply after the escalation."""
    url = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{repo}/pull/{number}"
    sources = {c["id"]: c for c in timeline if c.get("event") == "commented" and c.get("id")}

    @cache
    def verified(source_id: int) -> triage_decisions.Response | None:
        source = triage_decisions.parse(sources.get(source_id, {}))
        if source and decides(source.login) and original_response(timeline, source, graphql=graphql):
            return source
        return None

    checked = []
    for thread in threads:
        comments = thread["comments"]
        escalation = None
        for c in comments[1:]:
            if not is_triage_reply(c):
                continue
            body = c.get("body") or ""
            if ESCALATION.match(body):
                escalation = c
                receipt = triage_decisions.handoff(c)
                if receipt and receipt.entry == f"E{comments[0].get('databaseId')}" and "#issuecomment-" in receipt.source:
                    source = verified(int(receipt.source.rsplit("-", 1)[1]))
                    if (source and receipt.source == f"{url}#issuecomment-{source.id}" and receipt.entry in source.ids
                            and source.action in ("apply", "resolve") and source.created < c["createdAt"]
                            and triage_decisions.audit_line(url, receipt.entry, source) in body.splitlines()):
                        thread = dict(thread, grouped_handoff=c["databaseId"])
                continue
            if not escalation or c.get("lastEditedAt") or c.get("isMinimized"):
                continue
            key = f"E{comments[0].get('databaseId')}"
            found = re.search(rf"^Decision {key}: [^\n]+#issuecomment-([0-9]+)\)\)$", body, re.M)
            if not found:
                continue
            source = verified(int(found[1]))
            if (source and key in source.ids and escalation["createdAt"] < source.created < c["createdAt"]
                    and triage_decisions.audit_line(url, key, source) == found[0]
                    and triage_decisions.completed(body, source.action)):
                thread = dict(thread, grouped_completed=source.created, completed_action=source.action,
                              completed_reply=c["databaseId"])
        checked.append(thread)
    return checked


def decision_view(repo: str, pr: dict, threads: list[dict], decides: Callable[[str], bool],
                  timeline: list[dict]) -> triage_decisions.View:
    locks = lock_times(timeline)
    entries = []
    for thread in threads:
        escalation = next((c for c in reversed(thread["comments"][1:])
                           if is_triage_reply(c) and ESCALATION.match(c.get("body") or "")), None)
        if not escalation:
            continue
        pending = awaited_decision(thread, decides, locks)
        waiting = pending_escalation(thread, decides, locks)
        receipt = blocked_fix(thread, escalation, decides)
        if waiting and receipt and not pending:
            entries.append((dict(thread, handoff=receipt), escalation, "handoff"))
        elif pending or waiting:
            entries.append((thread, escalation, _kind(pending) if pending else ""))
        elif not thread["isResolved"] and thread.get("grouped_completed", "") > escalation["createdAt"]:
            # The reply landed but its dependent resolution didn't. Never repeat the fix.
            entries.append((thread, escalation, "resolution pending"))
        elif not thread["isResolved"] and receipt:
            source = next((c for c in reversed(thread["comments"]) if (c.get("createdAt") or "") > escalation["createdAt"]
                           and DECISION.search(c.get("body") or "") and (c.get("author") or {}).get("__typename") == "User"
                           and decides(_login(c["author"]))), None)
            if source and (reply := verified_recheck(thread["comments"], source)):
                entries.append((dict(thread, completed_action="apply", completed_reply=reply["databaseId"]),
                                escalation, "resolution pending"))
    return triage_decisions.View(repo, pr, timeline, entries)


def refresh_index(view: triage_decisions.View, dry_run: bool) -> None:
    body = view.render()
    if view.index:
        if view.index["body"] == body:
            return
        method, endpoint = "PATCH", f"issues/comments/{view.index['id']}"
    elif view.entries or not view.complete:
        method, endpoint = "POST", f"issues/{view.number}/comments"
    else:
        return
    run_gh(["api", f"repos/{view.repo}/{endpoint}", "--method", method, "--silent", "-f", f"body={body}"], dry_run)


def grouped_decision(view: triage_decisions.View, timeline: list[dict], decides: Callable[[str], bool],
                     dry_run: bool) -> triage_decisions.Response | None:
    """Prepare a new claim in memory; only the dispatch path may persist it."""
    selected = view.choose(timeline, decides)
    if selected and not original_response(timeline, selected):
        selected = None
    if view.claim:
        claimed_at = view.index["updated_at"]
        if selected and not round_started_since(timeline, claimed_at):
            age = datetime.now(timezone.utc) - datetime.fromisoformat(claimed_at.replace("Z", "+00:00"))
            if age < ACTIVE_RUN_WINDOW:
                return None
        # The round may have acquired its lock after the sweep read the PR labels.
        latest_lock = next((c["event"] for c in reversed(timeline)
                            if c.get("event") in ("labeled", "unlabeled")
                            and (c.get("label") or {}).get("name") == LOCK_LABEL), None)
        if latest_lock == "labeled" or any(r.get("status") != "completed" for r in _runs_for(
                fetch_recent_triage_runs(view.repo, claimed_at), view.number)):
            return None
        # A failed dispatch or partial publication needs a fresh decision, not an automatic retry.
        view.rotate(True)
    elif selected:
        if any(r.get("status") != "completed" for r in _runs_for(
                fetch_recent_triage_runs(view.repo, selected.created), view.number)):
            return None
        view.claim = selected.id
        view.response = selected
        return selected
    elif view.index:
        rejected = any(c.get("event") == "commented" and (c.get("created_at") or "") > view.issued
                       and (c.get("body") or "").startswith("triage:") and _is_person(c.get("user"))
                       and decides(c["user"]["login"]) for c in timeline)
        if rejected or view.render() != view.index["body"]:
            view.rotate(rejected)
    refresh_index(view, dry_run)
    return None


def original_response(timeline: list[dict], selected: triage_decisions.Response, *,
                      graphql: Callable[..., dict] | None = None) -> bool:
    """REST timestamps can hide same-second edits. Confirm the original IssueComment, not a quote."""
    source = next(c for c in timeline if c.get("event") == "commented" and c.get("id") == selected.id)
    query = """query($id: ID!) { node(id: $id) { ... on IssueComment {
      databaseId createdAt lastEditedAt isMinimized body author { __typename login } } } }"""
    if graphql is None:
        data = json.loads(gh_text(["api", "graphql", "-f", f"query={query}", "-f", f"id={source['node_id']}"]))["data"]
    else:
        data = graphql(query, id=source["node_id"])
    node = data["node"]
    return bool(node and node["databaseId"] == selected.id and node["body"] == source["body"]
                and node["createdAt"] == selected.created and not node["lastEditedAt"] and not node["isMinimized"]
                and node["author"] == {"__typename": "User", "login": selected.login})


def validate_group(view: triage_decisions.View, timeline: list[dict], decides: Callable[[str], bool],
                   locator: int, snapshot: dict | None = None) -> None:
    """Recompute the claim both before the agent and before publishing. Never manufacture a human reply."""
    selected = view.choose(timeline, decides)
    if (not selected or view.claim != locator or selected.id != locator
            or len([t for t in lock_times(timeline) if t >= view.index["updated_at"]]) != 1
            or not original_response(timeline, selected)):
        raise ValueError("Grouped decision expired, changed or already consumed. Review the refreshed index.")
    if snapshot is None:
        return
    if snapshot["evidence"]["head"] != view.head:
        raise ValueError("The grouped decision does not match the checkout.")
    for key in selected.ids:
        live = view.entries[key][0]
        rows = snapshot["resolved_threads" if live["isResolved"] else "unresolved_threads"]
        row = next((t for t in rows if t["thread_id"] == live["id"]), None)
        if (not row or row["reply_to_comment_id"] != live["comments"][0]["databaseId"]
                or [c["comment_id"] for c in row["comments"]] != [c["databaseId"] for c in live["comments"]]
                or any(a["readable"] and a["body"] != b["body"] for a, b in zip(row["comments"], live["comments"]))):
            raise ValueError("The grouped decision does not match the locked review threads.")
        row.update(needs_action=True, explain_only=False, decision=selected.action,
                   grouped={"entry": key, "author": selected.login, "reason": selected.reason,
                            "audit": triage_decisions.audit_line(view.url, key, selected),
                            "url": f"{view.url}#issuecomment-{selected.id}"})
        row["handoff_line"] = triage_decisions.Handoff(key, row["grouped"]["url"], view.branch, view.head).line()
    snapshot["resolved_threads"] = [t for t in snapshot["resolved_threads"] if t["needs_action"]]
    snapshot["explain_only"] = False


def validate_live_decisions(repo: str, number: int, decides: Callable[[str], bool]) -> None:
    locator = os.environ.get("DECISION_ID")
    guards = json.loads(os.environ.get("INLINE_GUARDS") or "[]")
    pr = select_prs(repo, str(number), "")[0]
    if (pr["state"] != "open" or pr["draft"] or pr["head"]["repo"]["full_name"] != repo
            or LOCK_LABEL not in {label["name"] for label in pr["labels"]} or not (locator or guards)
            or (locator and os.environ["GITHUB_RUN_ATTEMPT"] != "1")):
        raise ValueError("Decisions require the original locked round on an open same-repository PR.")
    timeline = fetch_timeline(repo, number)
    threads = with_group_history(repo, number, fetch_threads(repo, number), timeline, decides)
    path = Path(os.environ["THREADS_JSON"]) if "--prepare-group" in sys.argv else None
    snapshot = json.loads(path.read_text(encoding="utf-8")) if path else None
    if locator:
        view = decision_view(repo, pr, threads, decides, timeline)
        validate_group(view, timeline, decides, int(locator), snapshot)
    if path:
        path.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
        return

    items = json.loads(Path(os.environ["GH_AW_AGENT_OUTPUT"]).read_text(encoding="utf-8"))["items"]
    by_id = {t["id"]: t for t in threads}
    locks = lock_times(timeline)
    for guard in guards:
        thread = by_id.get(guard["thread"])
        current = awaited_decision(thread, decides, locks) if thread else None
        # An edit after this round's lock may postdate the snapshot: the latest wording must govern.
        edited = (current or {}).get("lastEditedAt") or ""
        if (not thread or thread["comments"][0]["databaseId"] != guard["root"] or thread["isResolved"] != guard["resolved"]
                or (pr["head"]["sha"], quote(pr["head"]["ref"])) != (guard["head"], guard["branch"])):
            raise ValueError("The original branch or review thread changed before publication.")
        if guard.get("action") == "review":
            if current or any(is_triage_reply(c) for c in thread["comments"][1:]):
                raise ValueError("A new decision or triage reply superseded this review.")
        elif (not current or current["url"] != guard["source"] or _kind(current) != guard.get("action", "apply")
              or (edited and edited >= max(locks, default=""))):
            raise ValueError("The inline decision changed before publication.")
    if locator:
        triage_decisions.check_outputs(view, view.response, items, guards)
    else:
        triage_decisions.check_inline_outputs(guards, items)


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


def count_diagnostics(threads: list[dict], decides: Callable[[str], bool], locks: list[str],
                      page_sizes: list[int]) -> list[str]:
    """Evidence for SDD gates' counts in the job log: timeline page sizes, triage lock times, and for each
    counted thread its kind, comment IDs and decision cutoff. Never comment bodies or logins."""
    lines = [f"Count evidence: timeline pages {len(page_sizes)} (events per page: "
             f"{', '.join(map(str, page_sizes)) or 'none'}); triage locks {len(locks)} "
             f"(latest: {', '.join(sorted(locks)[-3:]) or 'none'})."]
    if any(size < TIMELINE_PAGE_SIZE for size in page_sizes[:-1]):
        lines.append("::warning::A timeline page before the last one is short; lock events may be missing "
                     "from the review thread count.")
    undecided = undecided_resolutions(threads, decides, locks)
    for thread in threads:
        decision = awaited_decision(thread, decides, locks)
        if not thread.get("isResolved"):
            kind = "unresolved"
        elif thread in undecided:
            kind = "resolved without a decision"
        elif decision:
            kind = "resolved, decision not carried out"
        else:
            continue
        comments = thread.get("comments") or []
        last, since = decision_cutoff(comments, locks)
        escalation = pending_escalation(thread, decides, locks)

        def comment_id(comment: dict | None) -> str:
            return "none" if (comment or {}).get("databaseId") is None else str(comment["databaseId"])

        lines.append(
            f"Counted {thread.get('id')} ({kind}): root {comment_id(comments[0] if comments else None)}, "
            f"pending decision {comment_id(decision)}, last triage reply "
            f"{comment_id(comments[last] if last != -1 else None)}, decision cutoff {since or 'none'}, "
            f"waiting escalation {comment_id(escalation)}.")
    return lines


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
            threads.append(dict(node, comments=comments))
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


class PermissionUnavailable(RuntimeError):
    """An indeterminate writer cannot be skipped in favor of an older decision."""


def permission_checker(repo: str) -> Callable[[str], bool]:
    @cache
    def has_write(login: str) -> bool:
        message = f"Cannot confirm repository permission for @{login}; retry triage when access data is available."
        try:
            data = json.loads(gh_text(["api", f"repos/{repo}/collaborators/{login}/permission"]))
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, json.JSONDecodeError) as err:
            raise PermissionUnavailable(message) from err
        if not isinstance(data, dict):
            raise PermissionUnavailable(message)
        # A custom role may only be recognizable by its base permission.
        roles = [data.get("permission"), data.get("role_name")]
        grants = {role in WRITE_ROLES for role in roles
                  if isinstance(role, str) and (role in WRITE_ROLES or role in NON_WRITE_ROLES)}
        if len(grants) != 1:
            raise PermissionUnavailable(message)
        return grants.pop()

    return has_write


def run_gh(args: list[str], dry_run: bool) -> None:
    if dry_run:
        print("DRY RUN: gh " + " ".join(args))
    else:
        subprocess.run(["gh", *args], check=True)


def run_created(repo: str, run_id: str, *, timeout: float | None = None) -> str:
    """When this workflow run was created (shortly after the review request that started it); empty
    outside Actions."""
    if not run_id:
        return ""
    return gh_text(["api", f"repos/{repo}/actions/runs/{run_id}", "--jq", ".created_at"], timeout=timeout).strip()


def write_output(line: str) -> None:
    print(line)
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if "--recover-ci" in sys.argv[1:]:
        # This is a standalone protected job, never part of the PR-context waiter.
        import ci_recovery_github
        return ci_recovery_github.run_from_environment(sys.modules[__name__])
    repo = os.environ["GITHUB_REPOSITORY"]
    handoff = os.environ.get("HANDOFF", "")
    if handoff and not continuation_wait.valid_inputs(os.environ.get("PR", ""), handoff):
        print("::error::A continuation recheck requires a positive PR number and full handoff digest.")
        return 1
    raw_pr = os.environ.get("PR", "")
    only = raw_pr.strip().removeprefix("#").lstrip("0")
    if raw_pr and not re.fullmatch(r"[1-9][0-9]*", only):
        print("::error::PR must be a positive pull request number.")
        return 1
    if "--sweep-one" in sys.argv[1:] and (not only or raw_pr != only):
        print("::error::A sweep writer requires exactly one canonical pull request number.")
        return 1
    head_sha = os.environ.get("HEAD_SHA", "").strip()
    if head_sha and not re.fullmatch(r"[0-9a-f]{40}", head_sha):
        print(f"::error::HEAD_SHA must be a full commit SHA, not '{head_sha}'.")
        return 1
    if "--wait-review" in sys.argv[1:]:
        if not only:
            print("::error::--wait-review needs PR.")
            return 1
        requested_at = os.environ.get("REQUESTED_AT", "")
        if requested_at:
            try:
                datetime.strptime(requested_at, "%Y-%m-%dT%H:%M:%SZ")
            except ValueError:
                print("::error::REQUESTED_AT must be a UTC timestamp (YYYY-MM-DDTHH:MM:SSZ).")
                return 1
        timeout = min(int(os.environ.get("WAIT_SECONDS") or WAIT_SECONDS), WAIT_SECONDS)
        deadline = time.monotonic() + timeout
        try:
            floor = run_created(repo, os.environ.get("GITHUB_RUN_ID", ""), timeout=timeout)
            landed = wait_for_review(
                lambda remaining: fetch_timeline(repo, int(only), timeout=remaining),
                time.sleep, deadline - time.monotonic(), not_before=floor, requested_at=requested_at,
                load_pr=lambda remaining: json.loads(gh_text(["api", f"repos/{repo}/pulls/{only}"], timeout=remaining)))
        except subprocess.TimeoutExpired:
            landed = False
        if landed is None:
            print(f"PR #{only}: closed or draft; ending the review wait.")
        elif landed:
            print(f"PR #{only}: Copilot's review landed.")
        else:
            print(f"PR #{only}: Copilot's review didn't land within {timeout} seconds; sweeping anyway, "
                  "which catches a review that finished before this run started.")
        write_output(f"landed={str(bool(landed)).lower()}")
        return 0
    if "--resolve" in sys.argv[1:]:
        if not only and not head_sha and os.environ.get("GITHUB_EVENT_NAME") not in (None, "schedule", "workflow_dispatch"):
            print("::error::A targeted event cannot resolve all open pull requests.")
            return 1
        numbers = resolve_numbers(repo, only, head_sha)
        write_output(f"prs={json.dumps(sorted(set(numbers)))}")
        return 0
    dry_run = os.environ.get("DRY_RUN", "") in ("1", "true")
    writer = permission_checker(repo)
    # gh-aw's GH_AW_GITHUB_BLOCKED_USERS overrides every other trust.
    blocked = {u.lower().removesuffix("[bot]") for u in re.split(r"[\s,]+", os.environ.get("BLOCKED_USERS", "")) if u}

    def has_write(login: str) -> bool:
        return login.lower().removesuffix("[bot]") not in blocked and writer(login)

    if "--prepare-group" in sys.argv or "--verify-decisions" in sys.argv:
        validate_live_decisions(repo, int(only), has_write)
        return 0

    if "--count-review-threads" in sys.argv[1:]:
        # SDD gates: unresolved threads, and the escalated ones that wait on a person. Reads every page of
        # threads and comments, so a plain reply after an escalation doesn't hide it.
        if not only:
            print("::error::--count-review-threads needs PR.")
            return 1
        pages = fetch_timeline_pages(repo, int(only))
        timeline = [event for page in pages for event in page]
        checked = with_group_history(repo, int(only), fetch_threads(repo, int(only)), timeline, has_write)
        locks = lock_times(timeline)
        unresolved, escalated = review_thread_counts(checked, has_write, locks)
        write_output(f"unresolved={unresolved}")
        write_output(f"escalated={len(escalated)}")
        write_output(f"escalated_ids={','.join(escalated)}")
        # The evidence may check a permission the count didn't need: never fail the counted step or log a login.
        try:
            diagnostics = count_diagnostics(checked, has_write, locks, [len(page) for page in pages])
        except PermissionUnavailable:
            diagnostics = ["::warning::Count evidence unavailable: a repository permission could not be confirmed."]
        for line in diagnostics:
            print(line)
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
                threads.append(with_group_history(repo, n, fetch_threads(repo, n), timeline, has_write))
            return threads[0]

        action, reason, actor = "skip", precheck(pr), ""
        grouped = None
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
            indexes = triage_decisions.index_comments(timeline)
            if len(indexes) > 1:
                print(f"::warning::PR #{number}: multiple decision indexes; use inline replies until reconciled.")
            elif indexes or any(
                    is_triage_reply(c) and ESCALATION.match(c.get("body") or "")
                    for t in load_threads() for c in t["comments"][1:]):
                view = decision_view(repo, pr, load_threads(), has_write, timeline)
                # Maintaining an existing index can itself write to the PR.
                if blocker := target_blocker(repo, pr):
                    print(f"PR #{number}: skip: {blocker}.")
                    rows.append(f"| #{number} | skip | {blocker} |")
                    continue
                grouped = grouped_decision(view, timeline, has_write, dry_run)
                if grouped:
                    action, reason, actor = "dispatch", f"grouped response {grouped.id}", grouped.login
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
                                "-f", f"pr={number}", "-f", "wait=true", "-f", f"requested_at={requested}"], dry_run)
                        reason += "; started a run that waits for the requested Copilot review"
                except (subprocess.CalledProcessError, json.JSONDecodeError) as err:
                    # The next activity or scheduled sweep tries again.
                    print(f"::warning::PR #{number}: couldn't start a run that waits for Copilot's review: "
                          f"{(getattr(err, 'stderr', None) or '').strip() or err}")
        snapshot = []
        known_ids: set[int] = set()
        if action == "dispatch":
            if ref is None:
                ref = gh_text(["api", f"repos/{repo}", "--jq", ".default_branch"]).strip()
            since = (datetime.now(timezone.utc) - DISPATCH_CLOCK_SKEW).strftime("%Y-%m-%dT%H:%M:%SZ")
            # A failed run inside the clock-skew window can trigger a retry but isn't the new run. A failed
            # snapshot doesn't block the dispatch; the hold then counts any run listed since `since`.
            if not dry_run:
                try:
                    snapshot = _runs_for(fetch_dispatched_triage_runs(repo, since), number)
                    known_ids = {run["id"] for run in snapshot if "id" in run}
                except (subprocess.CalledProcessError, json.JSONDecodeError) as err:
                    print(f"::warning::PR #{number}: couldn't list triage runs before dispatching: "
                          f"{(getattr(err, 'stderr', None) or '').strip() or err}")
        if action in ("dispatch", "ask"):
            blocker = publication_blocker(repo, pr, snapshot)
            # Grouped responses have their own one-use claim. A completed
            # dispatch for another decision is not evidence of that claim.
            if not blocker and snapshot and not grouped:
                # A newly visible dispatch may already cover this decision, but a
                # completed run before the decision must not suppress a later one.
                decided_at, _ = pending_decision(load_threads(), timeline, has_write)
                blocker = dispatched_since(snapshot, number, max(decided_at, latest_copilot_review(timeline)),
                                           "the pending work")
            if blocker:
                print(f"PR #{number}: skip: {blocker}.")
                rows.append(f"| #{number} | skip | {blocker} |")
                continue
        print(f"PR #{number}: {action}: {reason}.")
        if action == "dispatch":
            # A blocked dispatch leaves the original response selectable. Once
            # we attempt dispatch, the claim must survive even a lost receipt.
            if grouped:
                refresh_index(view, dry_run)
            run_gh(dispatch_command(repo, ref, number, pr["head"]["sha"], actor, grouped.id if grouped else None), dry_run)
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
                        done, why = auto_continue.check_pr(
                            repo, pr, auto_continue.write_checker(repo, os.environ.get("BLOCKED_USERS", ""), strict=True),
                            relay_token, dry_run, handoff=handoff,
                            start_wait=continuation_wait.start if start_waiter and not handoff else None)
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
    try:
        sys.exit(main())
    except PermissionUnavailable as err:
        print(f"::error::{err}")
        sys.exit(1)
