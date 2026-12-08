import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


notify = load("notify_pr_state", "tooling/ci/notify.py")
status_block = load("status_block", "tooling/ci/status_block.py")
GATES = ROOT / ".specify/extensions/agentic/scripts/python/gates.py"

BOT = {"login": "github-actions[bot]"}


def pull(number=7, mergeable=False, state="dirty", ref="copilot/x", sha="a" * 40, repo="o/r",
         body="Closes #3\n\nSummary", draft=False):
    return {"number": number, "state": "open", "mergeable": mergeable, "mergeable_state": state, "draft": draft,
            "user": {"login": "alice"}, "body": body, "base": {"ref": "main"},
            "head": {"ref": ref, "sha": sha, "repo": {"full_name": repo}}}


class ConflictNoticeTest(unittest.TestCase):
    def run_conflict(self, pulls, comments=(), argv=(), team="alice bob", fail=()):
        """Runs `notify.py conflict`; `pulls` maps a number to the reads of that pull request in order.
        Posting on a number in `fail` fails like a refused API call."""
        reads = {str(n): list(seq) for n, seq in pulls.items()}
        posted, listed = [], []

        def gh(*args, **kwargs):
            if args[:3] == ("api", "--method", "POST"):
                if any(args[3] == f"repos/o/r/issues/{n}/comments" for n in fail):
                    raise subprocess.CalledProcessError(1, args, stderr="HTTP 403: Resource not accessible")
                posted.append((args[3], kwargs.get("input_text", "")))
                return "{}"
            if args[:2] == ("api", "repos/o/r/issues/3"):
                return json.dumps({"user": {"login": "carol"}})
            number = args[1].rsplit("/", 1)[-1]
            seq = reads[number]
            return json.dumps(seq.pop(0) if len(seq) > 1 else seq[0])

        def gh_list(path):
            listed.append(path)
            if "/comments" in path:
                return list(comments)
            return [seq[0] for seq in reads.values()]

        with patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r", "SDD_MAINTAINERS": team}), \
                patch.object(notify, "gh", side_effect=gh), \
                patch.object(notify, "gh_list", side_effect=gh_list), \
                patch.object(notify.time, "sleep"), redirect_stdout(StringIO()):
            self.code = notify.main(["conflict", *argv])
        return posted, listed

    def test_skips_drafts(self):
        posted, _ = self.run_conflict({7: [pull(draft=True)], 8: [pull(number=8)]})
        self.assertEqual([p[0] for p in posted], ["repos/o/r/issues/8/comments"])
        self.assertEqual(self.run_conflict({7: [pull(draft=True)]}, argv=["--number", "7"])[0], [])

    def test_a_refused_comment_doesnt_stop_the_scan(self):
        posted, _ = self.run_conflict({7: [pull()], 8: [pull(number=8)]}, fail=(7,))
        self.assertEqual([p[0] for p in posted], ["repos/o/r/issues/8/comments"])
        self.assertEqual(self.code, 1, "the run fails so the refusal is visible")

    def test_mentions_the_requester_and_maintainers_once_per_head_commit(self):
        posted, _ = self.run_conflict({7: [pull()]}, argv=["--number", "7"])
        self.assertEqual(len(posted), 1)
        path, body = posted[0]
        self.assertEqual(path, "repos/o/r/issues/7/comments")
        self.assertTrue(body.startswith("🔔 @carol @alice @bob: this pull request conflicts with `main`"))
        self.assertIn("`@copilot merge main into this branch and resolve the conflicts`", body)
        self.assertIn(f"<!-- sdd-notify:conflict head={'a' * 40} -->", body)
        # The same head commit was already announced: nothing new.
        announced = {"user": BOT, "created_at": "2026-12-07T12:00:00Z", "body": body}
        self.assertEqual(self.run_conflict({7: [pull()]}, [announced], ["--number", "7"])[0], [])
        # A new head commit that still conflicts is a new round; a forged marker doesn't count.
        forged = {**announced, "user": {"login": "mallory"}, "body": body.replace("a" * 40, "b" * 40)}
        self.assertEqual(len(self.run_conflict({7: [pull(sha="b" * 40)]}, [announced, forged],
                                               ["--number", "7"])[0]), 1)

    def test_waits_for_github_to_compute_mergeability(self):
        unknown = pull(mergeable=None, state="unknown")
        self.assertEqual(len(self.run_conflict({7: [unknown, unknown, pull()]}, argv=["--number", "7"])[0]), 1)
        clean = pull(mergeable=True, state="clean")
        self.assertEqual(self.run_conflict({7: [unknown, clean]}, argv=["--number", "7"])[0], [])

    def test_notifies_the_requester_for_a_closing_keyword_with_a_colon(self):
        posted, _ = self.run_conflict({7: [pull(body="Closes: #3\n\nSummary")]}, argv=["--number", "7"])
        self.assertEqual(len(posted), 1)
        self.assertTrue(posted[0][1].startswith("🔔 @carol @alice @bob:"))

    def test_checks_only_this_repositorys_pull_requests(self):
        posted, listed = self.run_conflict({7: [pull()], 8: [pull(number=8, repo="fork/r")],
                                            9: [pull(number=9, mergeable=True, state="blocked")]})
        self.assertEqual([p[0] for p in posted], ["repos/o/r/issues/7/comments"])
        self.assertIn("repos/o/r/pulls?state=open&per_page=100", listed)

    def test_peoples_own_branches_get_the_manual_steps(self):
        posted, _ = self.run_conflict({7: [pull(ref="feature", body="No issue")]}, argv=["--number", "7"])
        body = posted[0][1]
        self.assertTrue(body.startswith("🔔 @alice @bob:"), "no issue: the author is the requester")
        self.assertIn("**Resolve conflicts**", body)
        self.assertNotIn("@copilot", body)

    def test_closing_issue(self):
        self.assertEqual(notify.closing_issue("Fixes #12 and closes #13"), "12")
        self.assertEqual(notify.closing_issue("Refs #3"), "")


class DraftDoneTest(unittest.TestCase):
    CHECKED_OUT_SHA = "a" * 40

    def run_ready(self, phase="sdd:review", ref="copilot/x", events=(), comments=(), ready=True,
                  head_at_post=CHECKED_OUT_SHA, draft_at_post=True):
        pr = {"draft": True, "state": "open", "user": {"login": "alice"},
              "head": {"ref": ref, "sha": self.CHECKED_OUT_SHA},
              "created_at": "2026-12-07T08:00:00Z"}
        live_pr = {**pr, "draft": draft_at_post, "head": {**pr["head"], "sha": head_at_post}}
        pr_reads = iter([pr, live_pr])
        posted, checked = [], []

        def gh(*args, **kwargs):
            if args[:3] == ("api", "--method", "POST"):
                posted.append(kwargs.get("input_text", ""))
                return "{}"
            return json.dumps(next(pr_reads) if args[1] == "repos/o/r/pulls/7" else {"user": {"login": "carol"}})

        def merge_ready(ledger_dir):
            checked.append(ledger_dir)
            return ready

        lists = {"/events": events, "/comments": comments}
        env = {"GITHUB_REPOSITORY": "o/r", "SDD_MAINTAINERS": "alice bob", "PHASE": phase, "LEDGER_DIR": "specs/003-x"}
        with patch.dict(os.environ, env), \
                patch.object(notify, "gh", side_effect=gh), \
                patch.object(notify, "merge_ready", side_effect=merge_ready), \
                patch.object(notify.subprocess, "check_output", return_value=self.CHECKED_OUT_SHA + "\n"), \
                patch.object(notify, "gh_list", side_effect=lambda path: list(next(
                    v for k, v in lists.items() if k in path))), redirect_stdout(StringIO()):
            notify.main(["ready", "--number", "7", "--issue", "3"])
        self.assertTrue(set(checked) <= {"specs/003-x"})
        return posted

    def test_asks_once_per_draft_round_to_mark_copilots_finished_draft_ready(self):
        posted = self.run_ready()
        self.assertEqual(len(posted), 1)
        self.assertTrue(posted[0].startswith("🔔 @carol @alice @bob: Copilot finished"))
        self.assertIn("**Ready for review**", posted[0])
        asked = {"user": BOT, "created_at": "2026-12-07T09:00:00Z", "body": posted[0]}
        self.assertEqual(self.run_ready(comments=[asked]), [])
        back_to_draft = {"event": "convert_to_draft", "created_at": "2026-12-07T10:00:00Z"}
        self.assertEqual(len(self.run_ready(events=[back_to_draft], comments=[asked])), 1)
        asked_again = {**asked, "created_at": "2026-12-07T11:00:00Z"}
        self.assertEqual(self.run_ready(events=[back_to_draft], comments=[asked, asked_again]), [])

    def test_only_copilots_drafts_whose_ledger_is_ready_to_merge(self):
        self.assertEqual(self.run_ready(phase="sdd:implement"), [])
        self.assertEqual(self.run_ready(ref="feature"), [])
        self.assertEqual(self.run_ready(ready=False), [], "unchecked tasks or open questions")

    def test_does_not_announce_a_draft_whose_head_moved_before_posting(self):
        self.assertEqual(self.run_ready(head_at_post="b" * 40), [])

    def test_does_not_announce_a_pr_already_marked_ready_before_posting(self):
        self.assertEqual(self.run_ready(draft_at_post=False), [])

    def test_merge_ready_runs_the_ledgers_merge_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "specs" / "003-x"
            d.mkdir(parents=True)
            subprocess.run([sys.executable, str(GATES), "init", "--feature-dir", str(d), "--issue", "3"],
                           check=True, capture_output=True)
            with patch.object(notify, "GATES", GATES):
                self.assertFalse(notify.merge_ready(str(d)))
                self.assertFalse(notify.merge_ready(""))
                passed = ["clarify=passed", "plan=done", "tasks=done", "analyze=passed", "approval=approved",
                          "approved_by=@octocat", "implement=done", "converge=converged", "awaiting=none"]
                subprocess.run([sys.executable, str(GATES), "set", "--feature-dir", str(d), *passed],
                               check=True, capture_output=True)
                (d / "spec.md").write_text("# Spec\n", encoding="utf-8")
                (d / "tasks.md").write_text("- [ ] T001 Build it\n", encoding="utf-8")
                self.assertFalse(notify.merge_ready(str(d)), "an unchecked task")
                (d / "tasks.md").write_text("- [x] T001 Build it\n", encoding="utf-8")
                self.assertTrue(notify.merge_ready(str(d)))


class StatusBlockTest(unittest.TestCase):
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

    def test_main_writes_the_description_only_when_the_block_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, questions="")
            pr = {"head": {"sha": self.CHECKED_OUT_SHA},
                  "body": "Closes #3\n\n<!-- sdd-status:start -->\nstale\n<!-- sdd-status:end -->\n\nSuffix"}
            patched = []

            def gh(*args, input_text=None):
                if args[:3] == ("api", "--method", "PATCH"):
                    patched.append(input_text)
                    pr["body"] = input_text
                    return "{}"
                return json.dumps(pr)

            env = {"GITHUB_REPOSITORY": "o/r", "GITHUB_SERVER_URL": "https://github.com"}
            with patch.dict(os.environ, env), patch.object(status_block, "GATES", GATES), \
                    patch.object(status_block.subprocess, "check_output", return_value=self.CHECKED_OUT_SHA + "\n"), \
                    patch.object(status_block, "gh", side_effect=gh), redirect_stdout(StringIO()):
                status_block.main(["--number", "7", "--ledger-dir", str(d)])
                status_block.main(["--number", "7", "--ledger-dir", str(d)])
            self.assertEqual(len(patched), 1)
            self.assertTrue(patched[0].startswith("Closes #3\n\n<!-- sdd-status:start -->"))
            self.assertTrue(patched[0].endswith("<!-- sdd-status:end -->\n\nSuffix"))
            self.assertIn("**Issue** #3", patched[0])
            self.assertIn(f"/blob/{self.CHECKED_OUT_SHA}/", patched[0])
            self.assertNotIn("stale", patched[0])

    def test_main_does_not_write_when_the_pull_request_head_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.ledger(tmp, questions="")
            pr = {"head": {"sha": "b" * 40},
                  "body": "<!-- sdd-status:start -->\nnewer run\n<!-- sdd-status:end -->"}
            with patch.dict(os.environ, {"GITHUB_REPOSITORY": "o/r"}), \
                    patch.object(status_block, "GATES", GATES), \
                    patch.object(status_block.subprocess, "check_output", return_value=self.CHECKED_OUT_SHA + "\n"), \
                    patch.object(status_block, "gh", return_value=json.dumps(pr)) as gh, \
                    redirect_stdout(StringIO()) as stdout:
                self.assertEqual(status_block.main(["--number", "7", "--ledger-dir", str(d)]), 0)
            gh.assert_called_once_with("api", "repos/o/r/pulls/7")
            self.assertIn("head changed", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
