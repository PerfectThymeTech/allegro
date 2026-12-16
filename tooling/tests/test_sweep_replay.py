"""Deterministic queue accounting, not a prediction of GitHub runner availability.

The baseline is sdd-triage-sweep.yml at c698dfee. Each burst starts with a
running check. The other events arrive while it is publishing, and all their
lookups finish before its lock is released. Separate bursts do not overlap.
"""

import os
import re
import sys
import unittest
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path
from unittest.mock import patch

from tooling.tests import test_continuation_wait as handoff_tests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci"))
import triage_sweep  # noqa: E402


WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows/sdd-triage-sweep.yml"
QUEUE_BRANCH = "gh-readonly-queue/main/pr-14-abcdef"


@dataclass(frozen=True)
class Event:
    second: int
    source: str
    targets: tuple[int, ...] = ()
    head: str = ""
    changes: tuple[tuple[int, str], ...] = ()
    wait: int = 0


@dataclass
class Counts:
    runs: int = 0
    sweep_runs: int = 0
    resolve: int = 0
    sweep: int = 0
    redundant: int = 0
    triages: int = 0
    waits: Counter = field(default_factory=Counter)
    effects: list = field(default_factory=list)

    @property
    def jobs(self):
        """Runner allocations for the sweep family, excluding upstream and downstream workflows."""
        return self.resolve + self.sweep + self.waits["review_jobs"] + self.waits["shutdown_jobs"]

    @property
    def held(self):
        return sum(value for key, value in self.waits.items() if key.endswith("_seconds"))


HEAD = "a" * 40
SHARED = (14, 15)
BURSTS = (
    (Event(0, "gates", SHARED, HEAD),
     Event(1, "ci", SHARED, HEAD),
     Event(2, "check", SHARED, HEAD, ((14, "decision A"),)),
     Event(3, "check", SHARED, HEAD),
     Event(4, "check", SHARED, HEAD, ((15, "decision B"),)),
     Event(5, "check", SHARED, HEAD),
     Event(6, "check", SHARED, HEAD)),
    (Event(0, "comment", (14,)),
     Event(1, "comment", (14,), changes=((14, "new review"),)),
     Event(2, "comment", (14,)),
     Event(3, "comment", (14,))),
    (Event(0, "check", (), "b" * 40), Event(1, "check", (), "b" * 40),
     Event(2, "check", (), "b" * 40), Event(3, "check", (), "b" * 40)),
    (Event(0, "gates", (16,), "c" * 40, ((16, "notice"),)),
     Event(1, "ci", (17,), "d" * 40, ((17, "new head"),))),
    (Event(0, "queue", (), "e" * 40),),
    (Event(0, "closed", (18,)),),
    (Event(0, "actions-check", (), HEAD),),
    (Event(0, "issue"),),
    (Event(0, "manual", (14,)),),
    (Event(0, "schedule", (14, 15, 16, 17)),),
    # Missing request recovered after the review was submitted but before
    # this run was created. The old creation-time floor forces a full wait.
    (Event(0, "review", (19,), changes=((19, "early review"),), wait=600),),
    (Event(0, "review", (20,), changes=((20, "delayed review"),), wait=80),),
)
EXPECTED = [(14, "decision A"), (15, "decision B"), (14, "new review"),
            (16, "notice"), (17, "new head"), (19, "early review"), (20, "delayed review"),
            (21, "relay 3"), (22, "relay 8")]


def baseline(events):
    """All admitted events resolve; only the last pending writer per PR survives."""
    return [event for event in events if event.source not in ("actions-check", "issue")]


def activity_key(context):
    """Exercise the workflow's ordered guard clauses, without executing YAML as code."""
    block = WORKFLOW.read_text(encoding="utf-8").split("\nconcurrency:\n", 1)[1].split("\njobs:", 1)[0]
    expression = " ".join(block.split("${{", 1)[1].split("}}", 1)[0].split())

    def matches(guard):
        prefix = re.fullmatch(r"!startsWith\(([\w.]+), '([^']+)'\)", guard)
        if prefix:
            return not context.get(prefix[1], "").startswith(prefix[2])
        name, operator, *value = guard.split() if " " in guard else (guard, "")
        actual = context.get(name, "")
        if not operator:
            return bool(actual)
        if operator not in ("==", "!=") or len(value) != 1:
            raise ValueError(f"Unsupported guard: {guard}")
        return (actual == value[0].strip("'")) == (operator == "==")

    for clause in expression.split(" || "):
        *guards, key = clause.split(" && ")
        if all(matches(guard) for guard in guards):
            if key == "'schedule'":
                return "schedule"
            match = re.fullmatch(r"format\('(\w+)-\{0\}', ([\w.]+)\)", key)
            if not match:
                raise ValueError(f"Unsupported key: {key}")
            return match[1], context[match[2]]
    raise ValueError("Missing isolated fallback")


def subscribed(event):
    if event.source not in ("ci", "gates", "queue", "triage"):
        return True
    ci = WORKFLOW.with_name("ci.yml").read_text(encoding="utf-8")
    ci_name = re.search(r"^name: (.+)$", ci, re.M)[1]
    source = {"ci": ci_name, "gates": "SDD gates", "queue": ci_name, "triage": "SDD review triage"}[event.source]
    triggers = WORKFLOW.read_text(encoding="utf-8").split("\n  workflow_run:\n")[1].split("\n  check_run:")[0]
    workflows = re.search(r"workflows: \[(.+)\]", triggers)[1].split(", ")
    ignored = re.findall(r'^      - "(.+)"$', triggers.partition("    branches-ignore:")[2], re.M)
    branch = QUEUE_BRANCH if event.source == "queue" else "feature/topic"
    return source in workflows and not any(fnmatchcase(branch, glob) for glob in ignored)


def grouped(events, *, filter_jobs=False):
    active, pending = [], {}
    for event in baseline(events):
        ctx = {"vars.AGENTIC_WORKFLOWS": "on", "github.run_id": event.second}
        if event.source in ("ci", "gates", "queue", "triage"):
            ctx.update({"github.event_name": "workflow_run", "github.event.workflow_run.head_sha": event.head,
                        "github.event.workflow_run.event": "merge_group" if event.source == "queue" else "pull_request"})
        elif event.source == "check":
            ctx.update({"github.event_name": "check_run", "github.event.check_run.app.slug": "other",
                        "github.event.check_run.head_sha": event.head})
        elif event.source in ("comment", "closed"):
            ctx.update({"github.event_name": "issue_comment", "github.event.issue.pull_request": True,
                        "github.event.issue.number": event.targets[0], "github.event.comment.user.type": "User",
                        "github.event.issue.state": "closed" if event.source == "closed" else "open"})
        else:
            ctx["github.event_name"] = "schedule" if event.source == "schedule" else "workflow_dispatch"
        key = activity_key(ctx)
        if filter_jobs and key == ("run", event.second) and ctx["github.event_name"] != "workflow_dispatch":
            continue
        if key not in pending:
            active.append(event)
            pending[key] = None
        else:
            pending[key] = event
    return active + [event for event in pending.values() if event]


def review_wait(event):
    clock = [0]
    bot = {"login": "Copilot"}
    requested = "2026-12-05T10:00:00Z"
    request = {"event": "review_requested", "created_at": requested, "requested_reviewer": bot}
    early = event.changes[0][1] == "early review"
    review = {"event": "reviewed", "user": bot,
              "submitted_at": "2026-12-05T10:01:00Z" if early else "2026-12-05T10:03:20Z"}

    def timeline(remaining):
        return [request, review] if early or clock[0] >= 80 else [request]

    with patch.object(triage_sweep.time, "monotonic", side_effect=lambda: clock[0]):
        landed = triage_sweep.wait_for_review(
            timeline, lambda s: clock.__setitem__(0, clock[0] + s), not_before="2026-12-05T10:02:00Z",
            requested_at=requested if early else "",
            load_pr=lambda remaining: {"state": "open", "draft": False, "requested_reviewers": [] if early else [bot]})
    if not landed:
        raise AssertionError(f"Missed review: {event}")
    return clock[0]


def publication(change, already_visible):
    """Re-read synthetic evidence through the real decision and dispatch visibility checks."""
    number, name = change
    at = "2026-12-05T10:03:20Z"
    repo = {"full_name": "example/repo"}
    owner = {"login": "owner", "type": "User"}
    pr = {"number": number, "head": {"repo": repo}, "base": {"repo": repo}, "user": owner}
    thread = {"comments": [{"author": {"login": "Copilot", "__typename": "Bot"}}]}
    timeline = []
    runs = []
    if name.startswith("decision"):
        thread["comments"].append({"author": {"login": "owner", "__typename": "User"},
                                   "body": "triage: apply", "createdAt": at})
    else:
        timeline.append({"event": "reviewed", "submitted_at": at, "user": {"login": "Copilot"}})
    listed = {"id": number, "created_at": at, "display_title": f"SDD review triage: PR #{number}", "status": "queued"}
    if already_visible:
        if name == "notice":
            timeline.append({"event": "commented", "created_at": at, "body": triage_sweep.ask_comment(1)})
        else:
            runs.append(listed)
    action, _, _ = triage_sweep.plan(pr, timeline, lambda: [thread], lambda: runs,
                                     lambda login: name != "notice" and login == "owner")
    if action != "dispatch":
        return action, 0
    clock = [0]
    with patch.object(triage_sweep.time, "monotonic", side_effect=lambda: clock[0]):
        visible = triage_sweep.wait_until_dispatched(
            lambda: [listed] if clock[0] >= 5 else [], number, at, set(), lambda s: clock.__setitem__(0, clock[0] + s))
    if not visible:
        raise AssertionError(f"Dispatch did not become visible for PR #{number}")
    return action, clock[0]


def shutdown(first, last, used):
    """Start the actual waiter at the first observation; the second arrives during its first sleep."""
    case = handoff_tests.HandoffTest()
    case.setUp()
    try:
        case.comments = [
            dict(case.comment(f"<!-- sdd-auto-continue:relay after={i} approval=1 session={i} tasks=0 passes=0 -->"),
                 created_at="2026-12-15T10:50:00Z") for i in range(1, used + 1)]
        case.seconds = first
        case.assertEqual(triage_sweep.main(), 0)

        def advance(seconds):
            end = case.seconds + seconds
            if case.seconds < last <= end:
                case.seconds = last
                with patch.dict(os.environ, {"HANDOFF": "", "GITHUB_RUN_ID": "91"}):
                    case.assertEqual(triage_sweep.main(), 0)
            case.seconds = end

        with patch.object(triage_sweep.time, "sleep", side_effect=advance):
            case.assertEqual(case.wait(), 0)
        case.assertEqual((len(case.waits), len(case.rechecks), len(case.posts)), (1, 1, 0))
        case.assertTrue(0 <= case.seconds <= 60)
        case.recheck()
        case.assertEqual(len(case.posts), 1)
        marker = re.search(r"after=88 approval=1 session=(\d+) ", case.posts[0][-1])
        case.assertIsNotNone(marker)
        return case.seconds, int(marker[1])
    finally:
        case.doCleanups()


def replay(admit=baseline, *, replace_pending=True, trigger=lambda event: True, direct=False, helpers=False):
    counts = Counts()
    direct_events = set()
    if direct:
        routes = WORKFLOW.read_text(encoding="utf-8").split("needs.resolve.result == 'skipped' && (")[1]
        direct_events = set(re.findall(r"github.event_name == '(\w+)'", routes.split("    runs-on:")[0]))
    event_names = {"comment": "issue_comment", "manual": "workflow_dispatch", "review": "pull_request"}
    latest = {}
    for burst in BURSTS:
        # Upstream harness workflows exist even if their completion is ignored.
        counts.runs += sum(e.source in ("gates", "ci", "queue") for e in burst)
        created = [event for event in burst if trigger(event)]
        counts.runs += len(created)
        counts.sweep_runs += len(created)
        admitted = admit(created)
        counts.resolve += sum(event_names.get(e.source) not in direct_events for e in admitted)
        writers = defaultdict(list)
        seen = {}
        for event in admitted:
            if event.source == "review":
                counts.waits["review_jobs"] += 1
                counts.waits["review_seconds"] += review_wait(event) if helpers else event.wait
            # A repeated observation of unchanged state is redundant; the
            # first negative probe and activity carrying new work are not.
            key = event.head or event.targets
            if key in seen and not any(e.changes and seen[key] < e.second <= event.second for e in burst):
                counts.redundant += 1
            seen[key] = event.second
            for pr in event.targets:
                writers[pr].append(event)
        for pr, jobs in writers.items():
            if replace_pending and len(jobs) > 2:
                jobs = [jobs[0], jobs[-1]]
            counts.sweep += len(jobs)
            # The live state comes from the original stream, not just the
            # events whose jobs survived. A second read sees the entire burst.
            for i, job in enumerate(jobs):
                for event in burst:
                    if not i and event.second > job.second:
                        continue
                    for change in event.changes:
                        if change[0] == pr:
                            latest[pr] = change
                if pr not in latest:
                    continue
                change = latest[pr]
                if helpers:
                    action, held = publication(change, change in counts.effects)
                    if action == "skip":
                        continue
                    if action != ("ask" if change[1] == "notice" else "dispatch"):
                        raise AssertionError(f"Unexpected action for {change}: {action}")
                elif change in counts.effects:
                    continue
                else:
                    held = 5
                counts.effects.append(change)
                if change[1] != "notice":
                    counts.triages += 1
                    counts.runs += 1
                    counts.waits["visibility_seconds"] += held

    # The two shutdown timelines exercised end-to-end in test_continuation_wait.
    # The first observation schedules a waiter; the second finds it listed.
    for pr, first, last, used in ((21, -146, -117, 2), (22, -36, -20, 7)):
        counts.runs += 2  # upstream harness checks
        counts.waits["shutdown_jobs"] += 1
        counts.runs += 1  # separate waiter
        if helpers:
            now, relay = shutdown(first, last, used)
        else:
            now, relay = first, used + 1
            while now < 0:
                now += 30
        counts.waits["shutdown_seconds"] += now - first
        for second in (first, last, now):
            counts.runs += 1
            counts.sweep_runs += 1
            if "workflow_dispatch" not in direct_events or second < 0:  # only the final recheck carries a PR
                counts.resolve += 1
            counts.sweep += 1
            if second >= 0:
                counts.effects.append((pr, f"relay {relay}"))
    return counts


class SweepReplayTest(unittest.TestCase):
    def test_older_dispatched_wait_cannot_replace_a_newer_native_request(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        waiter = workflow.split("\njobs:\n  wait:")[1].split("\n  resolve:")[0]
        self.assertIn("REQUESTED_AT: ${{ inputs.requested_at }}", waiter)
        self.assertIn("format('sdd-triage-recovery-{0}-{1}', inputs.pr, inputs.requested_at || github.run_id)", waiter)
        self.assertIn("format('sdd-triage-wait-pr-{0}', github.event.pull_request.number)", waiter)
        self.assertIn("cancel-in-progress: ${{ github.event_name == 'pull_request' }}", waiter)
        self.assertNotIn("sdd-triage-sweep-pr-", waiter)
        self.assertNotIn(": write", waiter)
        title = re.search(r"format\('([^']+)', inputs.pr, inputs.requested_at\)", workflow)[1]
        for at in ("2026-12-05T10:00:00Z", "2026-12-05T10:08:00Z"):
            run = {"display_title": title.format(14, at), "created_at": "2026-12-05T10:09:00Z"}
            self.assertEqual(triage_sweep.waiter_since([run], 14, "2026-12-05T10:08:00Z"), at.endswith("08:00Z"))

    def test_net_sweep_work_and_handoffs(self):
        def filtered(events):
            return grouped(events, filter_jobs=True)

        before = replay()
        after = replay(filtered, replace_pending=False, trigger=subscribed, direct=True, helpers=True)
        self.assertCountEqual(after.effects, EXPECTED)
        self.assertEqual((before.triages, after.triages), (6, 6))
        self.assertEqual((after.runs, after.resolve, after.sweep, after.jobs, after.redundant), (47, 11, 21, 36, 1))
        self.assertEqual((before.waits["review_seconds"], after.waits["review_seconds"]), (680, 80))
        self.assertEqual((before.held, after.held), (920, 320))
        for label, counts in (("baseline", before), ("current", after)):
            print(f"{label}: {counts.runs} harness runs ({counts.sweep_runs} sweeps, "
                  f"{counts.waits['shutdown_jobs']} continuation waits); {counts.jobs} sweep-family jobs "
                  f"({counts.resolve} lookups, {counts.sweep} PR checks, "
                  f"{counts.waits['review_jobs'] + counts.waits['shutdown_jobs']} waits); "
                  f"redundant executions: {counts.redundant}; {counts.held}s held "
                  f"(review {counts.waits['review_seconds']}, shutdown {counts.waits['shutdown_seconds']}, "
                  f"visibility {counts.waits['visibility_seconds']}); {counts.triages} triage dispatches; "
                  f"{len(counts.effects)} effects: {counts.effects}")

    def test_trigger_and_job_filters_preserve_the_only_recovery_signal(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        # Admission must match the grouping guards: a skipped job must never
        # displace a live recovery signal, even when it has the same head.
        resolve = workflow.split("\n  resolve:\n")[1].split("    runs-on:")[0]
        sweep = workflow.split("\n  sweep:\n")[1].split("    runs-on:")[0]
        admission = " ".join((resolve.split("    if: >-")[1] + sweep.split("    if: >-")[1]).split())
        for source, guards in (
            ("workflow_run", "github.event.workflow_run.event != 'merge_group' && github.event.workflow_run.head_sha"),
            ("check_run", "github.event.check_run.app.slug != 'github-actions' && "
                          "!startsWith(github.event.check_run.check_suite.head_branch, 'gh-readonly-queue/') && "
                          "github.event.check_run.head_sha"),
            ("issue_comment", "github.event.issue.pull_request && github.event.issue.state == 'open' && "
                              "github.event.comment.user.type == 'User' && github.event.issue.number"),
        ):
            self.assertIn(f"(github.event_name == '{source}' && {guards})", admission)
        self.assertFalse(subscribed(Event(0, "queue")))
        for source in ("ci", "gates", "triage", "check", "comment", "manual", "schedule", "review"):
            with self.subTest(source=source):
                event = Event(0, source, (14,), HEAD)
                self.assertTrue(subscribed(event))
                self.assertEqual(grouped([event], filter_jobs=True), [event])
        self.assertNotIn("conclusion", admission)
        self.assertNotIn("pull_requests", admission)
        self.assertEqual(activity_key({"vars.AGENTIC_WORKFLOWS": "on", "github.event_name": "check_run",
                                       "github.event.check_run.head_sha": HEAD, "github.event.check_run.pull_requests": [],
                                       "github.event.check_run.conclusion": "failure",
                                       "github.event.check_run.app.slug": "custom-ci"}), ("head", HEAD))
        self.assertIn("types: [review_requested]", workflow)
        self.assertIn('["workflow_run", "check_run", "issue_comment", "schedule"]', workflow)

    def test_prevented_run_and_skipped_closed_pr_have_different_costs(self):
        counts = replay(lambda events: grouped(events, filter_jobs=True), replace_pending=False, trigger=subscribed)
        grouped_only = replay(grouped, replace_pending=False)
        self.assertCountEqual(counts.effects, EXPECTED)
        self.assertEqual(grouped_only.runs - counts.runs, 1)
        self.assertEqual(grouped_only.resolve - counts.resolve, 2)
        self.assertEqual(grouped_only.sweep - counts.sweep, 1)
        self.assertEqual(grouped_only.waits, counts.waits)

    def test_only_explicit_direct_routes_can_bypass_discovery(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        resolver, writer = workflow.split("\n  resolve:\n")[1].split("\n  sweep:\n")
        lookup = " ".join(resolver.split("    if: >-")[1].split("    runs-on:")[0].split())
        publish = " ".join(writer.split("    if: >-")[1].split("    runs-on:")[0].split())
        for guard in (lookup, publish):
            self.assertTrue(guard.startswith("vars.AGENTIC_WORKFLOWS == 'on' && !cancelled() && ("))
            self.assertIn("!inputs.wait || (!inputs.handoff && needs.wait.result == 'success')", guard)
            self.assertIn("(!inputs.requested_at || inputs.wait)", guard)
        self.assertIn("github.event_name == 'schedule'", lookup)
        self.assertNotIn("issue_comment", lookup)
        self.assertNotIn("github.event_name == 'pull_request'", lookup)
        self.assertIn("needs: [wait, resolve]", writer)
        self.assertIn("needs.resolve.result == 'success' && needs.resolve.outputs.prs && "
                      "needs.resolve.outputs.prs != '[]'", publish)
        direct = publish.split("needs.resolve.result == 'skipped' && (")[1]
        self.assertIn("github.event_name == 'pull_request' && needs.wait.result == 'success' && "
                      "github.event.pull_request.number", direct)
        self.assertIn("github.event_name == 'workflow_dispatch' && inputs.pr > 0", direct)
        self.assertIn("github.event_name == 'issue_comment'", direct)
        self.assertNotIn("workflow_run", direct)
        self.assertNotIn("check_run", direct)
        matrix = " ".join(writer.split("      matrix:")[1].split("    permissions:")[0].split())
        self.assertIn("fromJSON(needs.resolve.outputs.prs || format('[{0}]', "
                      "toJSON(inputs.pr || github.event.pull_request.number || github.event.issue.number)))", matrix)
        self.assertIn("PR: ${{ matrix.pr }}", writer)
        self.assertIn("run: python3 tooling/ci/triage_sweep.py --sweep-one", writer)
        self.assertIn("ref: ${{ github.event.repository.default_branch }}", writer)
        self.assertIn("fail-fast: false", writer)

    def test_direct_routing_saves_only_the_known_pr_lookups(self):
        def filtered(events):
            return grouped(events, filter_jobs=True)

        before = replay(filtered, replace_pending=False, trigger=subscribed)
        after = replay(filtered, replace_pending=False, trigger=subscribed, direct=True)
        # Two admitted comments, one manual, two completed review waits and two handoffs.
        self.assertEqual(before.resolve - after.resolve, 7)
        self.assertEqual((after.runs, after.sweep, after.waits), (before.runs, before.sweep, before.waits))
        self.assertCountEqual(after.effects, EXPECTED)

    def test_burst_coalesces_before_discovery_without_cancelling_publication(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("\nconcurrency:\n", workflow)
        group = workflow.split("\nconcurrency:\n")[1].split("\njobs:")[0]
        self.assertIn("  cancel-in-progress: false", group)
        self.assertNotIn("queue:", group)
        writer = workflow.split("\n  sweep:\n")[1].split("    strategy:")[0]
        self.assertIn("group: sdd-triage-sweep-pr-${{ matrix.pr }}", writer)
        self.assertIn("      cancel-in-progress: false", writer)
        self.assertEqual(re.findall(r"^\s*queue: (.*)$", workflow, re.M), ["max"])
        self.assertIn("      queue: max", writer)
        self.assertEqual(grouped(BURSTS[0]), [BURSTS[0][0], BURSTS[0][-1]])
        self.assertEqual(grouped(BURSTS[1]), [BURSTS[1][0], BURSTS[1][-1]])
        self.assertEqual(grouped(BURSTS[3]), list(BURSTS[3]))
        counts = replay(grouped, replace_pending=False)
        self.assertCountEqual(counts.effects, EXPECTED)
        self.assertLess(counts.jobs, replay().jobs)
        self.assertEqual(counts.runs, replay().runs, "pending replacement does not prevent run creation")

    def test_filtered_and_distinct_work_cannot_evict_a_pending_recheck(self):
        base = {"vars.AGENTIC_WORKFLOWS": "on", "github.run_id": 100,
                "github.event.check_run.head_sha": HEAD, "github.event.issue.number": 14}
        for ctx in ({"github.event_name": "issue_comment", "github.event.comment.user.type": "Bot",
                     "github.event.issue.pull_request": True, "github.event.issue.state": "open"},
                    {"github.event_name": "issue_comment", "github.event.comment.user.type": "User",
                     "github.event.issue.pull_request": True, "github.event.issue.state": "closed"},
                    {"github.event_name": "issue_comment", "github.event.comment.user.type": "User"},
                    {"github.event_name": "workflow_run"},
                    {"github.event_name": "workflow_run", "github.event.workflow_run.head_sha": HEAD,
                     "github.event.workflow_run.event": "merge_group"},
                    {"github.event_name": "check_run", "github.event.check_run.check_suite.head_branch": QUEUE_BRANCH},
                    {"github.event_name": "check_run", "github.event.check_run.head_sha": ""},
                    {"github.event_name": "check_run", "github.event.check_run.app.slug": "github-actions"},
                    {"github.event_name": "check_run", "vars.AGENTIC_WORKFLOWS": "off"},
                    {"github.event_name": "pull_request", "github.event.pull_request.number": 14},
                    {"github.event_name": "workflow_dispatch", "inputs.pr": "14", "inputs.handoff": "a" * 64},
                    {"github.event_name": "workflow_dispatch", "inputs.pr": "14", "inputs.wait": True}):
            with self.subTest(ctx=ctx):
                self.assertEqual(activity_key(base | ctx), ("run", 100))
        self.assertEqual(activity_key(base | {"github.event_name": "schedule"}), "schedule")

    def test_baseline(self):
        counts = replay()
        self.assertCountEqual(counts.effects, EXPECTED)
        # 25 input sweeps + 5 upstream runs + 6 triages + 2 shutdowns at 6 runs each.
        self.assertEqual((counts.runs, counts.resolve, counts.sweep, counts.jobs), (48, 29, 22, 55))
        self.assertEqual(counts.redundant, 9)
        self.assertEqual((counts.waits["review_seconds"], counts.waits["shutdown_seconds"]), (680, 210))
        self.assertEqual(counts.waits["visibility_seconds"], 30)

    def test_dropping_the_pending_check_loses_real_work(self):
        first_only = replay(lambda burst: baseline(burst)[:1])
        self.assertEqual(set(EXPECTED) - set(first_only.effects),
                         {(14, "decision A"), (15, "decision B"), (14, "new review"), (17, "new head")})
