"""Exercise the decision rule and the trusted checks on inline decisions without posting to GitHub."""

import json
import os
import tempfile
from pathlib import Path
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci"))
import notify
import triage_decisions as choices
import triage_sweep as sweep


BOT = {"__typename": "Bot", "login": "github-actions"}
FOOTER = "\n<!-- gh-aw-agentic-workflow: review, workflow_id: sdd-review-triage, run: x -->"
HEAD = "a" * 40
REPO = "octo/repo"
PR = {"number": 14, "state": "open", "draft": False,
      "head": {"sha": HEAD, "ref": "feature", "repo": {"full_name": REPO}},
      "base": {"repo": {"full_name": REPO}}, "labels": []}


def at(second):
    return f"2026-12-15T01:00:{second:02d}Z"


def reply(number, body, second=2, author=BOT):
    return {"databaseId": number, "url": f"https://github.com/{REPO}/pull/14#discussion_r{number}",
            "body": body, "author": author, "createdAt": at(second),
            "lastEditedAt": None, "isMinimized": False}


def thread(number):
    return {"id": f"PRRT_{number}", "isResolved": False, "isOutdated": False, "path": "example.py",
            "comments": [reply(number, "Review", 1, {"__typename": "User", "login": "reviewer"}),
                         reply(number + 100, "🙋 **Escalated:** Choose.\n**Recommended:** apply\nEvidence: line 4" + FOOTER)]}


def blocked(root=11, decision="discussion_r77", branch="feature", sha=HEAD):
    return ("🙋 **Escalated:** CI-only dependency missing.\n\n"
            f"Handoff E{root}: [decision](https://github.com/octo/repo/pull/14#{decision}) on `{branch}` at `{sha}`\n\n"
            "**Recommended:** Land the proposed change on this branch.\n\n"
            "**Evidence:** Run the project checks on the new head.\n\n"
            "Maintainer: reply `triage: apply` here after it lands.")


class DecisionTest(unittest.TestCase):
    def setUp(self):
        self.threads = [thread(11), thread(22), thread(33)]
        self.enterContext(patch.object(sweep, "_review_head", return_value=HEAD))
        self.writer = lambda name: name in ("owner", "writer")
        env = patch.dict(os.environ, {"GITHUB_SERVER_URL": "https://github.com"})
        env.start()
        self.addCleanup(env.stop)

    def guidance(self, notified=("PRRT_11", "PRRT_22", "PRRT_33")):
        with patch.object(sweep, "permission_checker", return_value=self.writer), \
                patch.dict(os.environ, {"BLOCKED_USERS": ""}), \
                patch.object(sweep, "run_gh", side_effect=AssertionError("must not write")):
            return notify.escalation_reason(REPO, 14, list(notified), self.threads)

    def test_notice_lists_mixed_threads_once_in_gate_order(self):
        first, second, _ = self.threads
        first["isResolved"] = True
        second["comments"][0]["author"] = {"__typename": "Bot", "login": "review-app[bot]"}
        second["comments"] += [reply(77, "triage: apply", 4, {"__typename": "User", "login": "owner"}),
                               reply(302, blocked(root=22) + FOOTER, 6)]
        self.threads.reverse()
        text = self.guidance(["PRRT_11", "PRRT_22"])
        self.assertTrue(text.startswith("2 escalated review threads"))
        self.assertEqual(text.count("#discussion_r"), 2)
        self.assertLess(text.index("[E11]"), text.index("[E22]"))
        self.assertIn("[E11](https://github.com/octo/repo/pull/14#discussion_r11) · reviewer · "
                      "resolved, still undecided", text)
        self.assertIn("[E22](https://github.com/octo/repo/pull/14#discussion_r22) · review-app[bot] · "
                      "blocked fix · reply `triage: apply` after the fix lands", text)
        self.assertNotRegex(text, r"@|E33|github-actions|Recommended|Evidence|Review decisions")
        only_handoff = self.guidance(["PRRT_22"])
        for notice in (text, only_handoff):
            self.assertIn("reply in each thread", notice)
            for command in ("apply", "reject <reason>", "<instructions>", "explain <question>"):
                self.assertIn(f"`triage: {command}`", notice.split("\n\n", 2)[-1])

    def test_notice_keeps_safe_root_details_without_echoing_comment_content(self):
        first, second, third = [t["comments"][0] for t in self.threads]
        first.update(author=None, url="https://bad.example", body="@someone [link](https://bad.example)")
        second["author"]["login"] = "name\n@someone <!-- hide -->"
        third.update(databaseId="33](https://bad.example)", author={"login": "known"})
        text = self.guidance()
        self.assertIn("[E11](https://github.com/octo/repo/pull/14#discussion_r11) · unknown reviewer", text)
        self.assertIn("[E22](https://github.com/octo/repo/pull/14#discussion_r22) · unknown reviewer", text)
        self.assertIn("known ·", text)
        self.assertEqual(text.count("#discussion_r"), 2)
        self.assertNotRegex(text, r"@|bad\.example|github-actions|<!--|PRRT_")

    def test_notice_omits_ambiguous_links_but_keeps_other_threads(self):
        self.threads[1]["comments"][0]["databaseId"] = 11
        text = self.guidance()
        self.assertNotIn("#discussion_r11", text)
        self.assertIn("[E33](https://github.com/octo/repo/pull/14#discussion_r33)", text)
        self.assertEqual(text.count("  - "), 3)

    def test_notice_reports_pending_triage_and_resolution_without_requesting_replay(self):
        owner = {"__typename": "User", "login": "owner"}
        url = "https://github.com/octo/repo/pull/14#discussion_r77"
        self.threads[0]["comments"] += [
            reply(77, "triage: apply", 4, owner),
            reply(201, f"Applied in fix.\n{choices.recheck_line(11, url)}\n"
                       f"Evidence: passed at `{HEAD[:12]}`: regression." + FOOTER, 8)]
        self.threads[2]["comments"].append(reply(99, "triage: apply", 9, owner))
        text = self.guidance(["PRRT_11", "PRRT_33"])
        self.assertIn("resolution pending", text)
        self.assertIn("awaiting triage", text)
        self.assertEqual(text.count("No reply needed"), 2)
        self.assertNotRegex(text, r"triage:|E22")
        self.threads[0]["isResolved"] = True
        resolved = self.guidance(["PRRT_11"])
        self.assertIn("decision recorded · **No reply needed**", resolved)
        self.assertNotIn("triage:", resolved)

    def test_notice_never_guesses_writer_access(self):
        self.threads[0]["comments"].append(reply(99, "triage: apply", 4, {"__typename": "User", "login": "owner"}))
        self.assertIn("awaiting triage", self.guidance(["PRRT_11"]))
        with patch.object(self, "writer", side_effect=sweep.PermissionUnavailable):
            text = self.guidance(["PRRT_11"])
        self.assertIn("check current status", text)
        self.assertNotIn("No reply needed", text)

    def test_decision_checker_respects_blocks_and_distinguishes_unknown_permissions(self):
        permissions = ['{"permission":"read"}', '{"permission":"write"}', '{}']
        with patch.dict(os.environ, {"BLOCKED_USERS": "other, WRITER[bot]"}), \
                patch.object(sweep, "gh_text", side_effect=permissions) as lookup:
            decides = sweep.decision_checker(REPO)
            self.assertFalse(decides("writer"))
            lookup.assert_not_called()
            self.assertFalse(decides("reader"))
            self.assertTrue(decides("owner"))
            self.assertTrue(decides("owner"))
            self.assertEqual(lookup.call_count, 2, "reuse the cached writer permission")
            with self.assertRaises(sweep.PermissionUnavailable):
                decides("unknown")

    def test_a_missing_round_start_no_longer_blocks_the_shared_read(self):
        """FR-006: the escalation's missing lock event is not evidence; no label history is read."""
        t = self.threads[0]
        t["isResolved"] = True
        t["comments"].insert(1, reply(77, "triage: reject", 1, {"__typename": "User", "login": "owner"}))
        t["comments"].append(reply(78, "Later reply." + FOOTER, 5))
        events = [{"event": "labeled", "label": {"name": sweep.LOCK_LABEL}, "created_at": at(4)}]
        report = {}
        with patch.object(sweep, "fetch_timeline", return_value=events), \
                patch.object(sweep, "fetch_threads", return_value=self.threads), \
                patch.object(sweep, "_review_head", return_value=HEAD), \
                patch.object(sweep, "_pr_nodes", side_effect=AssertionError("no label history")):
            _, threads = sweep.verified_review_history(REPO, 14, self.writer, head=HEAD, reader="publish", report=report)
        self.assertEqual((report["coverage"], report["labels"]), ("complete", "removed"))
        self.assertEqual(len(threads), len(self.threads))

    def test_a_permission_failure_stops_publication_without_the_login(self):
        locked = dict(PR, labels=[{"name": sweep.LOCK_LABEL}])
        failure = sweep.PermissionUnavailable("Cannot confirm repository permission for @owner.")
        env = {"GITHUB_REPOSITORY": REPO, "PR": "14", "GITHUB_RUN_ATTEMPT": "1",
               "INLINE_GUARDS": '[{"thread":"PRRT_11"}]'}
        with patch.dict(os.environ, env, clear=True), \
                patch.object(sys, "argv", ["sweep", "--verify-decisions"]), patch.object(sweep, "fetch_pr", return_value=locked), \
                patch.object(sweep, "_read_review_history", side_effect=failure), redirect_stdout(StringIO()) as out:
            self.assertEqual(sweep.main(), 1)
        line = sweep.history_error(sweep.HistoryIncomplete("permission unavailable"))
        self.assertEqual([item for item in out.getvalue().splitlines() if item.startswith("::error::")],
                         [f"::error::{line}"])
        self.assertNotIn("@owner", out.getvalue())

    def test_no_extra_targets_in_a_guarded_round(self):
        source = "https://github.com/octo/repo/pull/14#discussion_r77"
        guard = {"root": 11, "thread": "PRRT_11", "action": "apply", "head": HEAD, "source": source,
                 "resolved": False, "previous": ""}
        answer = {"type": "reply_to_pull_request_review_comment", "comment_id": 11, "output_id": "reply",
                  "body": f"Applied in fix.\n{choices.recheck_line(11, source)}\nEvidence: passed at `{HEAD[:12]}`: test."}
        close = {"type": "resolve_pull_request_review_thread", "thread_id": "PRRT_11", "depends-on": "reply"}
        choices.check_inline_outputs([guard], [answer, close])
        for outside in (dict(answer, comment_id=900), dict(close, thread_id="PRRT_other")):
            with self.subTest(outside=outside), self.assertRaisesRegex(ValueError, "outside the locked review batch"):
                choices.check_inline_outputs([guard], [answer, close, outside])

    def test_inline_handoff_is_keyed_to_real_thread_decision_and_revision(self):
        owner = {"__typename": "User", "login": "owner"}
        a = self.threads[0]
        a["comments"] += [reply(77, "triage: apply", 4, owner), reply(302, blocked() + FOOTER, 6)]
        self.assertEqual(sweep.finding_state(a, self.writer).reason, "handoff")
        for override in [{"body": blocked(root=22) + FOOTER}, {"body": blocked(decision="discussion_r78") + FOOTER},
                         {"body": blocked() + FOOTER + "\n<!-- gh-aw-agentic-workflow: workflow_id: other -->"},
                         {"author": owner}, {"lastEditedAt": at(9)}]:
            old = a["comments"][-1]
            a["comments"][-1] = dict(old, **override)
            with self.subTest(override=override):
                self.assertNotEqual(sweep.finding_state(a, self.writer).reason, "handoff")
            a["comments"][-1] = old
        a["comments"].append(reply(78, "triage: apply", 10, owner))
        self.assertTrue(sweep.finding_state(a, self.writer).decision.url.endswith("#discussion_r78"))

    def test_first_inline_apply_needs_proof_and_ordered_writes(self):
        guard = {"thread": "PRRT_11", "root": 11, "source": "https://github.com/octo/repo/pull/14#discussion_r77",
                 "branch": "feature", "head": HEAD, "action": "apply", "previous": "", "resolved": False}
        bare = {"type": "reply_to_pull_request_review_comment", "comment_id": 11, "body": "Applied in fix.",
                "output_id": "reply"}
        close = {"type": "resolve_pull_request_review_thread", "thread_id": "PRRT_11", "depends-on": "reply"}
        link = "\n" + choices.recheck_line(11, guard["source"])
        bare["body"] += link
        proof = dict(bare, body=f"Applied in fix.\nEvidence: passed at `{HEAD[:12]}`: focused regression.{link}")
        push = {"type": "push_to_pull_request_branch", "output_id": "push"}
        patch = dict(bare, body=f"Applied in fix.\nEvidence: passed on matching patch: focused regression.{link}")
        # The reply carries exactly the guard's link: not none, another decision or another PR (FR-003).
        for body in (proof["body"].removesuffix(link), proof["body"] + "\n" + choices.none_line(11),
                     proof["body"].replace("discussion_r77", "discussion_r78"),
                     proof["body"] + "\n" + choices.recheck_line(11, guard["source"].replace("77", "78")),
                     proof["body"].replace("Decision E11", "Decision E22"),
                     proof["body"].replace("pull/14", "pull/15")):
            with self.subTest(body=body), self.assertRaises(ValueError):
                choices.check_inline_outputs([guard], [dict(proof, body=body), close])
        for items in ([bare, close], [proof, dict(close, **{"depends-on": "other"})], [push, patch, close],
                      [push, dict(proof, **{"depends-on": "push"}), close]):
            with self.subTest(items=items), self.assertRaises(ValueError):
                choices.check_inline_outputs([guard], items)
        choices.check_inline_outputs([guard], [proof, close])
        choices.check_inline_outputs([guard], [push, dict(patch, **{"depends-on": "push"}), close])
        choices.check_inline_outputs([dict(guard, action="instructions")], [dict(bare, body="Not applied: as requested." + link), close])
        choices.check_inline_outputs([dict(guard, action="instructions")], [proof, close])
        rejected = dict(guard, action="reject")
        choices.check_inline_outputs([rejected], [dict(bare, body="Not applied: as requested." + link), close])
        with self.assertRaisesRegex(ValueError, "E11 was rejected by a person, which is final"):
            choices.check_inline_outputs([rejected], [dict(bare, body="🙋 **Escalated:** I doubt it." + link)])
        # An acknowledgment alone is no outcome for instructions (P283b Q9).
        for body, closure in (("", close), ("Instructions carried out." + link, close),
                              ("Instructions carried out." + link, dict(close, **{"depends-on": "other"})),
                              ("Applied in unverified fix." + link, close), ("Not applied: as requested.", close)):
            with self.subTest(body=body), self.assertRaises(ValueError):
                choices.check_inline_outputs([dict(guard, action="instructions")], [dict(bare, body=body), closure])

    def test_a_question_gets_one_linked_answer_and_never_a_resolution(self):
        source = "https://github.com/octo/repo/pull/14#discussion_r78"
        guard = {"root": 11, "thread": "PRRT_11", "action": "explain", "head": HEAD, "resolved": False, "source": source}
        answer = {"type": "reply_to_pull_request_review_comment", "comment_id": 11, "output_id": "r",
                  "body": f"💬 **Explained** ([question]({source})): limits"}
        close = {"type": "resolve_pull_request_review_thread", "thread_id": "PRRT_11", "depends-on": "r"}
        choices.check_inline_outputs([guard], [answer])
        for items in ([answer, close], [dict(answer, body=answer["body"].replace("r78", "r77"))]):
            with self.subTest(items=items), self.assertRaises(ValueError):
                choices.check_inline_outputs([guard], items)

    def test_inline_publication_requires_one_handoff_and_evidence_on_recheck(self):
        source = "https://github.com/octo/repo/pull/14#discussion_r77"
        guard = {"thread": "PRRT_11", "root": 11, "source": source, "branch": "feature", "head": HEAD,
                 "previous": "", "resolved": False}
        answer = {"type": "reply_to_pull_request_review_comment", "comment_id": 11, "body": blocked(),
                  "output_id": "reply"}
        close = {"type": "resolve_pull_request_review_thread", "thread_id": "PRRT_11", "depends-on": "reply"}
        choices.check_inline_outputs([guard], [answer])
        for items in [[answer, answer], [answer, close], [close], [dict(answer, body=blocked(branch="wrong"))]]:
            with self.assertRaises(ValueError):
                choices.check_inline_outputs([guard], items)
        guard["previous"] = choices.handoff(answer).line()
        with self.assertRaises(ValueError):
            choices.check_inline_outputs([guard], [answer])
        guard.update(head="b" * 40, source=source.replace("77", "78"))
        fresh = dict(answer, body=blocked(decision="discussion_r78", sha=guard["head"]))
        choices.check_inline_outputs([guard], [fresh])
        with self.assertRaises(ValueError):
            choices.check_inline_outputs([guard], [dict(answer, body="Applied in old.\nEvidence: passed at `aaaaaaaaaaaa`: CI"), close])
        proof = dict(answer, body="Applied in fix.\nEvidence: passed at `bbbbbbbbbbbb`: focused regression.")
        with self.assertRaises(ValueError):
            choices.check_inline_outputs([guard], [proof, close])
        proof["body"] += f"\nDecision E11: [decision]({guard['source']})"
        choices.check_inline_outputs([guard], [proof, close])
        guard["resolved"] = True
        choices.check_inline_outputs([guard], [proof])
        with self.assertRaises(ValueError):
            choices.check_inline_outputs([guard], [proof, close])

    def test_safe_output_guard_rechecks_live_branch_and_inline_source(self):
        url = "https://github.com/octo/repo/pull/14#discussion_r77"
        source = dict(reply(77, "triage: apply", 4, {"__typename": "User", "login": "owner"}), url=url)
        self.threads[0]["comments"].append(source)
        locked = dict(PR, state="open", draft=False, labels=[{"name": sweep.LOCK_LABEL}])
        root = self.threads[0]["comments"][0]
        guard = {"thread": "PRRT_11", "root": 11, "source": url, "branch": "feature",
                 "head": HEAD, "previous": "", "resolved": False, "action": "apply",
                 "revision": sweep.root_revision(root)}
        items = [{"type": "reply_to_pull_request_review_comment", "comment_id": 11, "body": blocked()}]
        env = {"GITHUB_REPOSITORY": REPO, "PR": "14", "GITHUB_RUN_ATTEMPT": "1",
               "GH_AW_AGENT_OUTPUT": "detected.json", "INLINE_GUARDS": json.dumps([guard])}
        with patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["sweep", "--verify-decisions"]), \
                patch.object(sweep, "fetch_pr", return_value=locked), \
                patch.object(sweep, "fetch_timeline", return_value=[]), \
                patch.object(sweep, "fetch_threads", return_value=self.threads), \
                patch.object(sweep, "permission_checker", return_value=self.writer), \
                patch.object(Path, "read_text", return_value=json.dumps({"items": items})) as read, \
                patch.object(sweep, "run_gh", side_effect=AssertionError("validator must never write")):
            self.assertEqual(sweep.main(), 0)
            read.assert_called_once()
            with patch.dict(os.environ, {"BLOCKED_USERS": "owner"}), self.assertRaises(ValueError):
                sweep.main()
            with patch.dict(locked["head"], {"ref": "other"}), self.assertRaises(ValueError):
                sweep.main()
            with patch.dict(source, {"body": "triage: leave this unchanged"}), self.assertRaises(ValueError):
                sweep.main()
            # The guard binds the finding the agent saw: an edit to its root after the snapshot, or a guard
            # without that binding, refuses publication.
            for changes in ({"lastEditedAt": at(5)}, {"body": root["body"] + " Also rename it."}):
                with self.subTest(root=changes), patch.dict(root, changes), \
                        self.assertRaisesRegex(ValueError, "review thread changed"):
                    sweep.main()
            unbound = {k: v for k, v in guard.items() if k != "revision"}
            with patch.dict(os.environ, {"INLINE_GUARDS": json.dumps([unbound])}), \
                    self.assertRaisesRegex(ValueError, "review thread changed"):
                sweep.main()
            # The guard records the decision's wording; lock times never decide which one governs (FR-006).
            lock = {"event": "labeled", "label": {"name": sweep.LOCK_LABEL}, "created_at": at(5)}
            for events in ([], [lock] * 1000):
                with patch.object(sweep, "fetch_timeline", return_value=events):
                    source["lastEditedAt"] = at(4)
                    with self.assertRaises(ValueError) as unrecorded:
                        sweep.main()
                    self.assertIn("decision changed", str(unrecorded.exception))
                    with patch.dict(os.environ, {"INLINE_GUARDS": json.dumps([dict(guard, edited=at(4))])}):
                        self.assertEqual(sweep.main(), 0)
                        source["lastEditedAt"] = at(6)
                        with self.assertRaises(ValueError) as edited:
                            sweep.main()
                        self.assertIn("decision changed", str(edited.exception))
                    source["lastEditedAt"] = None
            # A newer decision during the round refuses the old guard and stays pending.
            newer = dict(source, databaseId=78, url=url[:-1] + "8", createdAt=at(7))
            self.threads[0]["comments"].append(newer)
            with self.assertRaises(ValueError):
                sweep.main()
            self.assertEqual(sweep.finding_state(self.threads[0], self.writer).decision.url, newer["url"])
            self.threads[0]["comments"].remove(newer)
            # A linked apply reply without a verified fix isn't repeat delivery: the same decision stays pending,
            # so its guard stays publishable (US1 scenario 4).
            unproven = reply(399, f"Applied in abc1234.\n{choices.recheck_line(11, url)}" + FOOTER, 7)
            self.threads[0]["comments"].append(unproven)
            state = sweep.finding_state(self.threads[0], self.writer)
            self.assertEqual((state.state, state.reason, state.decision.url), ("follow", "", url))
            self.assertEqual(sweep.main(), 0)
            # An edit to the decision after that reply still refuses the guard (FR-007).
            with patch.dict(source, {"lastEditedAt": at(8)}), self.assertRaisesRegex(ValueError, "decision changed"):
                sweep.main()
            done = reply(400, f"Applied in fix.\nEvidence: passed at `{HEAD[:12]}`: test.\n"
                              f"{choices.recheck_line(11, url)}" + FOOTER, 8)
            self.threads[0]["comments"].append(done)
            with self.assertRaises(ValueError) as repeat:
                sweep.main()
            self.assertIn("nothing to publish", str(repeat.exception))
            for changes in ({"lastEditedAt": at(9)}, {"isMinimized": True}):
                with self.subTest(changes=changes), patch.dict(done, changes):
                    self.assertEqual(sweep.main(), 0)
            with patch.dict(done, {"body": f"{done['body']}\n{choices.recheck_line(11, newer['url'])}"}), \
                    self.assertRaisesRegex(ValueError, "decision changed"):
                sweep.main()
            self.threads[0]["comments"].remove(done)
            # An incomplete re-read stops visibly before any write (SC-003).
            with patch.object(sweep, "fetch_threads", side_effect=sweep.HistoryIncomplete("partial page")):
                self.assertEqual(sweep.main(), 1)
            self.assertEqual(sweep.main(), 0)


PR_URL = "https://github.com/octo/repo/pull/14"


class LinkLineTest(unittest.TestCase):
    """The link-line grammar (specs/283-direct-review-decisions/contracts/decision-rule.md#link-lines)."""

    def links(self, body):
        return choices.linked_decisions(body, PR_URL)

    def test_each_line_names_one_decision(self):
        inline = f"{PR_URL}#discussion_r905"
        cases = {
            "recheck": (f"Applied in x\n{choices.recheck_line(901, inline)}\nEvidence: passed", "E901", inline),
            "handoff": (blocked(901, "discussion_r905"), "E901", inline),
            "explained": (f"💬 **Explained** ([question]({inline})): because", "", inline),
            "none": (f"Applied in x\n{choices.none_line(901)}", "E901", None),
        }
        for name, (body, entry, url) in cases.items():
            with self.subTest(name):
                self.assertEqual(self.links(body),
                                 choices.Links(entry, frozenset({url} if url else ()), False))
        self.assertEqual(choices.none_line(901), "Decision E901: none")

    def test_conflicting_lines_link_nothing(self):
        cases = {
            "two decisions": f"Decision E901: [decision]({PR_URL}#discussion_r905)\n"
                             f"Decision E901: [decision]({PR_URL}#discussion_r906)",
            "none and a decision": f"Decision E901: none\nDecision E901: [decision]({PR_URL}#discussion_r905)",
            "two findings": f"Decision E901: [decision]({PR_URL}#discussion_r905)\n"
                            f"Decision E902: [decision]({PR_URL}#discussion_r905)",
            "malformed": "Decision E901: apply by someone",
            "inline link to a PR comment": f"Decision E901: [decision]({PR_URL}#issuecomment-905)",
            "handoff link to a PR comment": blocked(901, "issuecomment-4400"),
            "former grouped line": f"Decision E901: apply by `maintainer` ([source]({PR_URL}#issuecomment-4400))",
        }
        for name, body in cases.items():
            with self.subTest(name):
                self.assertTrue(self.links(body).conflict)

    def test_wrong_pr_is_a_conflict(self):
        for other in ("https://github.com/octo/repo/pull/15", "https://github.com/octo/other/pull/14",
                      "https://github.com/octo/repo/pull/140"):
            with self.subTest(other):
                links = self.links(f"Applied in x\nDecision E901: [decision]({other}#discussion_r905)")
                self.assertTrue(links.conflict)
                self.assertEqual(links.decisions, frozenset({f"{other}#discussion_r905"}))
        self.assertTrue(self.links(f"💬 **Explained** ([question](https://github.com/octo/repo/pull/15"
                                   "#discussion_r905)): because").conflict)

    def test_a_reply_without_a_link_line_is_legacy(self):
        for body in ("Applied in abc1234.\nEvidence: passed at `abc1234def56`: tests",
                     "Not applied: out of scope", "🙋 **Escalated:** Choose.\n**Recommended:** apply",
                     f"See {PR_URL}#discussion_r905 and Decision E901 later", ""):
            with self.subTest(body):
                self.assertIsNone(self.links(body))


OWNER = {"__typename": "User", "login": "owner"}
FIX = "Applied in abc1234.\nEvidence: passed at `abc1234def56`: unit tests"


def note(number, body, second, author=BOT, edited=None):
    return {"databaseId": number, "url": f"{PR_URL}#discussion_r{number}", "body": body, "author": author,
            "createdAt": at(second), "lastEditedAt": edited and at(edited), "isMinimized": False}


def outcome(number, body, second, edited=None):
    return note(number, body + FOOTER, second, edited=edited)


def escalate(number, second, extra=""):
    return outcome(number, "🙋 **Escalated:** Choose.\n**Recommended:** apply\n**Evidence:** line 4" + extra, second)


def decide(number, text, second, login="owner", edited=None):
    return note(number, text, second, {"__typename": "User", "login": login}, edited)


def finding(root, *replies, resolved=False, edited=None):
    copilot = {"__typename": "Bot", "login": "copilot-pull-request-reviewer"}
    return {"id": f"PRRT_{root}", "isResolved": resolved, "isOutdated": False, "path": "example.py",
            "comments": [note(root, "Null check missing", 1, copilot, edited), *replies]}


def linked(root, number):
    return choices.recheck_line(root, f"{PR_URL}#discussion_r{number}")


class FindingStateTest(unittest.TestCase):
    """The direct decision rule's synthetic matrix (specs/283-direct-review-decisions/contracts/decision-rule.md).
    Each case compares the exact (E<root>, state, reason, decision URL) set, never totals."""

    def setUp(self):
        self.decides = lambda login: login in ("owner", "writer")

    def observed(self, threads):
        found = set()
        for item in threads:
            state = sweep.finding_state(item, self.decides)
            found.add((state.entry, state.state, state.reason, state.decision.url if state.decision else None))
        for resolved in (False, True):
            self.check_readers([dict(t, isResolved=resolved) for t in threads])
        return found

    def check_readers(self, threads):
        """Every Python reader reports exactly the findings and decisions the shared rule does."""
        rule = {t["id"]: sweep.finding_state(t, self.decides) for t in threads}
        escalated = {t["id"] for t in threads if any(sweep.ESCALATION.match(c["body"]) and not c.get("lastEditedAt")
                                                  and not c.get("isMinimized") for c in t["comments"][1:])}
        waiting = {key for key, s in rule.items() if s.state == "human"
                   or (s.decision and s.decision.action == "explain" and key in escalated)}
        open_threads = {t["id"] for t in threads if not t["isResolved"]}
        self.assertEqual({t["id"] for t in threads if any(
            "needs a human" in line for line in sweep.finding_actions([t], self.decides))}, waiting)
        self.assertEqual(sweep.review_thread_counts(threads, self.decides),
                         (len(open_threads | {key for key, s in rule.items() if s.state != "handled"}), sorted(waiting)))
        self.assertEqual({t["id"] for t in sweep.undecided_resolutions(threads, self.decides)}, waiting - open_threads)
        self.assertEqual({t["id"] for t in threads if sweep.waiting_since(t, self.decides)}, waiting)

    def r(self, number):
        return f"{PR_URL}#discussion_r{number}"

    def test_lock_events_never_change_any_readers_states(self):
        """SC-002: 0 or 1,000 unrelated, missing or reordered lock events give identical per-finding states,
        and no reader makes a lock-history request to attribute a decision."""
        threads = [finding(1, escalate(2, 2), decide(3, "triage: apply", 3), outcome(4, f"{FIX}\n{linked(1, 3)}", 5)),
                   finding(11, escalate(12, 2), decide(13, "triage: reject -- not needed", 4)),
                   finding(21, escalate(22, 2)),
                   finding(31, escalate(32, 2), decide(33, "triage: apply", 3), outcome(34, FIX, 5))]
        locks = [{"event": "unlabeled" if i % 2 else "labeled", "id": i, "label": {"name": sweep.LOCK_LABEL},
                  "created_at": f"2026-12-15T{i // 3600 % 24:02d}:{i // 60 % 60:02d}:{i % 60:02d}Z"} for i in range(1000)]
        histories = {"none": [], "1,000 unrelated": locks, "missing": locks[1::2], "reordered": locks[::-1],
                     "only a release": locks[1:2]}
        graphql = Mock(side_effect=AssertionError("no timelineItems request"))
        observed = {}
        for name, timeline in histories.items():
            with self.subTest(name), patch.object(sweep, "_review_head", return_value=HEAD), \
                    patch.object(sweep, "fetch_timeline", return_value=timeline), \
                    patch.object(sweep, "fetch_threads", return_value=[dict(t) for t in threads]), \
                    patch.object(sweep, "_pr_nodes", graphql), \
                    redirect_stdout(StringIO()) as out:
                _, read = sweep.verified_review_history(REPO, PR["number"], self.decides, reader="gates")
                report = json.loads(out.getvalue().removeprefix("Review history: "))
                self.assertEqual((report["coverage"], report["labels"]), ("complete", "removed"))
                states = {(s.entry, s.state, s.reason, s.decision.url if s.decision else None)
                          for s in (sweep.finding_state(t, self.decides) for t in read)}
                self.check_readers(read)
                observed[name] = (states, sweep.review_thread_counts(read, self.decides))
        self.assertEqual(observed["none"][0], {("E1", "handled", "", None), ("E11", "follow", "", self.r(13)),
                                               ("E21", "human", "escalated", None),
                                               ("E31", "human", "legacy", None)})
        self.assertEqual(set(map(repr, observed.values())), {repr(observed["none"])})
        graphql.assert_not_called()

    def test_two_decisions_on_different_threads(self):
        threads = [finding(1, escalate(2, 2), decide(3, "triage: apply", 3),
                           outcome(4, f"{FIX}\n{linked(1, 3)}", 5)),
                   finding(11, escalate(12, 2), decide(13, "triage: reject -- not needed", 4))]
        self.assertEqual(self.observed(threads), {("E1", "handled", "", None),
                                                  ("E11", "follow", "", self.r(13))})

    def test_a_response_during_triage_stays_pending(self):
        threads = [finding(1, escalate(2, 2), decide(3, "triage: apply", 3),
                           decide(4, "triage: reject -- not needed", 4), outcome(5, f"{FIX}\n{linked(1, 3)}", 5))]
        self.assertEqual(self.observed(threads), {("E1", "follow", "", self.r(4))})

    def test_a_stale_decision_needs_a_human(self):
        root_edited = finding(1, escalate(2, 2), decide(3, "triage: apply", 3), edited=4)
        escalation = escalate(12, 2)
        escalation["lastEditedAt"] = at(4)
        escalation_edited = finding(11, escalation, decide(13, "triage: apply", 3))
        before = finding(21, escalate(22, 3), decide(23, "triage: apply", 4), edited=2)
        self.assertEqual(self.observed([root_edited, escalation_edited, before]),
                         {("E1", "human", "stale", None), ("E11", "human", "stale", None),
                          ("E21", "follow", "", self.r(23))})

    def test_only_trusted_escalations_open_a_new_occurrence(self):
        # An escalation edited after D makes D stale (contract step 3); a minimized one is ignored.
        for changes, expected in (({"lastEditedAt": at(6)}, ("human", "stale")),
                                  ({"isMinimized": True}, ("handled", "")), ({}, ("human", "escalated"))):
            with self.subTest(changes=changes):
                item = finding(1, escalate(2, 2), decide(3, "triage: apply", 3),
                               dict(escalate(4, 4, "\n" + choices.none_line(1)), **changes),
                               outcome(5, f"{FIX}\n{linked(1, 3)}", 5))
                self.assertEqual(self.observed([item]), {("E1", *expected, None)})
        for changes in ({"lastEditedAt": at(3)}, {"isMinimized": True}):
            with self.subTest(changes=changes):
                invalid = dict(escalate(2, 2), **changes)
                self.assertEqual(self.observed([finding(1, invalid)]), {("E1", "follow", "", None)})
                self.assertEqual(self.observed([finding(1, invalid, decide(4, "triage: explain why", 4))]),
                                 {("E1", "follow", "", self.r(4))})

    def test_editing_the_escalation_a_decision_answered_still_makes_it_stale(self):
        edited = dict(escalate(2, 2), lastEditedAt=at(6))
        answered = finding(1, edited, decide(3, "triage: apply", 3),
                           escalate(4, 4, "\n" + choices.none_line(1)))
        superseded = finding(11, edited, escalate(13, 3), decide(14, "triage: apply", 4))
        self.assertEqual(self.observed([answered, superseded]),
                         {("E1", "human", "stale", None), ("E11", "follow", "", self.r(14))})

    def test_a_decision_edited_after_its_outcome_needs_a_fresh_decision(self):
        after = finding(1, escalate(2, 2), decide(3, "triage: apply", 3, edited=6),
                        outcome(4, f"{FIX}\n{linked(1, 3)}", 5))
        before = finding(11, escalate(12, 2), decide(13, "triage: apply", 3, edited=4),
                         outcome(14, f"{FIX}\n{linked(11, 13)}", 5))
        self.assertEqual(self.observed([after, before]), {("E1", "human", "edited", None),
                                                          ("E11", "handled", "", None)})

    def test_edit_removing_triage_syntax_does_not_restore_an_older_outcome(self):
        after = finding(1, escalate(2, 2),
                        decide(3, "triage: apply", 3), outcome(4, f"{FIX}\n{linked(1, 3)}", 4),
                        decide(5, "No longer a triage command", 5, edited=7),
                        outcome(6, f"Not applied: not needed.\n{linked(1, 5)}", 6))
        self.assertEqual(self.observed([after]), {("E1", "human", "edited", None)})

        after["comments"].append(decide(8, "triage: apply", 8))
        self.assertEqual(self.observed([after]), {("E1", "follow", "", self.r(8))})

    def test_an_edited_or_unauthorized_answer_never_clears_an_escalation(self):
        edited = finding(1, escalate(2, 2), outcome(4, FIX, 4, edited=5))
        minimized = outcome(14, FIX, 4)
        minimized["isMinimized"] = True
        hidden = finding(11, escalate(12, 2), minimized)
        stranger = finding(21, escalate(22, 2), decide(23, "triage: apply", 3, login="stranger"),
                           outcome(24, f"{FIX}\n{linked(21, 23)}", 4))
        self.assertEqual(self.observed([edited, hidden, stranger]),
                         {(key, "human", "escalated", None) for key in ("E1", "E11", "E21")})

    def test_a_superseded_decisions_access_is_never_looked_up(self):
        def decides(login):
            self.assertEqual(login, "owner")
            return True

        item = finding(1, escalate(2, 2), decide(3, "triage: apply", 3, login="former"), decide(4, "triage: apply", 4))
        self.assertEqual(sweep.finding_state(item, decides).decision.url, self.r(4))

    def test_only_authorized_people_decide(self):
        stranger = finding(1, escalate(2, 2), decide(3, "triage: apply", 3, login="stranger"))
        bot = finding(11, escalate(12, 2), note(13, "triage: apply", 3, {"__typename": "Bot", "login": "owner"}))
        minimized = decide(23, "triage: apply", 3)
        minimized["isMinimized"] = True
        hidden = finding(21, escalate(22, 2), minimized)
        self.assertEqual(self.observed([stranger, bot, hidden]),
                         {("E1", "human", "escalated", None), ("E11", "human", "escalated", None),
                          ("E21", "human", "escalated", None)})

    def test_inline_decision_permalink_must_name_its_own_comment_on_this_pr(self):
        decision = decide(3, "triage: apply", 3)
        self.assertEqual(sweep.finding_state(finding(1, decision), self.decides).decision.url, self.r(3))
        for url in (self.r(4), self.r(3) + "x", self.r(3).replace("/pull/14", "/pull/15")):
            with self.subTest(url=url), self.assertRaisesRegex(sweep.HistoryIncomplete, "invalid review comment"):
                sweep.finding_state(finding(1, dict(decision, url=url)), self.decides)

    def test_receipt_requires_complete_edit_and_minimization_metadata(self):
        receipt = outcome(4, f"{FIX}\n{linked(1, 3)}", 4)
        decision = decide(3, "triage: apply", 3)
        invalid = (("lastEditedAt", False), ("isMinimized", None), ("lastEditedAt", "not a timestamp"))
        for key, value in invalid:
            with self.subTest(key=key, value=value), self.assertRaisesRegex(sweep.HistoryIncomplete, "reply metadata"):
                sweep.finding_state(finding(1, decision, dict(receipt, **{key: value})), self.decides)
        for key in ("lastEditedAt", "isMinimized"):
            with self.subTest(missing=key), self.assertRaisesRegex(sweep.HistoryIncomplete, "reply metadata"):
                sweep.finding_state(finding(1, decision, {k: v for k, v in receipt.items() if k != key}), self.decides)
        for changes in ({}, {"lastEditedAt": at(5)}, {"isMinimized": True}):
            with self.subTest(changes=changes):
                state = sweep.finding_state(finding(1, decision, dict(receipt, **changes)), self.decides)
                self.assertEqual(state.state, "follow" if changes else "handled")

    def test_a_link_to_another_pr_is_never_evidence(self):
        other = "https://github.com/octo/repo/pull/15#discussion_r3"
        wrong_link = finding(1, escalate(2, 2), decide(3, "triage: apply", 3),
                             outcome(4, f"{FIX}\nDecision E1: [decision]({other})", 5))
        self.assertEqual(self.observed([wrong_link]), {("E1", "human", "conflict", None)})

    def test_superseded_and_reopened_findings(self):
        superseded = finding(1, escalate(2, 2), decide(3, "triage: apply", 3),
                             outcome(4, f"{FIX}\n{linked(1, 3)}", 4), decide(5, "triage: reject -- revert", 5))
        reopened = finding(11, escalate(12, 2), decide(13, "triage: apply", 3),
                           outcome(14, f"{FIX}\n{linked(11, 13)}", 4),
                           escalate(15, 5, "\n" + choices.none_line(11)))
        self.assertEqual(self.observed([superseded, reopened]),
                         {("E1", "follow", "", self.r(5)), ("E11", "human", "escalated", None)})

    def test_old_receipt_cannot_clear_an_escalation_between_decision_and_receipt(self):
        inline = finding(1, escalate(2, 2), decide(3, "triage: apply", 3),
                         escalate(4, 4, "\n" + choices.none_line(1)), outcome(5, f"{FIX}\n{linked(1, 3)}", 5))
        self.assertEqual(self.observed([inline]), {("E1", "human", "escalated", None)})

    def test_reopened_finding_without_an_outcome_does_not_inherit_the_decision(self):
        reopened = finding(1, escalate(2, 2), decide(3, "triage: apply", 3),
                           escalate(4, 4, "\n" + choices.none_line(1)))
        first_escalation = finding(11, decide(13, "triage: apply", 3),
                                   escalate(14, 4, "\n" + choices.none_line(11)))
        newer = finding(21, escalate(22, 2), decide(23, "triage: apply", 3),
                        decide(24, "triage: reject -- not needed", 4), escalate(25, 5, "\n" + linked(21, 23)))
        self.assertEqual(self.observed([reopened, first_escalation, newer]),
                         {("E1", "human", "escalated", None), ("E11", "follow", "", self.r(13)),
                          ("E21", "follow", "", self.r(24))})

    def test_thread_resolution_is_never_a_decision_or_a_receipt(self):
        escalated = finding(1, escalate(2, 2), resolved=True)
        reject = finding(11, escalate(12, 2), decide(13, "triage: reject -- not needed", 3), resolved=True)
        untouched = finding(21, resolved=True)
        self.assertEqual(self.observed([escalated, reject, untouched]),
                         {("E1", "human", "escalated", None), ("E11", "follow", "", self.r(13)),
                          ("E21", "handled", "", None)})

    def test_untriaged_open_finding_needs_triage(self):
        self.assertEqual(self.observed([finding(1)]), {("E1", "follow", "", None)})

    def precheck(self, threads):
        pr = {"state": "open", "draft": False, "head": {"sha": HEAD, "repo": {"full_name": REPO}}}
        with patch.dict(os.environ, {"GITHUB_EVENT_NAME": "pull_request"}, clear=True), \
                patch.object(sweep, "gh_text", return_value=json.dumps(pr)), \
                patch.object(sweep, "verified_review_history", return_value=([], threads)):
            return sweep.triage_precheck(REPO, 14, self.decides)[0]

    def publishable_review(self, thread):
        """Whether publication accepts a review of an undecided thread the snapshot offered."""
        guard = {"thread": thread["id"], "root": thread["comments"][0]["databaseId"], "resolved": thread["isResolved"],
                 "head": HEAD, "branch": "feat", "revision": sweep.root_revision(thread["comments"][0]),
                 "action": "review"}
        pr = dict(PR, labels=[{"name": sweep.LOCK_LABEL}], head={"sha": HEAD, "ref": "feat", "repo": {"full_name": REPO}})
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, "agent.json")
            out.write_text(json.dumps({"items": []}), encoding="utf-8")
            env = {"INLINE_GUARDS": json.dumps([guard]), "GH_AW_AGENT_OUTPUT": str(out)}
            with patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["sweep", "--verify-decisions"]), \
                    patch.object(sweep, "fetch_pr", return_value=pr), \
                    patch.object(sweep, "verified_review_history", return_value=([], [thread])), \
                    patch.object(choices, "check_inline_outputs"):
                try:
                    sweep.validate_live_decisions(REPO, 14, self.decides)
                except ValueError:
                    return False
        return True

    def test_an_invalidated_reply_never_handles_an_undecided_open_finding(self):
        """E5035500451/E5036920255: an open finding with no decision or escalation whose only triage reply was
        edited or minimized still needs triage (follow(None)) in every reader, the pre-check and publication."""
        def hidden(number, body):
            reply = outcome(number, body, 4)
            reply["isMinimized"] = True
            return reply

        invalid = [finding(1, outcome(4, FIX, 4, edited=5)), finding(11, hidden(14, FIX)),
                   finding(21, outcome(24, f"{FIX}\n{choices.none_line(21)}", 4, edited=5)),
                   finding(31, hidden(34, f"Not applied: not needed.\n{choices.none_line(31)}"))]
        self.assertEqual(self.observed(invalid), {(f"E{k}", "follow", "", None) for k in (1, 11, 21, 31)})
        for item in invalid:
            with self.subTest(item["id"]):
                self.assertTrue(self.precheck([item]))
                self.assertTrue(self.publishable_review(item))
        # Controls: a trusted reply handles the finding; a resolved thread with only invalid output is not pending.
        trusted = finding(41, outcome(44, f"{FIX}\n{choices.none_line(41)}", 4))
        resolved = finding(51, outcome(54, FIX, 4, edited=5), resolved=True)
        self.assertEqual(self.observed([trusted]), {("E41", "handled", "", None)})
        self.assertEqual(sweep.finding_state(resolved, self.decides).state, "handled")
        self.assertFalse(self.precheck([trusted]))
        self.assertFalse(self.publishable_review(trusted))

    def test_only_an_explicit_none_link_answers_an_undecided_escalation(self):
        """E5035434909: after an escalation with no valid decision, only a later trusted reply that states
        `Decision E<root>: none` (and nothing else) clears it. An unlinked legacy reply keeps it blocking."""
        legacy = finding(1, escalate(2, 2), outcome(4, FIX, 4))
        legacy_reject = finding(11, escalate(12, 2), outcome(14, "Not applied: not needed.", 4))
        linked_none = finding(21, escalate(22, 2), outcome(24, f"{FIX}\n{choices.none_line(21)}", 4))
        other = finding(31, escalate(32, 2), outcome(34, f"{FIX}\n{choices.none_line(31)}\n{linked(31, 33)}", 4))
        self.assertEqual(self.observed([legacy, legacy_reject, linked_none, other]),
                         {("E1", "human", "escalated", None), ("E11", "human", "escalated", None),
                          ("E21", "handled", "", None), ("E31", "human", "conflict", None)})
        self.assertEqual(sweep.review_thread_counts([dict(legacy, isResolved=True)], self.decides), (1, ["PRRT_1"]))

    def test_a_posted_outcome_on_an_open_thread_asks_for_manual_closure(self):
        """E5036993994: a still-open thread whose verified outcome is posted keeps blocking and is listed once for
        a maintainer to resolve. Triage doesn't repeat the reply and nothing closes it automatically."""
        receipt = f"{FIX}\n{linked(1, 3)}"
        open_done = finding(1, escalate(2, 2), decide(3, "triage: apply", 3), outcome(4, receipt, 4))
        undecided_done = finding(11, outcome(14, f"{FIX}\n{choices.none_line(11)}", 4))
        closed = dict(open_done, id="PRRT_21", isResolved=True)
        self.assertEqual(sweep.review_thread_counts([open_done, undecided_done, closed], self.decides), (2, []))
        self.assertFalse(self.precheck([open_done, undecided_done]))
        closure = (f"- [E{{0}}]({{1}}) · outcome posted ([reply]({{2}})): resolve the thread; triage won't "
                   "repeat the reply.")
        self.assertEqual(sweep.finding_actions([open_done, undecided_done, closed], self.decides),
                         [closure.format(1, self.r(1), self.r(4)), closure.format(11, self.r(11), self.r(14))])
        # A newer decision or an edited finding is evaluated afresh, never offered for closure.
        newer = finding(1, escalate(2, 2), decide(3, "triage: apply", 3), outcome(4, receipt, 4),
                        decide(5, "triage: reject -- not needed", 5))
        stale = finding(1, escalate(2, 2), decide(3, "triage: apply", 3), outcome(4, receipt, 4), edited=6)
        self.assertEqual(sweep.finding_actions([newer], self.decides), [])
        self.assertIn("· needs a human (stale):", sweep.finding_actions([stale], self.decides)[0])
        self.assertEqual(len(sweep.finding_actions([stale], self.decides)), 1)
        self.assertIn("needs a human (stale)", sweep.finding_actions([stale], self.decides)[0])

    def test_instructions_need_a_fix_or_a_reasoned_rejection(self):
        acknowledged = finding(1, escalate(2, 2), decide(3, "triage: rename the helper", 3),
                               outcome(4, f"Done.\n{linked(1, 3)}", 4))
        fixed = finding(11, escalate(12, 2), decide(13, "triage: rename the helper", 3),
                        outcome(14, f"{FIX}\n{linked(11, 13)}", 4))
        declined = finding(21, escalate(22, 2), decide(23, "triage: rename the helper", 3),
                           outcome(24, f"Not applied: the name is public API.\n{linked(21, 23)}", 4))
        self.assertEqual(self.observed([acknowledged, fixed, declined]),
                         {("E1", "human", "unproven", None), ("E11", "handled", "", None),
                          ("E21", "handled", "", None)})

    def test_an_apply_request_is_not_proof_of_a_fix(self):
        threads = [finding(1, escalate(2, 2), decide(3, "triage: apply", 3),
                           outcome(4, f"Applied in abc1234.\n{linked(1, 3)}", 4)),
                   finding(11, escalate(12, 2), decide(13, "triage: reject -- no", 3),
                           outcome(14, f"{FIX}\n{linked(11, 13)}", 4))]
        self.assertEqual(self.observed(threads), {("E1", "follow", "", self.r(3)),
                                                  ("E11", "human", "unproven", None)})

    def test_an_unproven_apply_stays_pending_with_its_decision(self):
        """US1 scenario 4: an apply linked by a reply without a verified fix keeps the same decision in
        follow-through. A later linked reply with a fix handles it, and an edit to the decision after the
        unproven reply still asks a person again (FR-007)."""
        request = "Applied in abc1234."
        threads = [finding(1, escalate(2, 2), decide(3, "triage: apply", 3), outcome(4, f"{request}\n{linked(1, 3)}", 4)),
                   finding(31, escalate(32, 2), decide(33, "triage: apply", 3),
                           outcome(34, f"Done.\n{linked(31, 33)}", 4))]
        self.assertEqual(self.observed(threads), {("E1", "follow", "", self.r(3)), ("E31", "follow", "", self.r(33))})

        fixed = finding(1, escalate(2, 2), decide(3, "triage: apply", 3), outcome(4, f"{request}\n{linked(1, 3)}", 4),
                        outcome(5, f"{FIX}\n{linked(1, 3)}", 5))
        self.assertEqual(self.observed([fixed]), {("E1", "handled", "", None)})

        edited = finding(1, escalate(2, 2), decide(3, "triage: apply", 3, edited=5),
                         outcome(4, f"{request}\n{linked(1, 3)}", 4))
        newer = finding(11, escalate(12, 2), decide(13, "triage: apply", 3),
                        outcome(14, f"{request}\n{linked(11, 13)}", 4), decide(15, "triage: reject -- not needed", 5))
        reopened = finding(21, escalate(22, 2), decide(23, "triage: apply", 3),
                           outcome(24, f"{request}\n{linked(21, 23)}", 4),
                           escalate(25, 5, "\n" + choices.none_line(21)))
        self.assertEqual(self.observed([edited, newer, reopened]),
                         {("E1", "human", "edited", None), ("E11", "follow", "", self.r(15)),
                          ("E21", "human", "escalated", None)})

    def test_an_answered_question_after_a_handoff_still_waits_on_a_person(self):
        item = finding(11, escalate(12, 2), decide(77, "triage: apply", 3), outcome(14, blocked(11), 4),
                       decide(15, "triage: explain why", 5),
                       outcome(16, f"💬 **Explained** ([question]({self.r(15)})): because", 6))
        self.assertEqual(self.observed([item]), {("E11", "human", "escalated", None)})

    def test_repeat_delivery_changes_nothing(self):
        receipt = f"{FIX}\n{linked(1, 3)}"
        once = finding(1, escalate(2, 2), decide(3, "triage: apply", 3), outcome(4, receipt, 4))
        twice = finding(1, escalate(2, 2), decide(3, "triage: apply", 3), outcome(4, receipt, 4),
                        outcome(5, receipt, 5))
        self.assertEqual(self.observed([once]), self.observed([twice]))
        self.assertEqual(sweep.finding_state(twice, self.decides).receipt["databaseId"], 5)

    def test_unlinked_replies_after_a_decision(self):
        new_format = finding(1, escalate(2, 2), decide(3, "triage: apply", 3),
                             outcome(4, f"{FIX}\n{choices.none_line(1)}", 4))
        legacy = finding(11, escalate(12, 2), decide(13, "triage: apply", 3), outcome(14, FIX, 4))
        legacy_linked = finding(21, escalate(22, 2), decide(23, "triage: apply", 3),
                                outcome(24, f"{FIX}\n{linked(21, 23)}", 4))
        self.assertEqual(self.observed([new_format, legacy, legacy_linked]),
                         {("E1", "follow", "", self.r(3)), ("E11", "human", "legacy", None),
                          ("E21", "handled", "", None)})

    def test_questions_return_to_whoever_waited(self):
        answer = f"💬 **Explained** ([question]({self.r(3)})): because"
        escalated = finding(1, escalate(2, 2), decide(3, "triage: explain why", 3), outcome(4, answer, 4))
        answer = f"💬 **Explained** ([question]({self.r(13)})): because"
        plain = finding(11, decide(13, "triage: explain why", 3), outcome(14, answer, 4))
        waiting = finding(21, escalate(22, 2), decide(23, "triage: explain why", 3))
        self.assertEqual(self.observed([escalated, plain, waiting]),
                         {("E1", "human", "escalated", None), ("E11", "handled", "", None),
                          ("E21", "follow", "", self.r(23))})

    def test_inline_handoff_waits_on_a_person(self):
        threads = [finding(11, escalate(12, 2), decide(77, "triage: apply", 3), outcome(14, blocked(11), 4))]
        self.assertEqual(self.observed(threads), {("E11", "human", "handoff", None)})

    def test_a_reply_that_cites_a_former_grouped_decision_keeps_blocking(self):
        """Grouped decisions no longer exist, so a reply that carried one out clears nothing: the finding waits
        on a person, resolved or not, until an inline decision is carried out."""
        source = f"{PR_URL}#issuecomment-4400"
        threads = [finding(1, escalate(2, 2),
                           outcome(4, f"{FIX}\nDecision E1: apply by `owner` ([source]({source}))", 4), resolved=True),
                   finding(11, escalate(12, 2), outcome(14, blocked(11, "issuecomment-4400"), 4))]
        self.assertEqual(self.observed(threads), {("E1", "human", "conflict", None), ("E11", "human", "conflict", None)})
        self.assertEqual(sweep.review_thread_counts(threads, self.decides), (2, ["PRRT_1", "PRRT_11"]))

    def test_the_shared_read_binds_every_finding_to_the_requested_pr(self):
        """E5037368721 (FR-001, FR-009): a root comment whose URL names another PR, repository or anchor stops the
        read before any state, count or dispatch. The requested PR's own finding is the positive control."""
        def read(item):
            with patch.object(sweep, "_review_head", return_value=HEAD), \
                    patch.object(sweep, "fetch_timeline", return_value=[]), \
                    patch.object(sweep, "fetch_threads", return_value=[item]), redirect_stdout(StringIO()):
                return sweep.verified_review_history(REPO, PR["number"], self.decides, reader="gates")[1]

        self.assertEqual([t["id"] for t in read(finding(1, escalate(2, 2)))], ["PRRT_1"])
        for name, url in {"other PR": "https://github.com/octo/repo/pull/15#discussion_r1",
                          "other repository": "https://github.com/octo/other/pull/14#discussion_r1",
                          "other anchor": f"{PR_URL}#discussion_r9", "issue comment": f"{PR_URL}#issuecomment-1"}.items():
            item = finding(1, escalate(2, 2))
            item["comments"][0]["url"] = url
            with self.subTest(name), self.assertRaises(sweep.HistoryIncomplete):
                read(item)

    def test_an_incomplete_read_stops(self):
        no_author = decide(3, "triage: apply", 3)
        no_author["author"] = None
        anonymous = outcome(4, FIX, 4)
        anonymous["author"] = {}
        no_url = finding(1)
        del no_url["comments"][0]["url"]
        for name, item in {"decision author": finding(1, escalate(2, 2), no_author),
                           "triage author": finding(1, anonymous), "root URL": no_url,
                           "no comments": dict(finding(1), comments=[]),
                           "resolution": dict(finding(1), isResolved=None)}.items():
            with self.subTest(name), self.assertRaises(sweep.HistoryIncomplete):
                sweep.finding_state(item, self.decides)


class LegacyFindingTest(unittest.TestCase):
    """US3/FR-008: legacy findings resolve only through the existing link lines (Q2); any other unlinked
    decision blocks with a link to the finding and exactly one action, never through blanket grandfathering."""

    setUp, observed, check_readers, r = (FindingStateTest.setUp, FindingStateTest.observed,
                                         FindingStateTest.check_readers, FindingStateTest.r)

    def actions(self, threads):
        return sweep.finding_actions(threads, self.decides)

    def action(self, root, reason="legacy", resolved=False):
        why = f"({reason})" + (", already resolved on GitHub but undecided" if resolved else "")
        return (f"- [E{root}]({self.r(root)}) · needs a human {why}: reply `triage: <decision>` in the thread.")

    def test_each_existing_link_line_resolves_the_finding_directly(self):
        recheck = finding(1, escalate(2, 2), decide(3, "triage: apply", 3), outcome(4, f"{FIX}\n{linked(1, 3)}", 4))
        receipt = finding(21, escalate(22, 2), decide(23, "triage: apply", 3),
                          outcome(24, blocked(21, "discussion_r23"), 4))
        self.assertEqual(self.observed([recheck, receipt]),
                         {("E1", "handled", "", None), ("E21", "human", "handoff", None)})

    def test_no_blanket_grandfathering(self):
        """An outcome's kind, timing or a resolved thread never ties a legacy reply to its decision."""
        cases = {"applied with evidence": ("triage: apply", FIX),
                 "reasoned rejection": ("triage: reject -- not needed", "Not applied: out of scope"),
                 "instructions": ("triage: use a guard clause", FIX),
                 "plain note": ("triage: apply", "Done.")}
        for name, (text, body) in cases.items():
            for resolved in (False, True):
                with self.subTest(name, resolved=resolved):
                    item = finding(1, escalate(2, 2), decide(3, text, 3), outcome(4, body, 4), resolved=resolved)
                    self.assertEqual(self.observed([item]), {("E1", "human", "legacy", None)})
                    self.assertEqual(self.actions([item]), [self.action(1, resolved=resolved)])

    def test_an_unlinked_legacy_decision_asks_for_exactly_one_action(self):
        threads = [finding(1, escalate(2, 2), decide(3, "triage: apply", 3), outcome(4, FIX, 4)),
                   finding(11, escalate(12, 2), decide(13, "triage: apply", 3), outcome(14, FIX, 4)),
                   finding(21, escalate(22, 2), decide(23, "triage: apply", 3),
                           outcome(24, f"{FIX}\n{linked(21, 23)}", 4), resolved=True)]
        self.assertEqual(self.actions(threads), [self.action(1), self.action(11)])
        # A non-legacy finding that waits on a person keeps its own entry and the same one action.
        waiting = finding(31, escalate(32, 2))
        self.assertEqual(self.actions([waiting]), [self.action(31, "escalated")])

    def test_answering_one_legacy_finding_clears_only_that_finding(self):
        """SC-004: a fresh decision, then a reply that links it, clears that finding and nothing else."""
        def first(fresh=(), reply=()):
            return finding(1, escalate(2, 2), decide(3, "triage: apply", 3), outcome(4, FIX, 4), *fresh, *reply)

        other = finding(11, escalate(12, 2), decide(13, "triage: apply", 3), outcome(14, FIX, 4))
        before = self.observed([first(), other])
        self.assertEqual(before, {("E1", "human", "legacy", None), ("E11", "human", "legacy", None)})
        fresh = [decide(5, "triage: apply", 5)]
        self.assertEqual(self.observed([first(fresh), other]),
                         {("E1", "follow", "", self.r(5)), ("E11", "human", "legacy", None)})
        self.assertEqual(self.actions([first(fresh), other]), [self.action(11)])
        done = [outcome(6, f"{FIX}\n{linked(1, 5)}", 6)]
        self.assertEqual(self.observed([first(fresh, done), other]),
                         {("E1", "handled", "", None), ("E11", "human", "legacy", None)})
        self.assertEqual(self.actions([dict(first(fresh, done), isResolved=True), other]), [self.action(11)])
        # Until a maintainer resolves its thread, the handled finding is listed for manual closure only (E5036993994).
        self.assertEqual([line.split(" · ")[1].split(" (")[0] for line in self.actions([first(fresh, done), other])],
                         ["outcome posted", "needs a human"])

    def test_the_gates_summary_lists_each_blocking_finding_once(self):
        threads = [finding(1, escalate(2, 2), decide(3, "triage: apply", 3), outcome(4, FIX, 4)),
                   finding(11, escalate(12, 2)), finding(21)]
        with tempfile.TemporaryDirectory() as tmp:
            summary, output = Path(tmp, "summary.md"), Path(tmp, "output")
            env = {"GITHUB_REPOSITORY": REPO, "PR": "14", "GITHUB_STEP_SUMMARY": str(summary),
                   "GITHUB_OUTPUT": str(output)}
            with patch.dict(os.environ, env, clear=True), patch.object(sys, "argv", ["sweep", "--count-review-threads"]), \
                    patch.object(sweep, "decision_checker", return_value=self.decides), \
                    patch.object(sweep, "verified_review_history", return_value=([], threads)), \
                    redirect_stdout(StringIO()) as out:
                self.assertEqual(sweep.main(), 0)
            self.assertEqual(summary.read_text(encoding="utf-8"),
                             "### Review findings that need a person\n\n"
                             f"{self.action(1)}\n{self.action(11, 'escalated')}\n")
            self.assertIn("escalated_ids=PRRT_1,PRRT_11\n", output.read_text(encoding="utf-8"))
            self.assertNotIn("discussion_r", out.getvalue())
