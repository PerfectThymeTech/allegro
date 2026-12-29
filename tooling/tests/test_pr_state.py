import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import chdir, redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from tooling.tests.test_gates import copy_gate_extension

ROOT = Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


notify = load("notify_pr_state", "tooling/ci/notify.py")
status_block = load("status_block", "tooling/ci/status_block.py")
import auto_continue  # noqa: E402  (tooling/ci, on the path since status_block.py was loaded)
GATES = ROOT / ".specify/extensions/agentic/scripts/python/gates.py"

BOT = {"login": "github-actions[bot]"}


class CheckoutTestCase(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
        copy_gate_extension(root, ROOT / ".specify/extensions/agentic")
        (root / ".github").mkdir()
        shutil.copyfile(ROOT / ".github/pull_request_template.md", root / ".github/pull_request_template.md")
        self.enterContext(chdir(root))
        self.enterContext(patch("tempfile.gettempdir", return_value=str(root)))


def pull(number=7, mergeable=False, state="dirty", ref="copilot/x", sha="a" * 40, repo="o/r",
         body="Closes #3\n\nSummary", draft=False, base="main", base_sha="f" * 40):
    return {"number": number, "state": "open", "mergeable": mergeable, "mergeable_state": state, "draft": draft,
            "user": {"login": "alice"}, "body": body, "base": {"ref": base, "sha": base_sha},
            "head": {"ref": ref, "sha": sha, "repo": {"full_name": repo}}}


def session(status, path="dynamic/copilot-swe-agent/copilot"):
    return {"path": path, "status": status, "id": 5, "created_at": "2026-12-07T11:00:00Z"}


class ConflictNoticeTest(CheckoutTestCase):
    discovery = "repos/o/r/pulls?state=open&per_page=100"
    head_query = "repos/o/r/pulls?state=open&head=o%3Arelease&per_page=100"
    base_query = "repos/o/r/pulls?state=open&base=release&per_page=100"

    def run_conflict(self, pulls, comments=(), argv=(), team="alice bob", fail=(), responses=None, cost=0,
                     sessions=()):
        """Runs `notify.py conflict`; `pulls` maps a number to the reads of that pull request in order.
        `responses` overrides raw reads by path. Each call takes `cost` simulated seconds.
        Posting on a number in `fail` fails like a refused API call."""
        reads = {str(n): list(seq) for n, seq in pulls.items()}
        posted, listed = [], []
        self.now, self.calls, self.waits = 0, [], []

        def sleep(seconds):
            self.waits.append(seconds)
            self.now += seconds

        def gh_text(args, deadline):
            if deadline <= self.now:
                raise subprocess.TimeoutExpired("gh", 0)
            return gh(*args, timeout=deadline - self.now)

        def gh(*args, **kwargs):
            writing = args[:3] == ("api", "--method", "POST")
            path = args[3] if writing else args[-1]
            self.calls.append((path, self.now, kwargs.get("timeout")))
            self.now += cost
            if writing:
                if any(args[3] == f"repos/o/r/issues/{n}/comments" for n in fail):
                    raise subprocess.CalledProcessError(1, args, stderr="HTTP 403: Resource not accessible")
                posted.append((args[3], kwargs.get("input_text", "")))
                return (responses or {}).get(path, 'HTTP/2.0 201 Created\r\n\r\n{"id":42}')
            if args[:3] == ("api", "--paginate", "--slurp") and "/actions/runs?" not in path:
                listed.append(path)
            if responses and path in responses:
                response = responses[path]
                if isinstance(response, subprocess.TimeoutExpired):
                    self.now += kwargs["timeout"] - cost
                if isinstance(response, Exception):
                    raise response
                return response
            if args[:3] == ("api", "--method", "DELETE"):
                return ""
            if path == self.discovery:
                return json.dumps([[seq[0] for seq in reads.values()]])
            if "/comments" in path:
                return json.dumps([comments])
            if args[:2] == ("api", "repos/o/r/issues/3"):
                return json.dumps({"user": {"login": "carol"}})
            if "/actions/runs?" in path:
                return json.dumps([{"workflow_runs": list(sessions)}])
            number = args[1].rsplit("/", 1)[-1]
            seq = reads[number]
            return json.dumps(seq.pop(0) if len(seq) > 1 else seq[0])

        Path("output").write_text("", encoding="utf-8")
        with patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r", "SDD_MAINTAINERS": team, "GITHUB_OUTPUT": "output"}), \
                patch.object(notify, "gh", side_effect=gh), \
                patch.object(auto_continue, "gh_text", side_effect=gh_text), \
                patch.object(notify.time, "monotonic", side_effect=lambda: self.now), \
                patch.object(notify.time, "sleep", side_effect=sleep), redirect_stdout(StringIO()) as output:
            self.code = notify.main(["conflict", *argv])
        self.output = output.getvalue()
        self.start = Path("output").read_text(encoding="utf-8")
        return posted, listed

    def assert_incomplete(self, stage):
        self.assertEqual(self.code, 1)
        self.assertIn(stage, self.output)
        self.assertIn("Actions → SDD conflicts → Run workflow", self.output)
        self.assertIn("default branch", self.output)
        self.assertNotIn("no conflict", self.output)

    def assert_only_warns(self, number):
        self.assertEqual(self.code, 0)
        self.assertIn(f"::warning::GitHub hasn't computed yet whether #{number} can be merged", self.output)
        self.assertNotIn("Incomplete conflict scan", self.output)

    def test_branch_unions_all_pages_by_number_and_filters_exact_local_matches(self):
        first = pull(7, ref="release")
        second = pull(8, True, "clean", ref="release", base="stable")
        target = pull(9, ref="fix", base="release")
        excluded = [pull(10, ref="Release"), pull(11, ref="release", repo="fork/r"),
                    {**pull(13, ref="release"), "state": "closed"}]
        responses = {self.head_query: json.dumps([[second, *excluded], [first]]),
                     self.base_query: json.dumps([[second], [target]])}
        posted, listed = self.run_conflict({7: [first], 8: [second], 9: [target]}, argv=["--branch=release"],
                                          responses=responses)
        self.assertEqual(self.code, 0)
        self.assertEqual(listed[:2], [self.head_query, self.base_query])
        self.assertNotIn(self.discovery, listed)
        self.assertEqual(sum(path == "repos/o/r/pulls/8" for path, _, _ in self.calls), 1)
        self.assertCountEqual([path for path, _ in posted],
                              ["repos/o/r/issues/7/comments", "repos/o/r/issues/9/comments"])

    def test_branch_encodes_both_filters_and_empty_results_stop_after_two_lists(self):
        branch = "-Fix/a+b#x&state=all%$(id)"
        encoded = "-Fix%2Fa%2Bb%23x%26state%3Dall%25%24%28id%29"
        queries = [self.head_query.replace("release", encoded), self.base_query.replace("release", encoded)]
        posted, listed = self.run_conflict({7: [pull()]}, argv=[f"--branch={branch}"],
                                          responses=dict.fromkeys(queries, "[[]]"), cost=10)
        self.assertEqual(self.code, 0)
        self.assertEqual(posted, [])
        self.assertEqual(listed, queries)
        self.assertEqual(self.calls, [(queries[0], 0, 480), (queries[1], 10, 470)])
        self.assertNotIn(branch, self.output)

    def test_branch_rechecks_both_refs_and_eligibility_after_discovery(self):
        current = [pull(7, ref="renamed"), pull(8, ref="Release"),
                   pull(10, ref="release", repo="fork/r"), {**pull(11, ref="release"), "state": "closed"},
                   pull(12, ref="fix", base="Release")]
        responses = {self.head_query: json.dumps([[pull(n, ref="release") for n in (7, 8, 10, 11)]]),
                     self.base_query: json.dumps([[pull(12, base="release")]])}
        posted, listed = self.run_conflict({pr["number"]: [pr] for pr in current}, argv=["--branch=release"],
                                          responses=responses)
        self.assertEqual(self.code, 0)
        self.assertEqual(posted, [])
        self.assertEqual(listed, [self.head_query, self.base_query])
        self.assertEqual(self.waits, [])

    def test_branch_missing_refs_need_live_evidence(self):
        responses = {self.head_query: '[[{"number":7},{"number":8},{"number":9}]]', self.base_query: "[[]]"}
        missing_base = {**pull(7, ref="release"), "base": None}
        pulls = {7: [missing_base], 8: [pull(8, ref="")], 9: [pull(9, ref="release")]}
        posted, _ = self.run_conflict(pulls, argv=["--branch=release"], responses=responses)
        self.assert_incomplete("#7")
        self.assertIn("#8", self.output)
        self.assertEqual([path for path, _ in posted], ["repos/o/r/issues/9/comments"])

    def test_failed_branch_direction_keeps_other_matches_without_broadening_scope(self):
        for failed, other, pr in ((self.head_query, self.base_query, pull(base="release")),
                                  (self.base_query, self.head_query, pull(ref="release"))):
            with self.subTest(failed=failed):
                responses = {failed: subprocess.CalledProcessError(1, "gh"), other: json.dumps([[pr]])}
                posted, listed = self.run_conflict({7: [pr]}, argv=["--branch=release"], responses=responses)
                self.assert_incomplete("discovery")
                self.assertCountEqual(listed, [failed, failed, other] + ["repos/o/r/issues/7/comments?per_page=100"] * 3)
                self.assertEqual([path for path, _ in posted], ["repos/o/r/issues/7/comments"])

    def test_invalid_branch_selectors_never_fall_back_to_full_discovery(self):
        for branch in ("", " ", "foo\n::warning::text", "a..b", "a//b", "invalid\udcff"):
            with self.subTest(branch=branch):
                self.run_conflict({}, argv=[f"--branch={branch}"])
                self.assert_incomplete("scope")
                self.assertEqual(self.calls, [])
                self.assertNotIn("::warning::text", self.output)
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
            self.run_conflict({}, argv=["--number", "7", "--branch=release"])
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(self.calls, [])

    def test_full_and_numbered_scans_do_not_apply_branch_filters(self):
        pulls = {7: [pull()], 8: [pull(8, ref="other", base="stable")]}
        posted, listed = self.run_conflict(pulls)
        self.assertEqual(len(posted), 2)
        self.assertEqual([path for path in listed if "/pulls?" in path], [self.discovery])
        posted, listed = self.run_conflict(pulls, argv=["--number", "8"])
        self.assertEqual([path for path, _ in posted], ["repos/o/r/issues/8/comments"])
        self.assertEqual(listed, ["repos/o/r/issues/8/comments?per_page=100"] * 3)

    def test_only_a_complete_empty_page_is_an_empty_scan(self):
        self.assertEqual(self.run_conflict({}), ([], [self.discovery]))
        self.assertEqual(self.code, 0)
        for raw in ("", "[]", "null", "{}", "[null]", "[[{}]]", "[[", '[[{"number":true}]]',
                    subprocess.CalledProcessError(1, "gh", stderr="untrusted output")):
            with self.subTest(raw=raw):
                posted, listed = self.run_conflict({}, responses={self.discovery: raw})
                self.assert_incomplete("discovery")
                self.assertNotIn("untrusted output", self.output)
                self.assertEqual(posted, [])
                self.assertEqual(listed, [self.discovery] * 2)

    def test_partial_discovery_keeps_known_candidates_once_but_fails_the_scan(self):
        for partial in (json.dumps([[pull()], None, [pull(), {"number": -1}]]),
                        subprocess.CalledProcessError(1, "gh", output=json.dumps([[pull()]]))):
            with self.subTest(partial=partial):
                posted, _ = self.run_conflict({7: [pull()]}, responses={self.discovery: partial})
                self.assertEqual([path for path, _ in posted], ["repos/o/r/issues/7/comments"])
                self.assert_incomplete("discovery")

    def test_invalid_number_never_becomes_a_full_scan_or_a_diagnostic(self):
        for value in ("", "0", "bad\n::warning::text"):
            with self.subTest(value=value):
                self.run_conflict({}, argv=["--number", value])
                self.assertEqual(self.calls, [])
                self.assert_incomplete("scope")
                self.assertNotIn("::warning::text", self.output)

    def test_missing_repository_and_unavailable_client_give_recovery_instructions(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(notify, "gh") as gh, \
                redirect_stdout(StringIO()) as output:
            self.code = notify.main(["conflict"])
            self.output = output.getvalue()
        gh.assert_not_called()
        self.assert_incomplete("scope")
        self.run_conflict({}, responses={self.discovery: FileNotFoundError("gh")})
        self.assert_incomplete("discovery")

    def test_incomplete_history_and_failed_detail_do_not_block_other_prs(self):
        for history in ("", "[[],null]", "[[{}]]", subprocess.CalledProcessError(1, "gh")):
            with self.subTest(history=history):
                responses = {"repos/o/r/issues/7/comments?per_page=100": history,
                             "repos/o/r/pulls/8": subprocess.CalledProcessError(1, "gh")}
                posted, _ = self.run_conflict({n: [pull(number=n)] for n in (7, 8, 9)}, responses=responses)
                self.assertEqual([path for path, _ in posted], ["repos/o/r/issues/9/comments"])
                self.assert_incomplete("history")
                self.assertIn("#7", self.output)
                self.assertIn("#8", self.output)

    def test_missing_eligibility_or_contradictory_evidence_is_not_clean_or_publishable(self):
        for change in ({"state": None}, {"head": {"repo": None}},
                       {"number": 8}, {"number": "7"}, {"mergeable": True}, {"mergeable_state": "clean"},
                       {"mergeable": None, "mergeable_state": "blocked"}, {"mergeable": 0}):
            with self.subTest(change=change):
                posted, _ = self.run_conflict({7: [{**pull(), **change}]}, argv=["--number", "7"])
                self.assertEqual(posted, [])
                self.assert_incomplete("#7")
        for raw in ("", "[]", "null", "malformed"):
            with self.subTest(raw=raw):
                self.run_conflict({7: [pull()]}, responses={"repos/o/r/pulls/7": raw})
                self.assert_incomplete("#7")

    def test_shared_rounds_publish_before_waiting_and_retry_only_unknown_prs(self):
        pulls = {n: [pull(n, None, "unknown")] for n in range(1, 25)}
        pulls[25] = [pull(25)]
        pulls[26] = [pull(26, None, "unknown"), pull(26, True, "clean")]
        posted, _ = self.run_conflict(pulls)
        self.assertEqual([path for path, _ in posted], ["repos/o/r/issues/25/comments"])
        self.assertEqual(self.waits, [5] * 5)
        times = {n: [at for path, at, _ in self.calls if path == f"repos/o/r/pulls/{n}"] for n in pulls}
        for n in range(1, 25):
            self.assertEqual(times[n], [0, 5, 10, 15, 20, 25])
        self.assertEqual(times[26], [0, 5])
        self.assertEqual([at for path, at, _ in self.calls if path == posted[0][0]], [0])
        self.assert_only_warns(24)

    def test_only_the_last_read_decides_whether_mergeability_is_still_unknown(self):
        unknown = pull(7, None, "unknown")
        for reads in ([{}, unknown], [pull(), unknown], [unknown] * 4 + [pull(), unknown]):
            with self.subTest(reads=len(reads)):
                self.assertEqual(self.run_conflict({7: reads}, argv=["--number", "7"])[0], [])
                self.assert_only_warns(7)
        keyless = {k: v for k, v in unknown.items() if k != "mergeable"}
        for last in ({}, keyless):
            with self.subTest(last=last):
                self.run_conflict({7: [unknown, last]}, argv=["--number", "7"])
                self.assert_incomplete("#7")
        # One failed read among unknown ones still fails the scan, also when the time runs out.
        for cost in (0, 200):
            self.run_conflict({7: [unknown], 8: [pull(8)]}, cost=cost,
                              responses={"repos/o/r/pulls/8": subprocess.CalledProcessError(1, "gh")})
            self.assert_incomplete("#8")

    def test_one_deadline_bounds_all_calls_and_prevents_late_work(self):
        posted, _ = self.run_conflict({7: [pull()]}, cost=10)
        self.assertEqual(len(posted), 1)
        for path, at, timeout in self.calls:
            self.assertEqual(timeout, (465 if "/actions/runs?" in path else 480) - at, path)
        posted, _ = self.run_conflict({7: [pull()], 8: [pull(8)]}, cost=240)
        self.assertEqual(posted, [])
        self.assertEqual(len(self.calls), 2)
        self.assert_incomplete("deadline")
        self.assertIn("#8", self.output)
        self.run_conflict({7: [pull(7, None, "unknown")]}, argv=["--number", "7"], cost=475)
        self.assertEqual(self.waits, [])
        self.assert_only_warns(7)
        self.run_conflict({7: [pull()]}, responses={"repos/o/r/pulls/7": subprocess.TimeoutExpired("gh", 480)})
        self.assert_incomplete("deadline")
        self.assertIn("#7", self.output)

    def test_continuation_timeout_leaves_time_for_the_conflict_notice(self):
        path = "repos/o/r/actions/runs?branch=copilot%2Fx&event=dynamic&per_page=100"
        posted, _ = self.run_conflict({7: [pull()]}, responses={path: subprocess.TimeoutExpired("gh", 465)})
        self.assertEqual([endpoint for endpoint, _ in posted], ["repos/o/r/issues/7/comments"])
        self.assertIn("Couldn't check whether Copilot", self.output)
        self.assertIn(("repos/o/r/issues/7/comments", 465, 15), self.calls)
        self.assertEqual(self.start, "")
        self.assertEqual(self.code, 0)

    def test_a_refused_comment_doesnt_stop_the_scan(self):
        posted, _ = self.run_conflict({7: [pull()], 8: [pull(number=8)]}, fail=(7,))
        self.assertEqual([p[0] for p in posted], ["repos/o/r/issues/8/comments"])
        self.assertEqual(self.code, 1, "the run fails so the refusal is visible")
        self.assertEqual(sum(path == "repos/o/r/issues/7/comments" for path, _, _ in self.calls), 1)

    def test_final_read_discards_stale_notices_after_history_and_recipient_lookup(self):
        for last in ({**pull(), "state": "closed"}, pull(repo="fork/r"),
                     pull(mergeable=True, state="clean"), pull(ref="renamed"), pull(base="other")):
            with self.subTest(last=last):
                first = pull(base="release") if last["base"]["ref"] == "other" else pull(ref="release")
                responses = {self.head_query: json.dumps([[first]]), self.base_query: "[[]]"}
                posted, _ = self.run_conflict({7: [first, last]}, argv=["--branch=release"], responses=responses)
                self.assertEqual(self.code, 0)
                self.assertEqual(posted, [])
                self.assertEqual([p for p, _, _ in self.calls][-3:],
                                 [self.calls[-3][0], "repos/o/r/issues/3", "repos/o/r/pulls/7"])
                self.assertEqual(self.calls[-4][0], "repos/o/r/issues/7/comments?per_page=100")

    def test_changed_notice_inputs_requeue_with_fresh_history_and_recipients(self):
        for changed, expected in ((pull(sha="b" * 40), f"head={'b' * 40}"),
                                  (pull(base_sha="d" * 40), "merge main"),
                                  (pull(base="stable"), "@copilot merge stable"),
                                  (pull(body="No issue"), "@alice @bob:"),
                                  ({**pull(body=""), "user": {"login": "dana"}}, "@dana @bob:")):
            with self.subTest(expected=expected):
                first = pull(body="") if "dana" in expected else pull()
                posted, listed = self.run_conflict({7: [first, changed]}, team="bob")
                self.assertEqual(self.code, 0)
                self.assertEqual(self.waits, [5])
                self.assertEqual(listed.count("repos/o/r/issues/7/comments?per_page=100"), 4)
                self.assertEqual(len(posted), 1)
                self.assertIn(expected, posted[0][1])

    def test_missing_revisions_never_publish(self):
        for pr in (pull(sha=""), pull(base_sha=None), pull(base=""), pull(ref=""), {**pull(), "user": None}):
            with self.subTest(pr=pr):
                posted, _ = self.run_conflict({7: [pr]})
                self.assertEqual(posted, [])
                self.assert_incomplete("#7")

    def test_changed_last_poll_does_not_restart_the_polling_budget(self):
        unknown = pull(mergeable=None, state="unknown")
        posted, _ = self.run_conflict({7: [unknown] * 5 + [pull(), pull(sha="b" * 40)]})
        self.assertEqual(posted, [])
        self.assertEqual(self.waits, [5] * 5)
        self.assertEqual(sum(path == "repos/o/r/pulls/7" for path, _, _ in self.calls), 7)
        self.assert_incomplete("#7")

    def test_repeated_changes_use_at_most_two_preparations_and_one_deadline(self):
        changed = pull(sha="b" * 40)
        for cost in (0, 60):
            with self.subTest(cost=cost):
                posted, listed = self.run_conflict({7: [pull(), changed, changed, pull()]}, cost=cost)
                self.assertEqual(posted, [])
                self.assert_incomplete("#7")
                self.assertEqual(listed.count("repos/o/r/issues/7/comments?per_page=100"), 2)
                self.assertTrue(all(at < 480 and timeout == 480 - at for p, at, timeout in self.calls
                                    if "/actions/runs?" not in p))
                if cost:
                    self.assertIn("deadline", self.output)

    def test_reopened_pr_honors_only_trusted_conflict_history_on_any_page(self):
        closed = {**pull(), "state": "closed"}
        self.assertEqual(self.run_conflict({7: [closed]})[0], [])
        notice = {"id": 1, "user": BOT, "created_at": "2026-12-07T12:00:00Z",
                  "body": f"<!-- sdd-notify:conflict head={'a' * 40} -->"}
        other = [{**notice, "user": {"login": "mallory"}},
                 {**notice, "body": notice["body"].replace("conflict", "harness")}]
        posted, _ = self.run_conflict({7: [pull()]}, comments=other)
        self.assertEqual(len(posted), 1)
        history = "repos/o/r/issues/7/comments?per_page=100"
        posted, _ = self.run_conflict({7: [pull()]}, responses={history: json.dumps([other, [notice]])})
        self.assertEqual(posted, [])
        self.assertEqual(self.code, 0)

    def test_missing_recipients_and_unreadable_issue(self):
        bot = {**pull(body=""), "user": BOT}
        posted, _ = self.run_conflict({7: [bot]}, team="ghost")
        self.assertEqual(posted, [])
        self.assert_incomplete("recipients")
        for failure in (subprocess.CalledProcessError(1, "gh"), "null"):
            posted, _ = self.run_conflict({7: [pull()]}, responses={"repos/o/r/issues/3": failure})
            self.assertEqual(self.code, 0)
            self.assertTrue(posted[0][1].startswith("🔔 @alice @bob:"))

    def test_ambiguous_post_fails_without_retrying_the_write(self):
        for reply in ("", "HTTP/2.0 201 Created\n\n{}", "HTTP/2.0 502 Bad Gateway\n\n{}"):
            with self.subTest(reply=reply):
                posted, _ = self.run_conflict({7: [pull()]}, responses={"repos/o/r/issues/7/comments": reply})
                self.assertEqual(len(posted), 1)
                self.assert_incomplete("publication")

    def test_mentions_the_requester_and_maintainers_once_per_conflict(self):
        posted, _ = self.run_conflict({7: [pull()]}, argv=["--number", "7"])
        self.assertEqual(len(posted), 1)
        path, body = posted[0]
        self.assertEqual(path, "repos/o/r/issues/7/comments")
        self.assertTrue(body.startswith("🔔 @carol @alice @bob: this pull request conflicts with `main`"))
        self.assertIn("`@copilot merge main into this branch and resolve the conflicts`", body)
        self.assertIn(f"<!-- sdd-notify:conflict head={'a' * 40} -->", body)
        # allegro#320 got six notices for a branch that kept conflicting: a push isn't a new conflict.
        announced = {"id": 42, "user": BOT, "created_at": "2026-12-07T12:00:00Z", "body": body}
        for sha in "ab":
            self.assertEqual(self.run_conflict({7: [pull(sha=sha * 40)]}, [announced], ["--number", "7"])[0], [])
        # A forged marker doesn't count.
        forged = {**announced, "user": {"login": "mallory"}}
        self.assertEqual(len(self.run_conflict({7: [pull()]}, [forged], ["--number", "7"])[0]), 1)

    def test_a_running_session_resolves_the_conflict_itself(self):
        """The scan stays quiet and has the session's end waited for, also for drafts (#398)."""
        for draft in (False, True):
            conflicted = {7: [pull(draft=draft)]}
            self.assertEqual(self.run_conflict(conflicted, sessions=[session("in_progress")])[0], [])
            self.assertEqual(self.code, 0)
            self.assertRegex(self.start, r"^start=7=[0-9a-f]{64}\n$")
            for others in ([session("completed")],
                           [session("in_progress", "dynamic/agents/copilot-pull-request-reviewer")]):
                self.assertEqual(len(self.run_conflict(conflicted, sessions=others)[0]), 1)
                self.assertEqual(self.start, "")

    def test_existing_notice_does_not_prevent_waiting_for_a_session(self):
        conflicted = {7: [pull(draft=True)]}
        posted, _ = self.run_conflict(conflicted)
        notice = {"id": 42, "user": BOT, "created_at": "2026-12-07T12:00:00Z", "body": posted[0][1]}

        posted, _ = self.run_conflict(conflicted, [notice], sessions=[session("in_progress")])
        self.assertEqual(posted, [])
        self.assertEqual(self.code, 0)
        self.assertRegex(self.start, r"^start=7=[0-9a-f]{64}\n$")

    def test_waits_for_github_to_compute_mergeability(self):
        unknown = pull(mergeable=None, state="unknown")
        self.assertEqual(len(self.run_conflict({7: [unknown, unknown, pull()]}, argv=["--number", "7"])[0]), 1)
        self.assertEqual(self.code, 0)
        self.assertEqual(self.waits, [5, 5])
        clean = pull(mergeable=True, state="clean")
        self.assertEqual(self.run_conflict({7: [unknown, clean]}, argv=["--number", "7"])[0], [])
        self.assertEqual(self.code, 0)
        self.assertEqual(self.waits, [5])

    def test_notifies_the_requester_for_a_closing_keyword_with_a_colon(self):
        posted, _ = self.run_conflict({7: [pull(body="Closes: #3\n\nSummary")]}, argv=["--number", "7"])
        self.assertEqual(len(posted), 1)
        self.assertTrue(posted[0][1].startswith("🔔 @carol @alice @bob:"))

    def test_checks_only_this_repositorys_pull_requests(self):
        posted, listed = self.run_conflict({7: [pull()], 8: [pull(number=8, repo="fork/r")],
                                            9: [pull(number=9, mergeable=True, state="blocked")]})
        self.assertEqual([p[0] for p in posted], ["repos/o/r/issues/7/comments"])
        self.assertIn("repos/o/r/pulls?state=open&per_page=100", listed)

    def test_peoples_own_branches_get_the_same_steps(self):
        posted, _ = self.run_conflict({7: [pull(ref="feature", body="No issue")]}, argv=["--number", "7"])
        body = posted[0][1]
        self.assertTrue(body.startswith("🔔 @alice @bob:"), "no issue: the author is the requester")
        self.assertIn("`@copilot merge main into this branch and resolve the conflicts`", body)
        self.assertIn("Or resolve them yourself", body)

    def test_closing_issue(self):
        self.assertEqual(notify.closing_issue("Fixes #12 and closes #13"), "12")
        self.assertEqual(notify.closing_issue("Refs #3"), "")

class NoticeTestCase(unittest.TestCase):
    PUSHED = "a" * 40
    COMMENTS = "repos/o/r/issues/7/comments"
    sessions = []

    def run_notice(self, argv, reads, lists=None, team="alice", refuse=None, code=0, other=None):
        """Runs notify.py on #7 and returns the bodies it posted there. `reads` and `lists` map a REST path
        to its answer (`other` answers the rest); an exception is raised, an iterator gives one answer per read."""
        answers = {"repos/o/r": {"default_branch": "main"}, "repos/o/r/issues/3": {"user": {"login": "carol"}}, **reads}
        posted, self.calls, self.edits = [], [], []

        def gh(*args, input_text=None, timeout=None):
            self.calls.append(args)
            if args[:3] == ("api", "--method", "POST"):
                self.assertEqual(args[3], self.COMMENTS)
                if refuse:
                    raise refuse
                posted.append(input_text)
                return 'HTTP/2.0 201 Created\n\n{"id":42}'
            if args[:2] == ("api", "--method"):
                self.edits.append((args[2], input_text))
                return ""
            if args[1].startswith("repos/o/r/actions/runs?branch="):
                return json.dumps({"workflow_runs": self.sessions})
            answer = answers[args[1]] if args[1] in answers or not other else other(args[1])
            if isinstance(answer, Exception):
                raise answer
            return json.dumps(next(answer) if hasattr(answer, "__next__") else answer)

        def gh_list(path, timeout=None):
            self.calls.append((path,))
            return list(lists[path])

        with patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r", "SDD_MAINTAINERS": team}), \
                patch.object(notify, "gh", side_effect=gh), patch.object(notify, "gh_list", side_effect=gh_list), \
                patch.object(notify.time, "sleep"), redirect_stdout(StringIO()) as output:
            self.assertEqual(notify.main(argv), code)
        self.out = output.getvalue()
        return posted

    @staticmethod
    def announced(body, login=BOT["login"], at="2026-12-08T13:00:00Z"):
        return {"id": 1, "user": {"login": login}, "created_at": at, "body": body}


class RecordedNoticesTest(unittest.TestCase):
    """Replays situations recorded on allegro's pull requests (#337) against one stateful pull request."""

    def setUp(self):
        self.pr = {**pull(mergeable=True, state="blocked", body=""), "draft": True}
        self.pushed = "2026-12-26T03:29:01Z"
        self.comments, self.writes, self.ids = [], [], iter(range(100, 200))
        self.sessions, self.threads_read = [], ValueError
        self.compare_response = '{"status": "diverged"}'

    def comment(self, login, body, at):
        self.comments.append({"id": next(self.ids), "user": {"login": login}, "body": body, "created_at": at})

    def gh(self, *args, input_text=None, timeout=None):
        path = args[-1]
        if args[:2] == ("api", "--method"):
            method, path = args[2:4]
            self.writes.append(method)
            if method == "POST":
                self.comment(BOT["login"], input_text, "2026-12-26T09:59:00Z")
                return f'HTTP/2.0 201 Created\r\n\r\n{{"id":{self.comments[-1]["id"]}}}'
            row, = [c for c in self.comments if str(c["id"]) == path.rsplit("/", 1)[1]]
            if method == "DELETE":
                self.comments.remove(row)
            else:
                row["body"] = input_text
            return ""
        if path.startswith("repos/o/r/issues/7/comments"):
            return json.dumps([self.comments])
        if path.startswith("repos/o/r/actions/runs?branch=copilot%2Fx&"):
            return json.dumps({"workflow_runs": self.sessions})
        if path.startswith("repos/o/r/compare/"):
            return self.compare_response
        return json.dumps({"repos/o/r/pulls/7": self.pr,
                           f"repos/o/r/commits/{self.pr['head']['sha']}": {"commit": {"committer": {"date": self.pushed}}},
                           }[path])

    def gates(self, round_key="", threads=(), phase="sdd:approval"):
        """One SDD gates run: returns the notices on the pull request and the writes that led there."""
        self.writes, waiting = [], ["--phase", phase, "--round", round_key, "--threads", ",".join(threads)]
        with patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r", "SDD_MAINTAINERS": "alice", "PHASE": phase}), \
                patch.object(notify, "gh", side_effect=self.gh), redirect_stdout(StringIO()) as output, \
                patch("triage_sweep.fetch_threads", side_effect=self.threads_read):
            notify.main(["waiting", "--number", "7", "--label", "sdd:needs-input", "--requester", "alice", *waiting,
                         *(["--awaiting-human"] if round_key else [])])
            notify.main(["ready", "--number", "7", "--requester", "alice"])
        self.output = output.getvalue()
        return [c["body"] for c in self.comments if "sdd-notify:" in c["body"]], self.writes

    def test_an_answer_after_the_last_push_needs_no_notice(self):
        # allegro#345: approved at 03:31:57, asked again at 03:32:20. #365 and #236 were alike, #236 for threads.
        self.comment("alice", "@copilot Q5: A. I approve the spec, plan and tasks", "2026-12-26T03:31:57Z")
        self.assertEqual(self.gates("sdd:approval|1|2"), ([], []))
        self.assertEqual(self.gates(threads=["T1", "T2"]), ([], []))
        # A later push asks something new.
        self.pushed = "2026-12-26T03:43:18Z"
        self.assertEqual(self.gates("sdd:approval|1|3")[1], ["POST"])

    def test_an_answer_updates_the_notice_without_a_new_one(self):
        self.gates("sdd:clarify|1")
        self.comment("alice", "@copilot approve", "2026-12-26T03:31:57Z")
        notices, writes = self.gates("sdd:approval|1")
        self.assertEqual((len(notices), writes), (1, ["PATCH"]))
        self.assertIn("The approval question", notices[0])
        self.assertNotIn("The clarify questions", notices[0])

    def test_only_a_person_answers(self):
        # Review triage comments with the maintainer's token, then escalates.
        self.comment("alice", "Commit pushed: 1234567\n\n<!-- gh-aw-agentic-workflow: SDD review triage -->",
                     "2026-12-26T05:46:21Z")
        self.assertEqual(self.gates(threads=["T1"])[1], ["POST"])
        self.setUp()
        self.comment("alice", "@copilot continue", "2026-12-26T03:31:57Z")
        self.comment("Copilot", "Done. Q5 is open.", "2026-12-26T03:37:18Z")
        self.assertEqual(self.gates("sdd:approval|1|2")[1], ["POST"])

    def test_nothing_open_needs_no_notice(self):
        # allegro#341, #339 and #182: the ledger waited on a person, but no question was open.
        self.assertEqual(self.gates(phase="sdd:implement"), ([], []))

    def test_a_question_doesnt_wait_for_the_session_to_end(self):
        # allegro#345: asked at 06:16:03, and the session ended at 06:17:22 without another push.
        self.sessions = [session("in_progress")]
        self.assertEqual(self.gates("sdd:clarify|1|3")[1], ["POST"])

    def test_a_conflict_scan_during_the_reads_keeps_the_new_question(self):
        self.gates("sdd:clarify|1")

        def scan(*_):
            self.pr["mergeable"] = False
            old = self.comments.pop()["body"]
            self.comment(BOT["login"], notify.conflict_body(["alice"], "main", "a" * 40) + "\n\n" + old, self.pushed)
            raise ValueError

        with patch.object(self, "threads_read", scan):
            notice, = self.gates("sdd:approval|1", ["T1"])[0]
        self.assertIn("The approval question", notice)
        self.assertIn("conflicts with `main`", notice)

    def test_the_next_change_removes_what_an_overlap_left(self):
        # SDD gates and a conflict scan both read no notice, and both posted one.
        for body in (notify.done_body(["alice"]), notify.conflict_body(["alice"], "main", "a" * 40)):
            self.comment(BOT["login"], body, self.pushed)
        self.pr["mergeable"] = False
        notices, writes = self.gates("sdd:approval|1")
        self.assertEqual((len(notices), writes[:3]), (1, ["POST", "DELETE", "DELETE"]))
        self.assertIn("conflicts with `main`", notices[0])

    def test_more_threads_edit_the_one_notice(self):
        # allegro#290 got the full list six times, with 27 to 38 threads.
        threads = [f"T{n}" for n in range(38)]
        self.assertEqual(self.gates(threads=threads[:27])[1], ["POST"])
        for count in (30, 33, 34, 36, 38):
            notices, writes = self.gates(threads=threads[:count])
            self.assertEqual((len(notices), writes), (1, ["PATCH"]))
            self.assertIn(f"{count} escalated review thread(s)", notices[0])
        self.assertEqual(self.gates(threads=threads)[1], [], "nothing changed")
        # New threads after every earlier one was decided are a new question.
        self.assertEqual(self.gates(threads=["T99"])[1], ["POST", "DELETE"])

    def test_a_new_question_replaces_the_notice_with_everything_open(self):
        self.pr["mergeable"] = False
        self.comment(BOT["login"], notify.conflict_body(["alice"], "main", "a" * 40), "2026-12-26T02:29:09Z")
        self.comment(BOT["login"], notify.denied_body(["alice"], ["jq"], [], ""), "2026-12-26T02:30:00Z")
        self.gates(threads=["T1"])
        notices, writes = self.gates("sdd:approval|1|2", ["T1"])
        self.assertEqual(writes, ["POST", "DELETE"])
        denied, notice = notices
        self.assertIn("was denied something", denied)
        for part in ("The approval question", "1 escalated review thread(s)", "conflicts with `main`"):
            self.assertEqual(notice.count(part), 1)
        # Answered, decided and merged: the notice goes away.
        self.pr["mergeable"] = True
        self.assertEqual(self.gates(), ([denied], ["DELETE"]))

    def test_the_outdated_automation_hint_goes_with_the_update_or_the_last_open_item(self):
        self.gates(threads=["T1"])
        hint = "\n\n" + notify.harness_text("main", ["c" * 40, "d" * 40])
        self.comments[-1]["body"] += hint
        self.assertEqual(self.gates(threads=["T1"])[1], [], "the branch still lacks them")
        self.compare_response = '{"status": "ahead"}'
        notices, writes = self.gates(threads=["T1"])
        self.assertEqual((writes, "older copy" in notices[0]), (["PATCH"], False))
        self.compare_response = '{"status": "diverged"}'
        self.comments[-1]["body"] += hint
        self.assertEqual(self.gates(), ([], ["DELETE"]), "nothing else is open")

    def test_a_malformed_comparison_keeps_the_hint_and_updates_the_notice(self):
        self.gates(threads=["T1"])
        hint = notify.harness_text("main", ["c" * 40])
        self.comments[-1]["body"] += "\n\n" + hint
        for count, response in enumerate(("not JSON", "{}", "null"), start=2):
            with self.subTest(response=response):
                self.compare_response = response
                notices, writes = self.gates(threads=[f"T{n}" for n in range(1, count + 1)])
                self.assertEqual(writes, ["PATCH"])
                notice, = notices
                self.assertIn(hint, notice)
                self.assertIn(f"{count} escalated review thread(s)", notice)
                self.assertIn("Review automation comparison unavailable", self.output)

    def test_older_versions_notices_become_one(self):
        for round_key in ("sdd:clarify|1", "sdd:clarify|2"):
            self.comment(BOT["login"], notify.waiting_body(["alice"], ["x"], "sdd:needs-input", round_key),
                         "2026-12-26T02:29:09Z")
        notices, writes = self.gates("sdd:clarify|2")
        self.assertEqual((len(notices), writes), (1, ["PATCH", "DELETE"]), "nothing new")

    def test_the_finished_draft_notice_respects_an_answer_and_ends_with_the_draft(self):
        self.comment("alice", "I'll handle the next step.", "2026-12-26T03:31:57Z")
        with patch.object(notify, "merge_ready", return_value=True), \
                patch.object(notify.subprocess, "check_output", return_value=self.pr["head"]["sha"] + "\n"):
            self.assertEqual(self.gates(phase="sdd:review"), ([], []))
            self.pushed = "2026-12-26T03:43:18Z"
            self.assertEqual(self.gates(phase="sdd:review")[1], ["POST"])
        # Whoever marks it ready knows that (allegro#339, #371): the notice goes, and no other one comes.
        self.pr["draft"] = False
        with patch.object(notify, "handled_reviewers", return_value={"alice"}), \
                patch.object(notify, "ready_since", return_value=""), \
                patch.object(notify, "gh_list", side_effect=lambda path, **_: list(self.comments)):
            self.assertEqual(self.gates(phase="sdd:review"), ([], ["DELETE"]))


class HarnessNoticeTest(NoticeTestCase):
    CHANGE = "c" * 40
    OTHER_CHANGE = "d" * 40
    MERGE = "m" * 40

    def run_harness(self, pr=None, status="behind", comments=(), merge_ref_error=None,
                    argv=("--number", "7"), history="behind", other_status="ahead", same_timestamp=False, code=0):
        """`history` relates OTHER_CHANGE to CHANGE; `status` and `other_status` relate the merge commit to each."""
        def changed(path):
            self.assertTrue(path.startswith("repos/o/r/commits?sha=main&path="), path)
            triage = "sdd-review-triage" in path
            date = "2026-12-08T12:00:00Z" if triage or same_timestamp else "2026-12-01T00:00:00Z"
            return [{"sha": self.CHANGE if triage else self.OTHER_CHANGE, "commit": {"committer": {"date": date}}}]

        pr = pr or pull(mergeable=True, state="clean")
        compare = "repos/o/r/compare/{}...{}?per_page=1"
        reads = {"repos/o/r/pulls/7": pr,
                 "repos/o/r/git/ref/pull/7/merge": merge_ref_error or {"object": {"sha": self.MERGE}},
                 compare.format(self.CHANGE, self.MERGE): {"status": status},
                 compare.format(self.OTHER_CHANGE, self.MERGE): {"status": other_status},
                 compare.format(self.CHANGE, self.OTHER_CHANGE): {"status": history}}
        return self.run_notice(["harness", *argv], reads, {
            self.COMMENTS + "?per_page=100": comments,
            "repos/o/r/pulls?state=open&base=main&per_page=100": [pr]}, "alice bob", code=code, other=changed)

    def edited(self, **state):
        """What the scan writes to a pull request whose notice asks a question. It never posts a comment."""
        waiting = notify.waiting_body(["alice"], ["the approval question"], "sdd:needs-input", "sdd:approval|1")
        self.assertEqual(self.run_harness(comments=[self.announced(waiting + state.pop("hint", ""))], **state), [])
        self.assertTrue(all(method == "PATCH" and body.startswith(waiting) for method, body in self.edits))
        return [body[len(waiting):].strip() for _, body in self.edits]

    def test_an_outdated_branch_is_a_line_in_the_notice_that_pings_nobody(self):
        hint, = self.edited()
        self.assertIn("Select **Update branch**", hint)
        self.assertNotIn("@", hint)
        self.assertIn(f"<!-- sdd-notify:harness sha={self.CHANGE} -->", hint)
        self.assertEqual(self.edited(hint="\n\n" + hint), [], "nothing changed")
        older = "\n\n" + hint.replace(self.CHANGE, "e" * 40)
        self.assertEqual(self.edited(hint=older, status="diverged"), [hint], "a newer change replaces it")
        self.assertEqual(self.edited(hint="\n\n" + hint, status="ahead"), [""], "the branch is up to date")
        self.assertEqual(self.edited(argv=()), [hint], "the scan lists open pull requests into main")

    def test_without_an_open_item_there_is_no_hint(self):
        self.assertEqual((self.run_harness(), self.edits), ([], []))
        own = notify.harness_text("main", [self.CHANGE])  # Up to 2.1.0, the hint was a comment of its own.
        self.assertEqual((self.run_harness(comments=[self.announced(own)]), self.edits), ([], [("DELETE", None)]))

    def test_names_every_missing_change(self):
        for missing, state in (
                ([self.OTHER_CHANGE], {"status": "ahead", "history": "ahead", "other_status": "behind",
                                       "same_timestamp": True}),
                ([self.OTHER_CHANGE], {"status": "ahead", "history": "diverged", "other_status": "diverged"}),
                ([self.CHANGE, self.OTHER_CHANGE], {"history": "diverged", "other_status": "behind"})):
            with self.subTest(state=state):
                hint, = self.edited(**state)
                self.assertIn(f"<!-- sdd-notify:harness sha={','.join(missing)} -->", hint)

    def test_skips_current_conflicted_draft_and_ineligible_pull_requests(self):
        ready = pull(mergeable=True, state="clean")
        for status in ("ahead", "identical"):
            self.assertEqual(self.edited(status=status), [])
        for pr in (pull(), pull(mergeable=None, state="unknown"), {**ready, "draft": True},
                   pull(mergeable=True, state="clean", repo="fork/r"), {**ready, "base": {"ref": "release"}}):
            self.assertEqual(self.edited(pr=pr), [])
            self.assertFalse(any("/git/ref/pull/" in c[1] for c in self.calls if len(c) > 1))

    def test_only_a_missing_merge_ref_is_skipped(self):
        for error, code, message in (
                ("gh: Not Found (HTTP 404)\n", 0, "#7: has no merge commit."),
                *((error, 1, f"::warning::Couldn't check or comment on #7: {error}") for error in (
                    "gh: API rate limit exceeded (HTTP 403)", "gh: error connecting to api.github.com"))):
            with self.subTest(error=error):
                refused = subprocess.CalledProcessError(1, "gh", stderr=error)
                self.assertEqual(self.edited(merge_ref_error=refused, code=code), [])
                self.assertIn(message, self.out)


class QueueNoticeTest(NoticeTestCase):
    """#400: the merge queue removed the pull request because of a check."""

    def run_queue(self, reason="failed_checks", suites=(), comments=(), state="OPEN", at="2026-12-28T06:21:50Z"):
        # The last event isn't a removal once the pull request has a new commit or is queued again.
        event = {"createdAt": at, "reason": reason, "beforeCommit": {
            "url": "https://github.com/o/r/commit/abc", "checkSuites": {"nodes": list(suites)}}} if reason else {}
        answer = {"data": {"repository": {"pullRequest": {"state": state, "timelineItems": {"nodes": [event]}}}}}
        return self.run_notice(["queue", "--number", "7"], {"graphql": answer, "repos/o/r/pulls/7": pull()},
                               {self.COMMENTS + "?per_page=100": comments})

    @staticmethod
    def suite(run_id, *runs):
        return {"workflowRun": {"url": f"https://github.com/o/r/actions/runs/{run_id}"}, "checkRuns": {"nodes": [
            {"name": name, "conclusion": conclusion, "completedAt": f"2026-12-28T06:{minute}:00Z", "isRequired": required,
             "url": f"https://github.com/o/r/runs/{run_id}{minute}"} for name, conclusion, minute, required in runs]}}

    def test_names_the_check_that_failed_first_next_to_what_else_is_open(self):
        # allegro#474, plus an optional workflow that failed earlier and a job that the first failure cancelled.
        ci = self.suite(2, ("Project checks", "FAILURE", 21, True), ("Runtime tests", "FAILURE", 15, False),
                        ("Browser tests", "CANCELLED", 14, False))
        suites = [self.suite(1, ("Optional scan", "FAILURE", 10, False)), self.suite(3), ci]
        waiting = self.announced(notify.waiting_body(["carol"], ["A question"], "sdd:needs-input"))
        body, = self.run_queue(suites=suites, comments=[waiting])
        self.assertTrue(body.startswith("🔔 @carol @alice: the merge queue removed this pull request, because "
                                        "[`Runtime tests`](https://github.com/o/r/runs/215) failed "
                                        "([run](https://github.com/o/r/actions/runs/2))."), body)
        self.assertIn("select **Merge when ready** again", body)
        self.assertIn("`@copilot merge main into this branch and fix the check \"Runtime tests\"", body)
        self.assertIn("A question", body)
        self.assertEqual(self.edits, [("DELETE", None)], "one comment stays")

        self.assertEqual(self.run_queue(suites=suites, comments=[self.announced(body)]), [], "once per removal")
        self.assertEqual(self.edits, [])
        self.assertEqual(len(self.run_queue(suites=suites, comments=[self.announced(body)], at="2026-12-28T09:00:00Z")), 1)
        for change in ({"reason": None}, {"reason": "manual"}, {"reason": "merged"}, {"state": "MERGED"}):
            with self.subTest(change=change):
                self.assertEqual(self.run_queue(comments=[self.announced(body)], **change), [])
                (method, left), = self.edits
                self.assertEqual(method, "PATCH")
                self.assertNotIn("merge queue", left)
                self.assertIn("A question", left)

    def test_says_what_happened_to_a_required_check_and_never_blames_an_optional_one(self):
        gate, optional = ("SDD gates", "FAILURE", 24, True), ("Optional scan", "FAILURE", 10, False)
        checks = "([checks](https://github.com/o/r/commit/abc/checks))"
        for reason, runs, expected in (
                ("failed_checks", [gate], "[`SDD gates`](https://github.com/o/r/runs/124) failed ([run]"),
                ("failed_checks", [("CI", "STARTUP_FAILURE", 21, True)], "[`CI`](https://github.com/o/r/runs/121) failed to start"),
                ("failed_checks", [optional], f"a required check failed {checks}"),
                ("checks_timed_out", [], f"a required check didn't finish in time {checks}"),
                ("checks_timed_out", [gate], f"a required check didn't finish in time {checks}"),
                ("checks_timed_out", [("CI", "TIMED_OUT", 25, True), gate], "[`CI`](https://github.com/o/r/runs/125) timed out")):
            with self.subTest(reason=reason, runs=runs):
                body, = self.run_queue(reason=reason, suites=[self.suite(1, *runs)])
                self.assertIn(expected, body)

    def test_the_gate_runs_after_every_removal_but_a_merge_and_in_the_queue(self):
        workflow = (ROOT / ".github/workflows/sdd-gates.yml").read_text(encoding="utf-8")
        self.assertRegex(workflow, r"(?m)^    types: \[opened, .*\bdequeued\]$")
        # A skipped required check counts as passed, so a manual removal must not skip it.
        self.assertIn("\n    if: github.event.reason != 'MERGE'\n", workflow.split("\n  gates:\n")[1].split("\n    steps:\n")[0])
        step = workflow.split("- name: Say which check failed in the merge queue\n")[1].split("\n\n  start:\n")[0]
        self.assertIn("        if: ${{ !cancelled() && steps.pr.outputs.same_repo == 'true' }}\n", step)


class HeldRunsNoticeTest(NoticeTestCase):
    def run_held(self, pr=None, runs=(), comments=(), agent_token="true", started=()):
        """Runs `notify.py held` for triage's push PUSHED on #7 with the given held (and all started) runs."""
        query = f"repos/o/r/actions/runs?head_sha={self.PUSHED}&event=pull_request"
        return self.run_notice(["held", "--number", "7", "--sha", self.PUSHED, "--agent-token", agent_token], {
            "repos/o/r/pulls/7": pr or pull(mergeable=True, state="blocked", ref="feature"),
            query + "&status=action_required&per_page=100": {"workflow_runs": list(runs)},
            query + "&per_page=100": {"workflow_runs": [*runs, *started]},
        }, {self.COMMENTS + "?per_page=100": comments})

    def held_run(self, run_id, name, repo="o/r"):
        return {"id": run_id, "name": name, "html_url": f"https://github.com/o/r/actions/runs/{run_id}",
                "head_repository": {"full_name": repo}}

    def test_asks_once_per_pushed_commit_to_approve_its_held_runs(self):
        fork = self.held_run(3, "Fork", repo="fork/r")
        runs = [self.held_run(1, "CI"), self.held_run(2, "SDD gates"), fork]
        body, = self.run_held(runs=runs)
        self.assertIn("([CI](https://github.com/o/r/actions/runs/1), "
                      "[SDD gates](https://github.com/o/r/actions/runs/2))", body)
        self.assertIn("**Approve workflows to run**", body)
        self.assertIn(f"<!-- sdd-notify:held head={self.PUSHED} -->", body)
        self.assertEqual(self.run_held(runs=runs, comments=[self.announced(body)]), [], "once per pushed commit")
        self.assertEqual(self.run_held(runs=[fork]), [])
        blocked = pull(mergeable=True, state="blocked")
        for pr in ({**blocked, "state": "closed"}, pull(mergeable=True, state="blocked", sha="b" * 40)):
            self.assertEqual(self.run_held(pr=pr, runs=runs), [])

    def test_asks_once_for_a_push_when_a_github_token_push_started_no_runs(self):
        # #112: without GH_AW_AGENT_TOKEN, triage pushed with GITHUB_TOKEN; a private repository starts no runs.
        body, = self.run_held(agent_token="false")
        self.assertIn("Close and reopen the pull request, or push a commit", body)
        self.assertEqual(self.run_held(agent_token="false", comments=[self.announced(body)]), [],
                         "once per pushed commit")
        # With the secret, or once a run of the push started (a fork's doesn't count), nothing to ask.
        self.assertEqual(self.run_held(), [])
        self.assertEqual(self.run_held(agent_token="false", started=[self.held_run(4, "CI")]), [])
        self.assertEqual(len(self.run_held(agent_token="false", started=[self.held_run(4, "CI", repo="fork/r")])), 1)


class DivertedNoticeTest(NoticeTestCase):
    def run_diverted(self, reviews=(), comments=(), state="open"):
        """Runs `notify.py diverted` for #7 (branch `copilot/x`) with these open pull requests into the branch."""
        return self.run_notice(
            ["diverted", "--number", "7"],
            {"repos/o/r/pulls/7": {**pull(mergeable=True, state="blocked"), "state": state}},
            {"repos/o/r/pulls?state=open&base=copilot%2Fx&per_page=100": reviews,
             self.COMMENTS + "?per_page=100": comments})

    @staticmethod
    def review(number, title="[review] fix(x): y", labels=("needs-review",)):
        return {"number": number, "title": title, "labels": [{"name": n} for n in labels]}

    def test_announces_each_review_pull_request_once(self):
        # As gh-aw opened #93 for #90: `[review] <title>`, label needs-review, into the pull request's branch.
        reviews = [self.review(93), self.review(94, title="Unrelated"), self.review(95, labels=())]
        body, = self.run_diverted(reviews)
        self.assertIn("gh-aw opened #93 into this branch", body)
        self.assertIn("<!-- sdd-notify:diverted review=93 -->", body)
        self.assertNotIn("#94", body)
        announced = [self.announced(body)]
        self.assertEqual(self.run_diverted(reviews, announced), [], "once per review pull request")
        self.assertEqual(len(self.run_diverted([*reviews, self.review(96)], announced)), 1)
        self.assertEqual(self.run_diverted([self.review(93)], state="closed"), [])
        self.assertEqual(self.run_diverted(), [])
        self.assertNotIn((self.COMMENTS + "?per_page=100",), self.calls)

    def run_ready(self, phase="sdd:review", ref="copilot/x", comments=(), ready=True,
                  head_at_post="a" * 40, draft_at_post=True):
        pr = {**pull(ref=ref, draft=True), "created_at": "2026-12-07T08:00:00Z"}
        live = {**pr, "draft": draft_at_post, "head": {**pr["head"], "sha": head_at_post}}
        with patch.dict(os.environ, {"PHASE": phase, "LEDGER_DIR": "specs/003-x"}), \
                patch.object(notify, "merge_ready", return_value=ready) as checked, \
                patch.object(notify.subprocess, "check_output", return_value=self.PUSHED + "\n"):
            posted = self.run_notice(["ready", "--number", "7", "--issue", "3"],
                                     {"repos/o/r/pulls/7": iter([pr, live])},
                                     {self.COMMENTS + "?per_page=100": comments})
        self.assertTrue(all(call.args == ("specs/003-x",) for call in checked.call_args_list))
        return posted

    def test_asks_once_to_mark_copilots_finished_draft_ready(self):
        body, = self.run_ready()
        self.assertIn("**Ready for review**", body)
        self.assertEqual(self.run_ready(comments=[self.announced(body)]), [])

    def test_only_announces_copilots_unchanged_draft_that_may_merge(self):
        for blocked in ({"phase": "sdd:implement"}, {"ref": "feature"}, {"ready": False},
                        {"head_at_post": "b" * 40}, {"draft_at_post": False}):
            with self.subTest(blocked=blocked):
                self.assertEqual(self.run_ready(**blocked), [])


class MergeReadyTest(CheckoutTestCase):
    def test_merge_ready_runs_the_ledgers_merge_check(self):
        from tooling.tests.test_gates import commit_design, final_proof, standard_design

        with tempfile.TemporaryDirectory() as tmp, patch.object(notify, "GATES", GATES):
            d = Path(tmp) / "specs" / "003-x"
            d.mkdir(parents=True)
            subprocess.run([sys.executable, str(GATES), "init", "--feature-dir", str(d), "--issue", "3"],
                           check=True, capture_output=True)
            self.assertFalse(notify.merge_ready(str(d)))
            self.assertFalse(notify.merge_ready(""))
            passed = ["clarify=passed", "plan=done", "tasks=done", "analyze=passed", "approval=approved",
                      "approved_by=@octocat", "implement=done", "converge=converged", "awaiting=none"]
            subprocess.run([sys.executable, str(GATES), "set", "--feature-dir", str(d), *passed],
                           check=True, capture_output=True)
            standard_design(d)
            (d / "tasks.md").write_text("- [ ] T001 Build it\n", encoding="utf-8")
            commit_design(d)
            self.assertFalse(notify.merge_ready(str(d)), "an unchecked task")
            (d / "tasks.md").write_text("- [x] T001 Build it\n", encoding="utf-8")
            final_proof(d)
            self.assertTrue(notify.merge_ready(str(d)))


class DeniedNoticeTest(NoticeTestCase):
    def run_denied(self, scan, comments=(), state="open", refuse=None, code=0):
        """Runs `notify.py denied` for #7 with this denial scan (a dict, or None for no file)."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "denials.json")
            if scan is not None:
                path.write_text(json.dumps(scan), encoding="utf-8")
            return self.run_notice(["denied", "--number", "7", "--file", str(path)],
                                   {"repos/o/r/pulls/7": {**pull(mergeable=True, state="blocked"), "state": state}},
                                   {self.COMMENTS + "?per_page=100": comments}, refuse=refuse, code=code)

    def test_names_the_fix_once_per_denied_command_or_host(self):
        scan = {"commands": ["pwsh", "curl", "gh"], "hosts": ["learn.microsoft.com"]}
        body, = self.run_denied(scan)
        for fix in ("add `\"pwsh:*\"` to `tools.bash`", "`curl`: don't allow it", "`gh`: don't allow it",
                    "add `learn.microsoft.com` to `network.allowed`"):
            self.assertIn(fix, body)
        for m in ("command=pwsh", "command=curl", "command=gh", "host=learn.microsoft.com"):
            self.assertIn(f"<!-- sdd-notify:denied {m} -->", body)
        # Later rounds announce only what's new, and `pwsh++` isn't `pwsh`.
        self.assertEqual(self.run_denied(scan, [self.announced(body)]), [])
        scan["commands"].append("pwsh++")
        again, = self.run_denied(scan, [self.announced(body)])
        self.assertIn("<!-- sdd-notify:denied command=pwsh++ -->", again)
        self.assertNotIn("command=pwsh ", again)
        self.assertEqual(self.run_denied(scan, [self.announced(body), self.announced(again)]), [])
        # Someone else's comment with the marker doesn't suppress the notice.
        self.assertEqual(len(self.run_denied(scan, [self.announced(body, login="mallory")])), 1)

    def test_stays_quiet_without_a_valid_denial(self):
        # No scan, an empty one, only invalid entries, or only shell utilities: no API calls at all.
        for scan in (None, {}, {"commands": [], "hosts": []}, "not an object", {"commands": ["cd", "rm"]},
                     {"commands": ["rm -rf /", "`x`", 7], "hosts": ["Example.COM", "localhost", "a..b"]}):
            with self.subTest(scan=scan):
                self.assertEqual((self.run_denied(scan), self.calls), ([], []))
        self.assertEqual(self.run_denied({"commands": ["pwsh"]}, state="closed"), [])

    def test_keeps_shell_builtins_and_file_utilities_out_of_the_notice(self):
        utilities = ["awk", "cat", "cd", "cp", "find", "grep", "head", "ls", "mkdir", "mv", "rm", "sed"]
        body, = self.run_denied({"commands": [*utilities, "npm"], "hosts": ["learn.microsoft.com"]})
        self.assertIn('`"npm:*"`', body)
        self.assertIn("A URL on `learn.microsoft.com`", body)
        self.assertNotIn("command=cd", body)
        self.assertIn(": awk, cat, cd, cp, find, grep, head, ls, mkdir, mv.", self.out)

    def test_reports_a_refused_comment_without_its_body_or_a_token(self):
        # #148: the denied job's POST failed with an uncaught traceback and no HTTP status.
        token = "ghs_" + "A" * 36
        headers = ("HTTP/2.0 403 Forbidden\r\nX-Accepted-Github-Permissions: issues=write; pull_requests=write\r\n"
                   "X-Github-Request-Id: ABCD:1234\r\nX-Oauth-Scopes: repo, workflow\r\n\r\n")
        response = {"message": "Resource not accessible by integration",
                    "documentation_url": "https://docs.github.com/rest/issues/comments#create-an-issue-comment",
                    "status": "403"}
        cmd = ["gh", "api", "--method", "POST", "repos/o/r/issues/7/comments", "-F", "body=@-", "--include"]
        stderr = f"gh: Resource not accessible by integration (HTTP 403)\nAuthorization: token {token}\n"
        for indent in (None, 2):
            with self.subTest(indent=indent):
                refused = subprocess.CalledProcessError(1, cmd, output=headers + json.dumps(response, indent=indent),
                                                        stderr=stderr)
                self.assertEqual(self.run_denied({"commands": ["npm"]}, refuse=refused, code=1), [])
                self.assertIn("--include", next(c for c in self.calls if c[:3] == ("api", "--method", "POST")))
                self.assertEqual(self.out.strip().splitlines()[-1],
                                 "::error::Couldn't post the denial notice on #7: POST repos/o/r/issues/7/comments failed: "
                                 "HTTP 403 Resource not accessible by integration. The endpoint accepts these token "
                                 "permissions: issues=write; pull_requests=write. Docs: "
                                 "https://docs.github.com/rest/issues/comments#create-an-issue-comment. Request ID: ABCD:1234.")
                for secret in (token, "workflow", "review triage was denied", "npm:*"):
                    self.assertNotIn(secret, self.out)
        # Without an HTTP response (no network): the exit code and gh's last line, token removed.
        offline = subprocess.CalledProcessError(1, cmd, output="",
                                                stderr=f"error connecting to api.github.com with token {token}\n")
        self.run_denied({"commands": ["npm"]}, refuse=offline, code=1)
        self.assertIn("POST repos/o/r/issues/7/comments failed (exit 1) error connecting to api.github.com "
                      "with [redacted].", self.out)
        self.assertNotIn(token, self.out)


class StatusBlockTest(CheckoutTestCase):
    QUESTIONS = "---\nfeature: 003-x\ngate: analyze\nround: 2\nstatus: open\n---\n\n# Open questions\n\n## Q1: Keep the review trigger?\n"
    CHECKED_OUT_SHA = "a" * 40

    def ledger(self, tmp, questions=QUESTIONS):
        d = Path(tmp) / "specs" / "003-x"
        d.mkdir(parents=True)
        subprocess.run([sys.executable, str(GATES), "init", "--feature-dir", str(d), "--issue", "3"],
                       check=True, capture_output=True)
        (d / "spec.md").write_text("# Spec\n", encoding="utf-8")
        if questions:
            (d / "questions.md").write_text(questions, encoding="utf-8")
        return d

    def decisions(self, body, phase="clarify", gate="clarify"):
        questions = (self.QUESTIONS.split("# Open questions")[0].replace("analyze", gate)
                     .replace("status: open", "status: open\npresentation_id: P42") + body)
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, questions)
            return status_block.render("Gate table", d, "https://h/o/r/blob/abc1234",
                                       snapshot={"kind": "sdd", "phase": phase, "awaiting": "human"})

    def test_only_ready_ids_drive_summary_and_reply_example(self):
        block = self.decisions("""## Ready
## Q8: Format
**Question:** Use [CSV](https://bad.invalid) @team <b>Closes #42</b>?

**Recommended:** A: Matches import.

## Q13: Include headers?

## Blocked
## Q9: Delimiter?

## Settled
- Q3: UTF-8 — source
""")
        self.assertIn("| **Next** | Answer 2 open questions |", block)
        self.assertIn("(recommended: A: Matches import.)", block)
        self.assertIn("**Q13**: Include headers?", block)
        self.assertIn("`@copilot P42 Q8: <answer>, Q13: <answer>`", block)
        for raw in ("Q9", "Q3", "Q1:", "[CSV](", "@team", "<b>", "Closes #42"):
            self.assertNotIn(raw, block)
        context = self.decisions("## Blocked\n- Q7 waits for Q6\n\n## Settled\n- Q2: UTF-8\n")
        self.assertIn("[Full decision list](", context)
        self.assertNotIn("open question", context)
        self.assertNotIn("@copilot", context)

    def test_display_groups_are_not_intake_limits(self):
        for gate, size in (("clarify", 5), ("analyze", 10)):
            body = "## Ready\n" + "".join(f"## Q{i}: Choice {i}\n" for i in range(1, size + 2))
            block = self.decisions(body, gate, gate)
            self.assertIn(f"Answer {size + 1} open questions", block)
            self.assertIn(f"**Ready 1–{size}**", block)
            self.assertIn(f"**Q{size + 1}**: Choice {size + 1}", block)
            self.assertEqual(block.count("Answer in one pull request comment"), 1)

    def test_oversized_escaped_summaries_link_all_questions_instead_of_truncating(self):
        block = self.decisions("## Ready\n## Q12: " + "@" * 20000 + "\n## Q18: Final?\n")
        self.assertIn("Answer 2 open questions", block)
        self.assertIn("[Full decision list](", block)
        self.assertIn("too long", block)
        self.assertLess(len(block), 3000)
        self.assertNotIn("**Q18**", block)
        self.assertIn("`@copilot P42 Q12: <answer>, Q18: <answer>`", block)
        approval = self.decisions("## Q17: Implementation approval\n**Question:** " + "x" * 15000,
                                  "approval", "analyze")
        self.assertIn("[Full approval question](", approval)
        self.assertNotIn("Answer in one", approval)
        self.assertLess(len(approval), 3000)

    def test_approval_instruction_requires_the_sole_approval_prompt_and_phase(self):
        for heading in ("Implementation approval", "Approval to implement", "Approval",
                        "Do you approve the spec, plan, and tasks for implementation?"):
            body = f"## Q17: {heading}\n\n**Question:** Do you approve the design for implementation?\n"
            block = self.decisions(body, "approval", "analyze")
            self.assertIn("Maintainer: approve or request changes", block)
            self.assertIn("**Q17**: Do you approve", block)
            self.assertIn("`@copilot approve`", block)
            self.assertNotIn("Answer in one", block)
            self.assertNotIn("open question", block)
            early = self.decisions(body, "analyze", "analyze")
            self.assertNotIn("@copilot", early)
            mixed = self.decisions(body + "\n## Q18: Other?\n", "approval", "analyze")
            self.assertNotIn("@copilot approve", mixed)
            self.assertNotIn("Q17", mixed)
            self.assertIn("Answer 1 open question", mixed)
            self.assertIn("`@copilot P42 Q18: <answer>`", mixed)
            self.assertIn("separately", mixed)

    def test_expanded_gate_details_do_not_invite_approval_in_a_batch(self):
        approval = self.QUESTIONS.replace("Keep the review trigger?", "Implementation approval")
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, approval)
            subprocess.run([sys.executable, str(GATES), "set", "--feature-dir", str(d),
                            "clarify=passed", "plan=done", "tasks=done", "analyze=passed",
                            "awaiting=human"], check=True, capture_output=True)
            body, = self.refresh(d)
            self.assertIn("`@copilot approve`", body)
            self.assertNotIn("open question(s)", body)
            self.assertIn("<details open>", body)
            self.assertIn("| Approval to implement |", body)
            for extra in ("## Q8: Format?", "## Blocked\n- Q8 waits for Q7"):
                (d / "questions.md").write_text(approval + "\n" + extra, encoding="utf-8")
                body, = self.refresh(d)
                self.assertNotIn("@copilot approve", body)
                self.assertNotIn("approve or request changes", body)
                self.assertNotIn("2 open question(s)", body)
                self.assertIn("[Full decision list]", body)

    def test_render_links_existing_artifacts_and_lists_open_questions(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp)
            block = status_block.render("| Gate |", d, "https://h/o/r/blob/copilot/x")
            self.assertTrue(block.startswith("<!-- sdd-status:start -->") and block.endswith("<!-- sdd-status:end -->"))
            self.assertIn(f"[spec](https://h/o/r/blob/copilot/x/{d.as_posix()}/spec.md)", block)
            self.assertIn("[questions](", block)
            self.assertNotIn("[plan](", block, "only artifacts that exist")
            self.assertIn("- **Q1**: Keep the review trigger?", block)
            (d / "questions.md").write_text(self.QUESTIONS.replace("status: open", "status: answered"), encoding="utf-8")
            self.assertNotIn("**Q1**", status_block.render("| Gate |", d, "https://h"))

    def test_render_preserves_full_template_questions_and_recommendations(self):
        questions = self.QUESTIONS.replace("Keep the review trigger?", "Severity threshold") + """
**Question:** Which severity threshold should block
the merge?

Why it matters: This decides when to ask for a maintainer.

**Recommended:** Option A: Block high-severity findings,
and record lower-severity findings as risks.

| Option | Description |
| --- | --- |
| A | Block high-severity findings |

## Q2: Approval

**Question:** Do you approve the plan?

<!--
## Q3: Example only

**Question:** Should this template example be shown?
-->
"""
        with tempfile.TemporaryDirectory() as tmp:
            block = status_block.render("| Gate |", self.ledger(tmp, questions), "https://h")
        self.assertIn("- **Q1**: Which severity threshold should block the merge? "
                      "(recommended: Option A: Block high-severity findings, "
                      "and record lower-severity findings as risks.)", block)
        self.assertIn("- **Q2**: Do you approve the plan?\n", block)
        self.assertIn("`@copilot Q1: B, Q2: yes`", block)
        self.assertNotIn("Severity threshold\n", block)
        self.assertNotIn("Why it matters", block)
        self.assertNotIn("| Option |", block)
        self.assertNotIn("Q3", block)

    def test_replace_block_touches_only_the_marked_text(self):
        block = "<!-- sdd-status:start -->\nnew\n<!-- sdd-status:end -->"
        body = "Closes #3\r\n\r\nSummary\r\n<!-- sdd-status:start -->\r\nold\r\n<!-- sdd-status:end -->\r\nTail"
        self.assertEqual(status_block.replace_block(body, block), f"Closes #3\r\n\r\nSummary\r\n{block}\r\nTail")
        self.assertIsNone(status_block.replace_block(f"x\n{block}\ny", block), "already current")
        self.assertIsNone(status_block.replace_block("No markers here", block))
        self.assertIsNone(status_block.replace_block(None, block))

    def test_ambiguous_status_ownership_is_not_rewritten(self):
        start, end = status_block.START, status_block.END
        for body in (f"{start}\n{end}\n{start}\n{end}", f"{start}\n{start}\n{end}",
                     f"{end}\n{start}\n{end}", f"Example: {start}and{end}"):
            with self.subTest(body=body):
                self.assertIsNone(status_block.replace_block(body, "replacement"))

    def refresh(self, directory, *, first=None, second=None, paths=(), note="", counts=None, checks=None,
                preview=False):
        pr = pull(sha=self.CHECKED_OUT_SHA, body="Closes #3\n\n" + status_block.START +
                  "\nold\n" + status_block.END + "\n\n- [x] Author checklist")
        pr["base"]["sha"] = "f" * 40
        pr.update(title="Custom title")
        pr.update(first or {})
        reads = iter([pr, {**pr, **(second or {})}])
        writes = []

        def gh(*args, input_text=None):
            if args[:3] == ("api", "--method", "PATCH"):
                writes.append(input_text)
                return "{}"
            if args == ("api", f"repos/o/r/commits/{self.CHECKED_OUT_SHA}/check-runs?per_page=100"):
                if isinstance(checks, Exception):
                    raise checks
                return json.dumps(checks if checks is not None else {"total_count": 0, "check_runs": []})
            self.assertEqual(args, ("api", "repos/o/r/pulls/7"))
            return json.dumps(next(reads))

        def git(cmd, **kwargs):
            if cmd[1] == "rev-parse":
                return self.CHECKED_OUT_SHA + "\n"
            self.assertIn("f" * 40 + "..." + self.CHECKED_OUT_SHA, cmd)
            return "".join(f"{name}\0" for name in paths)

        env = {"GITHUB_REPOSITORY": "o/r", "GITHUB_SERVER_URL": "https://github.com",
               "UNRESOLVED_THREADS": "", "ESCALATED_THREADS": "", **(counts or {})}
        with patch.dict(os.environ, env), patch.object(status_block, "GATES", GATES), \
                patch.object(status_block.subprocess, "check_output", side_effect=git), \
                patch.object(status_block, "gh", side_effect=gh), \
                patch.object(status_block, "continuation_note", return_value=note), redirect_stdout(StringIO()) as out:
            args = ["--number", "7", "--ledger-dir", str(directory)]
            self.assertEqual(status_block.main(args + (["--preview"] if preview else [])), 0)
        if preview:
            self.assertEqual(writes, [])
            return json.loads(out.getvalue())
        return writes

    def gate_details(self, directory):
        return "\n".join(line for line in status_block.gate_status(directory).strip().splitlines()
                         if not line.startswith("| **Evidence** |"))

    def test_new_feature_and_bug_proposals_use_scoped_titles_and_squash_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, questions="")
            ledger = self.gate_details(d)
            (d / "spec.md").write_text("# Feature Specification: Keep albums private\n\n# Not the title\n",
                                       encoding="utf-8")
            env = {"GITHUB_REPOSITORY": "o/r", "BASE_SHA": "f" * 40}
            for kind in ("feat", "fix"):
                with self.subTest(kind=kind), patch.dict(os.environ, env), \
                        patch.object(status_block, "GATES", GATES), \
                        patch.object(status_block.subprocess, "check_output", return_value=self.CHECKED_OUT_SHA), \
                        patch.object(status_block, "gh", return_value='{"check_runs":[]}') as gh, \
                        redirect_stdout(StringIO()) as output:
                    self.assertEqual(status_block.main(["--new", kind, "--ledger-dir", str(d)]), 0)
                    proposal = json.loads(output.getvalue())
                    self.assertEqual(proposal["title"], f"{kind}(x): Keep albums private")
                    body = proposal["body"]
                    self.assertTrue(body.startswith("Closes #3\n"))
                    self.assertTrue(body.endswith("<!-- sdd-refs -->\nRefs #3"))
                    self.assertEqual(body.count(status_block.START), 1)
                    self.assertLess(body.index("## Summary"), body.index("### SDD status"))
                    self.assertIn("### SDD status\n\n| Field | Status |\n| --- | --- |\n"
                                  "| **Stage** | Clarify |\n| **Tasks** | No tasks listed |\n"
                                  "| **Next** | Agent continues the current stage |\n| **Changes** |", body)
                    self.assertIn("| **Evidence** | high-risk — Missing, malformed or duplicate sdd-scope; none due |", body)
                    self.assertIn(f"<details open>\n<summary>Gate details</summary>\n\n{ledger}\n\n"
                                  "</details>\n\nRevision:", body)
                    self.assertEqual(body.count("| Gate | State | Notes |"), 1)
                    self.assertIn("## Checklist", body)
                    self.assertTrue(all(call.args[:1] == ("api",) and "--method" not in call.args
                                        for call in gh.call_args_list))

    def test_managed_footer_follows_copilot_suffix_while_author_text_and_custom_title_survive(self):
        prefix = "Closes #3\r\n\r\n## Summary\r\n\r\nMy notes: Refs #89.\r\n\r\n"
        checklist = "\r\n\r\n## Checklist\r\n- [x] Done by hand\r\n\r\n"
        footer = "<!-- sdd-refs -->\r\nRefs #3"
        suffix = "\r\n\r\n<!-- copilot -->\r\nCopilot attribution"
        body = prefix + status_block.START + "\r\nold\r\n" + status_block.END + checklist + footer + suffix
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, questions="")
            pr = {"title": "Custom title", "body": body}
            preview = self.refresh(d, first=pr, preview=True)
            self.assertEqual(preview["title"], pr["title"])
            updated, = self.refresh(d, first=pr)
            self.assertEqual(updated, preview["body"])
            self.assertTrue(updated.startswith(prefix))
            self.assertIn(checklist, updated)
            self.assertIn(suffix, updated)
            self.assertTrue(updated.endswith(footer))
            self.assertEqual(updated.count("Refs #3"), 1)
            self.assertEqual(self.refresh(d, first={"body": updated}), [])
            # Only a suffix changed: the status block is already current.
            moved, = self.refresh(d, first={"body": updated + "\r\nNew note"})
            self.assertTrue(moved.endswith(footer))
            self.assertIn("New note", moved)

    def test_refresh_updates_the_continuation_in_place(self):
        prefix = "Closes #3\n\nKeep these notes.\n\n" + status_block.START + "\n"
        suffix = "\n" + status_block.END + "\n\n- [x] Author checklist\n\n<!-- sdd-refs -->\nRefs #3"
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, questions="")
            (d / "tasks.md").write_text("- [x] T001 Done\n- [ ] T002 Next\n", encoding="utf-8")
            for command, args in (("set", ["clarify=passed", "plan=done", "tasks=done", "analyze=passed",
                                           "approval=approved", "approved_by=alice", "implement=in-progress"]),
                                  ("log", ["paused after T001: session time budget"])):
                subprocess.run([sys.executable, str(GATES), command, "--feature-dir", str(d), *args],
                               check=True, capture_output=True)
            paused, = self.refresh(d, first={"body": prefix + "- **Stage:** Implement" + suffix})
            self.assertIn("| **Next** | Comment `@copilot continue` |", paused)
            self.assertIn(status_block.auto_continue.MANUAL_HINT, paused)
            self.assertEqual(self.refresh(d, first={"body": paused}), [])

            note = status_block.auto_continue.CONTINUES_MARK
            automatic, = self.refresh(d, first={"body": paused}, note=note)
            self.assertIn("| **Next** | Agent continues automatically |", automatic)
            self.assertNotIn(status_block.auto_continue.MANUAL_HINT, automatic)
            self.assertIn(note, automatic)
            self.assertEqual(self.refresh(d, first={"body": automatic}, note=note), [])
            for body in (paused, automatic):
                self.assertTrue(body.startswith(prefix) and body.endswith(suffix))
                self.assertEqual(body.count("**Stage"), 1)
                self.assertIn("| **Tasks** | 1/2 |", body)

    def test_legacy_title_gets_a_preview_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, questions="")
            legacy = {"title": "[#3] Spec", "body": f"Closes #3\n{status_block.START}\nold\n{status_block.END}\nTail"}
            proposal = self.refresh(d, first=legacy, preview=True)
            self.assertEqual(proposal["title"], legacy["title"])
            self.assertIn("| Field | Status |", proposal["body"])
            self.assertIn("Squash preview", proposal["body"])
            self.assertIn("feat(x): Spec", proposal["body"])
            self.assertNotIn("`feat(x): Spec`", proposal["body"], "entities don't render in code spans")
            self.assertTrue(proposal["body"].endswith(status_block.END + "\nTail"))
            self.assertNotIn("<!-- sdd-refs -->", proposal["body"])

    def test_issue_references_never_stop_the_refresh_and_only_managed_duplicates_go(self):
        footer = "<!-- sdd-refs -->\nRefs #3"
        block = f"{status_block.START}\nold\n{status_block.END}"
        notes = "## Summary\n\nMy notes: Refs #3.\n\n"
        copilot = "\n\n<!-- START COPILOT CODING AGENT SUFFIX -->\n\n- Fixes #3"
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, questions="")
            for prefix, tail, expected in (
                    ("Closes #3\n\n", f"\n\n{footer}\n{footer}", f"\n\n{footer}"),
                    ("Closes #3\n\n", f"\n\n{footer}{copilot}\n\n{footer}", f"{copilot}\n\n{footer}"),
                    # Copilot dropped the first line, and its suffix closes the issue.
                    ("", f"{copilot}\n\n{footer}", f"{copilot}\n\n{footer}"),
                    *(("Closes #3\n\n", f"\n\n{odd}", f"\n\n{odd}")
                      for odd in ("<!-- sdd-refs -->", footer + "1", "inline " + footer))):
                with self.subTest(tail=tail):
                    updated, = self.refresh(d, first={"body": prefix + notes + block + tail})
                    self.assertTrue(updated.startswith(prefix + notes + status_block.START))
                    self.assertTrue(updated.endswith(status_block.END + expected))
                    self.assertIn("| Field | Status |", updated)
                    self.assertEqual(self.refresh(d, first={"body": updated}), [])

    def test_no_patch_on_conflict_or_wrong_pr(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, questions="")
            for change in ({"state": "closed"}, {"title": "New title"}, {"body": "Author changed this"},
                           {"head": {"sha": "b" * 40}}, {"base": {"sha": "c" * 40}}):
                with self.subTest(change=change):
                    self.assertEqual(self.refresh(d, second=change), [])
            for change in ({"state": "closed"}, {"head": pull(repo="other/fork")["head"]},
                           {"head": pull(sha="b" * 40)["head"]},
                           {"body": "Closes #3\n\n| Field | Status |\n| --- | --- |\n| Mine | Keep |"},
                           {"body": f"Closes #3\n{status_block.START}\n{status_block.START}\n{status_block.END}"},
                           {"body": f"Closes #42\n{status_block.START}\nold\n{status_block.END}"}):
                with self.subTest(change=change):
                    self.assertEqual(self.refresh(d, first=change), [])

    def test_mobile_summary_uses_open_round_task_counts_and_safe_question_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, self.QUESTIONS.replace("analyze", "clarify") +
                            "\n**Question:** Keep [link](https://bad.invalid) @all Closes #23 <b>?\n")
            subprocess.run([sys.executable, str(GATES), "set", "--feature-dir", str(d),
                            "clarify=in-progress", "clarify_rounds=1"],
                           check=True, capture_output=True)
            (d / "tasks.md").write_text("- [x] T001 Done\n- [ ] T002 Next\n- [ ] Not a task\n", encoding="utf-8")
            body, = self.refresh(d, paths=["specs/003-x/spec.md"])
            self.assertIn("| **Stage** | Clarify · round 2 |\n| **Tasks** | 1/2 |\n"
                          "| **Next** | Ask agent to republish the decision list |\n"
                          "| **Changes** | Feature artifacts only (1) |\n"
                          "| **Evidence** | high-risk — Missing, malformed or duplicate sdd-scope; missing: spec, scope |", body)
            details, supporting = body.split("\n\n</details>\n\n")
            self.assertTrue(details.endswith(self.gate_details(d)))
            self.assertIn("no valid presentation ID", supporting)
            order = [supporting.index(part) for part in ("Checks unavailable", "Artifacts:", "**Q1**", "Squash preview")]
            self.assertEqual(order, sorted(order))
            for text in ("[link](", "@all", "Closes #23", "<b>"):
                self.assertNotIn(text, body)
            self.assertTrue(body.endswith("- [x] Author checklist"))

    def test_evidence_links_stay_in_gate_details_at_checked_head(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, self.QUESTIONS.replace("status: open", "status: open\npresentation_id: P42"))
            (d / "contracts").mkdir()
            (d / "contracts/result.md").write_text("Compatibility: Existing fields retained.")
            (d / "research.md").write_text("Considered two options.")
            with patch.object(status_block, "builds_on", return_value=[12]):
                body, = self.refresh(d, paths=["specs/002-y/spec.md"])
            self.assertIn("| **Builds on** | #12 |", body)
            base = f"https://github.com/o/r/blob/{self.CHECKED_OUT_SHA}/specs/003-x"
            top, rest = body.split("<details open>")
            details, after = rest.split("</details>")
            self.assertIn("| **Next** | Answer 1 open question |", top)
            self.assertIn("P42 Q1:", after)
            self.assertIn(f"{base}/questions.md", after)
            self.assertNotIn(tmp, body)
            for name in ("contracts/result.md", "research.md"):
                self.assertIn(f"({base}/{name})", details)
            self.assertNotIn("quickstart.md", body)
            self.assertNotIn("data-model.md", body)

    def test_evidence_text_cannot_add_rows_mentions_or_markup(self):
        hostile = "<b> | @all\n| [click](https://bad.invalid) `code` **bold** #42"
        snapshot = {"kind": "sdd", "phase": "plan",
                    "evidence": {"track": "standard", "reason": hostile, "missing": [hostile]}}
        summary = status_block.feature_summary(Path("specs/003-x"), snapshot, [], "", "")
        row, = [line for line in summary.splitlines() if "**Evidence**" in line]
        self.assertEqual(row.count("|"), 3)
        self.assertEqual(row.count("click"), 2)
        self.assertEqual(row.count("&#35;42"), 2)
        for token in ("@all", "<b>", "[click]", "`code`", "**bold**", " #42"):
            self.assertNotIn(token, summary)

    def test_progress_and_next_action_follow_ledger_and_continuation(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, questions="")
            snapshot = {"phase": "implement", "implement": "in-progress", "paused": "paused after T003",
                        "tasks_done": 3, "tasks_total": 8}
            paths = ["specs/003-x/plan.md", "src/api.py", "tests/test_api.py", "README.md"]
            for changes, note, stage, action in (
                    ({}, "", "Implement", "Comment `@copilot continue`"),
                    ({}, status_block.auto_continue.CONTINUES_MARK, "Implement", "automatic"),
                    ({"phase": "analyze", "analyze_passes": "2", "paused": ""}, "", "Analyze · pass 2", "Agent"),
                    ({"implement": "done", "converge_passes": "1", "paused": ""},
                     "", "Converge · pass 1", "Agent")):
                with self.subTest(stage=stage, note=note):
                    lines = status_block.feature_summary(d, {**snapshot, **changes}, paths, note, "").splitlines()
                    self.assertEqual(len(lines), 6)
                    self.assertEqual(lines[2], f"| **Stage** | {stage} |")
                    self.assertEqual(lines[3], "| **Tasks** | 3/8 |")
                    self.assertIn(action, lines[4])
                    self.assertEqual(lines[5], "| **Changes** | 1 feature artifact · 1 test path · 2 other paths |")
            summary = status_block.feature_summary(d, snapshot, paths, "", "", sources=[12, 15])
            self.assertTrue(summary.endswith("\n| **Builds on** | #12, #15 |"), summary)
            self.assertIn("| **Changes** | unavailable |", status_block.feature_summary(d, snapshot, None, "", ""))
            analyze = {**snapshot, "phase": "analyze", "analyze_passes": "2", "paused": ""}
            summary = status_block.feature_summary(d, analyze, paths, "", "", metadata={"gate": "analyze", "round": "7"})
            self.assertIn("| **Stage** | Analyze · pass 2 |", summary)

    def test_review_uses_existing_counts_without_deciding_threads(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, questions="")
            counts = {"UNRESOLVED_THREADS": "3", "ESCALATED_THREADS": "2"}
            with patch.dict(os.environ, counts):
                summary = status_block.feature_summary(d, {"phase": "review"}, [], "", "https://github.com/o/r/pull/7")
            self.assertIn("2 escalated", summary)
            self.assertIn("3 unresolved", summary)
            self.assertIn("[review discussion](https://github.com/o/r/pull/7) |", summary)
            self.assertNotIn("merge", summary.lower())
            with patch.dict(os.environ, {"UNRESOLVED_THREADS": "", "ESCALATED_THREADS": ""}):
                self.assertIn("counts unavailable", status_block.feature_summary(d, {"phase": "review"}, [], "", ""))

    def test_refresh_replaces_previous_evidence_with_exact_revision_links_only(self):
        sha = self.CHECKED_OUT_SHA
        previous = "b" * 40
        url = "https://github.com/o/r/actions/runs/77/job/"
        old = f"Closes #3\n{status_block.START}\n[{previous}]({url}1) success\n{status_block.END}"
        checks = [
            {"name": "Old", "head_sha": previous, "html_url": url + "1", "conclusion": "success"},
            {"name": "Build", "head_sha": sha, "html_url": url + "2", "conclusion": "failure"},
            {"name": "Tests", "head_sha": sha, "html_url": url + "3", "status": "in_progress"},
            {"name": "Lint", "head_sha": sha, "html_url": url + "4", "conclusion": "success"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp)
            body, = self.refresh(d, first={"body": old}, checks={"total_count": 4, "check_runs": checks})
            self.assertIn(f"https://github.com/o/r/commit/{sha}", body)
            for job in ("2", "3", "4"):
                self.assertIn(url + job, body)
            for stale in (previous, url + "1", "success", "failure", "in_progress"):
                self.assertNotIn(stale, body)
            self.assertLess(body.index(url + "2"), body.index("**Q1**"))
            self.assertIn("partial", body.lower())
            checks[2].update(status="completed", conclusion="success")
            self.assertEqual(self.refresh(d, first={"body": body},
                                          checks={"total_count": 4, "check_runs": checks[::-1]}), [])

    def test_missing_or_denied_evidence_keeps_revision_link_and_removes_stale_claim(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, questions="")
            for checks in (None, {"check_runs": None}, subprocess.CalledProcessError(1, "gh", stderr="denied")):
                with self.subTest(checks=checks):
                    body, = self.refresh(d, checks=checks)
                    self.assertIn("/commit/" + self.CHECKED_OUT_SHA, body)
                    self.assertIn("checks unavailable", body.lower())
                    self.assertNotIn("\nold\n", body)
                    self.assertIn("| **Tasks** | No tasks listed |", body)

    def test_partial_evidence_is_bounded_and_never_trusts_external_links_or_markup(self):
        sha = self.CHECKED_OUT_SHA
        base = "https://git.example.com/o/r"

        def run(name, url):
            return {"name": name, "head_sha": sha, "html_url": url}

        unsafe = [run("X](https://bad.invalid) @all", f"{base}/runs/35"),
                  run("Wrong repo", "https://git.example.com/o/other/runs/37"),
                  run("Injected", f"{base}/runs/39) [link](https://bad.invalid"),
                  run("Fake", "https://bad.invalid/o/r/runs/38")]
        with patch.object(status_block, "gh", return_value=json.dumps({"total_count": 4, "check_runs": unsafe})):
            line = status_block.check_evidence("https://git.example.com", "o/r", sha)
        self.assertNotIn("bad.invalid", line)
        self.assertNotIn("@all", line)
        self.assertNotIn("other/", line)
        runs = [run(f"Job {n}", f"{base}/actions/runs/{n}/job/{n}") for n in range(10, 16)]
        runs.append(run("SDD gates", f"{base}/actions/runs/99/job/42"))
        with patch.object(status_block, "gh", return_value=json.dumps({"total_count": 200, "check_runs": runs})):
            line = status_block.check_evidence("https://git.example.com", "o/r", sha)
        self.assertIn(f"[SDD gates]({base}/actions/runs/99/job/42)", line)
        self.assertIn("partial", line.lower())
        self.assertLessEqual(line.count("]("), 5, "revision plus at most four check links")

    def test_evidence_prefers_newer_check_and_marks_a_short_page_partial(self):
        base = "https://github.com/o/r"
        run = {"name": "Harness checks", "head_sha": self.CHECKED_OUT_SHA, "id": 11, "html_url": base + "/runs/11"}
        old = {**run, "id": 9, "html_url": base + "/runs/9"}
        for runs in ([run], [run, old], [old, run]):
            with self.subTest(runs=runs), patch.object(status_block, "gh", return_value=json.dumps(
                    {"total_count": 2, "check_runs": runs})):
                line = status_block.check_evidence("https://github.com", "o/r", self.CHECKED_OUT_SHA)
                self.assertIn("partial", line.lower())
                self.assertIn(run["html_url"], line)
                self.assertNotIn(old["html_url"], line)

    def test_assessments_keep_their_own_status_and_issue_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / ".specify" / "assessments" / "003-x"
            subprocess.run([sys.executable, str(GATES), "init", "--feature-dir", str(d),
                            "--issue", "3", "--kind", "assess"], check=True, capture_output=True)
            (d / "intake.md").write_text("# Intake\n", encoding="utf-8")
            body, = self.refresh(d, first={"body": f"Refs #3\n{status_block.START}\nold\n{status_block.END}"})
            self.assertTrue(body.startswith("Refs #3\n"))
            self.assertIn("**Assessment**", body)
            self.assertNotIn("**Evidence**", body)
            self.assertNotIn("| Field | Status |", body)
            self.assertNotIn("Gate details", body)
            self.assertNotIn("Closes", body)
            self.assertNotIn("Squash preview", body)
            self.assertNotIn("sdd-refs", body)

    def test_assessments_accept_their_own_closing_reference_only(self):
        snapshot = {"kind": "assess", "issue": "3"}
        self.assertTrue(status_block.matches_issue("Refs #3\n\nFixes #3", snapshot))
        self.assertFalse(status_block.matches_issue("Refs #3\n\nFixes #4", snapshot))
        self.assertFalse(status_block.matches_issue("Fixes #4", snapshot))


if __name__ == "__main__":
    unittest.main()
