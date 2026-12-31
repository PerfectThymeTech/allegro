---
feature: 655-native-checks-skip
issue: 655
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 2
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 1
converge_gap_passes: 0
updated: 2026-12-31
---

# Gate ledger: 655-native-checks-skip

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

- 2026-12-30 — clarify round 1: 2 questions posted
- 2026-12-30 — resumed with the answers to round 1; issue, linked rule, artifacts and diff compared: the scope is unchanged and the answers stay inside it
- 2026-12-30 — clarify round 1: 2 answered, 0 deferred
- 2026-12-30 — agent decision Q3: the short run may take at most 7 minutes on the runner — the accepted answer to Q1 expects about 5.6 of 11.9 minutes, and runners differ
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-31 — plan created or updated
- 2026-12-31 — tasks created or updated
- 2026-12-31 — independent design review during analyze pass 1: no way for untested code to pass; three findings, all checked and right
- 2026-12-31 — analyze pass 1 of commit cb388e85: F1, F2 and F3 MEDIUM, F4 LOW; no CRITICAL or HIGH
- 2026-12-31 — spec, plan and tasks corrected for F1 to F4; clarify and all later gates reopened
- 2026-12-31 — agent decision Q4 (F1, MEDIUM): everything runs if the job that finds the changed files fails without an answer — if it fails later, Project checks is red anyway, so no further condition is needed
- 2026-12-31 — agent decision Q5 (F2, MEDIUM): a cancelled run makes the next one complete only if its commit changed files outside specs — this is how the present comparison works, and FR-003 already says so
- 2026-12-31 — agent decision Q6 (F3, MEDIUM): T004 names the test that forbids conditions on steps — otherwise the commit of T004 would be red
- 2026-12-31 — agent decision Q7 (F4, LOW): the spec states that a test without a named path is only run by the merge queue — the plan already had this limit
- 2026-12-31 — clarify: fresh scan after the corrections found no question for a person; scope, FR-001 to FR-009 and the human answers are unchanged
- 2026-12-31 — plan and tasks checked again against the corrected spec; still 5 tasks
- 2026-12-31 — analyze pass 2: no findings, also in the second look of the independent review
- 2026-12-31 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-31 — resumed with the approval; issue, its comment, linked rule, approved design and diff compared: nothing changed since the approval question
- 2026-12-31 — Q8: approved for implementation by marvinbuss, also as owner of the pipeline and its security: https://github.com/PerfectThymeTech/allegro/pull/658#issuecomment-8238868674
- 2026-12-31 — marvinbuss asked to record Project checks as pending with the number of its run, not to wait for it, and to keep the pull request a draft until converge is done
- 2026-12-31 — T001: the two new expectations fail as planned before the fix, 165 other tests pass: native is never skipped today, and Project checks rejects a skipped native on main after the queue
- 2026-12-31 — T002: scope compared, unchanged. Both expectations from T001 pass with the condition and the new rule in Project checks; 392 tests in the two test files pass, and the quick check passes with 1705 tests
- 2026-12-31 — T003: scope compared, unchanged. Five new tests failed before because the command did not exist, and pass now. The short command takes 34 seconds here; it fails with a renamed settings contract and with a whitespace error in specs. The quick check passes with 1710 tests
- 2026-12-31 — T003: one earlier quick check overlapped with the renamed contract and another heavy command, and its secret and Terraform hooks failed; the clean rerun passed, and the Terraform check alone passes with the contract renamed, so it does not read specs
- 2026-12-31 — T004: scope compared, unchanged. The new test failed before because the short step did not exist, and passes now. Six deliberately wrong conditions, for example a short run in the merge queue, each make a test fail. The quick check passes with 1711 tests; windows-validation.yml is unchanged
- 2026-12-31 — T005: scope compared, unchanged. The document check passes for 1553 documents, and no guide says any more that the native checks always run or are never skipped, except an older changelog entry about the merge queue, where it is still true
- 2026-12-31 — implementation complete
- 2026-12-31 — converge pass 1, full, first comparison: issue 655, the linked rule, the approved design and the full diff agree; scope unchanged. 45 keys compared, no gap, no open task, next is eligible
- 2026-12-31 — final-reassessment {"type":"full","changes":"All 45 obligations of the spec, plan, tasks, constitution and tests were compared with the full diff at b2544795: no gap, and nothing outside the approved scope. On this head the quick check passed with 1711 tests and 12 skipped, which includes the policy tests; the short command passed with 51 tests and the contract comparison with 8. The document check passed on the final guides. SC-001 can be seen live only after the merge. SC-002 is estimated, not measured: the last complete run on main took 11:54, and without the three long steps and with the short command it is about 5:36. Project checks is pending in run 4888 and no job had failed.","request":{"selection":{"snapshot":{"feature":"655-native-checks-skip","approval":"commit:ee1457bab72ce06b8c1cb1fa750bcbadd9235f13","head":"commit:b25447953761e6c1ed5b7cac7d8316bae5fca50e","tree":"commit:b376425d13f1903bcd5a4f56bb7c89eed4cc2767","base":"commit:d9687990f3b1a0e641c03fb837661c08a6f18bf1","inputs":{"spec":"sha256:bd4712eea34563f08ec70cd31bf1f3a3e51459ba14366b6adeaa33e6b975015f","plan":"sha256:3bccd0e7664d6d5255a5db9625b946ce1e17106c4bff5abba5f9b49e4d0cb405","tasks":"sha256:31b0d3819331d14c4c2ec532554ca61a07d16fdf38ee72551274473376ad33a4","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009"],"acceptance":["US1/AC1","US1/AC2","US2/AC1","US2/AC2","US2/AC3","US3/AC1","US3/AC2"],"success":["SC-001","SC-002","SC-003"],"plan":["plan:native-job","plan:steps","plan:check-specs","plan:results","plan:guides","plan:recovery"],"tasks":["T001","T002","T003","T004","T005"],"constitution":["constitution:II","constitution:III","constitution:IX","constitution:X","constitution:XI","constitution:XIII","constitution:XIV","constitution:XV","constitution:XVI"],"tests":["test:job-condition","test:step-conditions","test:results","test:specs-list","test:check-specs","test:windows"]},"checks":["Project checks","policy tests","quick check","check-specs","documentation check","contract comparison","SDD gates local"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"policy tests":{"outcome":"success"},"quick check":{"outcome":"success"},"check-specs":{"outcome":"success"},"documentation check":{"outcome":"success"},"contract comparison":{"outcome":"success"},"SDD gates local":{"outcome":"success"}}},"approval":"commit:ee1457bab72ce06b8c1cb1fa750bcbadd9235f13","snapshot":"snapshot:0cf351a85c8e8f5978f65ab1903486766eb86ab33de92c55e89262f8aa594f66","pass":1}
- 2026-12-31 — converged after 1 pass(es), no gaps; Project checks pending in run 4888, not waited for as the maintainer asked: https://github.com/PerfectThymeTech/allegro/actions/runs/52872096928
