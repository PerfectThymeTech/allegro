---
feature: 702-cancelled-voice-start
issue: 702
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

# Gate ledger: 702-cancelled-voice-start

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

- 2027-01-01 — clarify passed after 0 round(s): the full scan found no open choice. Issue 702 decides the two cases, the expected release, what stays the same and the scope. The runbook row for a failed voice start gives the limit
- 2027-01-01 — plan and tasks done: remove the special branch for the first voice attempt, two tasks. A trial outside the repository showed the fault before the change and the release by the close after it
- 2027-01-01 — analyze pass 1: 3 findings, all LOW. F1: T001 and the data model use the word unconfirmed for two things. F2: no check names where the voice endpoint tests run. F3: the plan does not say what is due before approval and before merge
- 2027-01-01 — agent decision Q1 (F1, LOW): T001 names the field of the log event — both statements are right but looked like a contradiction
- 2027-01-01 — agent decision Q2 (F2, LOW): Project checks run the voice endpoint tests — they take long and CI runs them for every code push
- 2027-01-01 — agent decision Q3 (F3, LOW): the plan names what is due before approval and before merge — the analyze rules ask for it
- 2027-01-01 — analyze passed after 2 pass(es): no open finding, 2 tasks, all requirements covered; waiting for approval
- 2027-01-01 — approval requested in Q4 for the design at 2787789b
- 2027-01-01 — approved for implementation by marvinbuss (Q4: A, design 2787789b, with the agent decisions Q1, Q2 and Q3 and the background attempt after an unknown write): https://github.com/PerfectThymeTech/allegro/pull/703#issuecomment-8292247577
- 2027-01-01 — scope compared before T001: issue 702, the runbook row, the approval comment, the design approved at 2787789b and the diff, which holds only the feature artifacts; unchanged. The comment adds one working direction: a red or cancelled Project checks of the draft means nothing before all tasks are ticked
- 2027-01-01 — reproduction {"requirement":"docs/runbooks/scaling.md#L102","test":"code/backend/tests/integration/test_live_first_attempt.py::test_a_first_attempt_that_is_stored_but_never_sent_frees_the_slot","revision":"snapshot:d6065c6b54df91425d1c74147c5df424f8aada5409bb8dc4c320b4a38863eaf4","expected":"A voice start that is cancelled, or whose call ends, right after its first attempt was stored frees its slot through the normal close instead of the sweep. The same person can start again at once.","actual":"The slot was still held 30 seconds after the start was cancelled or its call ended, in both cases; only the sweep would free it","result":"fail"}
- 2027-01-01 — scope compared before T002: issue, runbook row, design approved at 2787789b and the diff, now with the new test file; unchanged
- 2027-01-01 — regression {"requirement":"docs/runbooks/scaling.md#L102","test":"code/backend/tests/integration/test_live_first_attempt.py::test_a_first_attempt_that_is_stored_but_never_sent_frees_the_slot","revision":"snapshot:9e80c46c026236cfb6983d0af44709633ada7ca176d418666d9b83d5984752fe","expected":"A voice start that is cancelled, or whose call ends, right after its first attempt was stored frees its slot through the normal close instead of the sweep. The same person can start again at once.","actual":"A voice start that is cancelled, or whose call ends, right after its first attempt was stored frees its slot through the normal close instead of the sweep. The same person can start again at once.","result":"pass"}
- 2027-01-01 — scope compared after the last task and before converge pass 1: issue 702, the runbook row, the approval comment, the design approved at 2787789b and the full diff agree; only admission.py and the new test file changed besides this directory. No new impact, no gate reopens
- 2027-01-01 — final-reassessment {"type":"full","changes":"Compared every requirement, scenario, success criterion, plan decision, both tasks and ten principles with the full diff to main, issue 702 and the approval. No gap, scope unchanged. The first voice attempt has no path of its own any more, so a cancelled start, an ended call and an unknown write are all taken back as for every other attempt, and nothing is sent. The runbook stays correct without a change. Run again on this commit: the 4 new tests, the 221 tests that T002 names, and the quick check with 1712 passed and 12 skipped. On the same code, the new tests passed 10 times alone and 10 times while other tests and three busy processes ran. A throwaway probe outside the repository showed that a start cancelled before the write stores nothing and frees its slot. The voice endpoint tests were stopped after 5 minutes with 239 passed and none failed, so they ran only in part, and Project checks has to run them all. The CodeQL tool skipped its analysis because the database is too large, so it proves nothing. Project checks is pending and has to pass before merge.","request":{"selection":{"snapshot":{"feature":"702-cancelled-voice-start","approval":"commit:6dad742b4a5318a7ef1677e5d2630aa67a9e6516","head":"commit:f503618cab724a35b98df8db6e3b5b65af2269b2","tree":"commit:a2a8a5a29a0d5b090c62c9d716f076bea7f34d5f","base":"commit:b02a2d0bd1b2913f136bc907f47f9c5b8db7597b","inputs":{"spec":"sha256:3d5bdd866f23dc1e1aeb929943bde18bad11cb64a8b2d22ae2937b489d301c2b","plan":"sha256:daf8fb0734cb8b2b998e41251ce90df4e4e2a15e92490167a4d7498427caaac0","tasks":"sha256:780a48ea74ba57e788793a9cafec64c1ef980715f264726c8fcb9b1f5f417970","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004"],"acceptance":["US1/AC1","US1/AC2","US1/AC3"],"success":["SC-001","SC-002"],"plan":["plan:one-path","plan:nothing-is-sent","plan:what-stays","plan:docstring","plan:unknown-write","plan:tests"],"tasks":["T001","T002"],"constitution":["constitution:II","constitution:III","constitution:VI","constitution:VII","constitution:IX","constitution:X","constitution:XI","constitution:XIII","constitution:XIV","constitution:XVI"],"tests":["test:regression","test:unknown-write","test:existing-attempts","test:second-attempt","test:slot-release"]},"checks":["Project checks","new tests","new tests repeated","named tests","quick check"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"new tests":{"outcome":"success"},"new tests repeated":{"outcome":"success"},"named tests":{"outcome":"success"},"quick check":{"outcome":"success"}}},"approval":"commit:6dad742b4a5318a7ef1677e5d2630aa67a9e6516","snapshot":"snapshot:9e80c46c026236cfb6983d0af44709633ada7ca176d418666d9b83d5984752fe","pass":1}
- 2027-01-01 — converged after 1 pass(es); Project checks pending
