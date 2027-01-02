---
feature: 722-prompt-review
issue: 722
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 4
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 3
converge_gap_passes: 2
updated: 2027-01-02
---

# Gate ledger: 722-prompt-review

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

- 2027-01-02 — agent decision (visual): cards below the prompt as the issue describes, and an applied text is marked in the field and named on its card, because colour alone is not accessible
- 2027-01-02 — clarify round 1: asked Q1 to Q3 as list P722A about a secret in the prompt, changing and undoing a suggestion, and what counts as important
- 2027-01-02 — clarify round 1: 3 answered, 0 deferred, by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/724#issuecomment-8302775144
- 2027-01-02 — scope compared on resume: issue, spec and full diff agree, no further impact
- 2027-01-02 — clarify passed after 1 round; fresh scan found no remaining questions, and the visual decision now names the label, the editable text and Undo
- 2027-01-02 — plan created or updated. Estimate: 500 new lines for the feature and 50 for the command of the fixed set, named per file
- 2027-01-02 — tasks created or updated
- 2027-01-02 — analysis started
- 2027-01-02 — analyze pass 1 on commit 85de81ff: 7 findings, F1 and F2 HIGH, F3 to F7 MEDIUM, no CRITICAL. An independent review agent without a part in the design read it against the code, and each finding was checked in the code. All hold
- 2027-01-02 — analyze F1 (HIGH), no choice in it: principle X of the constitution fixes what a deferral of the security and privacy review needs, so the plan now names every condition, the proof before the merge and the time of each review. The approval question names this
- 2027-01-02 — analyze F2 (HIGH), no choice in it: the answer of marvinbuss to Q2 says that Undo touches only its own passage and is off once the applied text was changed (https://github.com/PerfectThymeTech/allegro/pull/724#issuecomment-8302775144). The design could hit the same words elsewhere, so it now follows the applied text by its place. The approval question names this
- 2027-01-02 — agent decision Q4 (F3, MEDIUM): the secret check sees the whole field as it would be after the change — a replaced passage can join two harmless parts to a secret
- 2027-01-02 — agent decision Q5 (F4, MEDIUM): the review gets the real handover texts and whole descriptions of the other agents — FR-006 asks for what the agent really gets, and a cut could hide an overlap
- 2027-01-02 — agent decision Q6 (F5, MEDIUM): the command for the fixed set runs in the management app and asks the running runtime, one example at a time and at most ten a minute — FR-005 wants the limits of the judges shared, and a second process in the runtime would have its own places. This costs about 15 more lines
- 2027-01-02 — agent decision Q7 (F6, MEDIUM): a fault counts as found only by words in the title or the reason, and the maintainer confirms the hits — a passage can quote the fault by chance
- 2027-01-02 — agent decision Q8 (F7, MEDIUM): the contract names the real body of a refusal, as for the judges — the existing client reads it
- 2027-01-02 — plan created or updated
- 2027-01-02 — tasks created or updated
- 2027-01-02 — analyze pass 2 on commit 7baeb4f5: 4 findings, F8 HIGH, F9 to F11 MEDIUM, no CRITICAL. The independent review agent read the new version in full, and each finding was checked in the code. F1, F3, F5 and F7 are resolved
- 2027-01-02 — analyze F8, F9 and F10 are left over from F2, F4 and F6, which came back after their fixes, and F11 is about the limit of lines that marvinbuss set. So no agent decision is allowed, and a person decides
- 2027-01-02 — analyze pass 2: 4 finding(s) posted as questions Q11 to Q14, list P722B. The answers to P722A are in https://github.com/PerfectThymeTech/allegro/pull/724#issuecomment-8302775144
- 2027-01-02 — analyze round 2, list P722B: marvinbuss answered Q11: A, Q12: A, Q13: A and Q14: B in https://github.com/PerfectThymeTech/allegro/pull/724#issuecomment-8303383567. The list and its options are in questions.md of commit 51fcf02e
- 2027-01-02 — scope compared on resume: issue, spec and full diff agree. The issue asks that an applied change is highlighted; marvinbuss decided in Q14 that the card alone shows it in the first version. No further impact
- 2027-01-02 — the part of the agent decision (visual) about marking the text in the field is superseded by the answer to Q14; the cards below the prompt stay
- 2027-01-02 — analyze F8 to F11 are decided, so the spec changes (FR-014, SC-001, US2, visual decision) and every gate from clarify on is reopened. marvinbuss also allows settling MEDIUM and LOW findings of the next pass with the simplest solution, named in the approval question (https://github.com/PerfectThymeTech/allegro/pull/724#issuecomment-8303383567)
- 2027-01-02 — clarify passed again after the answers to P722B; fresh scan of the changed spec found no remaining questions
- 2027-01-02 — plan created or updated
- 2027-01-02 — tasks created or updated
- 2027-01-02 — analyze pass 3 started on the design of commit 14df77af
- 2027-01-02 — analyze pass 3 on commit 14df77af: 3 findings, F13 HIGH, F12 and F14 MEDIUM, no CRITICAL. The independent review agent read the new version in full and rates F12 as HIGH. F9, F10 and F11 are resolved, and no mark and no old limit is left
- 2027-01-02 — agent decision Q15 (F12, MEDIUM): the page judges by the text after each pause, so the same words typed again at once count as unchanged — the page gets no single edits, and in 400000 simulated edits Undo never replaced other words than the applied ones. F12 is a rest of F8; marvinbuss allows settling such findings in https://github.com/PerfectThymeTech/allegro/pull/724#issuecomment-8303383567
- 2027-01-02 — analyze F13 (HIGH), no choice in it: a passage that reaches across the place of a removed text no longer fits. The edge case about overlapping passages and FR-014 leave no other way. Without it a simulation found wrong texts after Undo, with it none in 300000 runs. The approval question names this
- 2027-01-02 — agent decision Q17 (F14, MEDIUM): Restore default counts as an edit, so the page compares after it as after typing — it changes the prompt without the edit event of the field, and Undo would use an old place
- 2027-01-02 — F12 and F13 change FR-014 and an edge case, so every gate from clarify on is reopened
- 2027-01-02 — clarify passed again after analysis pass 3; fresh scan of the changed spec found no remaining questions
- 2027-01-02 — plan created or updated
- 2027-01-02 — tasks created or updated
- 2027-01-02 — analyze pass 4 started
- 2027-01-02 — analyze pass 4 on commit 73928dd7: no findings. All artifacts read in full again, also by the independent review agent; saving was checked too and never changes the text of a prompt
- 2027-01-02 — analyze passed after 4 pass(es); waiting for approval
- 2027-01-02 — approval question Q18 posted for the design of commit 73928dd7
- 2027-01-02 — scope compared on resume: issue 722, the design of commit 73928dd7 and the full diff with main agree. Only the files of this feature differ. main has one new commit without a conflict and without a reason to merge it
- 2027-01-02 — approved for implementation by @marvinbuss: the design of commit 73928dd7 with the agent decisions Q4 to Q8, Q15 and Q17 and the correction of F13, https://github.com/PerfectThymeTech/allegro/pull/724#issuecomment-8303699961
- 2027-01-02 — terms that the approval changes: the limit is 600 new lines of product code in total instead of 560, and above it the work stops and asks. Issue 297 replaces the closed issue 273 wherever spec, plan and tasks name it. The ledger records both, and the approved files stay as they are
- 2027-01-02 — principle X, exception for an increment that is off: approved with the design, because int runs pinned images and a merge activates nothing. Before the merge the results of T002 and T005 are due. Deferred to before the first images with this feature go to int: the security and privacy review of the built code by an independent review agent, and the activation. Owner marvinbuss, tracked in issue 297
- 2027-01-02 — T001 scope compared before and after the work: issue 722, the approved design and the full diff agree, with the two terms that the approval changed
- 2027-01-02 — T001 done: its four test files pass with 71 tests. Without the product code the new unit file stopped at the missing module, so the contract cases were not seen failing one by one. In the full check every hook passed except the secret detection, which stopped because the files were edited while it ran and named no secret. Run again on the final files it passes, and so do lint, format and types of the runtime. The docs check passes
- 2027-01-02 — T001 size: 160 new product lines against an estimate of 129. With the other estimates unchanged the total would be 585 of the 600 lines allowed
- 2027-01-02 — T002 scope compared before and after the work: issue 722, the approved design and the full diff with the uncommitted changes agree, with the two terms that the approval changed
- 2027-01-02 — T002 done: its three management test files pass with 130 tests and the runtime test of the handover rules with 56. The new cases first ran when the service already existed, so they were not seen failing for the missing behavior; their first run failed only because the test built the secret detector wrongly. In the full check every hook passed except the secret detection, which stopped at a made-up value in the new test. With the marker that other tests use for such values it passes, and lint, format and 102 tests of the service and the judges pass again. The docs check passes with 177 diagrams
- 2027-01-02 — T002 size: 175 new product lines against an estimate of 108, so 335 together with T001. An untested draft of the page outside the repository has 409 lines in its two new files against an estimate of 239. With the small changes around it and the command, the total would be about 865 instead of the 600 lines allowed. Work stops before T003 and asks Q19
- 2027-01-02 — asked Q19 at the implement gate: a limit of 900 new product lines for everything approved, or a smaller scope
- 2027-01-02 — Q19 answered by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/724#issuecomment-8304259814: at most 750 new product lines, Undo without following a place, and no command for the fixed set. Apply all stays
- 2027-01-02 — scope compared on resume: issue 722, the approved design and the full diff with main agree, apart from the two changes of Q19. The issue asks that a maintainer runs the fixed set in int; marvinbuss decided that this happens by hand. No further impact. main is ahead without a conflict and without a reason to merge it
- 2027-01-02 — Q19 changes FR-014, FR-021, FR-022 and SC-001, so every gate from clarify on is reopened. Q11, Q15, Q17, the correction of F13 and the agent decisions Q6 and Q7 fall away, and issue 297 now stands in the plan
- 2027-01-02 — the changed parts were checked once by an independent agent, as marvinbuss asked. It rated one point high: the scenario for Undo still said at the same place. The rule in the comment of marvinbuss already settles this, so only the wording changed and no question was open. Three medium points fixed: SC-004 after other typing, the anchor sentence for an empty description, and failed reviews and the longest time in the check by hand
- 2027-01-02 — approval by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/724#issuecomment-8304259814: the comment approves both changes of the design and lets T003 go on without a new approval. Ask again above 750 product lines
- 2027-01-02 — T004 and T005 done: 128 tests of the four files named in T004 pass, and the 22 tests named in T005 pass. Product code has 750 new lines. The diff of infrastructure and of the configuration schema against main is empty, and existing test files only gained lines, so the merge activates nothing. The browser case for a good prompt already passed before T005, because T003 built that page; the cases for the set failed before, because the file was missing. No model has reviewed the 15 prompts yet
- 2027-01-02 — converge pass 1: compared code commit c850c664 with every requirement, scenario, criterion, plan statement, task, principle and test. One gap, MEDIUM, US1/AC1: no test runs a review through both real apps, each side is tested against a stand-in for the other. Next: repair with the new task T006. Repository check 1712 passed and 12 skipped. Scope is unchanged, T006 only adds a test
- 2027-01-02 — T006: the new case passes with both apps installed from the current code, and fails when the console calls another route. All 33 cases of the file pass. Lint, format and the documentation check pass
- 2027-01-02 — paused in converge after pass 1: session time budget. Pass 2 still has to compare everything again
- 2027-01-02 — resumed: converge pass 2
- 2027-01-02 — scope compared on resume: issue 722, the approved design in history and the full diff with main agree, and only the files of this feature differ. main has no conflict and the rules of the agents did not change, so it is not merged
- 2027-01-02 — converge pass 2: compared code commit c6d1c7a7 with every requirement, scenario, criterion, plan statement, task, principle and test. One gap, LOW, accessible use in the plan: an error of a review is announced by its own assertive alert and not by the one polite live region. FR-018 itself is met. Next: repair with the new task T007. 190 tests of the management app and 127 of the runtime for this feature pass, Project checks was still running without a failed job. Scope is unchanged
- 2027-01-02 — T007 done: with the changed test first, the error case failed in both themes because the status region stayed empty. After the change all 6 browser tests of the review pass. Product code still has 750 new lines against main. Chromium had to be prepared first, because this session runs on a new machine
- 2027-01-02 — final-reassessment {"type":"full","changes":"Pass 3 compared code commit 1833d0e8 with issue 722, the approved design and the full diff with main. Since pass 2 only T007 changed the code: an error of a review now stands in the one polite live region. Scope and design are unchanged, and no gap is left. Run freshly on this commit: the repository check with 1712 passed and 12 skipped, 33 end-to-end cases with both apps, 235 tests of the management app and 127 of the runtime for this feature, 40 browser tests of the inspector and the review, and the documentation check with 178 diagrams. Product code has 750 new lines. Infrastructure and the configuration schema are unchanged. Project checks is pending, because this commit goes out together with this record; no full run on this branch has failed so far","request":{"selection":{"snapshot":{"feature":"722-prompt-review","approval":"commit:eeabe226ab81e79e62516b7ad22d6996bb49d23a","head":"commit:1833d0e8169a853dee9df204b3e710741d8d27c8","tree":"commit:a2de4b7918a7932f7ca91f842e973cb759ab6cd2","base":"commit:1295b41f389558bf33ee2fea91284fdf7471193e","inputs":{"spec":"sha256:4983687a09b950d03d0076e8417dc74715467e61f05155e98c9fa7ec6fb0c933","plan":"sha256:0a1ba7fd421f50796ef2ded2dae5d31b63600bb45e06183d6d72913822d5bf9b","tasks":"sha256:7884a3a5a170b22128bb124dea8d005b10bb06e09c27a52074890e7af0298e5f","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010","FR-011","FR-012","FR-013","FR-014","FR-015","FR-016","FR-017","FR-018","FR-019","FR-020","FR-021","FR-022"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US1/AC4","US1/AC5","US1/AC6","US1/AC7","US1/AC8","US1/AC9","US1/AC10","US2/AC1","US2/AC2","US2/AC3","US2/AC4","US2/AC5","US2/AC6","US2/AC7","US2/AC8","US2/AC9","US3/AC1","US3/AC2","US3/AC3"],"success":["SC-001","SC-002","SC-003","SC-004","SC-005"],"plan":["plan:size","plan:flow","plan:layout","plan:reading-order","plan:accessible-use","plan:diagram","plan:rollout","plan:labeled-texts","plan:runtime-checks-passages","plan:one-request-one-clock","plan:cancel","plan:found-exactly-once","plan:offered-handovers","plan:fixed-set-by-hand","plan:secret-check-whole-field","plan:existing-edit-event"],"tasks":["T001","T002","T003","T004","T005","T006","T007"],"constitution":["constitution:I","constitution:II","constitution:III","constitution:IV","constitution:VI","constitution:VII","constitution:IX","constitution:X","constitution:XI","constitution:XIII","constitution:XIV","constitution:XVI","constitution:XVII","constitution:XVIII"],"tests":["test:runtime-review","test:judge-endpoint","test:request-and-limits","test:handovers","test:page-state","test:browser-journeys","test:fixed-set","test:both-apps"]},"checks":["Project checks","ci.py check","ci.py e2e","documentation check","management feature tests","runtime feature tests","browser tests of the inspector and the review"]},"ordinal":3,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"ci.py check":{"outcome":"success"},"ci.py e2e":{"outcome":"success"},"documentation check":{"outcome":"success"},"management feature tests":{"outcome":"success"},"runtime feature tests":{"outcome":"success"},"browser tests of the inspector and the review":{"outcome":"success"}}},"approval":"commit:eeabe226ab81e79e62516b7ad22d6996bb49d23a","snapshot":"snapshot:9166f698e78961dc62e485d0d196892b350d694a2cd68d0962a68f22101a2472","pass":3}
- 2027-01-02 — converged after 3 pass(es); every local check is green, Project checks is pending
- 2027-01-02 — size limit raised to 760 new lines of product code by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/724#issuecomment-8305697103, because the fixes from the independent security review added a few lines after convergence. The product code has 759
