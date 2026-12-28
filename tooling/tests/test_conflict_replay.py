"""SDD conflicts admission and simulated scheduling, not live runner timings."""

import json
import os
import re
import subprocess
import textwrap
import unittest
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from dataclasses import dataclass
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qsl, urlsplit

from tooling.ci import notify
from tooling.tests.test_pr_state import auto_continue, pull


GITHUB = Path(__file__).resolve().parents[2] / ".github"
WORKFLOW = GITHUB / "workflows/sdd-conflicts.yml"
CALLER = GITHUB / "workflows/sdd-conflicts-push.yml"


def jobs():
    return re.split(r"\n  (?:conflicts|harness|start):\n", WORKFLOW.read_text(encoding="utf-8"))[1:]


def job_script(job):
    return textwrap.dedent(job.rsplit("run: |\n", 1)[1])


def route(job, branch, default="main", event="push", deleted="false", ref=None, deadline="480"):
    """Run the actual last step with the notifier and real waits stubbed out."""
    env = dict(GITHUB_EVENT_NAME=event, GITHUB_REF=f"refs/heads/{branch}",
               PUSH_REF=f"refs/heads/{branch}" if ref is None else ref, DEFAULT_BRANCH=default,
               DELETED=deleted, SDD_CONFLICT_DEADLINE=deadline)
    stubs = 'python3() { printf "%s\\n" "$@"; }\nsleep() { :; }\n'
    return subprocess.run(["bash", "-c", stubs + job_script(job)], env=env, capture_output=True, text=True)


class ConflictWorkflowTest(unittest.TestCase):
    def setUp(self):
        self.workflow = WORKFLOW.read_text(encoding="utf-8")
        self.conflicts, self.harness, self.start = jobs()

    def test_all_branches_use_one_direct_route(self):
        self.assertFalse(CALLER.exists())
        self.assertEqual(self.workflow.split("\non:\n")[1].split("\n\n")[0],
                         '  push:\n    branches-ignore:\n'
                         '      - "gh-readonly-queue/**"\n  workflow_dispatch:')
        self.assertEqual(re.findall(r"^ +([\w-]+: (?:read|write))$", self.workflow, re.M),
                         ["actions: read", "contents: read", "pull-requests: write", "issues: write", "actions: write"])
        self.assertEqual(self.workflow.count("permissions:"), 2)

    def test_only_a_job_without_a_checkout_starts_the_sweep_or_the_wait(self):
        self.assertIn("    permissions:\n      actions: write\n    steps:\n", self.start)
        self.assertNotIn("uses:", self.start)
        key = "f" * 64
        for start, expected in ((f"7=sweep 8={key}",
                                 "workflow run sdd-triage-sweep.yml -f pr=7 --repo o/r --ref main\n"
                                 f"workflow run sdd-continuation-wait.yml -f handoff={key} -f pr=8 --repo o/r --ref main\n"),
                                ("7=$(id)", None), ("x=sweep", None)):
            with self.subTest(start=start):
                env = dict(START=start, GITHUB_REPOSITORY="o/r", DEFAULT_BRANCH="main")
                result = subprocess.run(["bash", "-c", 'gh() { echo "$*"; }\n' + job_script(self.start)], env=env,
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, int(expected is None), result.stderr)
                self.assertIn("::error::" if expected is None else expected, result.stdout)

    def test_no_workflow_level_replacement(self):
        self.assertNotIn("\nconcurrency:", self.workflow)

    def test_scoped_queues_and_lint_exception(self):
        self.assertNotIn("needs:", self.conflicts + self.harness)
        for job, group, queue in (
            (self.conflicts, "sdd-conflicts-${{ github.event_name }}-${{ github.ref }}", ""),
            (self.harness, "sdd-harness-freshness", "      queue: max\n"),
        ):
            self.assertIn(f"      group: {group}\n      cancel-in-progress: false\n{queue}    steps:\n", job)
            self.assertIn("    timeout-minutes: 10\n", job)
            self.assertIn("          persist-credentials: false\n", job)
            self.assertIn("github.actor != 'dependabot[bot]' && github.event.deleted != true", job)
            self.assertNotIn("${{", job_script(job))
        self.assertIn("github.event_name == 'workflow_dispatch' ||", self.harness)
        self.assertNotIn("github.ref == format(", self.conflicts)
        lint = (GITHUB / "actionlint.yaml").read_text(encoding="utf-8")
        self.assertIn('  .github/workflows/sdd-conflicts.yml:\n    ignore:\n'
                      '      - \'^unexpected key "queue" for "concurrency" section\\. '
                      'expected one of "cancel-in-progress", "group"$\'\n', lint)

    def test_exact_scope_and_freshness_even_when_actions_ignores_case(self):
        for key, expression in (("DEFAULT_BRANCH", "github.event.repository.default_branch"),
                                ("PUSH_REF", "github.event.ref"), ("DELETED", "toJSON(github.event.deleted)")):
            self.assertIn(f"{key}: ${{{{ {expression} }}}}", self.workflow)
        for branch, default, event, full in (
            ("main", "main", "push", True), ("Main", "main", "push", False),
            ("main", "Main", "push", False), ("release/1", "release/1", "push", True),
            ("fix", "main", "push", False), ("Fix", "main", "push", False),
            ("topic/$USER;echo'\"&", "main", "push", False), ("-dash", "main", "push", False),
            ("topic", "", "workflow_dispatch", True),
        ):
            with self.subTest(branch=branch, default=default, event=event):
                for job, mode in ((self.conflicts, "conflict"), (self.harness, "harness")):
                    result = route(job, branch, default, event)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    expected = ["tooling/ci/notify.py", mode]
                    if not full:
                        expected = expected + [f"--branch={branch}"] if mode == "conflict" else []
                    self.assertEqual(result.stdout.splitlines(), expected)

    def test_uncertain_push_never_becomes_full(self):
        for missing in (dict(default=""), dict(ref=""), dict(ref="refs/heads/other"), dict(deleted="null"),
                        dict(event="unexpected")):
            for job in (self.conflicts, self.harness):
                with self.subTest(missing=missing, job=job.splitlines()[0]):
                    result = route(job, "main", **missing)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("Actions → SDD conflicts → Run workflow", result.stdout)
                    self.assertNotIn("notify.py", result.stdout)

    def test_checkout_and_settling_share_the_deadline(self):
        self.assertNotEqual(route(self.conflicts, "main", deadline="").returncode, 0)
        before_checkout = self.conflicts.split("uses: actions/checkout")[0]
        self.assertIn('python3 -c \'import time; print(f"SDD_CONFLICT_DEADLINE={time.monotonic() + 480}")\''
                      ' >> "$GITHUB_ENV"', before_checkout)
        for event, now, deadline, remaining in (("push", 20, "480", 445), ("workflow_dispatch", 20, "480", 460),
                                                 ("push", 465, "480", None), ("push", 481, "480", None),
                                                 ("push", 20, "nan", None), ("push", 20, "", None)):
            with self.subTest(event=event, now=now, deadline=deadline):
                def settle(seconds):
                    nonlocal now
                    now += seconds

                with (
                    patch.dict(os.environ, GITHUB_REPOSITORY="o/r", GITHUB_EVENT_NAME=event,
                               SDD_CONFLICT_DEADLINE=deadline),
                    patch.object(notify.time, "sleep", side_effect=settle) as sleep,
                    patch.object(notify.time, "monotonic", side_effect=lambda: now),
                    patch.object(notify, "gh", return_value="[[]]") as gh,
                    redirect_stdout(StringIO()) as output,
                ):
                    code = notify.main(["conflict"])
                if remaining is None:
                    self.assertEqual(code, 1)
                    self.assertIn("Actions → SDD conflicts → Run workflow", output.getvalue())
                    sleep.assert_not_called()
                    gh.assert_not_called()
                else:
                    self.assertEqual(code, 0)
                    self.assertEqual(sleep.call_count, int(event == "push"))
                    self.assertEqual(gh.call_args.kwargs["timeout"], remaining)


@dataclass(frozen=True)
class Push:
    second: int
    branch: str = "main"
    opens: tuple[int, str] | None = None
    deleted: bool = False
    actor: str = "alice"
    manual: bool = False
    tag: bool = False
    default: str = "main"
    head_sha: str | None = None

    @property
    def possible_default(self):
        return self.branch.lower() == self.default.lower()


FIRST = (11, "a" * 40)
SECOND = (12, "b" * 40)
STAGGERED = (Push(0, opens=FIRST), Push(30, opens=SECOND), Push(60))
DISTINCT = (Push(0, "alpha", FIRST), Push(16, "beta", SECOND), Push(17, "other"))
MIXED = (Push(0, "alpha", FIRST), Push(20, "beta", SECOND), Push(40), Push(60, "other"),
         Push(80, "docs/topic"), Push(100), Push(120, "third"), Push(140, "fourth"))
JOB_SECONDS = {"conflicts": 20, "harness": 90}
CHANGE = "d" * 40
CONFLICTS, HARNESS, _ = jobs()
JOBS = {"conflicts": CONFLICTS, "harness": HARNESS}


class Replay:
    def __init__(self, events):
        self.runs = len(events)
        self.starts = {"conflicts": [], "harness": []}  # (run number, start second)
        self.replaced = []
        self.skipped = []
        self.reads = {"conflicts": Counter(), "harness": Counter()}
        self.posts = []
        self.delays = []


def eligible_since(events, source, sha, sample):
    if source.branch == source.default:
        return source.second
    return max(event.second for event in events
               if event.branch == source.branch and event.second <= sample
               and (event.head_sha or (event.opens and event.opens[1])) == sha)


def baseline(events):
    """Chronological branch pushes, one independent runner per old job group."""
    result = Replay(events)
    for job, duration in JOB_SECONDS.items():
        starts = result.starts[job]
        for run, push in enumerate(events, 1):
            if push.deleted or (job == "harness" and not push.possible_default):
                result.skipped.append((job, run))
                continue
            # Only the last reservation can still be pending. A replacement
            # inherits its slot without delaying or cancelling the active job.
            if starts and starts[-1][1] > push.second:
                pending, _ = starts.pop()
                result.replaced.append((job, pending))
            available = starts[-1][1] + duration if starts else 0
            starts.append((run, max(push.second, available)))

    # Single-page fixtures: local PRs into the default stay conflicted from opening.
    # Sample after push settling and model publication at conflict job end.
    opened = {push.opens: push.second for push in events if push.opens}
    notified = set()
    for job, starts in result.starts.items():
        reads = result.reads[job]
        for _, start in starts:
            reads["pulls"] += 1
            if job == "harness":
                # All three watched paths share one change; no ancestry comparisons.
                reads.update(repo=1, commits=3)
            heads = {event.branch: event.head_sha or event.opens[1] for event in events
                     if (event.head_sha or event.opens) and event.branch != event.default
                     and event.second <= start + 15}
            for (number, sha), since in opened.items():
                if since > start + 15:
                    continue
                source = next(event for event in events if event.opens and event.opens[0] == number)
                key = (number, heads.get(source.branch, sha) if source.branch != source.default else sha)
                reads["detail"] += 1
                if job == "harness":
                    continue
                reads["comments"] += 1
                if key not in notified:
                    notified.add(key)
                    published = start + JOB_SECONDS[job]
                    result.posts.append((key, published))
                    result.delays.append(published - eligible_since(events, source, key[1], start + 15))
    return result


def totals(result):
    """One attempt per run/job. Never charge skipped or displaced jobs as allocations."""
    return (result.runs, sum(map(len, result.starts.values())), len(result.replaced), len(result.skipped),
            sum(sum(counts.values()) for counts in result.reads.values()), len(result.posts))


def comment(body, number=0):
    return {"id": number, "user": {"login": "github-actions[bot]"}, "body": body, "created_at": "2026-12-17T01:00:00Z"}


class Repository:
    """GitHub API boundary shared by conflict and freshness invocations, including prior writes."""

    def __init__(self, pulls):
        self.pulls = {pr["number"]: pr for pr in pulls}
        self.changes = {}
        self.comments = defaultdict(list)
        self.reads, self.polls = Counter(), Counter()
        self.notices, self.bodies, self.attempts = [], [], []
        self.partial, self.writes = False, []
        self.race, self.refuse_delete = None, False  # `race` runs once, just before a notice is stored.
        self.cost, self.waits, self.timeouts = 0, [], []

    def sleep(self, seconds):
        self.waits.append((seconds, len(self.notices)))
        self.now += seconds

    def gh(self, *args, timeout=None, input_text=None):
        if timeout is not None:
            self.timeouts.append(timeout)
            if self.cost >= timeout:
                self.now += timeout
                raise subprocess.TimeoutExpired("gh", timeout)
            self.now += self.cost
        if args[:3] == ("api", "--method", "POST"):
            number = int(args[3].split("/")[-2])
            self.attempts.append(number)
            outcome = self.writes.pop(0) if self.writes else "ok"
            if outcome == "refused":
                raise subprocess.CalledProcessError(1, args)
            if self.race:
                race, self.race = self.race, None
                race()
            self.bodies.append(input_text)
            posted = len(self.bodies)
            self.comments[number].append(comment(input_text, posted))
            marker = re.search(r"<!-- sdd-notify:conflict head=([0-9a-f]{40}) -->", input_text)
            self.notices.append((number, marker[1]))
            return "" if outcome == "ambiguous" else f'HTTP/2.0 201 Created\n\n{{"id":{posted}}}'
        if args[:3] == ("api", "--method", "DELETE"):
            if self.refuse_delete:
                raise subprocess.CalledProcessError(1, args)
            for rows in self.comments.values():
                rows[:] = [row for row in rows if row["id"] != int(args[3].rsplit("/", 1)[1])]
            return ""

        url = urlsplit(args[-1])
        path = url.path.removeprefix("repos/o/r").strip("/")
        query = dict(parse_qsl(url.query))
        if path == "actions/runs":
            self.reads["sessions"] += 1
            return json.dumps([{"workflow_runs": []}])
        if args[:3] == ("api", "--paginate", "--slurp"):
            if path == "pulls":
                rows = [pr for pr in self.pulls.values() if pr["state"] == "open"
                        and ("head" not in query or query["head"] == "o:" + pr["head"]["ref"])
                        and ("base" not in query or query["base"] == pr["base"]["ref"])]
            elif path.endswith("/comments"):
                rows = self.comments[int(path.split("/")[1])]
            else:
                raise AssertionError(path)
            pages = [rows[i:i + 100] for i in range(0, len(rows), 100)] or [[]]
            self.reads[path.split("/")[-1]] += len(pages)
            if self.partial and "head" in query:
                raise subprocess.CalledProcessError(1, args, output=json.dumps(pages))
            return json.dumps(pages)
        if path.startswith("pulls/"):
            number = int(path.split("/")[1])
            self.reads["detail"] += 1
            self.polls[number] += 1
            if self.changes.get(number):
                self.pulls[number] = self.changes[number].pop(0)
            return json.dumps(self.pulls[number])
        if path == "issues/3":
            self.reads["issue"] += 1
            return json.dumps({"user": {"login": "carol"}})
        self.reads[path.split("/")[0] or "repo"] += 1
        if not path:
            return json.dumps({"default_branch": self.default})
        if path == "commits":
            return json.dumps([{"sha": CHANGE}])
        if path.startswith("git/ref/pull/"):
            return json.dumps({"object": {"sha": "e" * 40}})
        if path.startswith("compare/"):
            return json.dumps({"status": "behind"})
        raise AssertionError(path)

    def run(self, job, push, *, start=None, incomplete=False):
        self.now = push.second if start is None else start
        self.default = push.default
        event = "workflow_dispatch" if push.manual else "push"
        deadline = str(self.now + 480)
        step = route(JOBS[job], push.branch, push.default, event=event, deadline=deadline)
        step.check_returncode()
        if not step.stdout:  # Case variant of the default: allocated, but no freshness reads.
            if job != "harness" or push.manual or push.branch == push.default:
                raise AssertionError("Missing helper invocation")
            return
        env = dict(GITHUB_REPOSITORY="o/r", GITHUB_EVENT_NAME=event, SDD_MAINTAINERS="bob",
                   SDD_CONFLICT_DEADLINE=deadline)
        with (
            patch.dict(os.environ, env),
            patch.object(notify, "gh", side_effect=self.gh),
            patch.object(auto_continue, "gh_text", side_effect=lambda args, deadline: self.gh(*args, timeout=deadline - self.now)),
            patch.object(notify.time, "sleep", side_effect=self.sleep),
            patch.object(notify.time, "monotonic", side_effect=lambda: self.now),
            redirect_stdout(StringIO()) as output,
        ):
            code = notify.main(step.stdout.splitlines()[1:])
        self.output = output.getvalue()
        if code != int(incomplete) or (incomplete and "Actions → SDD conflicts → Run workflow" not in self.output):
            raise AssertionError((code, self.output))


def admitted(job, push):
    """Evaluate the two supported job guards, including Actions' case-insensitive ref equality."""
    guard = " ".join(JOBS[job].split("    if: ", 1)[1].split("    runs-on:", 1)[0].split())
    eligible = "github.actor != 'dependabot[bot]' && github.event.deleted != true"
    ready = not push.deleted and push.actor.lower() != "dependabot[bot]"
    if guard == eligible:
        return ready
    if guard == (">- " + eligible + " && (github.event_name == 'workflow_dispatch' || "
                 "github.ref == format('refs/heads/{0}', github.event.repository.default_branch))"):
        return ready and (push.manual or push.possible_default)
    raise AssertionError(guard)


def schedule(events):
    """One runner per group. Freshness has one FIFO queue. Conflicts have a queue per event and
    branch (ignoring case, like Actions), where a newer scan replaces the waiting one."""
    result = Replay(events)
    groups = defaultdict(list)
    for run, push in enumerate(events, 1):
        if not push.manual and (push.tag or push.branch.startswith("gh-readonly-queue/")):
            result.runs -= 1
            continue
        for job, duration in JOB_SECONDS.items():
            if not admitted(job, push):
                result.skipped.append((job, run))
                continue
            starts = groups[(job, push.manual, push.branch.lower()) if job == "conflicts" else job]
            if job == "conflicts" and starts and starts[-1][1] > push.second:
                result.replaced.append((job, starts.pop()[0]))
            start = max(push.second, starts[-1][1] + duration) if starts else push.second
            starts.append((run, start))
    for group, starts in groups.items():
        result.starts["harness" if group == "harness" else "conflicts"].extend(starts)
    for starts in result.starts.values():
        starts.sort()
    return result


def replay(events):
    """Use the baseline's opening times, settling window and end-of-job publication clock."""
    result = schedule(events)
    opened = {push.opens: push for push in events if push.opens}
    repo = Repository([])
    for start, job, run in sorted((start, job, run) for job, starts in result.starts.items() for run, start in starts):
        push = events[run - 1]
        sample = start + (0 if push.manual else 15)
        heads = {event.branch: event.head_sha or event.opens[1] for event in events
                 if (event.head_sha or event.opens) and event.branch != event.default and event.second <= sample}
        for (number, sha), source in opened.items():
            if source.second <= sample:
                ref = f"work/{number}" if source.branch == source.default else source.branch
                repo.pulls[number] = pull(number, ref=ref, sha=heads.get(ref, sha), base=source.default, body="")
        repo.reads = result.reads[job]
        prior = len(repo.notices)
        repo.run(job, push, start=start)
        for key in repo.notices[prior:]:
            published = start + JOB_SECONDS[job]
            result.posts.append((key, published))
            source = next(source for (number, _), source in opened.items() if number == key[0])
            result.delays.append(published - eligible_since(events, source, key[1], sample))
    return result


class ConflictBaselineTest(unittest.TestCase):
    def test_staggered_default_pushes_replace_only_pending_freshness(self):
        result = baseline(STAGGERED)
        self.assertEqual(result.runs, 3)
        self.assertEqual(result.starts["conflicts"], [(1, 0), (2, 30), (3, 60)])
        self.assertEqual(result.starts["harness"], [(1, 0), (3, 90)])
        self.assertEqual(result.replaced, [("harness", 2)])
        self.assertEqual(result.skipped, [])
        self.assertEqual(result.reads["conflicts"], {"pulls": 3, "detail": 5, "comments": 5})
        self.assertEqual(result.reads["harness"], {"repo": 2, "commits": 6, "pulls": 2, "detail": 3})
        self.assertEqual(result.posts, [(FIRST, 20), (SECOND, 50)])
        self.assertEqual(result.delays, [20, 20])

    def test_skips_do_not_displace_pending_conflicts_or_consume_reads(self):
        result = baseline((Push(0, "feature", FIRST), Push(16, "other", SECOND), Push(17, "feature"),
                           Push(18, "obsolete", deleted=True)))
        self.assertEqual(result.runs, 4)
        self.assertEqual(result.starts["conflicts"], [(1, 0), (3, 20)])
        self.assertEqual(result.starts["harness"], [])
        self.assertEqual(result.replaced, [("conflicts", 2)])
        self.assertCountEqual(result.skipped, [("harness", i) for i in range(1, 5)] + [("conflicts", 4)])
        self.assertEqual(result.reads["conflicts"], {"pulls": 2, "detail": 3, "comments": 3})
        self.assertEqual(result.reads["harness"], {})
        self.assertEqual(result.posts, [(FIRST, 20), (SECOND, 40)])
        self.assertEqual(result.delays, [20, 24])


class ScopedReplayTest(unittest.TestCase):
    def test_recorded_main_and_copilot_offsets_report_costs_separately(self):
        traces = (
            ((Push(0, opens=FIRST), Push(105, opens=SECOND)),
             (2, 4, 0, 0, 21, 2), (2, 4, 0, 0, 30, 2),
             [(FIRST, 20), (SECOND, 125)], 2),
            ((Push(0, "copilot/feature-sdd-conflict-scans", FIRST),
              Push(98, "copilot/feature-sdd-conflict-scans", head_sha="b" * 40),
              Push(160, "copilot/feature-sdd-conflict-scans", head_sha="c" * 40)),
             (3, 3, 0, 3, 9, 3), (3, 3, 0, 3, 18, 1),
             [(FIRST, 20), ((11, "b" * 40), 118), ((11, "c" * 40), 180)], 1),
        )
        for events, old_totals, new_totals, expected, notices in traces:
            with self.subTest(branch=events[0].branch):
                before, after = baseline(events), replay(events)
                self.assertEqual(totals(before), old_totals)
                self.assertEqual(totals(after), new_totals)
                self.assertEqual(before.posts, expected)
                # The branch's later pushes keep the same conflict: they announce nothing.
                self.assertEqual(after.posts, expected[:notices])
                self.assertEqual(before.delays, [20] * len(expected))
                self.assertEqual(after.delays, [20] * notices)

    def test_copilot_burst_replaces_only_the_waiting_scan(self):
        events = (Push(0, "copilot/topic", FIRST), Push(1, "copilot/topic", head_sha="b" * 40),
                  Push(2, "copilot/topic", head_sha="c" * 40))
        before, after = baseline(events), replay(events)
        self.assertEqual(totals(before), (3, 2, 1, 3, 6, 1))
        self.assertEqual(totals(after), (3, 2, 1, 3, 13, 1))
        self.assertEqual(before.posts, [((11, "c" * 40), 20)])
        self.assertEqual(after.posts, before.posts)
        self.assertEqual(after.delays, [18])

    def test_waiting_scans_are_replaced_only_by_their_own_branch(self):
        events = (Push(0), Push(0, "fix"), Push(0, "topic", manual=True), Push(1), Push(1, "topic", manual=True),
                  *(Push(second, "fix") for second in range(2, 12)), *(Push(12, f"work/{n}") for n in range(100)),
                  Push(13, "topic"))
        result = schedule(events)
        self.assertEqual(result.replaced, [("conflicts", run) for run in range(6, 15)])
        starts = dict(result.starts["conflicts"])
        self.assertEqual([starts[run] for run in (1, 2, 3)], [0, 0, 0])
        self.assertEqual([starts[run] for run in (4, 5, 15)], [20, 20, 20])  # full, manual, newest fix
        self.assertEqual([starts[run] for run in range(16, 117)], [12] * 100 + [13])

    def test_overlapping_scans_leave_only_the_first_notice(self):
        head, base, full, manual = Push(0, "work"), Push(0, "release"), Push(0), Push(0, manual=True)
        for last, first in ((head, base), (base, head), (head, full), (full, base), (full, manual)):
            with self.subTest(last=last, first=first):
                repo = Repository([pull(11, ref="work", base="release")])
                repo.race = lambda: repo.run("conflicts", first)
                repo.run("conflicts", last)
                self.assertEqual(repo.notices, [FIRST, FIRST])
                self.assertEqual([row["id"] for row in repo.comments[11]], [1])

    def test_a_clean_scan_lets_the_next_conflict_notify_again(self):
        repo = Repository([pull(11, ref="work")])
        repo.run("conflicts", Push(0))
        repo.pulls[11] = pull(11, True, "blocked", ref="work")
        repo.run("conflicts", Push(30))  # For example, a revert on main: no SDD gates run on the pull request.
        self.assertEqual(repo.comments[11], [])
        repo.pulls[11] = pull(11, ref="work")
        repo.run("conflicts", Push(60))
        self.assertEqual(repo.notices, [FIRST, FIRST])

    def test_a_newer_or_forged_conflict_notice_is_not_a_duplicate(self):
        notice = f"<!-- sdd-notify:conflict head={FIRST[1]} -->"
        forged = {**comment(notice, 1), "user": {"login": "mallory"}}
        for other in (comment(notice, 99), forged):
            with self.subTest(other=other):
                repo = Repository([pull(11, ref="work")])
                repo.bodies.append("")  # The scan's own notice gets ID 2.
                repo.race = lambda: repo.comments[11].append(other)
                repo.run("conflicts", Push(0, "work"))
                self.assertCountEqual([row["id"] for row in repo.comments[11]], [other["id"], 2])

    def test_failed_duplicate_cleanup_only_warns(self):
        repo = Repository([pull(11, ref="work", base="release")])
        repo.race, repo.refuse_delete = lambda: repo.run("conflicts", Push(0, "release")), True
        repo.run("conflicts", Push(0, "work"))
        self.assertIn("::warning::Couldn't remove an outdated notice on #11.", repo.output)

    def test_possible_default_pushes_are_isolated_even_for_number_like_names(self):
        for branch in ("main", "1e3", "0xff"):
            with self.subTest(branch=branch):
                events = tuple(Push(p.second, branch, p.opens, default=branch) for p in STAGGERED)
                after = replay(events)
                self.assertEqual(after.starts, {"conflicts": [(1, 0), (2, 30), (3, 60)],
                                                "harness": [(1, 0), (2, 90), (3, 180)]})
                self.assertEqual(after.posts, [(FIRST, 20), (SECOND, 50)])
                self.assertEqual(totals(after), (3, 6, 0, 0, 44, 2))

    def test_redundant_feature_pushes_preserve_current_shared_head(self):
        result = replay((Push(0, "fix", FIRST), Push(1, "fix", SECOND), Push(2, "fix")))
        self.assertEqual(result.replaced, [("conflicts", 2)])
        self.assertEqual(result.starts["conflicts"], [(1, 0), (3, 20)])
        self.assertCountEqual(result.posts, [((11, "b" * 40), 20), ((12, "b" * 40), 20)])

    def test_notice_oracle_rejects_stale_shared_head(self):
        result = replay((Push(0, "fix", FIRST), Push(1, "fix", SECOND), Push(2, "fix")))
        self.assertCountEqual(result.posts, [((11, "b" * 40), 20), ((12, "b" * 40), 20)])

    def test_later_push_repeats_no_notice_for_the_same_conflict(self):
        events = (Push(0, "fix", FIRST), Push(1, "fix", SECOND), Push(30, "fix", head_sha="c" * 40))
        result = replay(events)
        self.assertEqual(result.posts, [((11, "b" * 40), 20), ((12, "b" * 40), 20)])

    def test_redundant_numeric_default_keeps_every_pending_job(self):
        events = tuple(Push(p.second, "2026", p.opens, default="2026") for p in STAGGERED)
        before, after = baseline(events), replay(events)
        self.assertEqual(after.runs, before.runs)
        self.assertEqual(after.starts, {"conflicts": [(1, 0), (2, 30), (3, 60)],
                                        "harness": [(1, 0), (2, 90), (3, 180)]})
        self.assertEqual(after.replaced, [])
        self.assertEqual(after.skipped, [])
        self.assertEqual(after.posts, [(FIRST, 20), (SECOND, 50)])
        self.assertEqual(after.delays, [20, 20])
        self.assertEqual(totals(before), (3, 5, 1, 0, 26, 2))
        self.assertEqual(totals(after), (3, 6, 0, 0, 44, 2))

    def test_independent_branches_start_at_once_without_losing_a_signal(self):
        before, after = baseline(DISTINCT), replay(DISTINCT)
        self.assertEqual(totals(before), (3, 2, 1, 3, 8, 2))
        self.assertEqual(totals(after), (3, 3, 0, 3, 18, 2))
        self.assertEqual(after.posts, [(FIRST, 20), (SECOND, 36)])
        self.assertEqual(after.delays, [20, 20])

    def test_mixed_burst_preserves_read_count_and_full_work(self):
        before, after = baseline(MIXED), replay(MIXED)
        self.assertEqual(totals(before), (8, 10, 0, 6, 52, 2))
        self.assertEqual(totals(after), (8, 10, 0, 6, 52, 2))
        self.assertEqual(after.starts["harness"], [(3, 40), (6, 130)])
        self.assertEqual(after.posts, [(FIRST, 20), (SECOND, 40)])
        self.assertEqual(after.delays, [20, 20])
        self.assertEqual(before.posts, after.posts)

    def test_exclusions_case_collisions_and_manual_dispatch(self):
        events = (Push(0, "fix", FIRST), Push(1, "fix"), Push(2, "Fix", SECOND),
                  Push(3, "fix", deleted=True), Push(4, "fix", actor="dependabot[bot]"),
                  Push(5, "Main"), Push(6, "main"), Push(7, "topic", manual=True),
                  Push(8, "gh-readonly-queue/main/pr-1"), Push(9, "v1", tag=True))
        result = replay(events)
        self.assertEqual(result.runs, 8)
        self.assertEqual(result.replaced, [("conflicts", 2)])  # Fix and fix share a queue.
        self.assertEqual(result.posts, [(FIRST, 20), (SECOND, 27)])
        self.assertEqual(result.starts["conflicts"], [(1, 0), (3, 20), (6, 5), (7, 25), (8, 7)])
        self.assertEqual(result.starts["harness"], [(6, 5), (7, 95), (8, 185)])
        self.assertEqual(result.reads["harness"]["repo"], 2)  # Main starts but doesn't call the helper.

    def test_legacy_pending_replacement_needs_full_recovery(self):
        # Model a transition gap, not a prediction about mixed-version queue ordering:
        # old pending replacement followed by a branch-only scan instead of a full one.
        events = (Push(0, "legacy", FIRST), Push(16, "lost", SECOND), Push(17, "other"))
        old = baseline(events)
        self.assertEqual(old.replaced, [("conflicts", 2)])
        self.assertEqual(old.posts, [(FIRST, 20), (SECOND, 40)])
        repo = Repository([pull(11, ref="legacy"), pull(12, ref="lost", sha=SECOND[1])])
        repo.comments[11].append(comment(f"<!-- sdd-notify:conflict head={FIRST[1]} -->"))
        run, start = old.starts["conflicts"][-1]
        repo.run("conflicts", events[run - 1], start=start)
        self.assertEqual(repo.notices, [])
        repo.run("conflicts", Push(70, manual=True))
        self.assertEqual(repo.notices, [SECOND])

    def test_empty_and_scoped_reads_are_independent_of_unrelated_pulls(self):
        for count in (0, 101):
            repo = Repository([pull(n, ref=f"other/{n}") for n in range(1, count + 1)])
            repo.run("conflicts", Push(0, "missing"))
            self.assertEqual(repo.reads, {"pulls": 2})
            repo.pulls[200] = pull(200, ref="release", body="")
            repo.pulls[201] = pull(201, ref="copilot/work", base="release")
            repo.pulls[202] = pull(202, ref="release", repo="fork/r")
            repo.run("conflicts", Push(20, "release"))
            self.assertEqual(repo.reads, {"pulls": 4, "detail": 4, "comments": 6, "sessions": 2, "issue": 1})
            self.assertEqual(repo.notices, [(200, "a" * 40), (201, "a" * 40)])
            self.assertIn("@alice @bob:", repo.bodies[0])
            self.assertIn("@copilot merge main into this branch and resolve the conflicts", repo.bodies[0])
            self.assertIn("@carol @bob:", repo.bodies[1])
            self.assertIn("@copilot merge release into this branch and resolve the conflicts", repo.bodies[1])

    def test_rename_supersession_clearance_and_reopening(self):
        repo = Repository([pull(n, ref="old") for n in (11, 12, 13)])
        repo.changes[11] = [pull(11, ref="new")]
        repo.changes[12] = [pull(12, ref="old"), pull(12, ref="old", sha=SECOND[1])]
        repo.changes[13] = [pull(13, ref="old"), pull(13, True, "clean", ref="old")]
        repo.run("conflicts", Push(0, "old"))
        self.assertEqual(repo.notices, [SECOND])
        self.assertEqual(repo.polls[11], 1)
        repo.pulls[12]["state"] = "closed"
        repo.pulls[13]["state"] = "closed"
        repo.run("conflicts", Push(25, "new"))
        self.assertEqual(repo.notices, [SECOND, FIRST])
        repo.pulls[12]["state"] = "open"
        repo.pulls[13] = pull(13, ref="old")
        repo.run("conflicts", Push(50))
        repo.run("conflicts", Push(75, "other", manual=True))
        self.assertEqual(repo.notices, [SECOND, FIRST, (13, "a" * 40)])

    def test_each_full_path_recovers_missing_events_and_repeats_safely(self):
        for recovery in (Push(25), Push(25, "topic", manual=True)):
            with self.subTest(recovery=recovery):
                repo = Repository([pull(11, base="stable"), pull(12, True, "clean", ref="work"),
                                   pull(13), pull(14, repo="fork/r")])
                repo.comments[13] = [comment("noise")] * 100 + [comment(f"<!-- sdd-notify:conflict head={'a'*40} -->")]
                repo.run("conflicts", Push(0, "unrelated"))
                self.assertEqual(repo.notices, [])
                for _ in range(2):
                    for job in JOB_SECONDS:
                        repo.run(job, recovery)
                self.assertEqual(repo.notices, [FIRST], "an outdated branch alone needs no notice")
                self.assertIn("@carol @bob:", repo.bodies[0])
                self.assertIn("merge stable into this branch", repo.bodies[0])
                self.assertEqual(repo.reads["comments"], 12)

    def test_partial_pages_refused_and_ambiguous_posts_require_recovery(self):
        repo = Repository([pull(11, ref="work"), pull(12, ref="work", sha=SECOND[1])])
        repo.partial = True
        repo.writes = ["refused", "ambiguous"]
        repo.run("conflicts", Push(0, "work"), incomplete=True)
        self.assertEqual(repo.reads["pulls"], 3)
        self.assertEqual(repo.attempts, [11, 12])
        self.assertEqual(repo.notices, [SECOND])
        repo.partial = False
        repo.run("conflicts", Push(30, manual=True))
        self.assertEqual(repo.notices, [SECOND, FIRST])
        self.assertEqual(repo.attempts, [11, 12, 11])

    def test_shared_waits_and_expiry_do_not_hide_unfinished_work(self):
        unknown = [pull(n, None, "unknown", ref="work") for n in range(1, 25)]
        repo = Repository([*unknown, pull(25, ref="work")])
        repo.run("conflicts", Push(0, "work"))
        self.assertIn("whether #24 can be merged", repo.output)
        self.assertEqual(repo.notices, [(25, "a" * 40)])
        self.assertEqual(repo.waits, [(15, 0)] + [(5, 1)] * 5)
        self.assertEqual(repo.polls, {**dict.fromkeys(range(1, 25), 6), 25: 2})
        repo = Repository(unknown)
        repo.cost = 100
        repo.run("conflicts", Push(0, "work"), incomplete=True)
        self.assertEqual(repo.timeouts, [465, 365, 265, 165, 65])
        self.assertEqual(repo.now, 480)
        self.assertIn("unfinished check for #24", repo.output)
        self.assertEqual(repo.notices, [])

    def test_repeated_head_changes_cannot_restart_the_workflow_budget(self):
        states = [pull(11, ref="work", sha=c * 40, body="") for c in "abbc"]
        repo = Repository([states[0]])
        repo.changes[11] = states
        repo.cost = 45
        repo.run("conflicts", Push(0, "work"), incomplete=True)
        self.assertEqual(repo.now, 470)  # settling + ten reads + one shared wait
        self.assertEqual(repo.timeouts[-1], 55)
        self.assertIn("final validation for #11", repo.output)
        self.assertEqual(repo.attempts, [])
        repo.cost = 0
        repo.run("conflicts", Push(500, manual=True))
        self.assertEqual(repo.notices, [(11, "c" * 40)])
