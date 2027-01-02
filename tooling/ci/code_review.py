#!/usr/bin/env python3
"""Which review a pull request needs next: the one place that decides and starts it.

    code_review.py next --number <PR>

SDD gates asks `due` on every run and starts the triage sweep when something is
due, or a wait while a Copilot session still runs. The sweep then runs `next`,
which starts a spec-conformance review, requests a Copilot code review, and
removes a stale `sdd:spec-changes-requested`. At most LIMIT automatic reviews of
each kind follow each time the pull request becomes ready; then a person decides.

A Copilot review covers the head when nothing reviewable changed since: the
head's tree equals the clean merge of the reviewed commit and the merge base,
except for bookkeeping in the pull request's own feature ledger. Anything that
can't be read or compared means that a review is required. The requirement ends
once LIMIT reviews completed since the pull request last became ready, whoever
requested them: GitHub attributes the ruleset's request to a person too.

While Copilot's change request is outstanding, a request follows only after the
head provably repaired something since the reviewed commit. An automatic review
that failed with an error isn't requested again for the same head. It needs
GH_TOKEN, GITHUB_REPOSITORY, DEFAULT_BRANCH and the full Git history with file
contents.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auto_continue  # noqa: E402  (tooling/ci, next to this script)
import notify  # noqa: E402
import triage_sweep as sweep  # noqa: E402

SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
# Copilot posts its failures as ordinary COMMENTED reviews.
REVIEW_ERROR = re.compile(r"^\W*copilot encountered an error and was unable to review", re.I | re.M)
LEDGER = re.compile(r"specs/[0-9]+-[^/]+/gates\.md")
BOOKKEEPING = frozenset({"clarify_rounds", "analyze_passes", "converge_passes", "converge_gap_passes",
                         "review_rounds", "updated"})
# Only this form: date.fromisoformat also accepts 20261203 and 2026-W49-4.
UPDATED = re.compile(r"updated: (\d{4}-\d{2}-\d{2})", re.ASCII)
FRONT_MATTER = re.compile(r"---\n(.*?)\n---\n(.*)", re.DOTALL)
# HISTORY_ENTRY_RE of gates.py, copied: the checked-out gates.py is the pull request's own.
HISTORY_ENTRY = re.compile(r"- \d{4}-\d{2}-\d{2} — (.+)")
CHANGES_REQUESTED = ("a Copilot review requests changes; it blocks until Copilot approves or a person dismisses "
                     "it")
SHOWN_PATHS = 10
LIMIT = 2
SPEC_WORKFLOW = sweep.SPEC_WORKFLOW
SPEC_LABEL = "sdd:spec-changes-requested"
SPEC_REQUEST = "sdd:re-review"
SPEC_FOOTER = re.compile(r"workflow_id:\s*sdd-spec-review[\s,]")
SPEC_CHANGES = re.compile(r"(?:^|\n)\W*Verdict\W+Changes requested", re.I)
SPEC_ENDED = ("Both automatic spec-conformance reviews are used, and code changed since the last one requested changes. "
              f"Add `{SPEC_REQUEST}` for another review, or check these changes yourself before merging")
SPEC_FAILED = f"The automatic spec-conformance review ended without a result. Add `{SPEC_REQUEST}` to start it again"
SPEC_NOBODY = ("A spec-conformance review is due, but nobody it could start for has write access. "
               f"Add `{SPEC_REQUEST}` to start it")
COPILOT_ENDED = ("`SDD gates` still needs a Copilot review, and no automatic one follows. Re-request one from Copilot under "
                 "**Reviewers**, or dismiss Copilot's change request if there is one")
REVIEWER = "users/copilot-pull-request-reviewer%5Bbot%5D"
# The REST API can't request a review from a bot.
REQUEST = """mutation($pullRequest: ID!, $bots: [ID!]!) {
  requestReviews(input: {pullRequestId: $pullRequest, botIds: $bots, union: true}) { pullRequest { id } }
}"""


class Ineligible(ValueError):
    """A request that must not be made, or evidence that can't be read."""


# What reading or acting on a pull request can raise.
UNREADABLE = (subprocess.SubprocessError, sweep.PermissionUnavailable, KeyError, ValueError)


def _rows(items: object) -> list[dict]:
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise Ineligible("Incomplete GitHub evidence")
    return items


class GitHub:
    """Complete GitHub reads within one deadline. `gh` runs the CLI."""

    def __init__(self, repo: str, gh: Callable[..., str], *, timeout: float = 120):
        self.repo = repo
        self.gh = gh
        self.deadline = time.monotonic() + timeout

    def request(self, args: list[str]):
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise Ineligible("GitHub deadline reached")
        try:
            return json.loads(self.gh(["api", *args], timeout=min(20, remaining)))
        except (subprocess.SubprocessError, OSError):
            raise Ineligible("GitHub evidence unavailable") from None
        except (json.JSONDecodeError, RecursionError):
            raise Ineligible("Invalid GitHub response") from None

    def pages(self, path: str) -> list[dict]:
        separator = "&" if "?" in path else "?"
        pages = self.request(["--paginate", "--slurp", f"repos/{self.repo}/{path}{separator}per_page=100"])
        if not isinstance(pages, list) or not pages:
            raise Ineligible("Missing GitHub pages")
        return [item for page in pages for item in _rows(page)]

    def graphql(self, query: str, **variables) -> dict:
        args = ["graphql", "-f", f"query={query}"]
        for key, value in variables.items():
            args.extend(["-F" if isinstance(value, int) else "-f", f"{key}={value}"])
        result = self.request(args)
        if not isinstance(result, dict) or result.get("errors") or not isinstance(result.get("data"), dict):
            raise Ineligible("Incomplete GraphQL response")
        return result["data"]


@dataclass(frozen=True)
class Coverage:
    reviewed: str
    reason: str

    @property
    def covered(self) -> bool:
        return not self.reason


def _copilot(review: dict) -> bool:
    return ((review.get("user") or {}).get("login") in sweep.COPILOT_REVIEWERS and review["user"].get("type") == "Bot"
            and bool(review.get("submitted_at")))


def completed_reviews(reviews: list[dict]) -> list[dict]:
    """The reviews that Copilot completed and nobody dismissed, oldest first."""
    return sorted((r for r in reviews
                   if _copilot(r) and r.get("state") in ("COMMENTED", "APPROVED", "CHANGES_REQUESTED")
                   and not REVIEW_ERROR.search(r.get("body") or "")
                   and SHA.fullmatch(r.get("commit_id") or "")), key=lambda r: r["submitted_at"])


def requirement_ended(reviews: list[dict], events: list[dict]) -> bool:
    """Whether LIMIT reviews completed since the pull request last became ready. Reviews from before its latest
    return to draft never count. One that opened as ready has neither event, so all its reviews count; an empty
    history is no evidence, so the requirement stays."""
    since = max(notify.ready_since({}, events), notify.latest(events, lambda e: e.get("event") == "convert_to_draft"))
    return bool(events) and sum(r["submitted_at"] >= since for r in completed_reviews(reviews)) >= LIMIT


def change_request(reviews: list[dict]) -> dict | None:
    """Copilot's latest decision if it requests changes: only its approval or a dismissal supersedes that."""
    decisions = [r for r in reviews if _copilot(r) and r.get("state") in ("APPROVED", "CHANGES_REQUESTED")]
    latest = max(decisions, key=lambda r: r["submitted_at"], default=None)
    return latest if latest is not None and latest["state"] == "CHANGES_REQUESTED" else None


def changes_requested(reviews: list[dict]) -> bool:
    return change_request(reviews) is not None


def _git(*args: str) -> str:
    """Exact output: no newline translation, and undecodable content is an error."""
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout.decode("utf-8")


def _dated(field: str) -> bool:
    """Whether a ledger's `updated` field holds a real ISO date: nothing else validates it, so other text would
    pass unreviewed."""
    value = UPDATED.fullmatch(field)
    try:
        return bool(value and date.fromisoformat(value[1]))
    except ValueError:
        return False


def bookkeeping_only(old: str, new: str) -> bool:
    """Whether a ledger changed only its counters, its date and appended History entries."""
    before, after = FRONT_MATTER.fullmatch(old), FRONT_MATTER.fullmatch(new)
    if not before or not after:
        return False
    fields, changed = before[1].splitlines(), after[1].splitlines()
    if len(fields) != len(changed):
        return False
    for was, now in zip(fields, changed):
        key = was.partition(":")[0]
        if was != now and (key != now.partition(":")[0] or key not in BOOKKEEPING):
            return False
        if was != now and key == "updated" and not (_dated(was) and _dated(now)):
            return False
    body, added = before[2], after[2][len(before[2]):]
    if not after[2].startswith(body):
        return False
    return not added or (body.rpartition("\n## ")[2].startswith("History\n") and body.endswith("\n")
                         and all(HISTORY_ENTRY.fullmatch(line) for line in added.splitlines()))


def _material_changes(reviewed: str, base: str, head: str) -> list[str]:
    """The paths that changed since the review, other than through the base branch."""
    _git("merge-base", "--is-ancestor", reviewed, head)
    fork = _git("merge-base", base, head).strip()
    # Exits non-zero on a conflict: its resolution in the head was never reviewed.
    expected = _git("merge-tree", "--write-tree", reviewed, fork).strip()
    raw = _git("diff-tree", "-r", "-z", "--raw", "--no-renames", expected, f"{head}^{{tree}}").split("\0")[:-1]
    changes = list(zip(raw[::2], raw[1::2]))
    if len(changes) == 1:
        (meta, path), = changes
        old_mode, mode, old, new, status = meta.removeprefix(":").split(" ")
        if status == "M" and old_mode == mode and LEDGER.fullmatch(path):
            own = {"/".join(p.split("/")[:2]) for p in
                   _git("diff-tree", "-r", "-z", "--name-only", "--no-renames", fork, head).split("\0")
                   if p.startswith("specs/") and p.count("/") > 1}
            if own == {path.rpartition("/")[0]} and bookkeeping_only(_git("cat-file", "blob", old),
                                                                     _git("cat-file", "blob", new)):
                return []
    return [path for _, path in changes]


def coverage(reviews: list[dict], base: str, head: str) -> Coverage:
    """Whether the latest completed comment or approval covers `head`; `base` is the fetched base tip."""
    review = next((r for r in reversed(completed_reviews(reviews)) if r["state"] != "CHANGES_REQUESTED"), None)
    if changes_requested(reviews):
        return Coverage(review["commit_id"] if review else "", CHANGES_REQUESTED)
    if review is None:
        return Coverage("", "no completed Copilot review")
    reviewed = review["commit_id"]
    since = f"the last completed review covers `{reviewed[:7]}`, and "
    try:
        changed = _material_changes(reviewed, base, head)
    except (subprocess.CalledProcessError, OSError, ValueError):
        return Coverage(reviewed, since + "the changes since can't be compared (a merge conflict or a missing or "
                        "unreachable commit)")
    if not changed:
        return Coverage(reviewed, "")
    shown = ", ".join(f"`{re.sub(r'[^ -_a-~]', '?', path)}`" for path in changed[:SHOWN_PATHS])
    more = f" and {len(changed) - SHOWN_PATHS} more" if len(changed) > SHOWN_PATHS else ""
    return Coverage(reviewed, f"{since}{shown}{more} changed since")


def base_ref(branch: str) -> str:
    """The fetched tip of the pull request's base branch."""
    return f"refs/remotes/origin/{branch}"


def pending(pr: dict, timeline: list[dict]) -> bool:
    """Whether either GitHub source shows an outstanding Copilot review request."""
    return bool(sweep.review_pending(timeline)) or any(r["login"] in sweep.COPILOT_REVIEWERS
                                                       for r in pr["requested_reviewers"])


def changed_since(reviewed: str, base: str, head: str) -> bool:
    """Whether `head` changed anything reviewable since `reviewed`. A comparison that fails counts as a change."""
    try:
        return bool(_material_changes(reviewed, base, head))
    except (subprocess.CalledProcessError, OSError, ValueError):
        return True


def repaired(reviewed: str | None, base: str, head: str) -> bool:
    """Whether `head` provably changed something reviewable since the change request on `reviewed`. Unlike
    coverage and a triage round, a comparison that fails proves nothing."""
    if not SHA.fullmatch(reviewed or ""):
        return False
    try:
        return bool(_material_changes(reviewed, base, head))
    except (subprocess.CalledProcessError, OSError, ValueError):
        return False


def attempted(reviews: list[dict], timeline: list[dict], head: str) -> bool:
    """Whether an automatic request already led to a failed review of `head`. A repeated delivery would only repeat
    it; a person can still request another review."""
    requests = sorted((e.get("created_at") or "", (e.get("actor") or {}).get("login") or "") for e in timeline
                      if e.get("event") == "review_requested"
                      and (e.get("requested_reviewer") or {}).get("login") in sweep.COPILOT_REVIEWERS)
    failed = [r["submitted_at"] for r in reviews if _copilot(r) and r.get("commit_id") == head
              and r.get("state") != "DISMISSED" and REVIEW_ERROR.search(r.get("body") or "")]
    return any([by for asked, by in requests if asked <= at][-1:] == [notify.NOTIFIER] for at in failed)


def evaluate(api: GitHub, number: int) -> tuple[str, dict]:
    """The outcome for the live pull request, or "request" when a request may follow."""
    pr = api.request([f"repos/{api.repo}/pulls/{number}"])
    timeline = api.pages(f"issues/{number}/timeline")
    head, base = pr["head"]["sha"], base_ref(pr["base"]["ref"])
    if pr["state"] != "open":
        raise Ineligible("the pull request isn't open")
    if pr["draft"]:
        return "draft", pr
    if pending(pr, timeline):
        return "pending", pr
    reviews = api.pages(f"pulls/{number}/reviews")
    if coverage(reviews, base, head).covered:
        return "covered", pr
    outstanding = change_request(reviews)
    if outstanding is not None and not repaired(outstanding.get("commit_id"), base, head):
        return "blocked", pr
    if requirement_ended(reviews, timeline):
        return "ended", pr
    if attempted(reviews, timeline, head):
        return "attempted", pr
    return "request", pr


def request(api: GitHub, number: int) -> str:
    """Request one review if the live head needs it. Returns the outcome; raises Ineligible when no request was
    made or confirmed. Never retry after that: the request may have arrived."""
    outcome, pr = evaluate(api, number)
    if outcome != "request":
        return outcome
    # Read everything again right before writing: another requester or a review may have acted since.
    fresh, live = evaluate(api, number)
    if live["head"]["sha"] != pr["head"]["sha"]:
        raise Ineligible("the pull request changed while checking; SDD gates checks its new state")
    if fresh != "request":
        return fresh
    result = api.graphql(REQUEST, pullRequest=pr["node_id"], **{"bots[]": api.request([REVIEWER])["node_id"]})
    if result["requestReviews"]["pullRequest"]["id"] != pr["node_id"]:
        raise Ineligible("GitHub didn't confirm the review request")
    return "requested"


# --- The next review ------------------------------------------------------------

def spec_reviews(reviews: list[dict], since: str) -> list[dict]:
    """The spec-conformance reviews since `since`, oldest first."""
    def by_workflow(review: dict) -> bool:
        footers = sweep.GH_AW_FOOTER.findall(review.get("body") or "")
        return ((review.get("user") or {}).get("login") in sweep.TRIAGE_AUTHORS and bool(footers)
                and bool(SPEC_FOOTER.search(footers[-1])) and (review.get("submitted_at") or "") >= since)
    return sorted(filter(by_workflow, reviews), key=lambda r: r["submitted_at"])


def manual_spec_request(event: dict) -> bool:
    return (event.get("event") == "labeled" and (event.get("label") or {}).get("name") == SPEC_REQUEST
            and (event.get("actor") or {}).get("type") == "User")


def manual_spec_pending(events: list[dict], since: str, has_write: Callable[[str], bool]) -> bool:
    # Actions can list runs after the label event. Don't hold the queue indefinitely:
    # applying the label during a merge conflict can leave it with no run at all.
    cutoff = (datetime.now(timezone.utc) - timedelta(seconds=sweep.DISPATCH_VISIBLE_SECONDS)
              - sweep.DISPATCH_CLOCK_SKEW).strftime("%Y-%m-%dT%H:%M:%SZ")
    for event in reversed(events):
        if (event.get("event") in ("labeled", "unlabeled")
                and (event.get("label") or {}).get("name") == SPEC_REQUEST):
            at = event["created_at"]
            return (at > since and at >= cutoff and manual_spec_request(event)
                    and has_write(event["actor"]["login"]))
    return False


def spec_follow_up(reviews: list[dict], events: list[dict], base: str, head: str) -> str:
    """What the latest spec-conformance review leads to once its findings are closed: "review" if it requested
    changes and code changed since, "ended" if LIMIT automatic reviews ran by then, or ''. A review that a person
    asked for with SPEC_REQUEST doesn't count."""
    done = spec_reviews(reviews, ready_at(events))
    if not done or not SPEC_CHANGES.search(done[-1]["body"]) or not changed_since(done[-1]["commit_id"], base, head):
        return ""
    asked = {next((r["submitted_at"] for r in done if r["submitted_at"] > e["created_at"]), "") for e in events
             if manual_spec_request(e)}
    return "ended" if sum(r["submitted_at"] not in asked for r in done) >= LIMIT else "review"


def ready_at(events: list[dict]) -> str:
    return notify.latest(events, lambda e: e.get("event") == "ready_for_review")


def due(api: GitHub, number: int) -> tuple[list[str], str, dict, list[dict]]:
    """What the review flow should do now for the pull request, what only a person can do, and the live pull
    request with its timeline. The steps:

    - `spec`: start a spec-conformance review. Its first one never started, because the pull request became ready
      during a conflict or was opened as ready, or every review thread is closed and code changed since a review
      requested changes.
    - `label`: remove SPEC_LABEL, because the findings of the spec-conformance review are closed.
    - `copilot`: request a Copilot review, because every thread is closed and no review covers the content.

    SDD gates asks this to decide whether to start the sweep, and the sweep asks again before it acts."""
    pr = api.request([f"repos/{api.repo}/pulls/{number}"])
    labels, head, base = {label["name"] for label in pr["labels"]}, pr["head"], base_ref(pr["base"]["ref"])
    if (pr["state"] != "open" or pr["draft"] or pr.get("mergeable") is False
            or (head["repo"] or {}).get("full_name") != api.repo or auto_continue.triage_busy_reason(pr)):
        return [], "", pr, []
    timeline, reviews = api.pages(f"issues/{number}/timeline"), api.pages(f"pulls/{number}/reviews")
    threads, decides = sweep.fetch_threads(api.repo, number), sweep.decision_checker(api.repo)

    def started_by(authors: frozenset[str]) -> list[dict]:
        return [t for t in threads if (t["comments"][0].get("author") or {}).get("login") in authors]

    def still_open(found: list[dict]) -> int:
        return sweep.review_thread_counts(found, decides)[0]

    steps, person, ready = [], [], ready_at(timeline)
    all_closed = not still_open(threads)
    required = ((not ready or all_closed) and "sdd:exempt" not in labels
                and bool(auto_continue.ledger_dir(api.repo, pr)))
    runs = sweep.spec_runs(api.repo, pr, ready or pr["created_at"])
    # After posting its review, a run goes on for minutes, and nothing checks again when it ends. The review's
    # footer names its run.
    posted = [review["body"] for review in spec_reviews(reviews, "")]
    if all(run["status"] == "completed" or any(f"id: {run['id']}, workflow_id:" in body for body in posted)
           for run in runs):
        done = spec_reviews(reviews, ready)
        # The review skips a commit that it already reviewed, for example before a return to draft.
        # Nothing starts the first one of a feature that was opened as ready.
        first = (ready or required) and not done and all(r["commit_id"] != head["sha"] for r in spec_reviews(reviews, ""))
        last_review = done[-1]["submitted_at"] if done else ready
        latest_run = max((run["created_at"] for run in runs), default="")
        if not manual_spec_pending(timeline, max(last_review, latest_run), decides):
            follow_up = spec_follow_up(reviews, timeline, base, head["sha"]) if all_closed else ""
            if follow_up == "ended":
                # GitHub dates a review's findings at its submission or a second later. Whoever answered all of them
                # has checked the fixes.
                found = [t for t in started_by(sweep.TRIAGE_AUTHORS) if t["comments"][0]["createdAt"] >= last_review]
                if not found or not all(sweep.answered_by_person(t, decides) for t in found):
                    person.append(SPEC_ENDED)
            elif follow_up == "review" or first:
                if latest_run and latest_run >= last_review:
                    person.append(SPEC_FAILED)
                elif any(map(decides, sweep.candidates(pr, timeline))):
                    steps.append("spec")
                else:
                    person.append(SPEC_NOBODY)
            if SPEC_LABEL in labels and SPEC_NOBODY not in person and not still_open(started_by(sweep.TRIAGE_AUTHORS)):
                steps.append("label")
    if all_closed:
        if required or started_by(sweep.COPILOT_REVIEWERS) or not completed_reviews(reviews):
            outcome = evaluate(api, number)[0]
            if outcome == "request":
                steps.append("copilot")
            elif required and (outcome in ("attempted", "blocked") or outcome == "ended" and changes_requested(reviews)):
                person.append(COPILOT_ENDED)
    return steps, ". ".join(person), pr, timeline


def next_review(repo: str, number: int) -> str:
    """Carry out what is `due` in the sweep. It runs one at a time for a pull request."""
    api = GitHub(repo, sweep.gh_text)
    steps, _, pr, timeline = due(api, number)
    if not steps:
        return "no review is due"
    if any(run["status"] != "completed" for run in
           auto_continue.agent_sessions(auto_continue.branch_runs(repo, pr["head"]["ref"]))):
        return "a Copilot session is still running"
    done = []
    if "spec" in steps:
        actor = next(filter(sweep.decision_checker(repo), sweep.candidates(pr, timeline)))
        since = (datetime.now(timezone.utc) - sweep.DISPATCH_CLOCK_SKEW).strftime("%Y-%m-%dT%H:%M:%SZ")
        known = {run["id"] for run in sweep.spec_runs(repo, pr, since)}
        command = sweep.dispatch_command(repo, os.environ["DEFAULT_BRANCH"], number, pr["head"]["sha"], actor,
                                         SPEC_WORKFLOW, SPEC_REQUEST)
        earlier = spec_reviews(api.pages(f"pulls/{number}/reviews"), ready_at(timeline))
        requested = SPEC_REQUEST in {label["name"] for label in pr["labels"]}
        live = api.request([f"repos/{repo}/pulls/{number}"])
        if requested != (SPEC_REQUEST in {label["name"] for label in live["labels"]}):
            return "the manual spec-conformance review request changed while checking"
        # The first review, and one that a person asked for, check everything.
        if earlier and not requested:
            command += ["-f", f"since={earlier[-1]['commit_id']}"]
        sweep.gh_text(command)
        # Until the run is listed, the next sweep would start another one.
        sweep.wait_until_dispatched(lambda: sweep.spec_runs(repo, pr, since), number, since, known, time.sleep)
        done.append(f"started a spec-conformance review for @{actor}")
    if "label" in steps:
        sweep.gh_text(["pr", "edit", str(number), "--repo", repo, "--remove-label", SPEC_LABEL])
        done.append(f"removed `{SPEC_LABEL}`")
    if "copilot" in steps:
        outcome = request(api, number)
        done.append(f"Copilot review: {outcome}")
        if outcome == "requested":
            # A request made with this token starts no run, so start the wait for its review.
            sweep.gh_text(["workflow", "run", "sdd-triage-sweep.yml", "--repo", repo, "--ref",
                           os.environ["DEFAULT_BRANCH"], "-f", f"pr={number}", "-f", "wait=true"])
    return "; ".join(done)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Start the reviews that a pull request needs next.")
    parser.add_argument("command", choices=["next"])
    parser.add_argument("--number", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        print(f"PR #{args.number}: {next_review(os.environ['GITHUB_REPOSITORY'], args.number)}.")
    except (*UNREADABLE, TypeError) as error:
        print(f"::error::PR #{args.number}: couldn't start the next review: {notify.one_line(error)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
