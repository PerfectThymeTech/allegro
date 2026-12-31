#!/usr/bin/env python3
"""Triage sweep: starts the SDD review triage after Copilot code reviews.

GitHub holds the workflow runs that Copilot code review's events trigger
(`pull_request_review`, `pull_request_review_comment`) for approval: they end
as `action_required` with no jobs, and the approval API refuses them. So a
Copilot review never starts the review triage by itself. The sweep checks one
pull request (PR), without AI, and dispatches the triage when an unresolved
Copilot review thread has no triage reply yet. It also reruns SDD gates when
Copilot's review or the end of a round made their result stale
(gates_refresh_point, refresh_gates), removes the lock label of a round that
ended without doing so (stale_lock), and continues paused SDD work
(auto_continue.py).

A person's inline `triage:` reply starts the triage through its own review
event, not here. If that run is lost, `sdd:re-triage` starts one.

It skips a pull request that is a draft or comes from a fork, whose triage
round is running or requested (`sdd:review-triage`, `sdd:re-triage`), where a
round already started after the latest Copilot review (the lock label was
added), or where the triage was already dispatched since that review (a
dispatch that failed is retried, up to 3 times). The triage's own guards
(roles, pre-check, lock label, round limit) still apply. While a
spec-conformance review runs, it waits too: the round which that review starts
at its end, however it ends, handles the findings of both.

gh-aw runs a dispatched pull request round only on behalf of a person with
write access, named in `aw_context`. The sweep names the first of these with
write access: whoever requested the Copilot review, the pull request's
author, an assignee, or a person whose review was requested. When nobody
qualifies, it comments once and asks for the `sdd:re-triage` label.

`--wait-review` polls the pull request's timeline until Copilot submits a
review after its latest request and after this run (GITHUB_RUN_ID) was
created. It waits up to WAIT_SECONDS (10 minutes, including reads), prints
`landed=true` or `landed=false` to GITHUB_OUTPUT, and decides and writes
nothing else. The workflow then sweeps the pull request either way: a review
can finish before the run started (#59).

The review workflows also use this script as a reader: `--precheck`,
`--verify-decisions` for the triage, and `--count-review-threads` for SDD
gates.

Environment: GITHUB_REPOSITORY, GH_TOKEN, PR, optional BLOCKED_USERS (gh-aw's
GH_AW_GITHUB_BLOCKED_USERS: never acted for), optional DRY_RUN=1,
GITHUB_STEP_SUMMARY, GITHUB_OUTPUT.

The workflow runs one sweep per pull request at a time, and a newer waiting
sweep replaces an older one: every sweep reads the live state. After dispatching
triage, a sweep keeps its slot until the new run shows in the runs list (up to
DISPATCH_VISIBLE_SECONDS), so the next queued one sees it and skips. Dedupe
stays best-effort if GitHub takes longer than that to list the run.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from contextlib import contextmanager
from functools import cache
from typing import Callable, Iterator, NamedTuple
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auto_continue  # noqa: E402  (tooling/ci, next to this script)
import triage_decisions  # noqa: E402

# Copilot code review's identity: `Copilot` in REST timelines, the app login in
# GraphQL, and the app's bot login in REST reviews.
COPILOT_REVIEWERS = frozenset({"Copilot", "copilot-pull-request-reviewer", "copilot-pull-request-reviewer[bot]"})
# Copilot posts its failures as ordinary COMMENTED reviews (also code_review.REVIEW_ERROR).
REVIEW_ERROR = re.compile(r"^\W*copilot encountered an error and was unable to review", re.I | re.M)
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
SPEC_WORKFLOW = "sdd-spec-review.lock.yml"
# The triage's run-name ends with "PR #<number>".
RUN_TITLE = re.compile(r"\bPR #(\d+)\s*$")
RUN_LOOKBACK_DAYS = 30
FAILED_CONCLUSIONS = frozenset({"failure", "cancelled", "timed_out", "startup_failure"})
MAX_FAILED_DISPATCHES = 3
# A person's reply that starts with `triage:`; its first word names the kind
# (`triage: explain <question>` asks for more detail).
# A reply that lists finding IDs (`triage: apply E12 E34`) decides nothing: one reply decides one thread.
# Capture the verb on the same line, so a pasted list can't turn a later explanation into an apply.
DECISION = re.compile(r"^[ \t]*triage:(?![ \t]*(?:apply|resolve|reject|fixed)[ \t]+(?:E[0-9]+\b|all\b|\*)"
                      r"(?:[^\r\n]*@|[ \t]*(?:[-,;.*]|E[0-9]+\b|\r?$)))[ \t]*(\w*)", re.I | re.M)
# Triage runs created this long before a pending reply may still be going.
ACTIVE_RUN_WINDOW = timedelta(hours=3)
# --wait-review: how long to wait for a requested Copilot review, and how often to look.
WAIT_SECONDS = 600
POLL_SECONDS = 20
# After a triage dispatch: how long to hold this pull request's sweep slot until the new run is listed, how
# often to look, and how far before the dispatch a listed run may start (runner and GitHub clocks differ).
DISPATCH_VISIBLE_SECONDS = 30
DISPATCH_POLL_SECONDS = 5
DISPATCH_CLOCK_SKEW = timedelta(seconds=10)

THREADS_QUERY = """query($owner: String!, $name: String!, $pr: Int!, $after: String) {
  repository(owner: $owner, name: $name) { pullRequest(number: $pr) {
    headRefOid
    reviewThreads(first: 50, after: $after) { pageInfo { hasNextPage endCursor }
      nodes { id path line originalLine isResolved isOutdated resolvedBy { login databaseId } resolutionReason comments(first: 100) { pageInfo { hasNextPage endCursor }
        nodes { databaseId: fullDatabaseId url createdAt lastEditedAt isMinimized body authorAssociation author { login __typename ... on Bot { databaseId } ... on User { databaseId } } } } } } } } }"""
COMMENTS_QUERY = """query($id: ID!, $after: String) { node(id: $id) {
  ... on PullRequestReviewThread { comments(first: 100, after: $after) { pageInfo { hasNextPage endCursor }
    nodes { databaseId: fullDatabaseId url createdAt lastEditedAt isMinimized body authorAssociation author { login __typename } } } } } }"""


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


def latest_completed_copilot_review(timeline: list[dict]) -> str:
    """Submission time of the latest Copilot review that completed: not an error, a change request or dismissed."""
    times = [event.get("submitted_at") or "" for event in timeline
             if event.get("event") == "reviewed" and _login(event.get("user")) in COPILOT_REVIEWERS
             and str(event.get("state") or "").lower() in ("commented", "approved")
             and not REVIEW_ERROR.search(event.get("body") or "")]
    return max(times, default="")


def gates_refresh_point(timeline: list[dict]) -> tuple[str, bool]:
    """When Copilot's reviews or the end of a triage round last changed what SDD gates decides (empty: never), and
    whether Copilot's change request is outstanding: only a later approval or a dismissal ends one (the rule of
    code_review.change_request)."""
    reviews = [event for event in timeline
               if event.get("event") == "reviewed" and _login(event.get("user")) in COPILOT_REVIEWERS]
    ids = {event["id"] for event in reviews if event.get("id")}
    decisions = [(event.get("submitted_at") or "", str(event["state"]).lower()) for event in reviews
                 if str(event.get("state") or "").lower() in ("approved", "changes_requested")]
    decided, state = max(decisions, key=lambda decision: decision[0], default=("", ""))
    outstanding = state == "changes_requested"
    undone = "approved" if outstanding else "changes_requested"
    dismissed = [event.get("created_at") or "" for event in timeline if event.get("event") == "review_dismissed"
                 and (event.get("dismissed_review") or {}).get("review_id") in ids
                 and str(event["dismissed_review"].get("state") or "").lower() == undone]
    released = [event.get("created_at") or "" for event in timeline if event.get("event") == "unlabeled"
                and (event.get("label") or {}).get("name") == LOCK_LABEL]
    return max([decided if outstanding else latest_completed_copilot_review(timeline), *dismissed, *released]), outstanding


def review_pending(timeline: list[dict]) -> str:
    """The latest Copilot review request when no Copilot review followed it and nobody removed it, else empty."""
    changes = [((event.get("created_at") or "", index), event["event"]) for index, event in enumerate(timeline)
               if event.get("event") in ("review_requested", "review_request_removed")
               and _login(event.get("requested_reviewer")) in COPILOT_REVIEWERS]
    if not changes or max(changes)[1] != "review_requested":
        return ""
    requested = max(changes)[0][0]
    return requested if requested and latest_copilot_review(timeline) < requested else ""


def wait_for_review(load_timeline: Callable[[float], list[dict]], sleep: Callable[[float], None],
                    timeout: float = WAIT_SECONDS, interval: int = POLL_SECONDS, not_before: str = "", *,
                    load_pr: Callable[[float], dict] | None = None) -> bool | None:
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
            if load_pr and timeline != previous and (remaining := deadline - time.monotonic()) > 0:
                try:
                    live = load_pr(remaining)
                except (subprocess.CalledProcessError, json.JSONDecodeError) as err:
                    print(f"::warning::Couldn't check whether the pull request is still open: {err}")
                else:
                    previous = timeline
                    if time.monotonic() >= deadline:
                        return False
                    if live.get("state") == "closed" or live.get("draft") is True:
                        return None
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
    footers = GH_AW_FOOTER.findall(comment.get("body") or "")
    if not footers or not TRIAGE_FOOTER.search(footers[-1] + " "):
        return False
    author = comment.get("author") or {}
    if not author.get("__typename") or not author.get("login"):
        raise HistoryIncomplete("missing triage reply author")
    return author["__typename"] == "Bot" and author["login"] in TRIAGE_AUTHORS


def _unmodified_reply(comment: dict) -> bool:
    edited = comment.get("lastEditedAt")
    minimized = comment.get("isMinimized")
    if "lastEditedAt" not in comment or type(minimized) is not bool:
        raise HistoryIncomplete("missing or invalid triage reply metadata")
    if edited is not None:
        if not isinstance(edited, str):
            raise HistoryIncomplete("invalid triage reply metadata")
        try:
            _ordered_time(edited, "")
        except ValueError:
            raise HistoryIncomplete("invalid triage reply metadata") from None
    return edited is None and not minimized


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


def _kind(comment: dict) -> str:
    """The kind of a `triage:` reply: apply, reject, fixed, explain, or instructions."""
    found = DECISION.search(comment.get("body") or "")
    word = found.group(1).lower() if found else ""
    return word if word in ("apply", "reject", "fixed", "explain") else "instructions"


# --- The direct decision rule ---
# The original #283 contract is in specs/283-direct-review-decisions/contracts/decision-rule.md.
# Later changes: #335, #385, and #401 (`triage: fixed`; see "Answer an escalation" in docs/process.md).

PR_URL = re.compile(r"https://[^#\s]+/pull/[1-9][0-9]*")


class Decision(NamedTuple):
    """A person's decision on one finding: an inline `triage:` reply."""
    url: str
    action: str  # apply, reject, explain, instructions; finding_state turns an unsettled `fixed` into apply
    login: str
    created: str
    edited: str = ""


class FindingState(NamedTuple):
    """One finding's state. Only the field for the state is set (data model, Finding state)."""
    entry: str
    state: str  # human | follow | handled
    reason: str = ""
    decision: Decision | None = None
    receipt: dict | None = None


def _evidence(body: str, action: str) -> bool:
    """Whether a linked reply carries the outcome evidence its decision's action requires."""
    if action in ("apply", "reject"):
        return triage_decisions.completed(body, action)
    if action == "instructions":
        return triage_decisions.completed(body, "apply") or triage_decisions.completed(body, "reject")
    return False


def _settled(thread: dict, decides: Callable[[str], bool]) -> bool:
    """Whether the finding's own reviewer or a person with write access resolved the thread. Accounts are compared
    by ID: Copilot's reviewer and its coding agent share the login `Copilot`. The workflows' account never counts,
    because triage resolves with it, nor does Copilot giving up on its own valid finding (WONT_FIX)."""
    by, reviewer = thread.get("resolvedBy") or {}, thread["comments"][0].get("author") or {}
    login = _login(by)
    if not thread["isResolved"] or not login:
        return False
    if by.get("databaseId") and by["databaseId"] == reviewer.get("databaseId"):
        return login not in COPILOT_REVIEWERS | TRIAGE_AUTHORS or (
            login in COPILOT_REVIEWERS and thread.get("resolutionReason") != "WONT_FIX")
    return login not in COPILOT_REVIEWERS and not login.endswith("[bot]") and decides(login)


def finding_state(thread: dict, decides: Callable[[str], bool]) -> FindingState:
    """The one rule every reader uses. It reads no labels and no lock times. A thread that its reviewer or a person
    with write access resolved is handled, unless a change that a person asked for is still open (#109, #335)."""
    comments = thread.get("comments")
    if not isinstance(comments, list) or not comments or not isinstance(thread.get("isResolved"), bool):
        raise HistoryIncomplete("missing review comments")
    root = comments[0]
    url = root.get("url") if isinstance(root.get("url"), str) else ""
    pr_url = url.split("#", 1)[0]
    if type(root.get("databaseId")) is not int or not PR_URL.fullmatch(pr_url):
        raise HistoryIncomplete("invalid review comment")
    if any(not isinstance(c.get("body"), str) or not isinstance(c.get("createdAt"), str) or not c["createdAt"]
           for c in comments):
        raise HistoryIncomplete("invalid review comment")
    entry = f"E{root['databaseId']}"

    # 1. Trust: is_triage_reply raises when a footer's author is unknown.
    replies = [(i, c) for i, c in enumerate(comments) if i > 0 and is_triage_reply(c)]
    trusted = [(i, c) for i, c in replies if _unmodified_reply(c)]

    def links(c: dict) -> triage_decisions.Links | None:
        found = triage_decisions.linked_decisions(c["body"], pr_url)
        if found and found.entry not in ("", entry):
            return found._replace(conflict=True)
        return found

    def edited_after_link(i: int, c: dict) -> bool:
        edited, source = c.get("lastEditedAt"), c.get("url")
        return bool(edited and isinstance(source, str) and any(
            j > i and edited > reply["createdAt"] and (found := links(reply))
            and not found.conflict and found.decisions == {source} for j, reply in trusted))

    # 2. Keep a linked decision in the ordering even if the edit removed its command. The edit check
    # below will invalidate it rather than revive the outcome of an older decision (FR-007).
    settled = _settled(thread, decides)
    newest = change = None
    for i, c in reversed([*enumerate(comments)][1:]):
        if c.get("isMinimized") or not (DECISION.search(c["body"]) or edited_after_link(i, c)):
            continue
        author = c.get("author") or {}
        if not author.get("__typename") or not _login(author):
            raise HistoryIncomplete("missing decision author")
        # A superseded decision's access is never looked up: a former collaborator can't stop the read.
        # Only a settled thread looks past a question for the decision before it.
        if change or (newest and not settled) or author["__typename"] != "User" or not decides(_login(author)):
            continue
        cid = c.get("databaseId")
        if type(cid) is not int or cid <= 0 or c.get("url") != f"{pr_url}#discussion_r{cid}":
            raise HistoryIncomplete("invalid review comment")
        found = i, Decision(c["url"], _kind(c), _login(author), c["createdAt"], c.get("lastEditedAt") or "")
        newest = newest or found
        if found[1].action != "explain":
            change = found
    escalations = [i for i, c in trusted if ESCALATION.match(c["body"])]

    def carried_out(position: int, decision: Decision) -> bool:
        """Triage verified the outcome after the decision's last edit. Its replies from before 2.0 have neither a link
        nor an evidence line, so there the resolution confirms the change."""
        def reports(c: dict) -> bool:
            if not (found := links(c)):
                return c["body"].startswith("Applied in ") or _evidence(c["body"], decision.action)
            return not found.conflict and found.decisions == {decision.url} and _evidence(c["body"], decision.action)

        return any(i > position and c["createdAt"] >= decision.edited and reports(c) for i, c in trusted)

    if settled and (not change or change[1].action in ("reject", "fixed") or carried_out(*change)):
        return FindingState(entry, "handled", receipt=trusted[-1][1] if trusted else None)

    if newest:
        position, decision = newest
    else:
        if any((found := links(c)) and found.conflict for _, c in trusted):
            return FindingState(entry, "human", "conflict")
        if escalations:
            # Only an unedited later reply answers an escalation, and never through a decision that doesn't
            # count, such as one from a person without write access (US2 scenario 5).
            # It must state `Decision E<root>: none`: an unlinked legacy reply can't clear it (FR-003, FR-008).
            answer = trusted[-1] if trusted and trusted[-1][0] > escalations[-1] else None
            if not answer or not (found := links(answer[1])) or found.decisions:
                return FindingState(entry, "human", "escalated")
        # Edited or minimized triage output is no reply: the open finding still needs triage (step 2).
        if not trusted and not thread["isResolved"]:
            return FindingState(entry, "follow")
        # Copilot gave up on its own valid finding, and nobody answered it: accepting that is a person's decision.
        if not trusted and not settled and thread.get("resolutionReason") == "WONT_FIX" \
                and _login(thread.get("resolvedBy") or {}) in COPILOT_REVIEWERS:
            return FindingState(entry, "human", "escalated")
        return FindingState(entry, "handled", receipt=trusted[-1][1] if trusted else None)

    # 3. The root, the latest escalation or the escalation D answered, edited after D, makes D stale. An
    # edited escalation still opens no new occurrence (step 6 counts only trusted ones).
    shown = [(i, c) for i, c in replies if not c.get("isMinimized") and ESCALATION.match(c["body"])]
    latest = shown[-1][1] if shown else {}
    answered = next((c for i, c in reversed(shown) if i < position
                     and (_unmodified_reply(c) or (c.get("lastEditedAt") or "") > decision.created)), {})
    if any((c.get("lastEditedAt") or "") > decision.created for c in (root, latest, answered)):
        return FindingState(entry, "human", "stale")
    # A rejection or "fixed" in a resolved thread leaves nothing to do, whoever resolved it (#385, #401). A later
    # triage reply may not have known it, so there the steps below decide.
    if decision.action in ("reject", "fixed") and thread["isResolved"] and not any(i > position for i, _ in replies):
        return FindingState(entry, "handled", receipt=trusted[-1][1] if trusted else None)
    # Anywhere else, "fixed" is only a claim: triage checks it like an apply, which needs a verified fix.
    if decision.action == "fixed":
        decision = decision._replace(action="apply")
    later = [(i, c, links(c)) for i, c in trusted if i > position]
    if any(found and found.conflict for _, _, found in later):
        return FindingState(entry, "human", "conflict")

    # 4. L: the latest trusted reply after D that links exactly D.
    linking = [(i, c) for i, c, found in later if found and found.decisions == {decision.url}]
    if linking and decision.edited and decision.edited > linking[0][1]["createdAt"]:
        return FindingState(entry, "human", "edited")
    # 5. Without L, a legacy reply can't be tied to D; a new-format reply names something else (Q4).
    if not linking:
        if any(found is None for _, _, found in later):
            return FindingState(entry, "human", "legacy")
        # A first escalation or a reply to a different decision can race with D. A second escalation
        # that acted on no decision reopens the finding, even when D never got an outcome.
        if len(escalations) > 1 and any(i == escalations[-1] and found and not found.decisions
                                        for i, _, found in later):
            return FindingState(entry, "human", "escalated")
        return FindingState(entry, "follow", decision=decision)
    at, receipt = linking[-1]
    # 6. A linked reply cannot clear an occurrence that began after its decision.
    if escalations:
        latest = escalations[-1]
        if latest != at and latest > position:
            return FindingState(entry, "human", "escalated")
    # 7. A handoff or escalation waits on a person.
    if ESCALATION.match(receipt["body"]):
        blocked = triage_decisions.handoff(receipt)
        if blocked and blocked.entry == entry and blocked.source == decision.url:
            return FindingState(entry, "human", "handoff")
        return FindingState(entry, "human", "escalated")
    # 8. An answered question returns to whoever waited on it.
    if decision.action == "explain" and triage_decisions.EXPLAINED.match(receipt["body"]):
        if any(i < position for i in escalations):
            return FindingState(entry, "human", "escalated")
        return FindingState(entry, "handled", receipt=receipt)
    # 9. A request is never proof: the reply carries the evidence D's action requires.
    if _evidence(receipt["body"], decision.action):
        return FindingState(entry, "handled", receipt=receipt)
    # An apply without a verified fix stays pending with the same decision; nobody decides again (US1 scenario 4).
    if decision.action == "apply":
        return FindingState(entry, "follow", decision=decision)
    return FindingState(entry, "human", "unproven")


def answered_by_person(thread: dict, decides: Callable[[str], bool]) -> bool:
    """Whether a person's latest decision on the finding is `triage: fixed` or `triage: reject`."""
    for comment in reversed(thread["comments"][1:]):
        author = comment.get("author") or {}
        if (not comment.get("isMinimized") and DECISION.search(comment["body"]) and author.get("__typename") == "User"
                and _kind(comment) != "explain" and decides(_login(author))):
            return _kind(comment) in ("fixed", "reject")
    return False


def root_revision(comment: dict) -> str:
    """The finding's revision a publication guard binds: its edit time and the hash of its text."""
    body = comment.get("body") if isinstance(comment.get("body"), str) else ""
    return f"{comment.get('lastEditedAt') or ''}|{hashlib.sha256(body.encode('utf-8')).hexdigest()}"


def _runs_for(runs: list[dict], number: int) -> list[dict]:
    return [run for run in runs if (m := RUN_TITLE.search(run.get("display_title") or "")) and int(m.group(1)) == number]


def stale_lock(repo: str, pr: dict) -> bool:
    """Whether the lock label is left over from a round that ended without removing it (its `finish` job was cancelled
    or failed). `pr` must be read before this call: a round sets the label only after its run exists, so the run that
    set it is in the list. A rerun keeps its old creation time, so all runs since the pull request was opened count."""
    if LOCK_LABEL not in {label["name"] for label in pr.get("labels") or []}:
        return False
    pages = gh_pages(f"repos/{repo}/actions/workflows/{TRIAGE_WORKFLOW}/runs?created=%3E%3D{pr['created_at']}&per_page=100")
    runs = _runs_for([run for page in pages for run in page["workflow_runs"]], pr["number"])
    return all(run["status"] == "completed" for run in runs)


def release_stale_lock(repo: str, pr: dict, dry_run: bool) -> str:
    """Remove a left-over lock label, also from `pr`; returns when, or empty if nothing was removed."""
    try:
        if pr.get("state") != "open" or not stale_lock(repo, pr):
            return ""
        run_gh(["api", "-X", "DELETE", f"repos/{repo}/issues/{pr['number']}/labels/{LOCK_LABEL}", "--silent"], dry_run)
    except (subprocess.CalledProcessError, json.JSONDecodeError) as err:
        print(f"::warning::PR #{pr['number']}: couldn't check or remove a left-over `{LOCK_LABEL}`: "
              f"{(getattr(err, 'stderr', None) or '').strip() or err}")
        return ""
    print(f"PR #{pr['number']}: removed `{LOCK_LABEL}`: no triage run is active.")
    pr["labels"] = [label for label in pr["labels"] if label["name"] != LOCK_LABEL]
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def spec_runs(repo: str, pr: dict, since: str) -> list[dict]:
    """The runs of the spec-conformance review for the pull request since `since`. A run for another label doesn't
    name the pull request. A branch that lacks this version's workflow names none, so all of its runs count."""
    pages = gh_pages(f"repos/{repo}/actions/workflows/{SPEC_WORKFLOW}/runs?created=%3E%3D{since}&per_page=100")
    runs = [run for page in pages for run in page["workflow_runs"]]
    return _runs_for(runs, pr["number"]) + [
        r for r in runs if r["display_title"] == "SDD spec-conformance review" and r["head_branch"] == pr["head"]["ref"]]


def spec_round_follows(reviews: list[dict], rounds: list[dict], has_write: Callable[[str], bool]) -> bool:
    """Whether a running spec-conformance review will still start a triage round. gh-aw refuses a review that was
    started by someone without write access, and after its round started, only cleanup is left."""
    return any(run["status"] != "completed"
               and (run["event"] == "workflow_dispatch" or (_is_person(run["actor"]) and has_write(_login(run["actor"]))))
               and not any(triage["created_at"] >= run["created_at"] for triage in rounds) for run in reviews)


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
         has_write: Callable[[str], bool], load_reviews: Callable[[], list[dict]]) -> tuple[str, str, str]:
    """Decide one pull request: (`skip` | `wait` | `dispatch` | `ask`, reason, actor). No I/O of its own."""
    reason = precheck(pr)
    if reason:
        return "skip", reason, ""
    if auto_continue.triage_on_request():
        return "skip", "review triage starts only on request (SDD_TRIAGE); add `sdd:re-triage`", ""
    since = latest_copilot_review(timeline)
    if not since:
        return "skip", "no Copilot code review", ""
    pending = untriaged_copilot_threads(load_threads())
    if not pending:
        return "skip", "no Copilot thread waits for triage", ""
    if round_started_since(timeline, since):
        return "skip", "a triage round already ran after the latest Copilot review; add `sdd:re-triage` for another", ""
    runs = load_runs()
    reason = dispatched_since(runs, int(pr["number"]), since)
    if reason:
        return "skip", reason, ""
    if spec_round_follows(load_reviews(), _runs_for(runs, int(pr["number"])), has_write):
        return "wait", (f"{pending} Copilot thread(s) wait for the running spec-conformance review; the triage round at "
                        "its end handles both"), ""
    for login in candidates(pr, timeline):
        if has_write(login):
            return "dispatch", f"{pending} Copilot thread(s) wait for triage; started for @{login}", login
    if asked_since(timeline, since):
        return "skip", "nobody with write access to act for; already asked for `sdd:re-triage`", ""
    return "ask", f"{pending} Copilot thread(s) wait for triage; nobody with write access to act for", ""


def dispatch_command(repo: str, ref: str, number: int, head_sha: str, actor: str, workflow: str = TRIAGE_WORKFLOW,
                     label: str = "sdd:re-triage") -> list[str]:
    # gh-aw reads item_number in aw_context as a string.
    context = {"item_type": "pull_request", "item_number": str(number), "repo": repo, "pr_head_sha": head_sha,
               "trigger_label": label, "actor": actor}
    return ["workflow", "run", workflow, "--repo", repo, "--ref", ref,
            "-f", f"item_number={number}", "-f", f"aw_context={json.dumps(context, separators=(',', ':'))}"]


def ask_comment(pending: int) -> str:
    return (
        f"{MARKER}\n"
        f"Copilot code review left {pending} thread(s) that review triage hasn't handled. GitHub doesn't start "
        "workflows for Copilot's reviews, so the triage sweep starts the triage on behalf of the person who "
        "requested the review, the author, or an assignee, but none of them has write access.\n\n"
        "**Maintainers:** add the `sdd:re-triage` label to start the triage."
    )


_read_deadline: float | None = None


@contextmanager
def read_deadline(seconds: float) -> Iterator[None]:
    """Bound every gh_text read in the block by one overall deadline, so optional reads can't outlast a job."""
    global _read_deadline
    previous = _read_deadline
    deadline = time.monotonic() + seconds
    _read_deadline = deadline if previous is None else min(previous, deadline)
    try:
        yield
    finally:
        _read_deadline = previous


def remaining_read_time(timeout: float | None = None) -> float | None:
    """The timeout for the next read: `timeout`, capped by any active read_deadline; expired raises."""
    if _read_deadline is None:
        return timeout
    left = _read_deadline - time.monotonic()
    if left <= 0:
        raise subprocess.TimeoutExpired("gh", 0)
    return left if timeout is None else min(timeout, left)


def gh_text(args: list[str], *, timeout: float | None = None) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True, encoding="utf-8",
                          timeout=remaining_read_time(timeout)).stdout


def gh_pages(path: str, *, timeout: float | None = None) -> list:
    return json.loads(gh_text(["api", "--paginate", "--slurp", path], timeout=timeout) or "[]")


def fetch_pr(repo: str, number: int | str) -> dict:
    return json.loads(gh_text(["api", f"repos/{repo}/pulls/{number}"]))


def publication_blocker(repo: str, pr: dict, snapshot: list[dict]) -> str:
    """The sweep lock excludes other sweeps, not pushes or event-triggered triage."""
    number = pr["number"]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if (any(run.get("status") != "completed" for run in snapshot)
            or any(run.get("status") != "completed" for run in _runs_for(fetch_recent_triage_runs(repo, now), number))):
        return "a review triage run is queued or active"
    live = fetch_pr(repo, number)
    if reason := precheck(live):
        return reason
    head = live["head"]
    if (live.get("number") != number or live.get("state") != "open" or head["repo"]["full_name"] != repo
            or not head.get("ref") or not head.get("sha")
            or any(head[key] != pr["head"].get(key) for key in ("ref", "sha"))):
        return "the pull request changed while checking triage"
    return ""


class HistoryIncomplete(ValueError):
    """Only fixed categories, never API payloads, belong in the gate diagnostic."""


def fetch_timeline(repo: str, number: int, *, timeout: float | None = None, verify: bool = False,
                   stats: dict | None = None) -> list[dict]:
    pages = gh_pages(f"repos/{repo}/issues/{number}/timeline?per_page=100", timeout=timeout)
    if verify:
        if not isinstance(pages, list) or not pages or any(
                not isinstance(page, list) or (not page and len(pages) > 1) for page in pages):
            raise HistoryIncomplete("missing timeline page")
        seen = set()
        for page in pages:
            for event in page:
                if (not isinstance(event, dict) or not isinstance(event.get("event"), str) or not event["event"]
                        or (event.get("id") is not None and type(event["id"]) not in (int, str))):
                    raise HistoryIncomplete("invalid timeline event")
                if event["event"] == "labeled" and not event.get("id"):
                    raise HistoryIncomplete("invalid label history")
                # Timeline entries come from several ID namespaces (and some have no ID).
                if event.get("id") is not None:
                    key = (event["event"], event["id"])
                    if key in seen:
                        raise HistoryIncomplete("repeated timeline event")
                    seen.add(key)
    events = [event for page in pages for event in page]
    if stats is not None:
        stats.update(pages=len(pages), events=len(events))
    return events


# --- Escalated threads that wait on a person ---------------------------------------

# Triage's escalation reply starts with this (review-triager.agent.md, step 6).
ESCALATION = re.compile(r"\s*🙋\s*\*\*Escalated")


def waiting_since(thread: dict, decides: Callable[[str], bool]) -> str:
    """When a thread last started to wait on a person, or "". A `human` finding waits, and so does an
    unanswered `triage: explain` in an escalated thread: a question isn't a decision."""
    state = finding_state(thread, decides)
    comments = thread["comments"]
    replies = [c for c in comments[1:] if is_triage_reply(c)]
    asked = (state.decision and state.decision.action == "explain"
             and any(_unmodified_reply(c) and ESCALATION.match(c["body"]) for c in replies))
    if state.state != "human" and not asked:
        return ""
    # An edit of the finding, a triage reply or a decision can invalidate a decision after triage's last reply.
    edited = [c.get("lastEditedAt") or "" for c in (comments[0], *replies, *filter(
        lambda c: DECISION.search(c["body"]), comments[1:]))]
    return max([c["createdAt"] for c in (comments[0], *replies)] + edited)


def replies_revision(comments: list[dict]) -> list:
    """Changes with every new, edited or hidden reply. The snapshot in sdd-review-triage.md records the same."""
    return [len(comments), sum(c.get("isMinimized") is True for c in comments),
            max(c.get("lastEditedAt") or "" for c in comments)]


def unchanged(guard: dict, thread: dict | None, state: FindingState | None) -> bool:
    """Whether a thread still is what the snapshot showed the agent: its finding, its replies, its resolution and its
    decision. A snapshot from an older copy of the workflow has no `replies`."""
    if (not thread or thread["comments"][0]["databaseId"] != guard["root"] or thread["isResolved"] != guard["resolved"]
            or root_revision(thread["comments"][0]) != guard.get("revision") or state.state != "follow"
            or guard.get("replies") not in (None, replies_revision(thread["comments"]))):
        return False
    decision = state.decision
    if guard.get("action") == "review":
        return not decision
    # No lock time decides which wording governs (FR-006).
    return bool(decision) and (decision.url, decision.action, decision.edited) == (
        guard.get("source"), guard.get("action", "apply"), guard.get("edited", ""))


def ended_while_quiet(output: Path) -> bool:
    """Whether gh-aw's post-result watchdog ended the agent. Its log lies next to the agent's output."""
    log = output.with_name("agent-stdio.log")
    return log.is_file() and bool(re.search(r"^\[copilot-harness\] .*post-result watchdog terminating",
                                            log.read_text(encoding="utf-8", errors="replace"), re.M))


def validate_live_decisions(repo: str, number: int, decides: Callable[[str], bool]) -> None:
    """Check the agent's output before publication, and take out what changed during the round. The finish job finds
    the annotation by its title and starts another round. That needs a new head or a changed thread, so rounds
    can't keep restarting each other."""
    guards = json.loads(os.environ.get("INLINE_GUARDS") or "[]")

    def publish(items: list[dict], again: bool) -> None:
        Path(os.environ["GH_AW_AGENT_OUTPUT"]).write_text(json.dumps({"items": items}), encoding="utf-8")
        if again:
            print("::notice title=Review triage continues::Another round handles what changed during this one.")

    pr = fetch_pr(repo, number)
    if pr["state"] != "open":
        print(f"PR #{number} is {pr['state']}: nothing is published.")
        return publish([], False)
    if (pr["head"]["repo"]["full_name"] != repo
            or LOCK_LABEL not in {label["name"] for label in pr["labels"]} or not guards):
        raise ValueError("Decisions require the original locked round on a same-repository PR.")
    if pr["draft"]:
        print(f"PR #{number} is a draft: nothing is published.")
        return publish([], False)
    if any((pr["head"]["sha"], quote(pr["head"]["ref"])) != (g["head"], g["branch"]) for g in guards):
        print(f"The branch moved from {guards[0]['head'][:7]} to {pr['head']['sha'][:7]}: nothing is published.")
        return publish([], True)
    _, threads = verified_review_history(repo, number, decides, head=pr["head"].get("sha") or "")
    live = {t["id"]: (t, finding_state(t, decides)) for t in threads}
    changed = [g for g in guards if not unchanged(g, *live.get(g["thread"], (None, None)))]
    url = f"{os.environ.get('GITHUB_SERVER_URL') or 'https://github.com'}/{repo}/pull/{number}"
    items = json.loads(Path(os.environ["GH_AW_AGENT_OUTPUT"]).read_text(encoding="utf-8"))["items"]
    items = triage_decisions.use_replied_threads(guards, items)
    kept, items = triage_decisions.leave_out(guards, changed, items, url)
    triage_decisions.check_inline_outputs(kept, items, url=url,
                                          ended=ended_while_quiet(Path(os.environ["GH_AW_AGENT_OUTPUT"])))
    left = [g["thread"] for g in guards if g not in kept]
    print(f"Left out {len(left)} of {len(guards)} thread(s): {len(changed)} changed during the round.")
    publish(items, any(tid in live and live[tid][1].state == "follow" for tid in left))


def review_thread_counts(threads: list[dict], decides: Callable[[str], bool]) -> tuple[int, list[str]]:
    """SDD gates' counts: (threads that block the merge, IDs of the escalated ones, which wait on a person).
    Every open thread blocks, and so does a resolved one that finding_state doesn't count as handled."""
    blocking = [t for t in threads if finding_state(t, decides).state != "handled" or not t["isResolved"]]
    return len(blocking), sorted(t["id"] for t in blocking if waiting_since(t, decides))


def finding_actions(threads: list[dict], decides: Callable[[str], bool]) -> list[str]:
    """One line per finding that waits on a person: a link to the finding and the one action that clears it. A
    legacy decision no reply links asks for a fresh decision through the same path, never a replay (FR-008)."""
    lines = []
    for thread in threads:
        if not waiting_since(thread, decides):
            continue
        state = finding_state(thread, decides)
        why = f" ({state.reason})" if state.reason else ""
        resolved = ", already resolved on GitHub" if thread["isResolved"] else ""
        lines.append((int(state.entry[1:]), f"- [{state.entry}]({thread['comments'][0]['url']}) · needs a human"
                      f"{why}{resolved}: reply `triage: <decision>` in the thread."))
    for thread in threads:
        state = finding_state(thread, decides)
        # A verified outcome is posted but its thread is still open: a maintainer resolves it. Triage never
        # repeats the reply and nothing closes it automatically; gates keeps counting it until then.
        if state.state == "handled" and state.receipt and not thread["isResolved"]:
            lines.append((int(state.entry[1:]), f"- [{state.entry}]({thread['comments'][0]['url']}) · outcome posted "
                          f"([reply]({state.receipt['url']})): resolve the thread; triage won't repeat the reply."))
    return [line for _, line in sorted(lines)]


def triage_precheck(repo: str, number: int, decides: Callable[[str], bool]) -> tuple[bool, str]:
    """The triage pre-check: (whether to start an agent round, why). A finding needs triage when it has no triage
    reply yet, or when a decision waits to be carried out (`finding_state` "follow"). An approval only carries the
    `triage:` replies submitted with it, so then only pending decisions count. An incomplete read raises."""
    pr = json.loads(gh_text(["api", f"repos/{repo}/pulls/{number}"]))
    if not isinstance(pr, dict) or pr.get("state") not in ("open", "closed"):
        raise HistoryIncomplete("review data unavailable or invalid")
    if pr["state"] != "open" or pr.get("draft"):
        return False, f"PR #{number} is {'a draft' if pr.get('draft') else pr['state']}."
    head = ((pr.get("head") or {}).get("repo") or {}).get("full_name")
    if head != repo:
        return False, f"PR #{number} comes from a fork; agents don't run on fork pull requests."
    event = os.environ.get("GITHUB_EVENT_NAME", "")
    payload = {}
    if event == "pull_request_review":
        try:
            payload = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
        except (KeyError, OSError, ValueError) as err:
            raise HistoryIncomplete("review data unavailable or invalid") from err
    decisions_only = ((payload.get("review") or {}).get("state") or "").lower() == "approved"
    _, threads = verified_review_history(repo, number, decides, head=(pr.get("head") or {}).get("sha") or "")
    pending = [state.entry for state in (finding_state(t, decides) for t in threads)
               if state.state == "follow" and (state.decision or not decisions_only)]
    return bool(pending), f"{len(pending)} thread(s) on PR #{number} need triage."


def copilot_review_run(run: dict) -> bool:
    return run.get("event") == "pull_request_review" and _login(run.get("actor")) in COPILOT_REVIEWERS


def refresh_gates(repo: str, pr: dict, dry_run: bool, since: str = "", outstanding: bool = False) -> None:
    """Refresh stale gates once, using the run-selection policy of triage's finish job: the merge box counts only
    the newest run of each event, also after a rerun of an older one. With `since` (from gates_refresh_point), only
    rerun a run whose latest attempt started before it: a rerun moves `run_started_at`, so each run is repeated at
    most once per change. When the rerun passes, it reruns the other event's red run itself.
    While a change request is `outstanding`, a pass is stale too, but only the newest run decides the check.
    The list can lag behind an overlapping sweep's rerun, so the chosen run is read again on its own."""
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
    def candidate(run: dict) -> bool:
        return (run.get("conclusion") in ("failure", "cancelled", *(["success"] if outstanding else []))
                and (not since or (run.get("run_started_at") or since) < since))

    # GitHub holds the runs of Copilot's own reviews or gives them no job, so they don't hide another run.
    # Two runs can start in the same second, so the ID decides then.
    newest = {"" if outstanding else run["event"]: run
              for run in sorted(runs, key=lambda run: (run.get("created_at", ""), run.get("id", 0)))
              if run.get("event") in ("pull_request", "pull_request_review") and not copilot_review_run(run)
              and (not run.get("pull_requests") or any(link.get("number") == number for link in run["pull_requests"]))}
    rerun = max(filter(candidate, newest.values()), key=lambda run: run["event"], default=None)
    if since and not rerun:
        return
    # Both actions share the PR's cancel-in-progress group, including with runs on a newer head.
    current = gh_text(["api", f"repos/{repo}/pulls/{number}", "--jq", ".head.sha"]).strip()
    if not current or current != head_sha:
        print(f"PR #{number}: couldn't confirm the head is still {head_sha[:7]}; deferring SDD gates refresh.")
        return
    if since:
        latest = json.loads(gh_text(["api", f"repos/{repo}/actions/runs/{rerun['id']}"]))
        if latest.get("status") != "completed" or not candidate(latest):
            print(f"PR #{number}: SDD gates run {rerun['id']} already ran again; deferring refresh.")
            return
    if rerun:
        print(f"PR #{number}: rerunning SDD gates run {rerun['id']} for the merge box.")
        run_gh(["run", "rerun", str(rerun["id"]), "--repo", repo], dry_run)
    else:
        print(f"PR #{number}: no PR run to rerun; dispatching SDD gates.")
        run_gh(["workflow", "run", "sdd-gates.yml", "--repo", repo, "--ref", pr["head"]["ref"],
                "-f", f"pr={number}"], dry_run)


def _review_query(query: str, args: list[str], after: str | None) -> dict:
    command = ["api", "graphql", "-f", f"query={query}", *args]
    if after:
        command += ["-f", f"after={after}"]
    response = json.loads(gh_text(command))
    if response.get("errors"):
        raise HistoryIncomplete("partial review history response")
    return response["data"]


def _review_nodes(first: dict, next_page: Callable[[str], dict], *, verify: bool) -> Iterator[dict]:
    page = first
    cursors = set()
    while True:
        nodes, info = page["nodes"], page["pageInfo"]
        if not isinstance(nodes, list) or not isinstance(info["hasNextPage"], bool):
            raise HistoryIncomplete("invalid review history page")
        if not nodes and (cursors or info["hasNextPage"]):
            raise HistoryIncomplete("missing review history page")
        cursor = info.get("endCursor")
        if verify and cursor in cursors:
            raise HistoryIncomplete("repeated review history cursor")
        yield from nodes
        if not info["hasNextPage"]:
            return
        if not isinstance(cursor, str) or not cursor or cursor in cursors:
            raise HistoryIncomplete("review history cursor did not advance")
        cursors.add(cursor)
        page = next_page(cursor)


def _pr_nodes(repo: str, number: int, query: str, field: str, head: str | None) -> Iterator[dict]:
    owner, name = repo.split("/", 1)
    args = ["-f", f"owner={owner}", "-f", f"name={name}", "-F", f"pr={number}"]

    def load(after):
        pr = _review_query(query, args, after)["repository"]["pullRequest"]
        if head and pr["headRefOid"] != head:
            raise HistoryIncomplete("PR head changed")
        return pr[field]

    return _review_nodes(load(None), load, verify=bool(head))


def _ordered_time(value: str, previous: str) -> str:
    # Compare the same UTC second in REST, GraphQL and the existing decision policy.
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(Z|[+-]\d\d:\d\d)", value):
        raise HistoryIncomplete("invalid review history time")
    stamp = datetime.strptime(value, "%Y-%m-%dT%H:%M:%S%z").astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if stamp < previous:
        raise HistoryIncomplete("review history out of order")
    return stamp


def fetch_threads(repo: str, number: int, *, head: str | None = None) -> list[dict]:
    threads = []
    thread_ids, comment_ids = set(), set()
    for node in _pr_nodes(repo, number, THREADS_QUERY, "reviewThreads", head):
        tid = node["id"]
        if head:
            if (not re.fullmatch(r"[A-Za-z0-9_+/=-]+", tid) or tid in thread_ids
                    or not isinstance(node["isResolved"], bool)):
                raise HistoryIncomplete("invalid review thread")
            thread_ids.add(tid)

        def load(after):
            return _review_query(COMMENTS_QUERY, ["-f", f"id={tid}"], after)["node"]["comments"]

        comments = []
        previous = ""
        for comment in _review_nodes(node["comments"], load, verify=bool(head)):
            # GitHub serializes fullDatabaseId (BigInt) as a decimal string.
            if isinstance(comment.get("databaseId"), str):
                comment["databaseId"] = int(comment["databaseId"])
            if head:
                cid = comment["databaseId"]
                if (type(cid) is not int or cid <= 0 or cid in comment_ids or not isinstance(comment["body"], str)
                        or not isinstance(comment.get("url"), str) or not comment["url"]):
                    raise HistoryIncomplete("invalid review comment")
                comment_ids.add(cid)
                previous = comment["createdAt"] = _ordered_time(comment["createdAt"], previous)
            comments.append(comment)
        if head and not comments:
            raise HistoryIncomplete("missing review comments")
        threads.append(dict(node, comments=comments))
    return threads


def _review_head(repo: str, number: int) -> str:
    return gh_text(["api", f"repos/{repo}/pulls/{number}", "--jq", ".head.sha"]).strip()


def _revision(value: str | None) -> str:
    return value if isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) else "unknown"


def _reader_revision(reader: str) -> str:
    if reader != "sweep":
        return _revision(os.environ.get("HARNESS_SHA"))
    # The sweep checks out the default branch, not necessarily the triggering SHA.
    try:
        return _revision(subprocess.run(["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parent,
                                        check=True, capture_output=True, text=True).stdout.strip())
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def verified_review_history(repo: str, number: int, decides: Callable[[str], bool], *,
                            head: str | None = None, reader: str = "",
                            report: dict | None = None) -> tuple[list[dict], list[dict]]:
    """Bind the read to the selected PR head. Gates has no prior selection.

    A caller that passes `report` fills in and prints that one "Review history" line itself, after its own reads."""
    reader = reader or ("gates" if "--count-review-threads" in sys.argv else "publish" if "--verify-decisions" in sys.argv else "precheck" if "--precheck" in sys.argv
              else "sweep")
    own = report is None
    fresh = {"reader": reader, "revision": _reader_revision(reader), "head": "unknown",
             "started": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
             "timeline": "unknown", "labels": "removed", "coverage": "incomplete", "reason": ""}
    if own:
        report = fresh
    else:
        for key, value in fresh.items():
            report.setdefault(key, value)
    try:
        report["head"] = _revision(_review_head(repo, number) if head is None else head)
        result = _read_review_history(repo, number, decides, report)
        report["coverage"] = "complete"
        return result
    except HistoryIncomplete as err:
        report["reason"] = str(err)
        raise
    except (PermissionUnavailable, subprocess.SubprocessError, OSError, ValueError, KeyError,
            TypeError, AttributeError, OverflowError) as err:
        report["reason"] = "permission unavailable" if isinstance(err, PermissionUnavailable) else "review data unavailable or invalid"
        raise HistoryIncomplete(report["reason"]) from err
    finally:
        if own:
            report["finished"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            print("Review history: " + json.dumps(report))


def verify_review_roots(repo: str, number: int, threads: list[dict]) -> None:
    """Bind every finding to the requested PR and its actual root comment before trusting links."""
    server = (os.environ.get("GITHUB_SERVER_URL") or "https://github.com").rstrip("/")
    for thread in threads:
        root = (thread.get("comments") or [{}])[0]
        if not isinstance(root.get("url"), str) or not re.fullmatch(
                re.escape(f"{server}/{repo}/pull/{number}#discussion_r{root.get('databaseId')}"), root["url"],
                re.IGNORECASE):
            raise HistoryIncomplete("review thread outside this pull request")


def _read_review_history(repo: str, number: int, decides: Callable[[str], bool],
                         report: dict) -> tuple[list[dict], list[dict]]:
    """Read one stable observation. Label events never attribute a decision, so no lock history is read."""
    head = report["head"]
    if head == "unknown":
        raise HistoryIncomplete("missing PR head")
    stats = {}
    timeline = fetch_timeline(repo, number, verify=True, stats=stats)
    report["timeline"] = stats
    threads = fetch_threads(repo, number, head=head)
    verify_review_roots(repo, number, threads)
    for thread in threads:
        # Establish every finding's authority inside the observation, so no reader reports an unread one as clean.
        finding_state(thread, decides)
    if _review_head(repo, number) != head:
        raise HistoryIncomplete("PR head changed")
    return timeline, threads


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


def decision_checker(repo: str) -> Callable[[str], bool]:
    """Only unblocked writers can decide; an unknown permission is not a denial."""
    writer = permission_checker(repo)
    blocked = {u.lower().removesuffix("[bot]") for u in re.split(r"[\s,]+", os.environ.get("BLOCKED_USERS", "")) if u}

    def has_write(login: str) -> bool:
        return login.lower().removesuffix("[bot]") not in blocked and writer(login)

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


def history_error(err: HistoryIncomplete | PermissionUnavailable) -> str:
    reason = str(err) if isinstance(err, HistoryIncomplete) else "repository permission unavailable"
    return (f"Review history incomplete: {reason}. "
            "Check timeline, review and permission access and refresh the check on a stable PR head.")


def main() -> int:
    try:
        return _main()
    except (HistoryIncomplete, PermissionUnavailable) as err:
        print(f"::error::{history_error(err)}")
        return 1
    except ValueError as err:
        if "--verify-decisions" in sys.argv:
            reason = str(err) if isinstance(err, triage_decisions.RoundStopped) else (
                f"{triage_decisions.quoted(str(err))} Add `sdd:re-triage` to try again.")
            # The finish job finds this annotation by its title. `%` starts an escape in workflow commands.
            print(f"::error title=Review triage stopped::{reason.replace('%', '%25')}")
        raise


def sweep_pr(repo: str, pr: dict, has_write: Callable[[str], bool], dry_run: bool) -> tuple[list[str], bool]:
    """Sweep one pull request: (its summary rows, whether its review history was unreadable)."""
    continue_on = auto_continue.enabled(os.environ.get("SDD_AUTO_CONTINUE"))
    relay_token = os.environ.get("RELAY_TOKEN", "")
    rows = []
    number = int(pr["number"])
    released = release_stale_lock(repo, pr, dry_run)
    action, reason, actor = "skip", precheck(pr), ""
    awaited = False
    if not reason:
        try:
            timeline, threads = verified_review_history(repo, number, has_write, head=pr["head"].get("sha") or "")
            awaited = any([waiting_since(t, has_write) for t in threads])
            # A spec review can still be queued regardless of its age.
            action, reason, actor = plan(pr, timeline, lambda: threads, lambda: fetch_triage_runs(repo), has_write,
                                         lambda: spec_runs(repo, pr, pr["created_at"]))
        except (HistoryIncomplete, PermissionUnavailable) as err:
            reason = history_error(err)
            print(f"::error::PR #{number}: {reason}")
            rows.append(f"| #{number} | blocked | {reason} |")
            return rows, True
        try:
            # SDD gates depends on Copilot's reviews and on the lock label, but their own events can't start it.
            since, outstanding = gates_refresh_point(timeline)
            since = max(since, released)
            if since:
                refresh_gates(repo, pr, dry_run, since, outstanding)
        except (subprocess.CalledProcessError, json.JSONDecodeError) as err:
            # Triage dispatch below doesn't depend on it.
            print(f"::warning::PR #{number}: couldn't rerun SDD gates: "
                  f"{(getattr(err, 'stderr', None) or '').strip() or err}")
    snapshot = []
    known_ids: set[int] = set()
    if action == "dispatch":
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
        if not blocker and snapshot:
            # A newly visible dispatch may already cover this review.
            blocker = dispatched_since(snapshot, number, latest_copilot_review(timeline))
        if blocker:
            print(f"PR #{number}: skip: {blocker}.")
            rows.append(f"| #{number} | skip | {blocker} |")
            return rows, False
    print(f"PR #{number}: {action}: {reason}.")
    if action == "dispatch":
        run_gh(dispatch_command(repo, ref, number, pr["head"]["sha"], actor), dry_run)
        # Hold this pull request's slot until the run is listed: the next queued sweep job for it reads
        # the same list and would otherwise start triage again (#99 got two runs 9 seconds apart).
        if not dry_run and not wait_until_dispatched(lambda: fetch_dispatched_triage_runs(repo, since),
                                                     number, since, known_ids, time.sleep):
            print(f"::warning::PR #{number}: the dispatched triage run wasn't listed within "
                  f"{DISPATCH_VISIBLE_SECONDS} seconds; a sweep right after this one may start it again.")
    elif action == "ask":
        body = ask_comment(untriaged_copilot_threads(threads))
        run_gh(["pr", "comment", str(number), "--repo", repo, "--body", body], dry_run)
    rows.append(f"| #{number} | {action} | {reason} |")
    if continue_on and ((pr.get("head") or {}).get("ref") or "").startswith("copilot/"):
        # Give triage priority; a queued run may not have taken the label lock yet.
        done = "skip"
        try:
            if action == "dispatch":
                why = "review triage was dispatched in this sweep"
            elif action == "wait":
                why = "review triage follows the running spec-conformance review"
            elif awaited:
                why = "an escalated review thread waits for a human decision"
            elif not (why := auto_continue.pr_skip_reason(repo, pr)):
                now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                runs = _runs_for(fetch_recent_triage_runs(repo, now), number)
                if any(run.get("status") != "completed" for run in runs):
                    why = "a review triage run is queued or active"
                else:
                    done, why = auto_continue.check_pr(
                        repo, pr, auto_continue.write_checker(repo, os.environ.get("BLOCKED_USERS", ""), strict=True),
                        relay_token, dry_run)
                    if done == "stop" and auto_continue.CONTINUES_MARK in (pr.get("body") or ""):
                        # The status block still says the next session starts by itself: rerun SDD
                        # gates, whose status refresh shows the stop.
                        refresh_gates(repo, pr, dry_run)
        except (subprocess.CalledProcessError, json.JSONDecodeError, KeyError, ValueError) as err:
            done, why = "skip", f"couldn't check: {(getattr(err, 'stderr', None) or '').strip() or err}"
            print(f"::warning::PR #{number}: automatic continuation {why}")
        print(f"PR #{number}: continue: {done}: {why}.")
        rows.append(f"| #{number} | continue: {done} | {why} |")
    return rows, False


def _main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    repo = os.environ["GITHUB_REPOSITORY"]
    raw_pr = os.environ.get("PR", "")
    only = raw_pr.strip().removeprefix("#").lstrip("0")
    if raw_pr and not re.fullmatch(r"[1-9][0-9]*", only):
        print("::error::PR must be a positive pull request number.")
        return 1
    if "--wait-review" in sys.argv[1:]:
        if not only:
            print("::error::--wait-review needs PR.")
            return 1
        timeout = min(int(os.environ.get("WAIT_SECONDS") or WAIT_SECONDS), WAIT_SECONDS)
        deadline = time.monotonic() + timeout
        try:
            floor = run_created(repo, os.environ.get("GITHUB_RUN_ID", ""), timeout=timeout)
            landed = wait_for_review(
                lambda remaining: fetch_timeline(repo, int(only), timeout=remaining),
                time.sleep, deadline - time.monotonic(), not_before=floor,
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
    dry_run = os.environ.get("DRY_RUN", "") in ("1", "true")
    has_write = decision_checker(repo)

    if "--verify-decisions" in sys.argv:
        validate_live_decisions(repo, int(only), has_write)
        return 0

    if "--precheck" in sys.argv[1:]:
        if not only:
            write_output("needs_triage=false")
            print("No pull request number.")
            return 0
        needs, reason = triage_precheck(repo, int(only), has_write)
        print(reason)
        write_output(f"needs_triage={str(needs).lower()}")
        return 0

    if "--count-review-threads" in sys.argv[1:]:
        # SDD gates: unresolved threads, and the escalated ones that wait on a person. Reads every page of
        # threads and comments, so a plain reply after an escalation doesn't hide it.
        if not only:
            print("::error::--count-review-threads needs PR.")
            return 1
        _, checked = verified_review_history(repo, int(only), has_write)
        unresolved, escalated = review_thread_counts(checked, has_write)
        write_output(f"untriaged={untriaged_copilot_threads(checked)}")
        write_output(f"unresolved={unresolved}")
        write_output(f"escalated={len(escalated)}")
        write_output(f"escalated_ids={','.join(escalated)}")
        if (summary := os.environ.get("GITHUB_STEP_SUMMARY")) and (actions := finding_actions(checked, has_write)):
            with open(summary, "a", encoding="utf-8") as fh:
                fh.write("### Review findings that need a person\n\n" + "\n".join(actions) + "\n")
        return 0
    if not only or raw_pr != only:
        # The workflow's concurrency group uses the number as given.
        print("::error::The sweep needs PR as a plain pull request number.")
        return 1
    rows, failed = sweep_pr(repo, fetch_pr(repo, only), has_write, dry_run)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("### Triage sweep\n\n| PR | Result | Why |\n| --- | --- | --- |\n" + "\n".join(rows) + "\n")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
