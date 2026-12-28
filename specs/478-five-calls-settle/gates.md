---
feature: 478-five-calls-settle
issue: 478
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
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 478-five-calls-settle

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

- 2026-12-28 — reproduced in a scratch copy: five settlements in step in every round, four tries: one of five gives up; with only the first read in step all five succeed
- 2026-12-28 — tries needed in step for five calls: 5 for settle, fence and heartbeat; release writes twice, so with 8 one of five fails and with 10 all succeed; reserve not probed
- 2026-12-28 — failed run 52235843761: not the retry limit. The calls of that test share one event loop and its store never yields; 0 version conflicts measured. A fifth settlement 0.25 s late gives the same result (four stopped, fifth cleanup_pending in about 1 ms); 0.18 s late passes. Why it was late in CI is not proven
- 2026-12-28 — clarify round 1 published as P478C1: Q1 failed load test, Q2 number of tries
- 2026-12-28 — clarify round 1 answered in https://github.com/PerfectThymeTech/allegro/pull/479#issuecomment-8144975670 (Q1: B, Q2: A). Decided by Copilot in the maintainer's local Allegro Project under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from @marvinbuss's account; not personal decisions of his
- 2026-12-28 — measured in a scratch copy, five calls in step in every round: with 4 tries one reservation and one settlement of five fail; with 8 one release of five fails; with 9 and 10 every change succeeds
- 2026-12-28 — scope reassessed after the answers: the load test correction is added to the spec and sdd-scope; no other impact changes; nothing was approved before
- 2026-12-28 — clarify scan after round 1: no remaining questions
- 2026-12-28 — source in sdd-scope corrected: the check rejected spec 008 because that feature has no approval ledger. It now cites the merged contract of 008 (guarantees G1 and G4), which states the same requirement; the restored requirement and the standard track stay
- 2026-12-28 — plan, research, data model and quickstart written; numbers from the scratch copy
- 2026-12-28 — tasks written: T001 failing test, T002 fix, T003 load test
- 2026-12-28 — analyze pass 1: 2 LOW findings (F1: no task checks FR-002 and FR-003; F2: T002 is pushed without the repository check); no size limit exceeded
- 2026-12-28 — agent decision Q3 (F1, LOW): T002 checks that the diff shows only the constant, its comment and the five loop lines — that proves FR-002 and FR-003 without another test
- 2026-12-28 — agent decision Q4 (F2, LOW): T002 also runs the repository check before its push — otherwise a style error would show only in T003
- 2026-12-28 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-28 — approval requested as Q5 for the design at 4439f198
- 2026-12-28 — approved for implementation in https://github.com/PerfectThymeTech/allegro/pull/479#issuecomment-8146190463 (Q5: A) at 4439f198: spec, plan and T001 to T003, including agent decisions Q3 and Q4. Decided by Copilot in the maintainer's local Allegro Project under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from the account of marvinbuss; not a personal decision of his. No merge approval
- 2026-12-28 — scope reassessed before T001: issue 478, the contract of 008 and the design at 4439f198 are unchanged; main has no new commits; the diff holds only this feature directory
- 2026-12-28 — reproduction {"requirement":"specs/008-allegro-platform-hardening/contracts/test-authority.md#guarantees","test":"code/backend/tests/unit/test_admission.py::test_five_calls_in_step_each_settle_and_release","revision":"snapshot:e859f3a5cc46112fb0c5fc749743cfff693b927275adf3715a72a63f8b13347b","expected":"With five calls at a time, each call can store its change to the shared record also when all five write at the same moment, so no slot stays taken because of the other calls. The load test that failed in the merge queue waits until all five requests are settled.","actual":"One of five settlements in step ends with authority_conflict after four tries, so its request stays open.","result":"fail"}
- 2026-12-28 — T001 checked: with 8 tries the test fails at the release instead, with 9 and 10 it passes. The most a call loses is 8 writes, as the plan says. The repository check passes: 1959 passed, 9 skipped
- 2026-12-28 — reproduction {"requirement":"specs/008-allegro-platform-hardening/contracts/test-authority.md#guarantees","test":"code/backend/tests/unit/test_admission.py::test_five_calls_in_step_each_settle_and_release","revision":"snapshot:78c864c9f9c47407ac1a4e76aa7a46a791e1754cb0e8c985bf70a9c707322059","expected":"With five calls at a time, each call can store its change to the shared record also when all five write at the same moment, so no slot stays taken because of the other calls. The load test that failed in the merge queue waits until all five requests are settled.","actual":"One of five settlements in step ends with authority_conflict after four tries, so its request stays open.","result":"fail"}
- 2026-12-28 — the gate compares the whole test file of the failing and the passing run, and T002 adapts another test in that file. So the adapted test gets its own commit with a new failing run before the fix, instead of one commit with it. Both are pushed together, as planned. The approved wording stays
- 2026-12-28 — regression {"requirement":"specs/008-allegro-platform-hardening/contracts/test-authority.md#guarantees","test":"code/backend/tests/unit/test_admission.py::test_five_calls_in_step_each_settle_and_release","revision":"snapshot:81b27debc26f029d4073fb242b7c8ce77c5f62501d60d7608de835a2597debec","expected":"With five calls at a time, each call can store its change to the shared record also when all five write at the same moment, so no slot stays taken because of the other calls. The load test that failed in the merge queue waits until all five requests are settled.","actual":"With five calls at a time, each call can store its change to the shared record also when all five write at the same moment, so no slot stays taken because of the other calls. The load test that failed in the merge queue waits until all five requests are settled.","result":"pass"}
- 2026-12-28 — T002 checked: the diff of admission.py shows only the constant, its comment and the five loop lines. All 146 tests of test_admission.py and the repository check pass on this code. Scope compared with the issue and the approved design: unchanged
- 2026-12-28 — scope reassessed before T003: issue 478, the design at 4439f198 and the diff are unchanged in scope
- 2026-12-28 — regression {"requirement":"specs/008-allegro-platform-hardening/contracts/test-authority.md#guarantees","test":"code/backend/tests/unit/test_admission.py::test_five_calls_in_step_each_settle_and_release","revision":"snapshot:4d87043efbb0da6aec038915e3668cc4174c41b818a0b0f8339814837ae7cb35","expected":"With five calls at a time, each call can store its change to the shared record also when all five write at the same moment, so no slot stays taken because of the other calls. The load test that failed in the merge queue waits until all five requests are settled.","actual":"With five calls at a time, each call can store its change to the shared record also when all five write at the same moment, so no slot stays taken because of the other calls. The load test that failed in the merge queue waits until all five requests are settled.","result":"pass"}
- 2026-12-28 — T003 checked: with only hold_greeting the test fails because pending is not complete, as in the merge queue. After the change all 5 tests of the file pass, and this one passed 10 more times in a row. With one request that never settles it fails with condition_not_reached. The repository check passes
- 2026-12-28 — scope reassessed against the final diff: one constant with its comment and five loop lines, one new and one adapted unit test, one load test. Issue, contract and approved design are unchanged
- 2026-12-28 — implementation complete
- 2026-12-28 — scope reassessed before converge pass 1: issue 478, the contract of 008, the design approved at 4439f198 and the full diff to main are unchanged in scope
