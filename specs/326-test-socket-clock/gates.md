---
feature: 326-test-socket-clock
issue: 326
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

# Gate ledger: 326-test-socket-clock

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

- 2026-12-28 — scope: compared issue 326 with contract conversation.md L50-L54 of feature 002, which the issue doesn't mention: it says to reject backward time, so intent and security stay unknown until Q1 is answered. Probe on e0fccfc reproduced the CI failure with a 500 ms backward step
- 2026-12-28 — clarify round 1: 2 question(s) posted as P326-1
- 2026-12-28 — clarify round 1: 2 answered (Q1: A, Q2: A), 0 deferred. Source: pull/495#issuecomment-8156699438, decided by Copilot in the maintainer's local Allegro Project under the standing instruction in issue 176, not a personal decision of marvinbuss
- 2026-12-28 — scope: Q1 changes the rule of conversation.md L50-L54, so intentChanged and security are now yes. A throwaway prototype on df5d7a9 kept sessions through steps of 1 to 900 ms on either or both applications and refused 1500 ms with one log entry
- 2026-12-28 — agent decision Q3: apply the rule once per application where it reads the clock — the four checks and all other time limits then see the same time, and no check needs its own copy
- 2026-12-28 — agent decision Q4: the runtime uses the earlier of the signed admission deadline and its own start plus ten seconds — a 20 ms step on the runtime failed on this fifth comparison, and the earlier time can only shorten the limit
- 2026-12-28 — agent decision Q5: one log entry for each refused clock step, not for each refusal — cleanup would otherwise repeat it
- 2026-12-28 — agent decision Q6: small steps that add up to more than the allowed skew count as one larger step — otherwise repeated steps could hide a large one
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — agent decision Q7: small steps that add up between two readings of the same check are still refused by that check, as today; reason: keeps the existing drift bound unchanged
- 2026-12-28 — spec probe table corrected with later measurements; fresh scan after Q7 found no remaining questions
- 2026-12-28 — plan created or updated
- 2026-12-28 — tasks created or updated
- 2026-12-28 — analyze pass 1 at c6bc474: 3 finding(s) (C1 MEDIUM, I1 LOW, C2 LOW), all in tasks.md, settled as agent decisions
- 2026-12-28 — agent decision Q8 (C1, MEDIUM): scenario 4 is also tested at the existing checks — a test of the new class alone can't pass before the fix, as SC-001 wants
- 2026-12-28 — agent decision Q9 (I1, C2, LOW): T001 names the first failure of its runtime cases, and T002 cites the data model fields itself — each task then stands on its own
- 2026-12-28 — analyze pass 2 at 20dc540: 1 finding (A1 MEDIUM), the plan didn't name the track of principle X
- 2026-12-28 — agent decision Q10 (A1, MEDIUM): the plan proposes Standard, says why, and names the threats — principle X asks for the track before implementation, and the approver decides whether it is Enhanced
- 2026-12-28 — plan updated for A1; tasks, analysis and approval reset
- 2026-12-28 — tasks checked against the updated plan: no change needed
- 2026-12-28 — analyze passed after 3 pass(es); waiting for approval. Pass 3 at 5e9097c: 5 FR and 4 SC covered by 2 tasks, 0 findings, 0 accepted risks, checklist complete
- 2026-12-28 — approval of 5e9097c asked as Q11, with the track of principle X and agent decisions Q3 to Q10
- 2026-12-28 — approved for implementation at 5e9097c on the Standard track in https://github.com/PerfectThymeTech/allegro/pull/495#issuecomment-8157611773, with the agent decisions listed under Q11: decided by Copilot under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from the account of marvinbuss as principle XI allows since version 8.1.0, not a personal decision of his. No merge.
- 2026-12-28 — scope compared before T001: issue 326, the contract of feature 002 and the design at 5e9097c are unchanged; the branch has no product change, and main at dde52b5 adds no reader of test time. Scope unchanged.
- 2026-12-28 — reproduction {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#L50-L54","test":"code/e2e/tests/test_live_journey.py::test_a_small_clock_step_keeps_the_test_session","revision":"snapshot:8977ad74d05ab72f2953a173d55ea9b5ba88f85deb27f4d8168261121aead3ec","expected":"A valid ticket opens its test session although the system clock steps back slightly, and a refused connection shows its close code and reason in the test output.","actual":"All 12 cases fail. A step of 20 or 900 ms back on the management clock before the connection closes it before it is accepted, with 1008 test_permission_denied; during the session it ends with 1008 test_unavailable. On the runtime clock the session fails with upstream_unavailable before the connection and ends with 1008 unauthorized during it.","result":"fail"}
- 2026-12-28 — T001 finished: 166 tests pass in the runtime clock and admission files, and the checks pass. In the end-to-end file only the 8 cases that step the management clock still fail, as planned; T002 fixes them. Without the shorter admission deadline its new test fails with invalid_conversation_deadlines
- 2026-12-28 — scope compared before T002: issue 326, the contract of feature 002 and the design at 5e9097c are unchanged, and the runtime diff of T001 stays inside the plan. The console router was not given a clock by the composition and read its own default, so it also needs the shared one; it is one of the readers that the plan covers. Scope unchanged.
- 2026-12-28 — T002 finished: all 19 end-to-end tests of the live journey pass, 314 tests pass in the management clock, console, observability, composition and ticket files, and the checks pass. A test of the composed app proves that a larger step is refused at the ticket and logged once
- 2026-12-28 — regression {"requirement":"specs/002-multimodal-agent-management/contracts/conversation.md#L50-L54","test":"code/e2e/tests/test_live_journey.py::test_a_small_clock_step_keeps_the_test_session","revision":"snapshot:f51d62247113dddc2b990c38e777bd7c8609d5387605f0cb5605d087b724d879","expected":"A valid ticket opens its test session although the system clock steps back slightly, and a refused connection shows its close code and reason in the test output.","actual":"A valid ticket opens its test session although the system clock steps back slightly, and a refused connection shows its close code and reason in the test output.","result":"pass"}
- 2026-12-28 — scope compared after T002: issue 326, the contract of feature 002 and the design at 5e9097c are unchanged, and main at dde52b5 is merged. The full diff holds the two clocks, their wiring, the shorter admission deadline, the log entry, tests and two documents, all named in the plan. The management clock is also built when no console tests are configured, and then nobody reads it. No identity, role, grant, signature or limit changes. Scope unchanged.
- 2026-12-28 — implementation complete
