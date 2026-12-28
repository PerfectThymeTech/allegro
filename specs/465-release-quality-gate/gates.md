---
feature: 465-release-quality-gate
issue: 465
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 3
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 465-release-quality-gate

This file records the human-gated loops for this feature. Agents update the
front matter with `.specify/extensions/agentic/scripts/python/gates.py`, and
the `SDD gates` CI check reads it before merge. Mark a gate as passed only
after its requirements are met. *Who decided* in `REVIEW.md` says what counts
as a person's answer or approval.

| Key | Meaning |
| --- | --- |
| `awaiting` | Who must act next: `human` (open questions), `agent`, or `none` |
| `clarify` | `passed` only when a fresh clarify scan finds **no** remaining questions |
| `analyze` | `passed` only when a fresh analyze pass reports **no** unresolved findings |
| `accepted_risks` | LOW/MEDIUM analyze findings that the human explicitly accepted (listed below) |
| `approval` | The human approved the plan and tasks for implementation |
| `converge` | `/speckit-converge` reported `Converged` |
| `converge_gap_passes` | Nonconverging passes since the last explicit answer to the converge gate, across sessions |

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-27 — agent decision (visual): the result is a row above the publish button and Last result the last labeled row of a dataset — follows the issue's image and the components that exist
- 2026-12-27 — clarify round 1: 2 question(s) posted
- 2026-12-27 — clarify round 1: 2 answered, 0 deferred. Q1 A (every publish needs a passed result except the first configuration; no start without drafts or the evaluation setting) and Q2 A (a run that stops on its own sends Quality run stopped with the reason), presentation P465-C1. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/470#issuecomment-8132405594; not personal decisions of his
- 2026-12-27 — scope compared with issue 465, the answers and the full diff: unchanged, feature artifacts only. FR-005 is left out as the answers direct: a draft that uses a newer field for the first time gets a higher schema version when it is published, so the fingerprints differ (measured on the branch of 466, two of three cases)
- 2026-12-27 — agent decision Q3 (FR-015, US4): Needs attention has one line that names the live version, the draft or both — a rule there gives one line, and the issue asks for a line
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
- 2026-12-27 — analyze pass 1: 0 CRITICAL, 1 HIGH, 1 MEDIUM, 3 LOW. Settled as agent decisions or by rule, spec unchanged; plan, quickstart and tasks corrected and the tasks checked again against the plan
- 2026-12-27 — agent decision Q4 (U1, MEDIUM): reading a result for a publish or a check of the draft may take 5 seconds in total, then it counts as not readable — the plan named a limit that doesn't exist, and the Overview gives the whole answer 10 seconds
- 2026-12-27 — analyze pass 1, no choice in it: C1 HIGH, the notification task cites every constrained field of the data model; U2 LOW, the plan says where the role and the owner are checked before the reader; C2 LOW, the quickstart runs the tests of runs and live composition; C3 LOW, the publish task names the job that runs the Terraform assertion
- 2026-12-27 — agent decision Q5 (I1, MEDIUM; I2, LOW): the reader names a damaged result before a cancelled or stopped run, and the review gives numbers only for passed and failed — the first is the order of the Quality page (FR-002), the second is what FR-001 asks for
- 2026-12-27 — analyze pass 2: 0 CRITICAL, 0 HIGH, 1 MEDIUM, 1 LOW, both settled as Q5 in the data model and the contract; plan and tasks checked again, no change needed
- 2026-12-27 — analyze passed after 3 pass(es) at f559527; waiting for approval. main with 462 is merged and doesn't touch the design
- 2026-12-27 — approval asked as Q6, with the agent decisions (visual), Q3, Q4 and Q5, the fix of the HIGH finding C1 and the deferral of two independent reviews to issue 273
- 2026-12-27 — approved for implementation: Q6 A for the spec, plan and tasks at f559527, with the agent decisions and the fix of C1. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/470#issuecomment-8132806952 as principle XI allows since version 8.1.0; not a personal decision of his. The security review of the publish check and the privacy review of the draft results are deferred to issue 273 and stay due before the gate or the evaluation setting is switched on anywhere
- 2026-12-27 — the approval changes the order of the merges, not the scope: the branch of 466 at b8092bc and main are merged now, main isn't merged again before the maintainer does it, and T001 also lets the Quality page read the running run and the latest result before the parts of the next run, with one test
- 2026-12-27 — scope compared with issue 465, the approval and the diff before implementation: unchanged apart from that point of the review of 466
- 2026-12-27 — T001 scope: issue, approval of 8132806952, approved design and diff compared; unchanged. Added as the approval asks: the Quality page reads the run and the result before the parts of the next run, and a missing dataset version only keeps a new run from starting
- 2026-12-27 — T001 done: reader, dataset query and count. 93 integration and unit tests, 2 browser tests and ci.py check pass. One assertion of the Quality page tests changed on purpose: overview with a missing version is no longer refused, start still is
- 2026-12-27 — scope compared before T002: issue, linked comments, approved design at f559527 and full diff agree; no new impact
- 2026-12-27 — T002 done: every state of the contract is refused or published as its table says, sent directly to the server; named test files pass except test_live_composition_leaks_no_secret in test_audit_privacy, which needs the built frontend folder that this clone lacks and fails the same way at b8092bc of 466; CI builds it
- 2026-12-27 — T002 places: the check is in services/quality_gate.py, the fingerprint of a draft moved to adapters/test_copies.py; no change of the approved design
- 2026-12-27 — scope check before T003: issue, approved design and diff compared, unchanged
- 2026-12-27 — implement T003: the 221 tests of the five Python files it names pass and so do 17 of the status page; the keyboard journey from a failed result to a publish passes in both themes. Form that differs from the plan: the row Quality follows the approval, because the checkbox to confirm changed instructions is above it today, and without the evaluation setting the Overview leaves out the new check with a state of its own. The journey opens the review again after each visit to Quality, as an editor does.
- 2026-12-27 — scope check before T004: the issue, the approved design at f559527 and the diff of T001 to T003 match. T004 adds the notification, its diagram and docs as approved; main isn't merged again, as the maintainer asked.
- 2026-12-27 — T004 done: 263 passed and 1 skipped in test_notifications, test_quality_gate, test_quality_runs, test_evaluation_runs and test_judging. The starter is told after a verdict or a stop, never for a cancelled run or a Simulated callers run. Not tested: that a Simulated callers run sends none
- 2026-12-27 — paused after T004: session time budget. Next: scope check against the final diff, the converge pass, then ci.py quick once and CodeQL
- 2026-12-28 — resumed: the missing test for the Simulated callers page, scope check against the final diff, then the converge pass. main with 466, 462 and 469 was merged by the maintainer in 35ec5fc6
- 2026-12-28 — the missing test of T004: a finished and a stopped run of the Simulated callers page send nothing. It passes, and both cases fail when the rule for Quality runs is taken out
- 2026-12-28 — scope check against the final diff: issue 465 and its comments, the approved design at f559527, the comment 8133977472 and the whole diff to main agree; no new impact and no change of the approved wording
- 2026-12-28 — implementation complete
- 2026-12-28 — converge pass 1, found while running the checks: the unit test of the sentences for rejected publishes did not know that the new rule quality_gate is about the whole configuration, so ci.py quick failed. One line of test data fixes it, the sentence was right. Fixed in the same pass as the maintainer asked in 8133977472
