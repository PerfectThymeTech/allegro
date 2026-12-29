---
feature: 344-windows-worker-check
issue: 344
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
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-29
---

# Gate ledger: 344-windows-worker-check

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

- 2026-12-29 — scope recorded: internal repair of FR-002 of spec 271, lightweight track; issue #344 and the maintainer's comment on it are the authority
- 2026-12-29 — clarify passed after 0 round(s): issue #344 names the outcome, a wait of about five seconds, the unchanged Linux check and no retries or skips, and the maintainer's comment on it limits the change to this test and asks for one manual Windows run, so no question is open
- 2026-12-29 — plan created; planning evidence from a scratch copy, not the branch: with the check as it is today both cases of the new test fail with AssertionError, with the wait all 50 tests of test_smoke.py pass on Linux
- 2026-12-29 — tasks created: T001 failing test, T002 fix, T003 manual Windows run
- 2026-12-29 — analyze passed after 1 pass(es); waiting for approval
- 2026-12-29 — approval requested as Q1 for the design at 3159a395
- 2026-12-29 — answer to Q1 received: approved by @marvinbuss with one addition, the same check in the nested editor test (https://github.com/PerfectThymeTech/allegro/pull/541#issuecomment-8179607314); the addition goes into spec, plan, T001 and T002 before the approval is recorded, so clarify and the later gates are rescanned
- 2026-12-29 — clarify passed after a fresh scan of the changed spec: the addition is settled by the maintainer's answer and nothing else is open; plan and tasks carry it as FR-004
- 2026-12-29 — analyze passed after 2 pass(es): the second pass covers the addition and has no findings
- 2026-12-29 — approved for implementation by @marvinbuss with Q1: A (https://github.com/PerfectThymeTech/allegro/pull/541#issuecomment-8179607314); the approval covers the design at 3159a395 and the addition, written down at 95d42cfe, and he asked for no new approval of it; he starts the Windows run of T003
- 2026-12-29 — scope reassessed before T001: issue #344, FR-002 of spec 271 and the approved design are unchanged, and the diff holds only this feature's artifacts; no gate reopens
- 2026-12-29 — reproduction {"requirement":"specs/271-windows-timeout-cleanup/spec.md#FR-002","test":"code/tools/tests/test_smoke.py::test_worker_check_on_windows_waits_and_reports_a_survivor","revision":"snapshot:281d8717a6bf388e8f7a91cac7116a1e2e66d00848ff1d9d2d7480b0eb0cc520","expected":"The check of a command's worker passes on Windows when the worker was stopped, even if Windows still lists it for a moment, and fails when the worker survives.","actual":"The check failed at once with AssertionError in both cases, because it compared the state running with a zombie and never waited for the worker.","result":"fail"}
- 2026-12-29 — regression {"requirement":"specs/271-windows-timeout-cleanup/spec.md#FR-002","test":"code/tools/tests/test_smoke.py::test_worker_check_on_windows_waits_and_reports_a_survivor","revision":"snapshot:01bd9b09bea4f65a8990bdec849618125ad6c61a17ff57554ac48b4182816910","expected":"The check of a command's worker passes on Windows when the worker was stopped, even if Windows still lists it for a moment, and fails when the worker survives.","actual":"The check of a command's worker passes on Windows when the worker was stopped, even if Windows still lists it for a moment, and fails when the worker survives.","result":"pass"}
- 2026-12-29 — T002 checked on Linux: all seven cases of the T001 command, all 50 tests of test_smoke.py and the quick check pass (1677 passed, 12 skipped); the real process cases passed ten more times in a row; with the Windows branch forced, a real process that ended after half a second was accepted and one that kept running failed after five seconds; the cleanup in ci.py is unchanged. Windows itself is not proven yet, that is T003
- 2026-12-29 — T003 waits for @marvinbuss: he starts the Windows validation on this branch and reports the result (https://github.com/PerfectThymeTech/allegro/pull/541#issuecomment-8179607314); no question is open, and converge follows T003
- 2026-12-29 — T003 done: @marvinbuss started the Windows validation on 93bf3976 and reported that it passed (https://github.com/PerfectThymeTech/allegro/pull/541#issuecomment-8180244910); checked through the API: attempt 1 of https://github.com/PerfectThymeTech/allegro/actions/runs/52484782724 ran on that commit and its step Check source and tooling regressions, which runs the four cases of the worker check and the nested editor test, succeeded. The log of the job was not readable yet, so the result of the whole step is the evidence. The later steps of the run were still going; the maintainer keeps their 55-minute limit out of this pull request
- 2026-12-29 — implementation complete
- 2026-12-29 — the regression test is rerun because the merges of main changed the code around it; all seven cases of the T001 command pass
- 2026-12-29 — regression {"requirement":"specs/271-windows-timeout-cleanup/spec.md#FR-002","test":"code/tools/tests/test_smoke.py::test_worker_check_on_windows_waits_and_reports_a_survivor","revision":"snapshot:fbafb033b521c9e338b177c033cf4c0e62373f0386864211b468e60bd0876226","expected":"The check of a command's worker passes on Windows when the worker was stopped, even if Windows still lists it for a moment, and fails when the worker survives.","actual":"The check of a command's worker passes on Windows when the worker was stopped, even if Windows still lists it for a moment, and fails when the worker survives.","result":"pass"}
- 2026-12-29 — scope reassessed before converge pass 1: issue #344 with the maintainer's comment on it, FR-002 of spec 271, the design approved at 3159a395 with the addition at 95d42cfe, and the full diff against main match; the code change is two test files, ci.py is unchanged, and no gate reopens
