#!/usr/bin/env python3
"""Whether a pull request's head still needs a Copilot code review, and one request when it does.

    code_review.py request --number <PR> [--before <SHA> --after <SHA>]

A review covers the head when nothing reviewable changed since: the head's tree
equals the clean merge of the reviewed commit and the merge base, except for
bookkeeping in the pull request's own feature ledger. Anything that can't be
read or compared means that a review is required.

The requirement ends once LIMIT reviews completed since the pull request last
became ready: later changes are then for the person who merges, who can always
request another review.

`request` asks Copilot for at most one review with the workflow token, and for
none once the requirement ended. While Copilot's change request is outstanding,
it requests only after the head provably repaired something since the reviewed
commit. An automatic review that failed with an error isn't requested again for
the same head. It needs GH_TOKEN, GITHUB_REPOSITORY and the full Git history
with file contents.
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
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notify  # noqa: E402  (tooling/ci, next to this script)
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
REVIEWER = "users/copilot-pull-request-reviewer%5Bbot%5D"
# The REST API can't request a review from a bot.
REQUEST = """mutation($pullRequest: ID!, $bots: [ID!]!) {
  requestReviews(input: {pullRequestId: $pullRequest, botIds: $bots, union: true}) { pullRequest { id } }
}"""


class Ineligible(ValueError):
    """A request that must not be made, or evidence that can't be read."""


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


def round_material(before: str, base: str, after: str) -> bool:
    """Whether a triage round that started at `before` and pushed `after` changed anything reviewable. A
    comparison that fails counts as material."""
    try:
        return bool(_material_changes(before, base, after))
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


def evaluate(api: GitHub, number: int, before: str | None = None, after: str | None = None) -> tuple[str, dict]:
    """The outcome for the live pull request, or "request" when a request may follow."""
    pr = api.request([f"repos/{api.repo}/pulls/{number}"])
    timeline = api.pages(f"issues/{number}/timeline")
    head, base = pr["head"]["sha"], base_ref(pr["base"]["ref"])
    if after is not None:
        if head != after:
            return "moved", pr
        if not SHA.fullmatch(before or ""):
            return "unproven", pr
    if pr["state"] != "open":
        raise Ineligible("the pull request isn't open")
    if pr["draft"]:
        return "draft", pr
    if after is not None and not round_material(before, base, head):
        return "bookkeeping", pr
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


def request(api: GitHub, number: int, before: str | None = None, after: str | None = None) -> str:
    """Request one review if the live head needs it. With `after`, only for the triage round that started at
    `before` and pushed `after`. Returns the outcome; raises Ineligible when no request was made or confirmed.
    Never retry after that: the request may have arrived."""
    outcome, pr = evaluate(api, number, before, after)
    if outcome != "request":
        return outcome
    # Read everything again right before writing: another requester or a review may have acted since.
    fresh, live = evaluate(api, number, before, after)
    if fresh != "moved" and live["head"]["sha"] != pr["head"]["sha"]:
        raise Ineligible("the pull request changed while checking; SDD gates checks its new state")
    if fresh != "request":
        return fresh
    result = api.graphql(REQUEST, pullRequest=pr["node_id"], **{"bots[]": api.request([REVIEWER])["node_id"]})
    if result["requestReviews"]["pullRequest"]["id"] != pr["node_id"]:
        raise Ineligible("GitHub didn't confirm the review request")
    return "requested"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Request a Copilot code review if the head needs one.")
    parser.add_argument("command", choices=["request"])
    parser.add_argument("--number", type=int, required=True)
    parser.add_argument("--before", help="a triage round's starting head (with --after)")
    parser.add_argument("--after", help="the commit that triage round pushed")
    args = parser.parse_args(argv)
    if args.before is not None and args.after is None:
        parser.error("--before needs --after")
    try:
        outcome = request(GitHub(os.environ["GITHUB_REPOSITORY"], sweep.gh_text), args.number, args.before, args.after)
    except (Ineligible, KeyError, TypeError) as error:
        print(f"failed: {notify.one_line(error)}")
        return 1
    print(outcome)
    return 0


if __name__ == "__main__":
    sys.exit(main())
