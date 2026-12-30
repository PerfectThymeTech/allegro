#!/usr/bin/env python3
"""Shows what every open pull request still needs, and answers review findings.

    python3 tooling/repo/pull_requests.py status
    python3 tooling/repo/pull_requests.py answer 42 --head <commit> replies.json

`status` only reads. `replies.json` has one reply per finding, by the ID that `status` shows:

    {"5083748231": "triage: fixed 1a2b3c4\\n\\nThe check is there now.", "5083748278": "triage: reject <reason>"}

`answer` resolves these threads, then posts all replies in one review. In that order, the findings are settled
without a triage round. It stops when the pull request has another head commit or a triage round is running, and
you can repeat it: nothing is posted twice. It never merges, queues, approves or cancels anything.

Both use the readers of SDD gates and review triage (tooling/ci), so they agree on what counts as open or answered.
They need the GitHub CLI. `--repo owner/name` names another repository than the current one.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from urllib.parse import quote

import doctor

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci"))
import auto_continue  # noqa: E402
import notify  # noqa: E402
import triage_sweep as sweep  # noqa: E402

PULLS = """query($owner: String!, $name: String!, $after: String) { repository(owner: $owner, name: $name) {
  pullRequests(first: 50, after: $after, states: OPEN, orderBy: {field: CREATED_AT, direction: ASC}) {
    pageInfo { hasNextPage endCursor }
    nodes { number title url isDraft headRefOid headRefName baseRefName mergeable mergeStateStatus reviewDecision
      headRepository { nameWithOwner } mergeQueueEntry { position state } autoMergeRequest { enabledAt }
      labels(first: 100) { nodes { name } } } } } }"""
CHECKS = """query($owner: String!, $name: String!, $oid: GitObjectID!, $after: String) {
  repository(owner: $owner, name: $name) { object(oid: $oid) { ... on Commit { statusCheckRollup {
    contexts(first: 100, after: $after) { pageInfo { hasNextPage endCursor } nodes {
      ... on CheckRun { name status conclusion databaseId url: detailsUrl checkSuite { app { databaseId } } }
      ... on StatusContext { name: context conclusion: state url: targetUrl } } } } } } } }"""
DRAFT = """query($owner: String!, $name: String!, $pr: Int!) { viewer { login }
  repository(owner: $owner, name: $name) { pullRequest(number: $pr) { id reviews(first: 5, states: PENDING) { nodes {
    id body comments(first: 100) { pageInfo { hasNextPage }
      nodes { id: fullDatabaseId body replyTo { id: fullDatabaseId } } } } } } } }"""
START = """mutation($pr: ID!, $oid: GitObjectID!) {
  addPullRequestReview(input: {pullRequestId: $pr, commitOID: $oid}) { pullRequestReview { id } } }"""
REPLY = """mutation($review: ID!, $thread: ID!, $body: String!) { addPullRequestReviewThreadReply(
  input: {pullRequestReviewId: $review, pullRequestReviewThreadId: $thread, body: $body}) { comment { id } } }"""
DISCARD = """mutation($review: ID!) {
  deletePullRequestReview(input: {pullRequestReviewId: $review}) { pullRequestReview { id } } }"""

RUNNING = {f".github/workflows/{sweep.TRIAGE_WORKFLOW}": "a triage round",
           f".github/workflows/{sweep.SPEC_WORKFLOW}": "a spec-conformance review",
           "dynamic/agents/copilot-pull-request-reviewer": "a Copilot review",
           auto_continue.AGENT_PATH: "a Copilot session"}
PASSED = {"SUCCESS", "NEUTRAL", "SKIPPED"}
UNFINISHED = {None, "", "PENDING", "EXPECTED"}


class Stop(Exception):
    """Why nothing more is done."""


def graphql(query: str, **variables) -> dict:
    # Over standard input: replies can be long and contain any character, also on Windows.
    answer = json.loads(notify.gh("api", "graphql", "--input", "-",
                                  input_text=json.dumps({"query": query, "variables": variables})))
    if answer.get("errors"):
        raise Stop(answer["errors"][0].get("message") or "GitHub returned an error")
    return answer["data"]


def pages(query: str, pick: Callable[[dict], dict | None], **variables) -> list[dict]:
    nodes, after = [], None
    while True:
        page = pick(graphql(query, after=after, **variables)["repository"])
        if not page:
            return nodes
        nodes += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return nodes
        after = page["pageInfo"]["endCursor"]


# --- status ---------------------------------------------------------------------


def required_checks(repo: str, branch: str) -> dict[str, set[int]]:
    rules = [rule for page in sweep.gh_pages(f"repos/{repo}/rules/branches/{quote(branch, safe='')}?per_page=100")
             for rule in page]
    return doctor.required_checks(rules)


def active_runs(repo: str) -> list[dict]:
    """Every unfinished run. GitHub holds the runs of Copilot's own review events: they never start."""
    runs = {}
    for status in ("queued", "in_progress", "pending", "waiting", "requested"):
        for page in sweep.gh_pages(f"repos/{repo}/actions/runs?status={status}&per_page=100"):
            runs.update({run["id"]: run for run in page["workflow_runs"] if not sweep.copilot_review_run(run)})
    return list(runs.values())


def running(pr: dict, runs: list[dict]) -> list[str]:
    """The reviews, rounds and sessions of a pull request. A dispatched run is listed under the default branch, so its
    title names the pull request."""
    found = set()
    for run in runs:
        title = sweep.RUN_TITLE.search(run.get("display_title") or "")
        repo = (run.get("head_repository") or {}).get("full_name")
        own = (int(title[1]) == pr["number"] if title else run.get("head_branch") == pr["headRefName"]
               and repo == (pr["headRepository"] or {}).get("nameWithOwner"))
        # A triage or spec review run without a number in its title does nothing for this pull request.
        if own and run.get("path") in RUNNING and (title or run["path"].startswith("dynamic/")):
            found.add(RUNNING[run["path"]])
    if sweep.LOCK_LABEL in {label["name"] for label in pr["labels"]["nodes"]}:
        found.add("a triage round")
    return sorted(found)


def started_workflows(pr: dict, runs: list[dict]) -> list[str]:
    """The project's unfinished workflows for the head commit. A check of theirs can still be missing: GitHub lists a
    job only when the jobs before it are done."""
    return sorted({run["name"] for run in runs if run.get("head_sha") == pr["headRefOid"] and run.get("path") not in RUNNING})


def check_provider(check: dict) -> int | None:
    suite = check.get("checkSuite") or {}
    return (suite.get("app") or {}).get("databaseId")


def check_problems(required: dict[str, set[int]], checks: list[dict], started: list[str]) -> list[str]:
    problems = []
    waits = f" yet (running: {', '.join(f'`{name}`' for name in started)})" if started else ""
    for name, providers in sorted(required.items()):
        contexts = sorted((c for c in checks if c.get("name") == name), key=lambda c: c.get("databaseId") or 0)
        for provider in sorted(providers) if providers else [None]:
            label = f"`{name}`" + (f" (GitHub App {provider})" if provider else "")
            runs = [c for c in contexts if provider is None or check_provider(c) == provider]
            # Two events can start the same check. One run then cancels the other, which says nothing about the check.
            newest = ([c for c in runs if c["conclusion"] != "CANCELLED"] or runs or [None])[-1]
            if not newest:
                problems.append(f"{label} hasn't started{waits}")
            elif newest["conclusion"] in UNFINISHED:
                problems.append(f"{label} is running")
            elif newest["conclusion"] not in PASSED:
                result = "was canceled" if newest["conclusion"] == "CANCELLED" else "failed"
                problems.append(f"{label} {result}: {newest['url']}")
    return problems


def blocked_reason(required: dict[str, set[int]], checks: list[dict]) -> str:
    """Why GitHub blocks a merge although nothing seems to be missing: it counts the newest run of each event."""
    red = [c for c in checks if (providers := required.get(c.get("name", ""))) is not None
           and (not providers or check_provider(c) in providers) and c["conclusion"] not in PASSED | UNFINISHED]
    return (f"an older run of `{red[-1]['name']}` still counts, rerun it: {red[-1]['url']}" if red
            else "GitHub blocks the merge for a reason that this overview doesn't know")


def missing(pr: dict, required: dict[str, set[int]], checks: list[dict], findings: int, active: list[str],
            started: list[str]) -> list[str]:
    """What the pull request still needs before a person can merge it; empty when nothing is missing."""
    problems = ["to be marked ready for review"] if pr["isDraft"] else []
    if auto_continue.NEEDS_INPUT_LABEL in {label["name"] for label in pr["labels"]["nodes"]}:
        problems.append(f"a person's answer (`{auto_continue.NEEDS_INPUT_LABEL}`)")
    if pr["mergeable"] == "CONFLICTING":
        problems.append(f"conflicts with `{pr['baseRefName']}`")
    elif pr["mergeable"] == "UNKNOWN":
        problems.append("GitHub is still checking for conflicts, look again in a minute")
    elif pr["mergeStateStatus"] == "BEHIND":
        problems.append(f"needs the latest `{pr['baseRefName']}`")
    problems += check_problems(required, checks, started)
    if findings:
        problems.append(f"{findings} open finding{'s' * (findings > 1)}")
    problems += [f"{what} is running" for what in active]
    if pr["reviewDecision"] == "CHANGES_REQUESTED":
        problems.append("a reviewer requested changes")
    elif pr["reviewDecision"] == "REVIEW_REQUIRED":
        problems.append("needs an approving review")
    if not problems and pr["mergeStateStatus"] == "BLOCKED":
        problems.append(blocked_reason(required, checks))
    return problems


def finding_line(thread: dict, decides: Callable[[str], bool]) -> str:
    """One open finding, or empty when it doesn't block the merge."""
    blocks, waits = sweep.review_thread_counts([thread], decides)
    if not blocks:
        return ""
    state = sweep.finding_state(thread, decides).state
    todo = "waits for a person" if waits else "answered, but not resolved" if state == "handled" else "waits for triage"
    root = thread["comments"][0]
    return (f"    {root['databaseId']} {thread['path']}:{thread['line'] or thread.get('originalLine') or '-'} by "
            f"{(root['author'] or {}).get('login')}, {todo}: {root['url']}")


def describe(pr: dict, required: dict[str, set[int]], checks: list[dict], findings: list[str], active: list[str],
             started: list[str], default: str) -> list[str]:
    queue, problems = pr["mergeQueueEntry"], missing(pr, required, checks, len(findings), active, started)
    state = (f"merge queue, place {queue['position']} ({queue['state'].lower().replace('_', ' ')})" if queue
             else "READY TO MERGE" if not problems else "draft" if pr["isDraft"] else "not ready")
    auto = ", merges by itself once ready" if pr["autoMergeRequest"] and not queue else ""
    target = "" if pr["baseRefName"] == default else f" (into `{pr['baseRefName']}`)"
    lines = [f"#{pr['number']} {pr['headRefOid'][:8]} {state}{target}{auto}: {pr['title']}"]
    if problems:
        lines.append("    missing: " + "; ".join(problems))
    return lines + findings


def status(repo: str, default: str) -> int:
    owner, name = repo.split("/", 1)
    prs = pages(PULLS, lambda r: r["pullRequests"], owner=owner, name=name)
    runs = active_runs(repo)
    required = {branch: required_checks(repo, branch) for branch in sorted({pr["baseRefName"] for pr in prs})}
    decides = sweep.decision_checker(repo)

    def read(pr: dict) -> tuple[bool, list[str]]:
        try:
            checks = pages(CHECKS, lambda r: ((r["object"] or {}).get("statusCheckRollup") or {}).get("contexts"),
                           owner=owner, name=name, oid=pr["headRefOid"])
            threads = sweep.fetch_threads(repo, pr["number"], head=pr["headRefOid"])
            findings = [line for thread in threads if (line := finding_line(thread, decides))]
            return True, describe(pr, required[pr["baseRefName"]], checks, findings, running(pr, runs),
                                  started_workflows(pr, runs), default)
        except (Stop, sweep.HistoryIncomplete, sweep.PermissionUnavailable, subprocess.CalledProcessError) as err:
            return False, [f"#{pr['number']} {pr['headRefOid'][:8]} unknown: {pr['title']}", f"    {reason(err)}"]

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(read, prs))
    print(f"{repo}, {len(prs)} open pull request(s), {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC")
    for _, lines in results:
        print("\n".join(lines))
    return 0 if all(complete for complete, _ in results) else 1


# --- answer ---------------------------------------------------------------------


def read_replies(path: str) -> dict[int, str]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as err:
        raise Stop(f"can't read {path}: {err}") from None
    if not isinstance(data, dict) or not data:
        raise Stop(f"{path} needs one reply per finding: {{\"<finding ID>\": \"triage: fixed <commit>\"}}")
    replies = {}
    for key, body in data.items():
        if not re.fullmatch(r"E?[1-9][0-9]*", key):
            raise Stop(f"`{key}` is no finding ID")
        found = sweep.DECISION.match(body) if isinstance(body, str) else None
        # Other replies leave the thread open for triage, so they aren't posted here.
        if not found or found[1].lower() not in ("fixed", "reject") or not body[found.end():].strip():
            raise Stop(f"the reply to {key} must start with `triage: fixed <commit or reason>` or `triage: reject <reason>`")
        replies[int(key.removeprefix("E"))] = body.strip()
    if len(replies) != len(data):
        raise Stop(f"{path} names a finding twice")
    return replies


def blocker(repo: str, number: int, head: str) -> str:
    """Why nothing may be posted now, or empty."""
    pr = sweep.fetch_pr(repo, number)
    if pr["state"] != "open":
        return f"#{number} is {pr['state']}"
    if not pr["head"]["sha"].startswith(head):
        return f"#{number} is at {pr['head']['sha']}, not at {head}: check your answers against the new commit"
    if label := auto_continue.triage_busy_reason(pr):
        return f"a triage round is running or requested ({label}): try again when it has ended"
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if any(run["status"] != "completed" for run in sweep._runs_for(sweep.fetch_recent_triage_runs(repo, now), number)):
        return "a triage run is queued or running: try again when it has ended"
    return ""


def publish(threads: list[str], review: str) -> str:
    """Resolves the threads, then submits the review, and returns its link. GitHub runs the parts of one request in
    their order. So no push or triage round gets between the last check and the review, except during this request."""
    given = {f"t{i}": thread for i, thread in enumerate(threads)}
    parts = [f"{key}: resolveReviewThread(input: {{threadId: ${key}}}) {{ thread {{ id }} }}" for key in given]
    if review:
        given["review"] = review
        parts.append("submitted: submitPullRequestReview(input: {pullRequestReviewId: $review, event: COMMENT}) "
                     "{ pullRequestReview { url } }")
    data = graphql(f"mutation({', '.join(f'${key}: ID!' for key in given)}) {{ {' '.join(parts)} }}", **given)
    return data["submitted"]["pullRequestReview"]["url"] if review else ""


def same(one: str, other: str) -> bool:
    return one.split() == other.split()


def answer(repo: str, number: int, head: str, replies: dict[int, str]) -> int:
    if not re.fullmatch(r"[0-9a-f]{7,40}", head):
        raise Stop("--head needs the commit that your answers are about, with at least 7 characters")
    live = sweep.fetch_pr(repo, number)["head"]["sha"]
    threads = {thread["comments"][0]["databaseId"]: thread for thread in sweep.fetch_threads(repo, number, head=live)}
    if unknown := sorted(set(replies) - set(threads)):
        raise Stop(f"#{number} has no finding {', '.join(map(str, unknown))}")
    owner, name = repo.split("/", 1)
    data = graphql(DRAFT, owner=owner, name=name, pr=number)
    viewer, pr = data["viewer"]["login"], data["repository"]["pullRequest"]

    # GitHub shows a person's unsent review only to that person, and among the comments of the threads.
    drafts = pr["reviews"]["nodes"]
    unsent = {int(comment["id"]): comment for draft in drafts for comment in draft["comments"]["nodes"]}
    roots = {comment["databaseId"]: root for root, thread in threads.items() for comment in thread["comments"]}
    for draft in drafts:
        if draft["body"] or draft["comments"]["pageInfo"]["hasNextPage"] or any(
                not same(comment["body"], replies.get(roots.get(int((comment["replyTo"] or {}).get("id") or 0)), ""))
                for comment in draft["comments"]["nodes"]):
            raise Stop(f"you have an unsent review on #{number}: submit or discard it on GitHub first")

    posted = {root for root in replies if any(
        same(comment["body"], replies[root]) and (comment["author"] or {}).get("login") == viewer
        and comment["databaseId"] not in unsent for comment in threads[root]["comments"][1:])}
    unresolved = [root for root in replies if not threads[root]["isResolved"]]
    new = [root for root in replies if root not in posted]
    if not new and not unresolved:
        print(f"Nothing to do: all {len(replies)} finding(s) on #{number} already have this answer.")
        return 0

    decides = sweep.decision_checker(repo)
    if not decides(viewer):
        raise Stop(f"@{viewer} has no write access to {repo}, so the answers wouldn't count")
    if why := blocker(repo, number, head):
        raise Stop(why)
    # Left over from a call that broke off. Nothing gets lost: each comment in it is a reply that follows below.
    for draft in drafts:
        graphql(DISCARD, review=draft["id"])
    review = ""
    if new:
        review = graphql(START, pr=pr["id"], oid=live)["addPullRequestReview"]["pullRequestReview"]["id"]
        for root in new:
            graphql(REPLY, review=review, thread=threads[root]["id"], body=replies[root])
        # Nobody has seen anything yet, so this is the last moment to stop without a trace.
        if why := blocker(repo, number, head):
            graphql(DISCARD, review=review)
            raise Stop(why)
    url = publish([threads[root]["id"] for root in unresolved], review)
    if new:
        print(f"Answered {len(new)} finding(s) on #{number}: {url}")
    if late := [root for root in unresolved if root in posted]:
        print(f"Resolved {len(late)} thread(s) that already had the reply."
              + ("" if new else " Rerun `SDD gates`: it doesn't notice that by itself."))
    others = [thread for root, thread in threads.items() if root not in replies]
    print(f"Other open findings: {sweep.review_thread_counts(others, decides)[0]}")
    return 0


def reason(err: Exception) -> str:
    if isinstance(err, subprocess.CalledProcessError):
        return (err.stderr or "").strip() or f"gh failed with exit code {err.returncode}"
    return str(err)


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for command, text in (("status", "show all open pull requests"), ("answer", "answer review findings")):
        sub = commands.add_parser(command, help=text)
        sub.add_argument("--repo", help="owner/name; default: the current repository")
    sub.add_argument("number", type=int, help="the pull request")
    sub.add_argument("replies", help="JSON file with one reply per finding")
    sub.add_argument("--head", required=True, help="the commit that the answers are about")
    args = parser.parse_args(argv)
    try:
        current = json.loads(notify.gh("repo", "view", *filter(None, [args.repo]),
                                       "--json", "nameWithOwner,defaultBranchRef"))
        repo = current["nameWithOwner"]
        if args.command == "status":
            return status(repo, current["defaultBranchRef"]["name"])
        return answer(repo, args.number, args.head.lower(), read_replies(args.replies))
    except (Stop, doctor.PolicyError) as err:
        print(f"Stopped: {err}", file=sys.stderr)
    except (sweep.HistoryIncomplete, sweep.PermissionUnavailable, subprocess.CalledProcessError) as err:
        print(f"Stopped: {reason(err)}\nYou can run the same command again.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
