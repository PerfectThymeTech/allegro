---
feature: 690-old-ticket-blocks-start
issue: 690
awaiting: agent
clarify: passed
clarify_rounds: 0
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
updated: 2027-01-01
---

# Gate ledger: 690-old-ticket-blocks-start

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

- 2027-01-01 — clarify passed after 0 round(s): the full scan found no open choice. Issue 690 decides which tickets count, the longest time, the limit of three seconds, the checks that stay, the four ages of the test and the scope
- 2027-01-01 — plan written: the fault and the planned fix were tried in a scratch copy outside the repository. research.md has the results and what the trial did not cover
- 2027-01-01 — tasks written: two tasks, the failing tests and the fix
- 2027-01-01 — analyze pass 1: 1 finding, F1 (MEDIUM). No test covers that a ticket of another session does not count for the time limit of a connection
- 2027-01-01 — agent decision Q1 (F1, MEDIUM): add this test to T001 — removing the check of the session broke no test in the trial, and the check decides whose ticket sets the limit
- 2027-01-01 — analyze passed after 2 pass(es): no open finding, 2 tasks, all requirements covered; waiting for approval
- 2027-01-01 — approval requested in Q2 for the design at 8371783
- 2027-01-01 — approved for implementation by marvinbuss (Q2: A, design 8371783, with agent decision Q1 and the choices that the question names): https://github.com/PerfectThymeTech/allegro/pull/691#issuecomment-8280605982
- 2027-01-01 — scope compared before T001: issue 690, the approval comment, the design approved at 8371783 and the diff, which holds only the feature artifacts; unchanged. The comment adds working directions only: Project checks is recorded as pending without a run number, and the last code commit is pushed together with the record of convergence
- 2027-01-01 — reproduction {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#one-end-to-end-admission-deadline","test":"code/management/tests/contract/test_browser_tests.py::test_old_unused_ticket_never_blocks_the_next_start","revision":"snapshot:47ddec861a11451a02dd21b7bfed7aef087c5d21d9979da67f4f56bc1ded49f4","expected":"An old, unused ticket never shortens the time of another start and never refuses it. Signing in still takes at most three seconds, and each ticket still works once, only for its own user, session and request, and never after its own time is over.","actual":"At all four ages the second start is closed with code 1008. At 8.9 seconds it is closed after 0.1 seconds with test_authentication_deadline, at 9.0, 9.5 and 9.99 seconds it is refused before it opens.","result":"fail"}
- 2027-01-01 — T001 checked on the source without the fix: 10 of the 12 new cases fail for the approved cause and 132 tests pass, among them all 130 existing ones. The case of 10.5 seconds and the test with another session pass already, as the task says
- 2027-01-01 — regression {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#one-end-to-end-admission-deadline","test":"code/management/tests/contract/test_browser_tests.py::test_old_unused_ticket_never_blocks_the_next_start","revision":"snapshot:6009745beaefec390af31539f55743caa760b07d9bf350740820604f7db8df58","expected":"An old, unused ticket never shortens the time of another start and never refuses it. Signing in still takes at most three seconds, and each ticket still works once, only for its own user, session and request, and never after its own time is over.","actual":"An old, unused ticket never shortens the time of another start and never refuses it. Signing in still takes at most three seconds, and each ticket still works once, only for its own user, session and request, and never after its own time is over.","result":"pass"}
- 2027-01-01 — T002 checked: scope compared before the task with issue 690, the contract of feature 002 and the design approved at 8371783, and unchanged. All 142 tests of the file pass with the unchanged tests of T001. The 12 new cases passed 10 times alone and 10 times while the whole file ran beside them. Without the limit of three seconds, without the check of the session, or with the shortest time instead of the longest, tests fail as they should. The quick check passes
- 2027-01-01 — scope compared after the last task and before converge pass 1: issue 690, the contract of feature 002, the design approved at 8371783 and the full diff agree; only test_sessions.py and its test file changed besides this directory. No new impact, no gate reopens
- 2027-01-01 — implementation complete
- 2027-01-01 — final-reassessment {"type":"full","changes":"Compared every requirement, scenario, success criterion, plan decision, both tasks and nine principles with the full diff to main, issue 690 and the approval. No gap, scope unchanged. A ticket whose time is over no longer counts, the longest time of the others sets the limit, at most three seconds, and the ticket that is used is still held to its own time, in the signature check and again right before it is marked as used. The documents stay correct, so none changes. Run again on this commit: the 142 tests of the file and the quick check with 1712 passed and 12 skipped. The 12 new cases passed 10 times alone and 10 times beside the whole file, on the same code. The CodeQL tool skipped its analysis because the database is too large, so it proves nothing. Project checks is pending, as the maintainer directed with the approval, and has to pass before merge.","request":{"selection":{"snapshot":{"feature":"690-old-ticket-blocks-start","approval":"commit:8359e2ed2740fad2d76c10c6bcbe0b8d07c2135d","head":"commit:d4de19ede342d825f9855d69e7be3180e59dd65a","tree":"commit:98f881cd3583353985159c69181705ecc616ed26","base":"commit:ed65911556ecfe5361a11b2164bd99d8e50a1732","inputs":{"spec":"sha256:445edeee8527aadb4e2c16cb24648cf4fd5425f03d82df89cab316e8a167acf0","plan":"sha256:0a59aa2fe52848362f83ade288e21df00e6e764768a247f626e48aa8643f15a7","tasks":"sha256:d16c92f87479d4e0b4bd1e980bce8ac284c51a5d9a480378de7dea20eff3374a","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US1/AC4"],"success":["SC-001","SC-002"],"plan":["plan:one-calculation","plan:limit-for-signing-in","plan:what-stays","plan:old-ticket-refused-after-opening","plan:tests"],"tasks":["T001","T002"],"constitution":["constitution:II","constitution:III","constitution:VI","constitution:IX","constitution:X","constitution:XI","constitution:XIII","constitution:XIV","constitution:XVI"],"tests":["test:regression","test:old-beside-fresh","test:longest-time","test:other-session"]},"checks":["Project checks","ticket and connection tests","new tests repeated","quick check"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"ticket and connection tests":{"outcome":"success"},"new tests repeated":{"outcome":"success"},"quick check":{"outcome":"success"}}},"approval":"commit:8359e2ed2740fad2d76c10c6bcbe0b8d07c2135d","snapshot":"snapshot:6009745beaefec390af31539f55743caa760b07d9bf350740820604f7db8df58","pass":1}
- 2027-01-01 — converged after 1 pass(es); Project checks pending, without the number of a run as the maintainer directed
