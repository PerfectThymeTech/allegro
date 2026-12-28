---
feature: 481-live-console-drafts
issue: 481
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 6
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 1
converge_gap_passes: 1
updated: 2026-12-28
---

# Gate ledger: 481-live-console-drafts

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

- 2026-12-28 — specified from issue #481; compared with #298 and the draft code on main
- 2026-12-28 — agent decision (visual): reuse the existing draft pages unchanged — the issue rules out new pages and texts
- 2026-12-28 — clarify round 1: 4 question(s) posted (P481-1)
- 2026-12-28 — resumed: clarify round 1 answers; scope reassessed against issue #481, #298, main (#474, #475 merged) and the diff: unchanged
- 2026-12-28 — clarify round 1: 4 answered (Q1: A, Q2: A, Q3: A, Q4: A), 0 deferred — https://github.com/PerfectThymeTech/allegro/pull/483#issuecomment-8144975096, account @marvinbuss, decided by Copilot under the standing instruction in #176
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — clarify reopened: the entity Draft record named a wrong lifetime; corrected to what the test host does (kept as long as its audit record). No requirement or answer changes
- 2026-12-28 — clarify scan of the corrected spec: no open or ambiguous point; answers Q1 to Q4 still apply
- 2026-12-28 — plan created or updated
- 2026-12-28 — tasks created or updated
- 2026-12-28 — analysis started; no earlier approval exists
- 2026-12-28 — analyze pass 1 at 911dc0a: 9 findings, no CRITICAL. I1, G1 and U3 MEDIUM; C1, U1, U2, U4, I2 and D1 LOW. The skill's heuristic rates a missing field citation (C1) HIGH; rated LOW here, because the constructor already requires the value and only a reference is missing. The approval question names this
- 2026-12-28 — agent decision Q5 (I1, MEDIUM): SC-006 names the exception for tests of parts that only the test host has — they test memory that the container doesn't have
- 2026-12-28 — agent decision Q6 (G1, MEDIUM): T004 checks that Quality marks a draft's new failures — FR-004 names this and nothing checked it
- 2026-12-28 — agent decision Q7 (U3, MEDIUM): audit records that wait when the setting is removed are delivered when it returns, and the runbook asks to check first — a recovery without the setting would break FR-002
- 2026-12-28 — agent decision Q8 (C1, LOW): T003 cites draft-command-v1.ttl — only the reference was missing
- 2026-12-28 — agent decision Q9 (U1, LOW): more than 100 open drafts count as a failed read, and a history query asks for 1001 — same behavior as the scan limit today
- 2026-12-28 — agent decision Q10 (U2, LOW): the marker is repaired at most three times, then the known conflict — no endless loop
- 2026-12-28 — agent decision Q11 (U4, LOW): refusing a draft keeps the connection of a signed-in tester — testers share the pages
- 2026-12-28 — agent decision Q12 (I2 and D1, LOW): corrected the sentences about requests from outside and about the derived key — the earlier wording was wrong or double
- 2026-12-28 — clarify, plan and tasks reopened for the fixes of analyze pass 1; the design wasn't approved yet
- 2026-12-28 — clarify scan of the spec after Q5: only the exception in SC-006 is new; no open or ambiguous point, answers Q1 to Q4 still apply
- 2026-12-28 — plan updated and checked against the spec: Q7, Q9, Q10 and Q11 included, constitution check unchanged
- 2026-12-28 — tasks updated: still five, same order; checks for Q6 to Q12 added
- 2026-12-28 — analyze pass 2 at 1b94a4d, with an independent read-only review against the code: 6 findings, no CRITICAL. U5, U6, G2, I3 and U7 MEDIUM, U8 LOW. The reviewer rated U5, U6, G2 and U7 HIGH; rated MEDIUM here, because the required behavior was already written and only the way or an edge case was missing. The approval question names this
- 2026-12-28 — agent decision Q13 (U5, MEDIUM): a save that crosses a direct update counts as saved just before it; the draft stays, callers get nothing of it, and the next step gives the known message — same result as in that order, and no change to the direct request (Q3)
- 2026-12-28 — agent decision Q14 (U6, MEDIUM): DraftPartition removes the store's own fields except the ETag before the existing strict checks, and the stand-in adds them — otherwise every stored draft would be refused
- 2026-12-28 — agent decision Q15 (G2, MEDIUM): is_open, pending_count and revision_metadata are answered by both partitions too, and api/draft_review.py awaits the list — they read the memory or are synchronous today
- 2026-12-28 — agent decision Q16 (I3, MEDIUM): a test helper assembles service, routes and recovery for DraftPartition — the builder of the test host refuses it and mustn't change
- 2026-12-28 — agent decision Q17 (U7, MEDIUM; U8, LOW): the loaded draft carries expires for every deadline check, and the ttl in the store has one second more — a renewed draft would end at the old date, or a fraction of a second early
- 2026-12-28 — clarify, plan and tasks reopened for the fixes of analyze pass 2; the design wasn't approved yet
- 2026-12-28 — clarify rescanned after Q13: nothing open
- 2026-12-28 — plan updated and checked against the spec: Q13 to Q17 included, constitution check unchanged
- 2026-12-28 — tasks updated: still five, same order; Q13 to Q17 added
- 2026-12-28 — analyze pass 3 at a6e61b0, with a second read-only review: the six fixes of pass 2 hold; 1 new finding, I4 MEDIUM, a consequence of the extra second of Q17 for one existing test and the order of the tasks
- 2026-12-28 — agent decision Q18 (I4, MEDIUM): T001 instead of T002 brings the extra second, and names what the test of the exact deadline expects on the new partition — the shared test would fail otherwise
- 2026-12-28 — tasks updated: still five, same order; Q18 added
- 2026-12-28 — analyze pass 4 at 80dde97, with a third read-only review: I4 is fixed; 1 new finding, I5 MEDIUM, of the same kind in other tests. All draft tests that depend on a lifetime were then searched: three change what they expect, no other
- 2026-12-28 — agent decision Q19 (I5, MEDIUM): T001 and T002 name all three existing tests whose expectation changes with the lifetime, and the scan through the memory counts as a part that only the test host has — FR-006 changes the rule, and two of the tests weren't named
- 2026-12-28 — tasks updated: still five, same order; Q19 added
- 2026-12-28 — analyze pass 5 at 93a5488, with a fourth read-only review: 2 finding(s) posted as questions in P481-5. P1 HIGH: the plan stores the publisher's name for good, against docs/security.md and the reason given for Q1. I6 MEDIUM: a fourth existing test depends on expired items, so the statement of pass 4 that no other test changes was wrong
- 2026-12-28 — Q20 answered A by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/483#issuecomment-8146189863 for P481-5: the publisher's name is not kept, it goes with the draft. Plan, research, quickstart and T002 changed
- 2026-12-28 — Q21 answered A by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/483#issuecomment-8146189863 for P481-5: one rule for expired items in T001 replaces the list of tests
- 2026-12-28 — scope compared on resume: issue, spec and impacts unchanged; plan and tasks changed only by Q20 and Q21, so tasks, analyze and approval were reset
- 2026-12-28 — analyze pass 6 at 685622a, the one check the maintainer asked for: no findings. T001 now also runs the tests of the frozen copies, fixed before the pass
- 2026-12-28 — approved for implementation by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/483#issuecomment-8146189863, on condition that this pass finds nothing HIGH or CRITICAL: the design at 685622a, agent decisions Q5 to Q19 and the visual decision. Decided by Copilot in the maintainer's Allegro Project under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from his account as Principle XI allows, not a personal decision of his. It covers neither merging nor switching drafts on
- 2026-12-28 — deferral granted with the approval: the independent security, privacy and platform reviews move to https://github.com/PerfectThymeTech/allegro/issues/298, owner marvinbuss, who names the reviewers. Reason: nothing is switched on here. It stays off because no environment has the setting, and removing the setting undoes it. Proof: tests without the setting in T004. Until the reviews are recorded there, nobody sets CALLER_DRAFT_STORAGE
- 2026-12-28 — implementation started; main has nothing new to merge; scope unchanged against the issue, the spec and the approved design
- 2026-12-28 — T001 scope comparison: issue 481, the approved design of 685622a and the full diff agree. The diff has the partition, the async questions and their tests, and no new impact, page, resource or setting.
- 2026-12-28 — T001 evidence: its named tests give 617 passed and 1 failed. The failure is test_live_composition_leaks_no_secret_into_health_events_logs_or_errors (store_unavailable), which failed the same way before any change here. The four other suites that use the draft host give 165 passed and 1 skipped. Types and format are clean. ci.py check is NOT green: its module check reports draft_partition.py as unreachable, because the builder that uses it comes with T003. No exception was added, so the finding is expected for T001 and T002 and must be gone with T003.
- 2026-12-28 — T001 correction: the module check also runs in the hook before a commit is published, so the finding could not wait. The plain assembly of compose_live_drafts was moved from T003 into this commit, where the shared fixture uses it instead of its own copy. The module check now has no finding, no exception was added, and nothing live calls the builder. T003 still adds the authority, the guard and the audit retention. No approved text changed.
- 2026-12-28 — T002 scope comparison: issue 481, the approved design of 685622a and the diff up to 6d6ab10 agree; the task adds the lifetime, the marker repair and their documents, and no new impact.
- 2026-12-28 — T002 evidence: its named tests with test_test_copies, test_release_approval and test_apply_default_prompts give 631 passed; ci.py check passes with exit 0 on the working tree of this commit; mypy has no issues
- 2026-12-28 — T003 scope comparison: issue 481, the approved design of 685622a and the diff with T002 agree; the task adds the live guard, the authority and the builder that nothing calls yet, and no new impact
- 2026-12-28 — T003 evidence: its named tests give 11 passed for the live drafts, and the recovery, tester access and draft suites pass. One test of test_security (the actual Reflex namespace) fails for a missing frontend folder that ci.py quick creates; it is checked again at the end. ci.py check passes with exit 0
- 2026-12-28 — T001 correction: its last commit was published as ebdec95, not as 6d6ab10 which entries above name; the content is the same
- 2026-12-28 — T004 scope comparison: issue 481, the approved design of 685622a and the full diff with T001 to T003 agree; the task adds the setting, its wiring in the live composition, the Terraform switch that no environment sets, and the documents, and no new impact
- 2026-12-28 — T004 evidence: the tests of the setting failed before the code. Now the live drafts, live settings and live composition suites give 152 passed, the settings contract 9 passed, and terraform test in a copy of the same files 90 passed. ci.py check passes with exit 0. Three tests still fail in this session: one in test_entrypoint (local mode) and one in test_security (the actual Reflex namespace) for a missing frontend folder that ci.py quick creates, and one in test_audit_privacy (live composition leaks no secret) with store_unavailable, which also failed before any change here and whose cause is not known. All three are to be checked again after ci.py quick
- 2026-12-28 — paused after T004: session time budget
- 2026-12-28 — resumed: T005
- 2026-12-28 — scope comparison before T005: issue 481, the approved design in 685622a, the full diff and main at 75a944c compared. Main switched Console v2 on in int, which the spec already names as the state that drafts need; drafts stay off there and no environment sets the switch. Requirements, impacts and evidence are unchanged, nothing reopens.
- 2026-12-28 — T005 evidence: the keyboard journey passes in both themes, and test_drafts.py with it (6 browser tests). ci.py check passes. The other quickstart files: 761 pass and 1 fails, test_audit_privacy.py on a frontend file that ci.py quick creates (.web/postcss.config.js), not on this change. The Terraform tests passed in CI on 42db4f0 and code/infra is unchanged since. The setting occurs only in container_apps.tf, variables.tf and composition.tftest.hcl
- 2026-12-28 — correction: the merge 0471e39 left conflict markers in architecture.md and test_application_settings_contract.py. Fixed in 1871a7d, 66 tests pass there
- 2026-12-28 — implementation complete: T001 to T005. Scope compared again with the issue, the approved design (spec and plan unchanged since the approval, tasks only ticked) and the full diff: nothing new, nothing reopens
- 2026-12-28 — converge pass 1 at c34e873, type full, initial comparison: all 68 keys compared (17 requirements, 18 scenarios, 7 success criteria, 6 plan decisions, 5 tasks, 9 principles, 6 test groups). Gaps: FR-004 HIGH, the live console leaves out the Quality result of a draft; FR-014 MEDIUM, three documents incomplete or contradicting; FR-015 LOW and FR-009 LOW, one test missing each. An independent read-only review found the same. Helper result: next repair, T006 to T009 appended, nothing reopened. ci.py quick was stopped at 23 percent because the code has to change
- 2026-12-28 — scope compared before the repairs: issue, spec, plan and the original tasks unchanged since the approval at 2b6b7bd; T006 to T009 only complete approved requirements. The warning before publishing is described for drafts in docs/configuration-guide.md; the enforced quality gate stays out of scope and off
- 2026-12-28 — T006 evidence: the new check in test_live_drafts.py failed first, because the review had no quality part, and passes after the fix; with test_quality_gate.py and test_live_composition.py 117 tests pass; mypy and ruff have no issues; ci.py check passes with exit 0 on the working tree with T006 to T009, before the last cut of the T009 test, for which ruff ran again
- 2026-12-28 — T007 evidence: the three documents corrected; the search for other wording that limits drafts to the disposable host finds none; ci.py check passes with exit 0
- 2026-12-28 — T008 evidence: test_the_default_prompts_command_publishes_once_and_keeps_a_draft passes, and all 35 tests of its file
- 2026-12-28 — T009 evidence: test_a_tester_uses_the_pages_without_getting_a_draft passes, and all 15 tests of its file. Test Lab and single cases need the editor role with and without drafts, so the test covers Quality, the page list and the refused draft requests
- 2026-12-28 — implementation complete again: T006 to T009. Compared with the issue, the approved spec and plan and the full diff: nothing new
- 2026-12-28 — deviation from the plan, wording only: its risk row on the draft guard names a test of a tester in Test Lab. The console gives a Test Lab session only to a person with the tester and the editor role, with and without drafts, so the test covers the page list, Quality and the refused draft requests. FR-009 and T009 are met; quickstart and research are corrected and the approved plan stays unchanged
