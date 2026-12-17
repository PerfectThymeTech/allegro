"""Bounded GitHub observations for CI recovery. The caller supplies the trusted sweep and transport."""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Literal
from urllib.parse import quote

import auto_continue
import ci_recovery as recovery
import notify
from ci_recovery import Ineligible, Pending, Stop, Unavailable

POLICY_PATH = Path(".github/sdd-ci-recovery.json")
TRUSTED_EVENTS = {"workflow_run", "check_run", "issue_comment", "schedule", "workflow_dispatch"}

FEATURE_QUERY = """query($owner:String!, $name:String!, $pr:Int!, $gates:String!, $tasks:String!, $questions:String!) {
  repository(owner:$owner, name:$name) {
    pullRequest(number:$pr) { headRefOid closingIssuesReferences(first:2) {
      totalCount nodes { number repository { nameWithOwner } } } }
    gates:object(expression:$gates) { ... on Blob { text isTruncated } }
    tasks:object(expression:$tasks) { ... on Blob { text isTruncated } }
    questions:object(expression:$questions) { ... on Blob { text isTruncated } }
  }
}"""

WORKFLOW_QUERY = """query($owner:String!, $name:String!, $trusted:String!, $head:String!, $source:String!) {
  repository(owner:$owner, name:$name) {
    defaultBranchRef { target { oid } }
    trusted:object(expression:$trusted) { ... on Blob { oid text isTruncated } }
    head:object(expression:$head) { ... on Blob { oid } }
    source:object(expression:$source) { ... on Blob { oid } }
  }
}"""

CHECKS_QUERY = """query($owner:String!, $name:String!, $sha:String!, $pr:Int!, $after:String) {
  repository(owner:$owner, name:$name) { object(expression:$sha) { ... on Commit {
    oid statusCheckRollup { contexts(first:100, after:$after) {
      pageInfo { hasNextPage endCursor }
      nodes {
        ... on CheckRun { name databaseId status conclusion isRequired(pullRequestNumber:$pr)
          checkSuite { databaseId app { slug databaseId } } }
        ... on StatusContext { context state creator { login } isRequired(pullRequestNumber:$pr) }
      }
    } }
  } } }
}"""


def _id(value: object) -> int:
    if type(value) is not int or value <= 0:
        raise Unavailable("Invalid GitHub identifier")
    return value


def _check_run(run: dict, snapshot: recovery.Snapshot, path: str, workflow_id: int, run_id: int,
               attempt: int, revision: str) -> None:
    if (run["id"] != run_id or run["workflow_id"] != workflow_id or run["path"] != path
            or run["repository"]["id"] != snapshot.repo_id or run["head_repository"]["id"] != snapshot.repo_id
            or run["event"] != "pull_request" or run["head_branch"] != snapshot.branch
            or run["head_sha"] != snapshot.head or [p["number"] for p in run["pull_requests"]] != [snapshot.number]
            or run["run_attempt"] != attempt):
        raise Ineligible("Run does not belong to the configured workflow and current PR")
    if revision != snapshot.head and run["display_title"] != f"sdd-ci-merge-{revision}":
        raise Ineligible("Run does not prove the current test merge; request fresh CI")
    if run["status"] != "completed":
        active = run["status"] == "in_progress"
        raise Pending("Current CI attempt has not completed", "retry" if attempt > 1 else "evidence",
                      started_at=(run.get("run_started_at") or "") if active else "", running=active)
    if run["conclusion"] not in ("success", "failure"):
        raise Ineligible("CI attempt has no usable result", Stop.RUNNER)


def _rows(items: object) -> list[dict]:
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise Unavailable("Incomplete GitHub evidence")
    return items


class GitHub:
    def __init__(self, repo: str, gh: Callable[..., str], sweep: ModuleType, *,
                 blocked_users: str = "", timeout: float = 120, relay: Callable[..., str] | None = None,
                 variables: Callable[..., str] | None = None):
        self.repo = repo
        self.gh = gh
        self.relay = relay
        self.variables = variables
        self.failure: recovery.Evidence | None = None
        self.sweep = sweep
        self.blocked = {name.lower().removesuffix("[bot]") for name in re.split(r"[\s,]+", blocked_users)}
        self.deadline = time.monotonic() + timeout

    def _command(self, args: list[str], *, use_relay: bool = False) -> str:
        return self._execute(self.relay if use_relay else self.gh, args)

    def _execute(self, transport: Callable[..., str] | None, args: list[str]) -> str:
        if transport is None:
            raise Ineligible("Recovery credential unavailable; request maintainer assistance", Stop.ACCESS)
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise Unavailable("Recovery observation deadline reached")
        try:
            return transport(args, timeout=min(20, remaining))
        except (subprocess.SubprocessError, OSError):
            raise Ineligible("GitHub evidence unavailable", Stop.ACCESS) from None

    def request(self, args: list[str], *, use_relay: bool = False):
        try:
            return json.loads(self._command(["api", *args], use_relay=use_relay))
        except (json.JSONDecodeError, RecursionError):
            raise Unavailable("Invalid GitHub response") from None

    def variable_pages(self) -> list[dict]:
        args = ["api", "--paginate", "--slurp", f"repos/{self.repo}/actions/variables?per_page=30"]
        try:
            return _rows(json.loads(self._execute(self.variables, args)))
        except (json.JSONDecodeError, RecursionError):
            raise Ineligible("Invalid recovery settings response", Stop.ACCESS) from None

    def _submit_retry(self, action: recovery.Action) -> None:
        endpoint = (f"jobs/{action.jobs[0]}/rerun" if len(action.jobs) == 1
                    else f"runs/{action.run_id}/rerun-failed-jobs")
        # These endpoints return 201 with no required JSON response body.
        response = self._command(["api", "--include", "--method", "POST", f"repos/{self.repo}/actions/{endpoint}"])
        if not re.match(r"HTTP/\d+(?:\.\d+)? 201(?:\s|$)", response):
            raise Ineligible("Retry was not confirmed; reconcile manually", Stop.UNCERTAIN)

    def pages(self, path: str, key: str = "") -> list[dict]:
        separator = "&" if "?" in path else "?"
        pages = self.request(["--paginate", "--slurp", f"repos/{self.repo}/{path}{separator}per_page=100"])
        if not isinstance(pages, list) or not pages:
            raise Unavailable("Missing GitHub pages")
        if not key:
            return [item for page in pages for item in _rows(page)]
        items = [item for page in _rows(pages) for item in _rows(page.get(key))]
        if any(page.get("total_count") != len(items) for page in pages):
            raise Unavailable("Incomplete or changing GitHub result")
        return items

    def graphql(self, query: str, **variables) -> dict:
        args = ["graphql", "-f", f"query={query}"]
        for key, value in variables.items():
            args.extend(["-F" if isinstance(value, int) else "-f", f"{key}={value}"])
        result = self.request(args)
        if not isinstance(result, dict) or result.get("errors") or not isinstance(result.get("data"), dict):
            raise Unavailable("Incomplete GraphQL response")
        return result["data"]

    def connection(self, load: Callable[..., dict]) -> Iterator[dict]:
        cursor = {}
        seen = set()
        while True:
            result = load(**cursor)
            yield from _rows(result["nodes"])
            info = result["pageInfo"]
            if info["hasNextPage"] is False:
                return
            after = info["endCursor"]
            if info["hasNextPage"] is not True or not after or after in seen:
                raise Unavailable("Incomplete GitHub pagination")
            seen.add(after)
            cursor = {"after": after}

    def threads(self, number: int) -> list[dict]:
        owner, name = self.repo.split("/")

        def page(**cursor):
            data = self.graphql(self.sweep.THREADS_QUERY, owner=owner, name=name, pr=number, **cursor)
            return data["repository"]["pullRequest"]["reviewThreads"]

        threads = []
        for thread in self.connection(page):
            def replies(**cursor):
                if not cursor:
                    return thread["comments"]
                return self.graphql(self.sweep.COMMENTS_QUERY, id=thread["id"], **cursor)["node"]["comments"]

            threads.append(dict(thread, comments=list(self.connection(replies))))
        return threads

    def feature(self, pr: dict) -> tuple[str, int, str, bool]:
        number, head = pr["number"], pr["head"]["sha"]
        feature = recovery.feature_directory(self.pages(f"pulls/{number}/files"), pr["changed_files"])
        refs = {key: f"{head}:specs/{feature}/{key}.md" for key in ("gates", "tasks", "questions")}
        owner, name = self.repo.split("/")
        data = self.graphql(FEATURE_QUERY, owner=owner, name=name, pr=number, **refs)["repository"]
        current = data["pullRequest"]
        links = current["closingIssuesReferences"]
        if current["headRefOid"] != head or links["totalCount"] != 1:
            raise Ineligible("Changed head or ambiguous issue")
        nodes = _rows(links["nodes"])
        if len(nodes) != 1:
            raise Unavailable("Incomplete closing issue reference")
        if nodes[0]["repository"]["nameWithOwner"] != self.repo:
            raise Ineligible("Closing issue belongs to another repository")
        issue = nodes[0]["number"]
        for field in refs:
            blob = data[field]
            if field == "questions" and blob is None:
                continue
            if blob["isTruncated"] is not False or not isinstance(blob["text"], str):
                raise Unavailable("Incomplete feature artifacts")
        approver, paused = recovery.approved_feature(feature, issue, pr["body"], data["gates"]["text"],
                                                     data["tasks"]["text"], (data["questions"] or {}).get("text"))
        return feature, issue, approver, paused

    def can_write(self, login: str) -> bool:
        if not re.fullmatch(r"[a-zA-Z0-9-]+", login) or login.lower() in self.blocked:
            return False
        access = self.request([f"repos/{self.repo}/collaborators/{login}/permission"])
        return isinstance(access, dict) and access.get("permission") in auto_continue.WRITE_ROLES

    def relay_actor(self) -> int:
        actor = self.request(["user"], use_relay=True)
        if (not isinstance(actor, dict) or actor.get("type") != "User"
                or not isinstance(actor.get("login"), str) or not self.can_write(actor["login"])):
            raise Ineligible("Relay owner must be a trusted writer", Stop.ACCESS)
        return _id(actor.get("id"))

    def snapshot(self, number: int) -> recovery.Snapshot:
        """Read afresh on every invocation, including permissions and pending work."""
        can_write = cache(self.can_write)
        try:
            pr = self.request([f"repos/{self.repo}/pulls/{number}"])
            try:
                recovery.check_pr(self.repo, number, pr)
            except Pending:
                self.check_spec_activity(number)
                raise
            head, base = pr["head"], pr["base"]
            branch = quote(head["ref"], safe="")
            feature, issue, approver, paused = self.feature(pr)
            if paused and not any(label["name"] == recovery.TRACKED for label in pr["labels"]):
                raise Ineligible("Untracked implementation has not converged")
            if not can_write(approver):
                raise Ineligible("Cannot verify implementation approver", Stop.ACCESS)
            runs = self.pages(f"actions/runs?event=dynamic&branch={branch}", "workflow_runs")
            unique = False
            if any(not run.get("pull_requests") and run.get("path") == auto_continue.AGENT_PATH for run in runs):
                prs = self.pages(f"pulls?state=all&head={self.repo.split('/')[0]}:{branch}")
                unique = [item["number"] for item in prs] == [number]
            comments = self.pages(f"issues/{number}/comments")
            trusted = auto_continue.comment_trust(can_write)
            requests = [c for c in comments if "@copilot" in (c.get("body") or "").lower() and trusted(c)]
            agent = recovery.implementing_agent(pr, runs, requests, unique)
            timeline = self.pages(f"issues/{number}/timeline")
            if notify.copilot_working(timeline):
                raise Pending("Pending Copilot work", "repair", running=True)
            if paused:
                raise Pending("Repair has not re-converged", "repair")
            if (self.sweep.review_pending(timeline)
                    or any(r["login"] in self.sweep.COPILOT_REVIEWERS for r in pr["requested_reviewers"])):
                raise Pending("Pending Copilot review", "review")
            threads = self.sweep.with_group_history(self.repo, number, self.threads(number), timeline, can_write,
                                                    graphql=self.graphql)
            if self.sweep.review_thread_counts(threads, can_write, self.sweep.lock_times(timeline))[0]:
                raise Ineligible("Unresolved review or pending triage decision")
            path = f"actions/workflows/{self.sweep.TRIAGE_WORKFLOW}/runs"
            triage = self.pages(f"{path}?created=%3E%3D{quote(pr['created_at'])}", "workflow_runs")
            for run in triage:
                if run.get("status") == "completed":
                    continue
                match = self.sweep.RUN_TITLE.search(run.get("display_title") or "")
                if (not match or int(match[1]) == number
                        or any(p["number"] == number for p in run.get("pull_requests", []))):
                    raise Ineligible("Queued, active or ambiguous review triage")
            return recovery.Snapshot(head["repo"]["id"], number, head["ref"], head["sha"], base["sha"],
                                     base["ref"], issue, feature, agent, approver)
        except (KeyError, TypeError, AttributeError, IndexError):
            raise Unavailable("Malformed GitHub evidence") from None

    def _revision(self, snapshot: recovery.Snapshot, path: str, workflow: recovery.Workflow,
                  default_sha: str) -> tuple[str, str, str, bool]:
        pr = self.request([f"repos/{self.repo}/pulls/{snapshot.number}"])
        if (pr["number"] != snapshot.number or pr["head"]["sha"] != snapshot.head
                or pr["base"]["sha"] != snapshot.base):
            raise Ineligible("PR revision changed while observing CI")
        merge = pr["merge_commit_sha"]
        if not merge or merge == snapshot.head or not re.fullmatch(r"[0-9a-f]{40}", merge):
            raise Ineligible("Missing test merge; request fresh CI")
        commit = self.request([f"repos/{self.repo}/git/commits/{merge}"])
        if commit["sha"] != merge or [p["sha"] for p in commit["parents"]] != [snapshot.base, snapshot.head]:
            raise Ineligible("Test merge has stale parents; request fresh CI")
        # pull_request loads the workflow from the merge even when its checkout tests the head.
        tested = merge if workflow.target == "merge" else snapshot.head
        owner, name = self.repo.split("/")
        files = self.graphql(WORKFLOW_QUERY, owner=owner, name=name, trusted=f"{default_sha}:{path}",
                             head=f"{snapshot.head}:{path}", source=f"{merge}:{path}")["repository"]
        trusted = files["trusted"]
        if (files["defaultBranchRef"]["target"]["oid"] != default_sha or trusted["isTruncated"] is not False
                or not re.fullmatch(r"[0-9a-f]{40}", trusted["oid"]) or not trusted["text"]
                or any(files[key]["oid"] != trusted["oid"] for key in ("head", "source"))):
            raise Ineligible("Workflow is not the reviewed default-branch version")
        titles = [line for line in trusted["text"].splitlines() if line.startswith("run-name:")]
        bound = titles == ["run-name: sdd-ci-merge-${{ github.sha }}"]
        if workflow.target == "merge" and not bound:
            raise Ineligible("No reviewed merge revision binding; request fresh CI")
        return tested, merge, trusted["oid"], bound

    def _original_source(self, original: dict, snapshot: recovery.Snapshot, path: str,
                         merge: str, trusted_oid: str, bound: bool) -> None:
        # GitHub commonly reports the PR head as head_commit. It is not the workflow source, and a
        # display title alone is workflow-controlled, so a bound title needs matching head_commit identity.
        source = (original.get("head_commit") or {}).get("id")
        if bound:
            title = re.fullmatch(r"sdd-ci-merge-([0-9a-f]{40})", original.get("display_title") or "")
            if not title or source != title[1]:
                raise Ineligible("Unverified original workflow revision; request fresh CI")
        if not source or source == snapshot.head or not re.fullmatch(r"[0-9a-f]{40}", source):
            raise Ineligible("Missing original workflow source; request fresh CI")
        if source == merge:
            return  # Already verified the current merge's parents and workflow blob.
        commit = self.request([f"repos/{self.repo}/git/commits/{source}"])
        parents = _rows(commit["parents"])
        if commit["sha"] != source or len(parents) != 2 or parents[1]["sha"] != snapshot.head:
            raise Ineligible("Cannot attribute the original workflow source to this head")
        blob = self.request([f"repos/{self.repo}/contents/{quote(path, safe='/')}?ref={source}"])
        if blob["type"] != "file" or blob["path"] != path or blob["sha"] != trusted_oid:
            raise Ineligible("The original workflow differs from the reviewed definition; request fresh CI")

    def _checks(self, number: int, sha: str) -> list[dict]:
        owner, name = self.repo.split("/")

        def page(**cursor):
            data = self.graphql(CHECKS_QUERY, owner=owner, name=name, sha=sha, pr=number, **cursor)
            commit = data["repository"]["object"]
            if commit["oid"] != sha:
                raise Ineligible("Wrong commit for CI checks")
            rollup = commit["statusCheckRollup"]
            if rollup is None and not cursor:
                return {"nodes": [], "pageInfo": {"hasNextPage": False}}
            return rollup["contexts"]

        return list(self.connection(page))

    def _jobs(self, path: str, run_id: int, attempt: int, head: str) -> tuple[recovery.Job, ...]:
        jobs = []
        for raw in self.pages(f"{path}/jobs", "jobs"):
            check = re.fullmatch(rf"https://api\.github\.com/repos/{re.escape(self.repo)}/check-runs/([1-9]\d*)",
                                 raw["check_run_url"])
            if (not check or raw["run_id"] != run_id or raw["run_attempt"] != attempt or raw["head_sha"] != head
                    or not isinstance(raw["name"], str) or not raw["name"] or raw["status"] != "completed"
                    or not isinstance(raw["conclusion"], str)):
                raise Ineligible("Job does not match the completed CI attempt")
            rows = _rows(raw["steps"])
            steps = tuple(s["name"] for s in rows if s["conclusion"] == "failure")
            uncertain = any(s["status"] != "completed" or s["conclusion"] not in ("success", "failure", "skipped")
                            for s in rows) or sum(s["name"] in steps for s in rows) != len(steps)
            jobs.append(recovery.Job(_id(raw["id"]), int(check[1]), raw["name"], raw["conclusion"],
                                     raw.get("runner_id") or 0, steps, uncertain))
        if not jobs or any(len({getattr(j, attr) for j in jobs}) != len(jobs) for attr in ("id", "check_id", "name")):
            raise Ineligible("Missing or ambiguous workflow jobs")
        return tuple(sorted(jobs, key=lambda job: job.id))

    def evidence(self, snapshot: recovery.Snapshot, path: str, workflow: recovery.Workflow,
                 default_sha: str) -> recovery.Evidence:
        """Join a reviewed policy entry to live checks, including jobs retained across partial reruns."""
        try:
            tested, merge, trusted_oid, bound = self._revision(snapshot, path, workflow, default_sha)
            filename = quote(path.rsplit("/", 1)[-1], safe="")
            registered = self.request([f"repos/{self.repo}/actions/workflows/{filename}"])
            if registered["path"] != path or registered["state"] != "active":
                raise Ineligible("Unregistered or disabled CI workflow")
            workflow_id = _id(registered["id"])
            runs = self.pages(f"actions/workflows/{workflow_id}/runs?event=pull_request&head_sha={snapshot.head}",
                              "workflow_runs")
            if not runs:
                raise Pending("Missing current CI run")
            if len(runs) != 1:
                raise Ineligible("Competing current CI runs")
            run = runs[0]
            run_id, attempt, suite_id = _id(run["id"]), _id(run["run_attempt"]), _id(run["check_suite_id"])
            _check_run(run, snapshot, path, workflow_id, run_id, attempt, tested)
            if attempt > 51:
                raise Ineligible("CI attempt history exceeds the platform limit")
            attempts = []
            effective = {}
            for n in range(1, attempt + 1):
                prefix = f"actions/runs/{run_id}/attempts/{n}"
                detail = self.request([f"repos/{self.repo}/{prefix}"])
                _check_run(detail, snapshot, path, workflow_id, run_id, n, tested)
                if workflow.target == "head":
                    if n == 1:
                        self._original_source(detail, snapshot, path, merge, trusted_oid, bound)
                    if bound and detail["display_title"] != run["display_title"]:
                        raise Ineligible("The retry does not match the original workflow source")
                if n == attempt and (detail["check_suite_id"] != suite_id or detail["conclusion"] != run["conclusion"]):
                    raise Ineligible("Inconsistent latest attempt")
                jobs = self._jobs(prefix, run_id, n, snapshot.head)
                attempts.append(jobs)
                effective.update({job.name: job for job in jobs})
            checks = self._checks(snapshot.number, snapshot.head)
            merge_checks = self._checks(snapshot.number, merge) if merge else []
            failed = recovery.current_failures(workflow, suite_id, effective, checks, merge_checks)
            if failed and run["conclusion"] != "failure":
                raise Ineligible("CI conclusion contradicts the failed required check")
            latest = self.request([f"repos/{self.repo}/actions/runs/{run_id}"])
            _check_run(latest, snapshot, path, workflow_id, run_id, attempt, tested)
            if latest["check_suite_id"] != suite_id or latest["conclusion"] != run["conclusion"]:
                raise Ineligible("CI changed during verification")
            history = tuple(attempts)
            previous = recovery.previous_failures(workflow, history)
            retried = tuple(job for job in history[-1] if job.name in previous and job.result == "success")
            return recovery.Evidence(workflow_id, run_id, suite_id, tested, history, failed, retried)
        except (KeyError, TypeError, AttributeError, IndexError):
            raise Ineligible("Missing or malformed CI evidence") from None

    def prove_repair(self, snapshot: recovery.Snapshot, repair: recovery.Action) -> None:
        """A later push by itself does not identify a corrective agent session."""
        if not repair.receipt or repair.agent_id == snapshot.agent_id or snapshot.head == repair.head:
            raise Ineligible("No new repair session and corrective push", Stop.NO_PROGRESS)
        run = self.request([f"repos/{self.repo}/actions/runs/{snapshot.agent_id}"])
        comparison = self.request([f"repos/{self.repo}/compare/{repair.head}...{snapshot.head}"])
        try:
            if (run["id"] != snapshot.agent_id or run["path"] != auto_continue.AGENT_PATH
                    or run["event"] != "dynamic" or run["head_repository"]["id"] != snapshot.repo_id
                    or run["head_branch"] != snapshot.branch or run["head_sha"] != repair.head
                    or run["status"] != "completed" or run["conclusion"] != "success"
                    or run["created_at"] < repair.requested_at):
                raise Ineligible("Cannot attribute the new head to a completed repair session")
            commits, files = _rows(comparison["commits"]), _rows(comparison["files"])
            if (comparison["status"] != "ahead" or comparison["merge_base_commit"]["sha"] != repair.head
                    or not commits or len(commits) != comparison["total_commits"] or commits[-1]["sha"] != snapshot.head
                    or not any(not f["filename"].startswith("specs/") for f in files)):
                raise Ineligible("No attributable corrective change beyond the feature ledger", Stop.NO_PROGRESS)
            corrective = False
            for commit in commits:
                sha = commit["sha"]
                if not re.fullmatch(r"[a-f0-9]{40}", sha):
                    raise Ineligible("Missing commit identity")
                ancestry = self.request([f"repos/{self.repo}/compare/{snapshot.base}...{sha}"])
                if ancestry["base_commit"]["sha"] != snapshot.base:
                    raise Ineligible("Cannot verify current base ancestry")
                if ancestry["status"] in ("behind", "identical") and sha != snapshot.head:
                    continue
                if ancestry["status"] not in ("ahead", "diverged"):
                    raise Ineligible("Missing or ambiguous repair ancestry")
                author, details = commit["author"], commit["commit"]
                if (author["type"] != "Bot" or author["login"] not in ("Copilot", "copilot-swe-agent[bot]")
                        or details["verification"]["verified"] is not True
                        or not run["created_at"] <= details["committer"]["date"] <= run["updated_at"]):
                    raise Ineligible("Unverified or competing commits on the repair branch")
                # An inherited file or merge alone is not evidence of a corrective change.
                if not corrective and len(_rows(commit["parents"])) == 1:
                    change = self.request([f"repos/{self.repo}/commits/{sha}"])
                    corrective = (change["sha"] == sha and any(
                        not f["filename"].startswith("specs/") for f in _rows(change["files"])))
            if not corrective:
                raise Ineligible("No branch-local corrective commit", Stop.NO_PROGRESS)
        except (KeyError, TypeError, AttributeError):
            raise Ineligible("Missing repair attribution evidence") from None

    def check_spec_activity(self, number: int) -> None:
        runs = self.pages("actions/workflows/sdd-spec-review.lock.yml/runs?exclude_pull_requests=false",
                          "workflow_runs")
        pending = False
        for run in runs:
            if run["status"] == "completed":
                continue
            linked = [item["number"] for item in _rows(run["pull_requests"])]
            if linked and number not in linked:
                continue
            pending = True
            if linked == [number] and run["status"] == "in_progress":
                raise Pending("Independent spec review is running", "review", running=True,
                              started_at=run.get("run_started_at") or "")
        if pending:
            raise Pending("An independent spec review may already be queued", "review")

    def review_needed(self, snapshot: recovery.Snapshot) -> recovery.Reviewer | None:
        try:
            pr = self.request([f"repos/{self.repo}/pulls/{snapshot.number}"])
            if pr["head"]["sha"] != snapshot.head or pr["base"]["sha"] != snapshot.base:
                raise Ineligible("Review target changed")
            branch = quote(snapshot.base_ref, safe="")
            base = self.request([f"repos/{self.repo}/branches/{branch}"])
            if base["commit"]["sha"] != snapshot.base:
                raise Ineligible("Required checks target a different base")
            rules = self.pages(f"rules/branches/{branch}")
            expected = recovery.expected_checks(rules, base["protection"]["required_status_checks"])
            merge = pr["merge_commit_sha"]
            if not merge or not re.fullmatch(r"[0-9a-f]{40}", merge):
                raise Ineligible("Invalid merge revision")
            commit = self.request([f"repos/{self.repo}/git/commits/{merge}"])
            if commit["sha"] != merge or [p["sha"] for p in commit["parents"]] != [snapshot.base, snapshot.head]:
                raise Ineligible("Required checks are not for the current test merge")
            effective = recovery.effective_checks(expected, self._checks(snapshot.number, snapshot.head),
                                                  self._checks(snapshot.number, merge))
            recovery.require_passing_checks(effective)
            self.check_spec_activity(snapshot.number)
            reviews = self.pages(f"pulls/{snapshot.number}/reviews")
            return recovery.missing_review(snapshot.head, reviews, self.sweep.GH_AW_FOOTER)
        except (KeyError, TypeError, AttributeError):
            raise Ineligible("Missing independent review evidence") from None

    def request_review(self, number: int, kind: recovery.Reviewer) -> None:
        if kind == "code":
            response = self._command(["pr", "edit", str(number), "--repo", self.repo,
                                      "--add-reviewer", "@copilot"], use_relay=True)
            if response.strip() != f"https://github.com/{self.repo}/pull/{number}":
                raise Ineligible("Copilot review request not confirmed")
        elif kind == "spec":
            labels = self.request(["--method", "POST", f"repos/{self.repo}/issues/{number}/labels",
                                   "-f", "labels[]=sdd:re-review"], use_relay=True)
            if not any(label.get("name") == "sdd:re-review" for label in _rows(labels)):
                raise Ineligible("Spec review request not confirmed")
        else:
            raise Ineligible("Unknown independent reviewer")


EDIT_QUERY = """query($id:ID!, $after:String) {
  node(id:$id) { ... on IssueComment {
    fullDatabaseId body author { login __typename } includesCreatedEdit
    userContentEdits(first:100, after:$after) { totalCount pageInfo { hasNextPage endCursor }
      nodes { id deletedAt editedAt editor { login __typename } } }
  } }
}"""


def _actions_bot(actor: dict) -> bool:
    return (actor.get("login") == "github-actions[bot]" and actor.get("type") == "Bot"
            or actor.get("login") == "github-actions" and actor.get("__typename") == "Bot")


class RecoveryStore:
    """Use only under the repository's serialized per-PR recovery job."""

    def __init__(self, api: GitHub, snapshot: recovery.Target, key: bytes, current: Callable[[], bool]):
        if not key:
            raise Ineligible("Missing recovery signing key", Stop.ACCESS)
        self.api = api
        self.snapshot = snapshot
        self.key = key
        self.current = current
        self.issue = f"issues/{snapshot.number}"

    def _recheck(self) -> None:
        if self.api.snapshot(self.snapshot.number) != self.snapshot or not self.current():
            raise Ineligible("PR ownership, settings or CI evidence changed")

    def _edit_count(self, comment: dict) -> int:
        metadata = None

        def load(**cursor):
            nonlocal metadata
            node = self.api.graphql(EDIT_QUERY, id=comment["node_id"], **cursor)["node"]
            history = node["userContentEdits"]
            page = (history["totalCount"], node["includesCreatedEdit"])
            if (str(node["fullDatabaseId"]) != str(comment["id"]) or node["body"] != comment["body"]
                    or not _actions_bot(node["author"]) or type(page[1]) is not bool
                    or metadata is not None and metadata != page):
                raise Ineligible("Recovery comment changed during inspection")
            metadata = page
            return history

        edits = list(self.api.connection(load))
        if (metadata is None or metadata[0] != len(edits) or len({e["id"] for e in edits}) != len(edits)
                or any(e["deletedAt"] is not None or not _actions_bot(e["editor"]) for e in edits)):
            raise Ineligible("Incomplete or untrusted recovery edit history")
        times = [e["editedAt"] for e in edits]
        if not all(times) or times != sorted(times, reverse=True):
            raise Ineligible("Out-of-order recovery edit history")
        return len(edits) - int(metadata[1])

    def _observe(self) -> tuple[bool, dict | None, int]:
        try:
            pr = self.api.request([f"repos/{self.api.repo}/pulls/{self.snapshot.number}"])
            if (pr["number"] != self.snapshot.number or pr["state"] != "open" or pr["draft"] is not False
                    or pr["head"]["repo"]["id"] != self.snapshot.repo_id or pr["head"]["ref"] != self.snapshot.branch
                    or pr["head"]["sha"] != self.snapshot.head):
                raise Ineligible("Recovery PR identity changed")
            tracked = any(label["name"] == recovery.TRACKED for label in _rows(pr["labels"]))
            events = [e for e in self.api.pages(f"{self.issue}/timeline")
                      if e["event"] in ("labeled", "unlabeled") and e["label"]["name"] == recovery.TRACKED]
            if (tracked != bool(events) or events and (len(events) != 1 or events[0]["event"] != "labeled"
                                                       or not _actions_bot(events[0]["actor"]))):
                raise Ineligible("Recovery tracking label or history changed")
            comments = [c for c in self.api.pages(f"{self.issue}/comments")
                        if _actions_bot(c["user"]) and recovery.STATE_MARKER in c["body"]]
            if len(comments) > 1 or (comments and not tracked):
                raise Ineligible("Ambiguous recovery comment ownership")
            if not comments:
                return tracked, None, 0
            return tracked, comments[0], self._edit_count(comments[0])
        except (KeyError, TypeError, AttributeError, IndexError):
            raise Ineligible("Malformed recovery comment history") from None

    def _read(self, comment: dict | None, edits: int) -> recovery.State:
        if not comment:
            raise Ineligible("Recovery status disappeared; do not reset the budget")
        return recovery.read_state(comment["body"], self.key, self.snapshot.repo_id, self.snapshot.number,
                                   comment["id"], edits)

    def _write(self, method: str, path: str, field: str):
        return self.api.request(["--method", method, f"repos/{self.api.repo}/{path}", "-f", field])

    def open(self) -> recovery.State:
        tracked, comment, edits = self._observe()
        if tracked:
            return self._read(comment, edits)
        self._recheck()
        self._write("POST", f"{self.issue}/labels", f"labels[]={recovery.TRACKED}")
        if self._observe() != (True, None, 0):
            raise Ineligible("Could not confirm exclusive recovery initialization")
        # The returned comment ID is needed to sign the first record. A crash here must not reset it.
        placeholder = f"CI recovery: initializing\n\n{recovery.STATE_MARKER}pending -->"
        self._recheck()
        created = self._write("POST", f"{self.issue}/comments", f"body={placeholder}")
        _, comment, edits = self._observe()
        if (not comment or not isinstance(created, dict) or created.get("id") != comment["id"]
                or edits != 0 or comment["body"] != placeholder):
            raise Ineligible("Could not verify new recovery comment")
        initial = recovery.State(self.snapshot.repo_id, self.snapshot.number, comment["id"], 1)
        self._recheck()
        return self._persist(initial, "CI recovery: tracking")

    def existing(self) -> recovery.State | None:
        tracked, comment, edits = self._observe()
        return self._read(comment, edits) if tracked else None

    def _body(self, state: recovery.State, status: str, evidence: recovery.Evidence | None = None) -> str:
        return state.render(recovery.mobile_status(self.api.repo, self.snapshot.head, state, status,
                                                   evidence or self.api.failure), self.key)

    def _persist(self, state: recovery.State, status: str, evidence: recovery.Evidence | None = None) -> recovery.State:
        body = self._body(state, status, evidence)
        self._write("PATCH", f"issues/comments/{state.comment_id}", f"body={body}")
        _, comment, edits = self._observe()
        if not comment or self._read(comment, edits) != state or comment["body"] != body:
            raise Ineligible("Could not verify persisted recovery state")
        return state

    def _compare(self, expected: recovery.State) -> None:
        _, comment, edits = self._observe()
        if self._read(comment, edits) != expected:
            raise Ineligible("Recovery state changed; discard this decision")

    def _reserve(self, expected: recovery.State, reservation: recovery.State, status: str) -> recovery.State:
        self._recheck()
        self._compare(expected)
        pending = self._persist(reservation, status)
        self._recheck()
        self._compare(pending)
        return pending

    def reserve(self, expected: recovery.State, action: recovery.Action, settings: recovery.Settings) -> recovery.State:
        if (not isinstance(self.snapshot, recovery.Snapshot) or action.head != self.snapshot.head
                or action.agent_id != self.snapshot.agent_id):
            raise Ineligible("Reservation no longer matches the observed revision or agent")
        return self._reserve(expected, expected.reserve(action, settings), f"CI recovery: {action.kind} reserved")

    def review(self, state: recovery.State, kind: recovery.Reviewer, now: str) -> None:
        request = recovery.ReviewRequest(self.snapshot.head, kind, now)
        if any(r.head == request.head and r.kind == kind for r in state.reviews):
            raise Ineligible("Review already reserved for this revision")
        actor = self.api.relay_actor()
        reserved = replace(state, edits=state.edits + 1, reviews=(*state.reviews, request), deadline=None)
        self._reserve(state, reserved, f"CI recovery: {kind} review reserved")
        if self.api.relay_actor() != actor:
            raise Ineligible("Relay identity changed before review request")
        self.api.request_review(self.snapshot.number, kind)
        self._compare(reserved)
        confirmed = replace(reserved, edits=reserved.edits + 1,
                            reviews=(*state.reviews, replace(request, confirmed=True)),
                            deadline=recovery.Deadline(request.head, "review", now))
        self._persist(confirmed, f"CI recovery: waiting for {kind} review on `{request.head[:12]}`")

    def verified(self, state: recovery.State, passed: tuple[recovery.Evidence, ...]) -> None:
        status = "CI recovery: verified by CI and independent reviews. Maintainer decides on merge."
        self._recheck()
        _, comment, edits = self._observe()
        if not comment or self._read(comment, edits) != state:
            raise Ineligible("Recovery state changed before recording verification")
        actions = state.settled_retries(self.snapshot.head, passed)
        actions = tuple(replace(a, completed=True, verified_on=self.snapshot.head)
                        if a.kind == "repair" and not a.completed else a for a in actions)
        if (state.verified_head != self.snapshot.head or state.deadline is not None or actions != state.actions
                or comment["body"] != self._body(state, status)):
            updated = replace(state, edits=state.edits + 1, verified_head=self.snapshot.head,
                              deadline=None, actions=actions)
            self._persist(updated, status)

    def confirm(self, pending: recovery.State, receipt: int) -> recovery.State:
        # A successful request can itself make the PR busy. Verify identity and history, not idleness.
        self._compare(pending)
        return self._persist(pending.confirm(receipt),
                             f"CI recovery: {pending.actions[-1].kind} requested. Wait for fresh evidence.")

    def record_pass(self, expected: recovery.State, passed: tuple[recovery.Evidence, ...], *,
                    stopped: bool = False) -> None:
        evidence = passed[0]
        status = f"CI recovery: retry passed for `{evidence.revision[:12]}`. No repair needed."
        self._recheck()
        _, comment, edits = self._observe()
        if not comment or self._read(comment, edits) != expected:
            raise Ineligible("Recovery state changed before recording the retry outcome")
        actions = expected.settled_retries(self.snapshot.head, passed)
        if actions != expected.actions or comment["body"] != self._body(expected, status, evidence):
            updated = replace(expected, edits=expected.edits + 1, deadline=None, manual_pass=stopped, actions=actions)
            self._persist(updated, status, evidence)

    def wait(self, state: recovery.State, pending: Pending, now: str) -> None:
        waiting = state.wait_for(self.snapshot.head, pending.stage, now, running=pending.running,
                                 started_at=pending.started_at)
        if waiting != state and self.current():
            self._compare(state)
            self._persist(waiting, f"CI recovery: waiting for {pending.stage}. No action needed yet.")

    def alert(self, state: recovery.State, stop: Stop, people: list[str]) -> None:
        """Reserve the alert before mentioning anyone; never replay a lost receipt."""
        failure = self.api.failure
        last = next((a for a in reversed(state.actions) if a.head == self.snapshot.head), None)
        origin = failure or last
        alert = recovery.Alert(self.snapshot.head, stop.name, run_id=origin.run_id if origin else 0,
                               attempt=origin.attempt if origin else 0, revision=origin.revision if origin else "")
        for prior in state.alerts:
            if prior.head == alert.head and prior.reason == alert.reason:
                if not prior.receipt:
                    raise Ineligible("Unconfirmed maintainer notification", Stop.ACCESS)
                return
        if not self.current():
            return
        status = f"CI recovery stopped: {stop.summary}. {stop.remedy}"
        reserved = replace(state, edits=state.edits + 1, alerts=(*state.alerts, alert),
                           deadline=None, manual_pass=False)
        self._compare(state)
        self._persist(reserved, status)
        if not self.current():
            raise Ineligible("Recovery disabled before notification")
        self._compare(reserved)
        mentions = notify.mention_line([p for p in people if notify.LOGIN_RE.fullmatch(p)])
        message = recovery.mobile_status(self.api.repo, self.snapshot.head, reserved, status, self.api.failure)
        body = f"{mentions or 'Maintainer action needed'}\n\n{message}"
        response = self._write("POST", f"{self.issue}/comments", f"body={body}")
        if (not isinstance(response, dict) or response.get("body") != body
                or not isinstance(response.get("user"), dict) or not _actions_bot(response["user"])):
            raise Ineligible("Notification not confirmed", Stop.ACCESS)
        confirmed = replace(alert, receipt=_id(response.get("id")))
        self._compare(reserved)
        self._persist(replace(reserved, edits=reserved.edits + 1, alerts=(*state.alerts, confirmed)), status)


@dataclass(frozen=True)
class RetryResult:
    outcome: Literal["idle", "waiting", "requested", "cleared", "persistent", "repair_requested",
                     "review_requested", "verified", "stopped", "blocked"]
    evidence: recovery.Evidence | None = None
    waiting_for: str = ""


def reconcile_retry(api: GitHub, snapshot: recovery.Snapshot, policy: dict[str, recovery.Workflow],
                    default_sha: str, settings: recovery.Settings | None, key: bytes,
                    enabled: Callable[[], bool], now: str) -> RetryResult:
    """Take at most one guarded retry action. A later observation verifies its result."""
    if settings is None or not enabled():
        return RetryResult("idle")

    def observe():
        return {path: api.evidence(snapshot, path, workflow, default_sha) for path, workflow in policy.items()}

    observed = observe()
    api.failure = next((item for item in observed.values() if item.failed), None)
    candidates = [(recovery.retry_disposition(policy[path], result), result) for path, result in observed.items()]
    failures = [candidate for candidate in candidates if candidate[1].failed]
    if len(failures) > 1:
        raise Ineligible("Multiple failing workflows need manual attribution")
    affected = failures or [candidate for candidate in candidates if candidate[0] == "cleared"]
    if not affected:
        return RetryResult("idle")
    outcome, evidence = affected[0]
    if not settings.retries:
        raise Ineligible("Automatic retry disabled; handle CI manually", Stop.MANUAL)
    store = RecoveryStore(api, snapshot, key, lambda: enabled() and observe() == observed)
    state = store.open()
    state.require_receipts()
    for prior in state.actions:
        if prior.kind != "retry":
            continue
        matched = next((item for _, item in affected if item.workflow_id == prior.workflow_id
                        and item.revision == prior.revision), None)
        if matched is None:
            continue
        if prior.head != snapshot.head or prior.run_id != matched.run_id or prior.attempt > matched.attempt:
            raise Ineligible("Current run conflicts with the reserved retry")
        original = {job.id: job.name for job in matched.attempts[prior.attempt - 1] if job.result == "failure"}
        repeated = {job.name for job in matched.attempts[-1]}
        if not all(original.get(job_id) in repeated for job_id in prior.jobs):
            raise Ineligible("No equivalent attempt for the originally reserved jobs")
        if prior.attempt == matched.attempt:
            return RetryResult("waiting", matched, "retry")
        if outcome == "retry":
            raise Ineligible("The earlier retry cannot be verified")
    if outcome == "cleared":
        store.record_pass(state, tuple(item for _, item in affected))
        return RetryResult("cleared", evidence)
    if outcome == "persistent":
        return RetryResult("persistent", evidence)
    action = recovery.Action("retry", evidence.workflow_id, evidence.revision, snapshot.head, evidence.run_id,
                             evidence.attempt, tuple(job.id for job in evidence.failed), snapshot.agent_id, now)
    pending = store.reserve(state, action, settings)
    api._submit_retry(action)
    store.confirm(pending, action.run_id)
    return RetryResult("requested", evidence)


def reconcile_repair(api: GitHub, snapshot: recovery.Snapshot, policy: dict[str, recovery.Workflow],
                     default_sha: str, settings: recovery.Settings | None, key: bytes,
                     enabled: Callable[[], bool], now: str) -> RetryResult:
    result = reconcile_retry(api, snapshot, policy, default_sha, settings, key, enabled, now)
    if result.outcome != "persistent" or settings is None or result.evidence is None:
        return result
    if not settings.repairs:
        raise Ineligible("Retry-only policy; repair manually", Stop.MANUAL)
    evidence = result.evidence

    def observe():
        return {path: api.evidence(snapshot, path, workflow, default_sha) for path, workflow in policy.items()}

    observed = observe()
    matches = [path for path, item in observed.items() if item.failed]
    if len(matches) != 1 or observed[matches[0]] != evidence:
        raise Ineligible("CI changed before repair")
    failures = recovery.actionable_failures(policy[matches[0]], evidence)
    store = RecoveryStore(api, snapshot, key, lambda: enabled() and observe() == observed)
    state = store.open()
    prior = [item for item in state.actions if item.kind == "repair"]
    if any(item.head == snapshot.head for item in prior):
        return RetryResult("waiting", evidence, "repair")
    if len(prior) >= settings.repairs:
        raise Ineligible("PR repair budget exhausted", Stop.BUDGET)
    action = recovery.Action("repair", evidence.workflow_id, evidence.revision, snapshot.head, evidence.run_id,
                             evidence.attempt, tuple(job.id for job in evidence.failed), snapshot.agent_id, now,
                             failures=failures)
    body = recovery.repair_body(api.repo, snapshot, action, len(prior) + 1, settings.repairs)
    actor = api.relay_actor()
    pending = store.reserve(state, action, settings)
    if api.relay_actor() != actor:
        raise Ineligible("Relay identity changed before repair")
    issue = f"repos/{api.repo}/issues/{snapshot.number}"
    posted = api.request(["--method", "POST", f"{issue}/comments", "-f", f"body={body}"], use_relay=True)
    if (not isinstance(posted, dict) or posted.get("body") != body
            or posted.get("issue_url") != f"https://api.github.com/{issue}"
            or not isinstance(posted.get("user"), dict) or posted["user"].get("id") != actor):
        raise Ineligible("Repair request not confirmed; reconcile manually")
    store.confirm(pending, _id(posted.get("id")))
    return RetryResult("repair_requested", evidence)


def _stopped_result(api: GitHub, snapshot: recovery.Snapshot, policy: dict[str, recovery.Workflow],
                    default_sha: str, key: bytes, enabled: Callable[[], bool], state: recovery.State,
                    alert: recovery.Alert) -> RetryResult:
    """After a stop the only permitted mutation is the signed status."""
    if not alert.run_id or any(not a.receipt for a in state.actions) or any(not r.confirmed for r in state.reviews):
        return RetryResult("stopped")

    def observe():
        return {path: api.evidence(snapshot, path, workflow, default_sha) for path, workflow in policy.items()}

    try:
        observed = observe()
        passed = [item for path, item in observed.items()
                  if item.run_id == alert.run_id and item.revision == alert.revision and item.attempt > alert.attempt
                  and recovery.retry_disposition(policy[path], item) == "cleared"]
    except Ineligible as error:
        if error.stop == Stop.ACCESS:
            raise
        # Stale or incomplete CI cannot clear the existing stop.
    else:
        if len(passed) == 1 and not any(item.failed for item in observed.values()):
            store = RecoveryStore(api, snapshot, key, lambda: enabled() and observe() == observed)
            store.record_pass(state, tuple(passed), stopped=True)
            return RetryResult("cleared", passed[0])
    if state.manual_pass:
        store = RecoveryStore(api, snapshot, key, enabled)
        store._recheck()
        store._compare(state)
        store._persist(replace(state, edits=state.edits + 1, manual_pass=False),
                       "CI recovery stopped. Recheck the latest attempt manually.")
    return RetryResult("stopped")


def reconcile_ci(api: GitHub, snapshot: recovery.Snapshot, policy: dict[str, recovery.Workflow],
                 default_sha: str, settings: recovery.Settings | None, key: bytes,
                 enabled: Callable[[], bool], now: str) -> RetryResult:
    """Verify a tracked repair or reconcile eligible CI, never initiate two requests in one sweep."""
    if settings is None or not enabled():
        return RetryResult("idle")
    if not policy:
        raise Ineligible("Missing recovery workflow policy")
    state = RecoveryStore(api, snapshot, key, enabled).existing()
    if state:
        if any(not alert.receipt for alert in state.alerts):
            raise Ineligible("Unconfirmed maintainer notification", Stop.ACCESS)
        stop = next((alert for alert in reversed(state.alerts) if alert.head == snapshot.head), None)
        if stop:
            return _stopped_result(api, snapshot, policy, default_sha, key, enabled, state, stop)
        state.check_repair_progress(snapshot.head, snapshot.agent_id)
    repairs = [a for a in state.actions if a.kind == "repair"
               and (not a.completed or a.verified_on == snapshot.head)] if state else []
    if not state or not repairs or (state.verified_head and state.verified_head != snapshot.head):
        return reconcile_repair(api, snapshot, policy, default_sha, settings, key, enabled, now)
    repair = repairs[-1]
    if snapshot.head == repair.head and snapshot.agent_id == repair.agent_id:
        return RetryResult("waiting", waiting_for="repair")
    api.prove_repair(snapshot, repair)

    def observe():
        return tuple(api.evidence(snapshot, path, workflow, default_sha) for path, workflow in policy.items())

    observed = observe()
    for prior in repairs:
        replacement = [item for item in observed if item.workflow_id == prior.workflow_id]
        if (len(replacement) != 1 or replacement[0].run_id == prior.run_id
                or replacement[0].revision == prior.revision):
            raise Ineligible("The repaired revision needs fresh CI from the original workflow")
    if any(item.failed for item in observed):
        return reconcile_repair(api, snapshot, policy, default_sha, settings, key, enabled, now)
    # A passing summary can hide a previously failed contributor skipped by a partial rerun.
    for workflow, evidence in zip(policy.values(), observed, strict=True):
        recovery.retry_disposition(workflow, evidence)
        for prior in repairs:
            if evidence.workflow_id == prior.workflow_id:
                recovery.require_repaired_jobs(workflow, evidence, prior.failures)
    needed = api.review_needed(snapshot)
    store = RecoveryStore(api, snapshot, key, lambda: enabled() and observe() == observed
                          and api.review_needed(snapshot) == needed)
    if needed is None:
        store.verified(state, observed)
        return RetryResult("verified")
    if any(review.head == snapshot.head and review.kind == needed for review in state.reviews):
        return RetryResult("waiting", waiting_for="review")
    store.review(state, needed, now)
    return RetryResult("review_requested")


def _tracked_target(api: GitHub, number: int) -> recovery.Target | None:
    """Allow reporting on an existing incident during a human gate or an active session, never new work."""
    pr = api.request([f"repos/{api.repo}/pulls/{number}"])
    try:
        head = pr["head"]
        if (pr["number"] != number or pr["state"] != "open" or pr["draft"] is not False
                or head["repo"]["full_name"] != api.repo or not head["ref"].startswith("copilot/")
                or not any(label["name"] == recovery.TRACKED for label in _rows(pr["labels"]))):
            return None
        return recovery.Target(_id(head["repo"]["id"]), number, head["ref"], head["sha"])
    except (KeyError, TypeError, AttributeError):
        raise Ineligible("Missing tracked PR identity") from None


def _report(store: RecoveryStore, problem: Ineligible, now: str, people: list[str]) -> RetryResult:
    if not store.current():
        return RetryResult("idle")
    state = store.existing()
    if state is None:
        if isinstance(problem, Pending):
            return RetryResult("waiting", waiting_for=problem.stage)
        if problem.stop == Stop.ACCESS:
            raise problem
        if not isinstance(store.snapshot, recovery.Snapshot):
            raise Ineligible("Cannot initialize a report before verifying eligibility")
        state = store.open()
    if any(not alert.receipt for alert in state.alerts):
        raise Ineligible("Unconfirmed maintainer notification", Stop.ACCESS)
    stop = problem.stop
    try:
        state.require_receipts()
        if isinstance(problem, Pending):
            if any(a.head == store.snapshot.head for a in state.alerts):
                return RetryResult("stopped")
            if problem.stage == "repair" and (state.verified_head or not any(
                    action.kind == "repair" for action in state.actions)):
                return RetryResult("idle")
            store.wait(state, problem, now)
            return RetryResult("waiting", waiting_for=problem.stage)
    except Ineligible as error:
        if error.stop not in (Stop.NO_START, Stop.TIMEOUT, Stop.UNCERTAIN):
            raise
        stop = error.stop
    store.alert(state, stop, people)
    return RetryResult("stopped")


def _overdue(store: RecoveryStore, now: str, people: list[str]) -> RetryResult:
    """A skipped or unusable observation of a tracked incident still enforces its existing clock, never a new one."""
    if not store.current():
        return RetryResult("idle")
    state = store.existing()
    if state is None:
        return RetryResult("idle")
    if any(not alert.receipt for alert in state.alerts):
        raise Ineligible("Unconfirmed maintainer notification", Stop.ACCESS)
    if any(alert.head == store.snapshot.head for alert in state.alerts):
        return RetryResult("stopped")
    old = state.deadline
    try:
        state.require_receipts()
        if not old or (old.head != store.snapshot.head and old.stage != "repair"):
            return RetryResult("idle")
        state.wait_for(old.head, old.stage, now, started_at=old.started_at, running=bool(old.started_at))
        return RetryResult("waiting", waiting_for=old.stage)
    except Ineligible as error:
        if error.stop not in (Stop.NO_START, Stop.TIMEOUT, Stop.UNCERTAIN):
            raise
        store.alert(state, error.stop, people)
        return RetryResult("stopped")


def monitor(api: GitHub, number: int, policy: dict[str, recovery.Workflow], default_sha: str,
            settings: recovery.Settings | None, key: bytes, enabled: Callable[[], bool], now: str,
            maintainers: str, codeowners: str, report_error: Callable[[str], None]) -> RetryResult:
    """One observation. The caller must fail the job on `blocked` and expose the safe operator summary."""
    api.failure = None
    if settings is None:
        return RetryResult("idle")
    try:
        if not enabled():
            return RetryResult("idle")
        people = notify.maintainers(maintainers, codeowners)
        try:
            snapshot = api.snapshot(number)
        except Ineligible as problem:
            if problem.stop == Stop.ACCESS:
                raise
            unavailable = isinstance(problem, Unavailable)
            if not unavailable and not isinstance(problem, Pending) and problem.stop != Stop.DESIGN:
                return RetryResult("idle")
            target = _tracked_target(api, number)
            if not target:
                return RetryResult("idle")
            store = RecoveryStore(api, target, key, enabled)
            if unavailable:
                return _overdue(store, now, people)
            return _report(store, problem, now, people)
        store = RecoveryStore(api, snapshot, key, enabled)
        try:
            result = reconcile_ci(api, snapshot, policy, default_sha, settings, key, enabled, now)
        except Ineligible as problem:
            return _report(store, problem, now, people)
        if result.outcome == "waiting":
            return _report(store, Pending("Awaiting requested work", result.waiting_for), now, people)
        return result
    except Ineligible as error:
        report_error(f"PR #{number}: CI recovery blocked. {error.stop.summary}. "
                     "Check permissions and the signed status history before intervening manually.")
        return RetryResult("blocked")


def _transport(token: str) -> Callable[..., str]:
    # Do not pass the signing key or the other identity to gh.
    environment = {k: v for k, v in os.environ.items()
                   if k not in ("SDD_CI_STATE_KEY", "SDD_CI_VARIABLES_TOKEN", "RELAY_TOKEN", "GH_TOKEN", "GITHUB_TOKEN")}
    environment.update(GH_TOKEN=token, GH_PROMPT_DISABLED="1")

    def run(args: list[str], *, timeout: float) -> str:
        return subprocess.run(["gh", *args], check=True, capture_output=True, text=True,
                              encoding="utf-8", env=environment, timeout=timeout).stdout

    return run


def _still_enabled(api: GitHub, branch: str, sha: str, settings: recovery.Settings) -> bool:
    """A queued workflow's vars context can predate opt-out or lower limits."""
    tip = api.request([f"repos/{api.repo}/branches/{quote(branch, safe='')}"])
    if not isinstance(tip, dict) or not isinstance(tip.get("commit"), dict) or not tip["commit"].get("sha"):
        raise Ineligible("Default branch unavailable", Stop.ACCESS)
    if tip["commit"]["sha"] != sha:
        return False
    pages = api.variable_pages()
    rows = [v for page in pages for v in _rows(page.get("variables"))]
    if not pages or any(page.get("total_count") != len(rows) for page in pages):
        raise Ineligible("Incomplete recovery settings", Stop.ACCESS)
    values = {v["name"]: v["value"] for v in rows if isinstance(v.get("name"), str) and isinstance(v.get("value"), str)}
    if len(values) != len(rows):
        raise Ineligible("Ambiguous recovery settings", Stop.ACCESS)
    return (recovery.parse_settings(values) == settings
            and values.get("GH_AW_GITHUB_BLOCKED_USERS", "") == os.environ.get("BLOCKED_USERS", "")
            and values.get("SDD_MAINTAINERS", "") == os.environ.get("SDD_MAINTAINERS", ""))


def run_from_environment(sweep: ModuleType) -> int:
    env = os.environ
    branch = env.get("DEFAULT_BRANCH", "")
    if (env.get("AGENTIC_WORKFLOWS") != "on" or env.get("SDD_AUTO_FIX_CI") != "on"
            or env.get("GITHUB_EVENT_NAME") not in TRUSTED_EVENTS or not branch
            or env.get("GITHUB_REF") != f"refs/heads/{branch}" or env.get("GITHUB_HEAD_REF")
            or env.get("HANDOFF") or env.get("RECOVERY_WAITER", "") not in ("", "false")
            or env.get("DRY_RUN") in ("1", "true")):
        return 0

    def summary(text: str) -> None:
        print(text)
        if path := env.get("GITHUB_STEP_SUMMARY"):
            with open(path, "a", encoding="utf-8") as handle:
                handle.write(f"### CI recovery\n\n{text}\n")

    repo, number, sha = env.get("GITHUB_REPOSITORY", ""), env.get("PR", ""), env.get("GITHUB_SHA", "")
    if (not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or not re.fullmatch(r"[1-9][0-9]{0,9}", number)
            or not re.fullmatch(r"[a-f0-9]{40}", sha) or env.get("GITHUB_SERVER_URL") != "https://github.com"):
        summary("CI recovery blocked. Verify the GitHub.com repository, PR number and default branch revision.")
        return 1
    key = env.get("SDD_CI_STATE_KEY", "").encode()
    identities = {env.get(name, "") for name in ("GH_TOKEN", "RELAY_TOKEN", "SDD_CI_VARIABLES_TOKEN", "SDD_CI_STATE_KEY")}
    if len(identities) != 4 or not all(value.strip() for value in identities) or len(key) < 32:
        summary(f"PR #{number}: CI recovery blocked. Check the distinct signing key, relay and Variables reader.")
        return 1
    try:
        settings = recovery.parse_settings(env)
        if settings is None:
            return 0
        if POLICY_PATH.is_symlink():
            raise ValueError("Expected a regular policy file")
        policy = recovery.parse_policy(POLICY_PATH.read_text(encoding="utf-8"))
        owners = Path(".github/CODEOWNERS")
        codeowners = owners.read_text(encoding="utf-8") if owners.is_file() else ""
    except (OSError, ValueError):
        summary(f"PR #{number}: CI recovery blocked. Check the default-branch policy, limits and CODEOWNERS.")
        return 1
    api = GitHub(repo, _transport(env["GH_TOKEN"]), sweep, blocked_users=env.get("BLOCKED_USERS", ""),
                 relay=_transport(env["RELAY_TOKEN"]), variables=_transport(env["SDD_CI_VARIABLES_TOKEN"]), timeout=240)
    try:
        result = monitor(api, int(number), policy, sha, settings, key,
                         lambda: _still_enabled(api, branch, sha, settings),
                         datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                         env.get("SDD_MAINTAINERS", ""), codeowners, summary)
    except ValueError:
        summary(f"PR #{number}: CI recovery blocked. Recheck live settings and GitHub response formats.")
        return 1
    if result.outcome == "blocked":
        return 1
    summary(f"PR #{number}: {result.outcome}.")
    return 0
