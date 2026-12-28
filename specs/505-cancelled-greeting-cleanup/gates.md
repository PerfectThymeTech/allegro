---
feature: 505-cancelled-greeting-cleanup
issue: 505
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

# Gate ledger: 505-cancelled-greeting-cleanup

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

- 2026-12-28 — specify: cause reproduced in scratch tests outside the branch: a stall between the write and the read-back in begin_attempt left the model attempt open (attempted 3, settled 1) and the stop reported pending at once (3 of 3). The failed CI run fits, but its log does not name the open item
- 2026-12-28 — specify: the load test's last check then fails with 4 instead of 5 requests, because that greeting was never sent; #396 research.md, Limits that stay, records the unconfirmed attempt as a known limit
- 2026-12-28 — clarify round 1: 3 question(s) posted (P505C1)
- 2026-12-28 — clarify round 1 answered in https://github.com/PerfectThymeTech/allegro/pull/506#issuecomment-8162382153 (Q1: A, Q2: A, Q3: A): 3 answered, 0 deferred. Decided by Copilot in the maintainer's local Allegro Project under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from @marvinbuss's account; not personal decisions of his
- 2026-12-28 — clarify passed after 1 round(s); decisions.py settled Q1 to Q3 and a fresh scan found no remaining questions
- 2026-12-28 — plan created or updated: settlements of never sent requests run in own tasks, the stop repeats its end mark. A first design was dropped because a stop with an unreachable record took 19.3 instead of 10.0 s (research.md)
- 2026-12-28 — tasks created: T001 reproduces both gaps, T002 fixes them
- 2026-12-28 — analyze pass 1 at 1b871ca: 1 finding, F1 (MEDIUM): FR-003 was checked only by a temporary change that isn't committed, although the dropped first design broke it
- 2026-12-28 — agent decision Q4 (F1, MEDIUM): the gap A test in T001 also requires that the cancel doesn't wait for the later read — this mistake then fails in CI; seen in a scratch copy to fail with the dropped design and to pass with the final one
- 2026-12-28 — analyze passed after 2 pass(es) at 5b0bc4b; waiting for approval (Q5)
- 2026-12-28 — approved for implementation (Q5: A) for the design at 5b0bc4b, including Q4, in https://github.com/PerfectThymeTech/allegro/pull/506#issuecomment-8163543904. Decided by Copilot under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from the account of marvinbuss; not a personal decision of his. Merging is not covered
- 2026-12-28 — scope reassessed before T001: issue 505, the voice endpoint documentation and the approved design at 5b0bc4b are unchanged; the diff holds only feature artifacts
- 2026-12-28 — reproduction {"requirement":"docs/conversation-endpoints.md#voice-endpoint","test":"code/backend/tests/unit/test_admission.py::test_an_attempt_whose_own_time_ends_while_it_is_recorded_is_settled","revision":"snapshot:96a854515deab8e57b42efe82206d13fcc944e2d9a5d779b95ee2d7d1c0e0923","expected":"A voice call that is stopped shortly after its greeting was cancelled reports cleanup complete once everything is closed, also when the greeting's time ended while its request was being recorded. No time limit gets longer.","actual":"The request was recorded as attempted once and settled zero times, for a model and for a tool request, so the attempt stayed open after its own time ended.","result":"fail"}
- 2026-12-28 — T001 observed before the fix: the gap B regression reports pending instead of complete in all five record variants; the unchanged load test fails the same way when the service is blocked for 0.5 seconds after the note of the first or third greeting, and passes without the block. The repository check passes
- 2026-12-28 — scope reassessed before T002 and against its diff: issue 505, the voice endpoint documentation and the approved design at 5b0bc4b are unchanged; the diff holds the three planned source files and the load test, and the tests of T001 are unchanged
- 2026-12-28 — regression {"requirement":"docs/conversation-endpoints.md#voice-endpoint","test":"code/backend/tests/unit/test_admission.py::test_an_attempt_whose_own_time_ends_while_it_is_recorded_is_settled","revision":"snapshot:1b3481086ebe090d7c95b4cf086a220bf4dffe0f1c60d1c84f39100f67873c8a","expected":"A voice call that is stopped shortly after its greeting was cancelled reports cleanup complete once everything is closed, also when the greeting's time ended while its request was being recorded. No time limit gets longer.","actual":"A voice call that is stopped shortly after its greeting was cancelled reports cleanup complete once everything is closed, also when the greeting's time ended while its request was being recorded. No time limit gets longer.","result":"pass"}
- 2026-12-28 — T002 observed with the fix: the T001 command passes (7) and so do the three named test files (492 tests, run in four parallel parts). With the 0.5 second block after the first or third greeting's note the load test passes, and on the unfixed source its new check fails because an attempt stays open. A stop with an unreachable record takes 10.0 seconds with and without the fix. The repository check passes
- 2026-12-28 — implementation complete
- 2026-12-28 — converge pass 1, observed in addition: a stop that already waits for the lock while the note is unconfirmed marks the end before the late settlement runs. A temporary voice test still ended with complete in 9 of 9 runs. A text turn whose own time ends in that same moment is a limit in research.md, found by reading only
