#!/usr/bin/env python3
"""Triage sweep: starts the SDD review triage after Copilot code reviews.

GitHub holds the workflow runs that Copilot code review's events trigger
(`pull_request_review`, `pull_request_review_comment`) for approval: they end
as `action_required` with no jobs, and the approval API refuses them. So a
Copilot review never starts the review triage by itself. This sweep runs on a
schedule, without AI, and dispatches the triage for each open pull request
with an unresolved Copilot review thread that has no triage reply yet.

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
as usual. It decides and writes nothing else.

Environment: GITHUB_REPOSITORY, GH_TOKEN, optional PR (check one pull request),
optional HEAD_SHA (check the open pull requests with this head commit),
optional DRY_RUN=1, GITHUB_STEP_SUMMARY, GITHUB_OUTPUT.

With `--resolve` it only prints `prs=[...]` (the pull request numbers the
trigger concerns) to GITHUB_OUTPUT. The workflow then runs one job per number
under a per-pull-request concurrency key; each job re-reads the pull request,
its timeline, threads, and triage runs after the queue. This best-effort dedupe
may miss an earlier dispatch if GitHub delays workflow-run visibility.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from functools import cache
from typing import Callable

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
LOCK_LABEL = "sdd:review-triage"
BUSY_LABELS = (LOCK_LABEL, "sdd:re-triage")
WRITE_ROLES = frozenset({"admin", "maintain", "write"})
TRIAGE_WORKFLOW = "sdd-review-triage.lock.yml"
# The triage's run-name ends with "PR #<number>".
RUN_TITLE = re.compile(r"\bPR #(\d+)\s*$")
RUN_LOOKBACK_DAYS = 30
FAILED_CONCLUSIONS = frozenset({"failure", "cancelled", "timed_out", "startup_failure"})
MAX_FAILED_DISPATCHES = 3
# --wait-review: how long to wait for a requested Copilot review, and how often to look.
WAIT_SECONDS = 600
POLL_SECONDS = 20

THREADS_QUERY = """query($owner: String!, $name: String!, $pr: Int!, $after: String) {
  repository(owner: $owner, name: $name) { pullRequest(number: $pr) {
    reviewThreads(first: 50, after: $after) { pageInfo { hasNextPage endCursor }
      nodes { id isResolved comments(first: 100) { pageInfo { hasNextPage endCursor }
        nodes { body author { login __typename } } } } } } } }"""
COMMENTS_QUERY = """query($id: ID!, $after: String) { node(id: $id) {
  ... on PullRequestReviewThread { comments(first: 100, after: $after) { pageInfo { hasNextPage endCursor }
    nodes { body author { login __typename } } } } } }"""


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
    labels = {label.get("name") for label in pr.get("labels") or []}
    busy = [name for name in BUSY_LABELS if name in labels]
    if busy:
        return f"`{busy[0]}` is set"
    return ""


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


def round_started_since(timeline: list[dict], since: str) -> bool:
    return any(event.get("event") == "labeled" and (event.get("label") or {}).get("name") == LOCK_LABEL
               and (event.get("created_at") or "") >= since for event in timeline)


def dispatched_since(runs: list[dict], number: int, since: str) -> str:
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
            return "triage was already started after the latest Copilot review"
    if failed >= MAX_FAILED_DISPATCHES:
        return f"triage failed {failed} times after the latest Copilot review; check its runs, then add `sdd:re-triage`"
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
         has_write: Callable[[str], bool]) -> tuple[str, str, str]:
    """Decide one pull request: (`skip` | `dispatch` | `ask`, reason, actor). No I/O of its own."""
    reason = precheck(pr)
    if reason:
        return "skip", reason, ""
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
            threads.append({"isResolved": node["isResolved"], "comments": comments})
        if not conn["pageInfo"]["hasNextPage"]:
            return threads
        after = conn["pageInfo"]["endCursor"]


def fetch_triage_runs(repo: str) -> list[dict]:
    since = (datetime.now(timezone.utc) - timedelta(days=RUN_LOOKBACK_DAYS)).strftime("%Y-%m-%d")
    pages = gh_pages(f"repos/{repo}/actions/workflows/{TRIAGE_WORKFLOW}/runs"
                     f"?event=workflow_dispatch&created=%3E%3D{since}&per_page=100")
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
                                 f"Copilot's review didn't land within {timeout} seconds; the next activity "
                                 "or the schedule starts triage."))
        write_output(f"landed={str(landed).lower()}")
        return 0
    if "--resolve" in sys.argv[1:]:
        numbers = resolve_numbers(repo, only, head_sha)
        write_output(f"prs={json.dumps(sorted(set(numbers)))}")
        return 0
    dry_run = os.environ.get("DRY_RUN", "") in ("1", "true")
    prs = select_prs(repo, only, head_sha)
    has_write = permission_checker(repo)

    @cache
    def load_runs() -> list[dict]:
        return fetch_triage_runs(repo)

    ref = None
    rows = []
    for pr in prs:
        number = int(pr["number"])
        threads: list[dict] = []

        def load_threads(n: int = number) -> list[dict]:
            if not threads:
                threads.extend(fetch_threads(repo, n))
            return threads

        action, reason, actor = "skip", precheck(pr), ""
        if not reason:
            action, reason, actor = plan(pr, fetch_timeline(repo, number), load_threads, load_runs, has_write)
        print(f"PR #{number}: {action}: {reason}.")
        if action == "dispatch":
            if ref is None:
                ref = gh_text(["api", f"repos/{repo}", "--jq", ".default_branch"]).strip()
            run_gh(dispatch_command(repo, ref, number, pr["head"]["sha"], actor), dry_run)
        elif action == "ask":
            body = ask_comment(untriaged_copilot_threads(load_threads()))
            run_gh(["pr", "comment", str(number), "--repo", repo, "--body", body], dry_run)
        rows.append(f"| #{number} | {action} | {reason} |")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        table = "| PR | Result | Why |\n| --- | --- | --- |\n" + "\n".join(rows) if rows else "No open pull requests."
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(f"### Triage sweep\n\n{table}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
