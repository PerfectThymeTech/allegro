---
feature: 329-voice-stop-race
issue: 329
awaiting: agent
clarify: passed
clarify_rounds: 0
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
review_rounds: 0
updated: 2026-12-26
---

# Gate ledger: 329-voice-stop-race

This file records the human-gated loops for this feature. Agents update the
front matter with `.specify/extensions/agentic/scripts/python/gates.py`, and
the `SDD gates` CI check reads it before merge. Don't mark a gate as passed
on the human's behalf.

| Key | Meaning |
| --- | --- |
| `awaiting` | Who must act next: `human` (open questions), `agent`, or `none` |
| `clarify` | `passed` only when a fresh clarify scan finds **no** remaining questions |
| `analyze` | `passed` only when a fresh analyze pass reports **no** unresolved findings |
| `accepted_risks` | LOW/MEDIUM analyze findings that the human explicitly accepted (listed below) |
| `approval` | The human approved the plan and tasks for implementation |
| `converge` | `/speckit-converge` reported `Converged` |
| `converge_gap_passes` | Nonconverging passes since the last explicit answer to the converge gate, across sessions |
| `review_rounds` | Rounds of automated review triage on the pull request (decisions are in the PR's triage summary comments) |

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-26 — clarify passed after 0 round(s): the issue and the voice session contract settle every choice. A stop also wins over a goodbye that ends at the same moment, because the issue says always.
- 2026-12-26 — plan created: a cleanly finished reader (a handled stop) decides the result before the goodbye and any failure; every other order is unchanged. Scratch copy: the planned regression failed on the current code and passed with the change.
- 2026-12-26 — tasks created: T001 failing regression, T002 fix, T003 documentation, T004-T005 verification.
- 2026-12-26 — agent decision Q1 (F1, MEDIUM): add Ruff and mypy to the checks of T001 and T002 — each push then passes the static checks on its own. Analyze pass 1 at 74ea1395: no other findings.
- 2026-12-26 — analyze passed after 2 pass(es) at 3ea1b240: FR-001 to FR-003 and SC-001 to SC-003 covered by T001-T005, no unresolved findings; waiting for approval
- 2026-12-26 — planning evidence from a scratch copy, not the branch: with the trial fix the issue's test passed 50 of 50 runs with all 4 processors busy. T001, T002 and T004 must repeat this on the branch.
- 2026-12-26 — approved for implementation by @marvinbuss's account [Q2: A](https://github.com/PerfectThymeTech/allegro/pull/339#issuecomment-8081233519) at 3ea1b240: spec, plan and T001-T005, including agent decision Q1. Decided by Copilot under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) to apply recommended options; not a personal review by him. No merge.
- 2026-12-26 — scope reassessed at the resume: issue #329, the voice session contract and the design are unchanged since 3ea1b240; main was merged and the diff holds only this feature's artifacts. No gate reopens.
- 2026-12-26 — implement session: T001-T005 (phases 1 and 2). The approval comment asks for all five tasks and one converge pass, so this session goes past the usual one-phase limit.
- 2026-12-26 — reset before T001; no code was written. Once a design is approved, gates.py expects the reason 'Previously approved full design' in the plan's Evidence line, so the approved plan failed with 'missing evidence: plan', here and in the CI check run locally. Only that reason string in plan.md changed. A plan change reopens tasks, analyze and approval; the approval of 3ea1b240 no longer applies.
- 2026-12-26 — correction: the implement session logged above did not start; the evidence check stopped it before T001.
- 2026-12-26 — analyze passed after 3 pass(es) at 80e5b8d6: no findings; FR-001 to FR-003 and SC-001 to SC-003 covered by T001-T005. Against 3ea1b240 only the reason string in the plan's Evidence line differs. In a throwaway clone with placeholder edits, a fresh approval then passed every evidence check up to finished implementation. Waiting for approval (Q3).
- 2026-12-26 — approved for implementation by @marvinbuss's account [Q3: A](https://github.com/PerfectThymeTech/allegro/pull/339#issuecomment-8081694041) at 80e5b8d6: spec, plan and T001-T005, including agent decision Q1. Decided by Copilot under his [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) to apply recommended options; not a personal review by him. No merge.
- 2026-12-26 — scope reassessed at the resume: issue #329, the voice session contract and the design are unchanged since 80e5b8d6; main has nothing new and the diff holds only this feature's artifacts. No gate reopens.
- 2026-12-26 — implement session: T001-T005 (phases 1 and 2). The approval comment asks for all five tasks and one converge pass, so this session goes past the usual one-phase limit.
- 2026-12-26 — reproduction {"requirement":"specs/008-allegro-platform-hardening/contracts/voice-session.md#server-control-messages","test":"code/backend/tests/integration/test_voice_session_end.py::test_a_stop_decides_the_end_when_another_task_finishes_with_it","revision":"snapshot:74c50a6d4ebd2f26fe326dd649992cf8fe7c1df78653e6270ff5a00c4b348258","expected":"A caller who stops a voice call receives ended with code stopped, and the call is not recorded as a failure.","actual":"Both cases failed in 4 of 4 runs without the fix: with a relay failure the last message was error with upstream_unavailable, and with a finished goodbye it was ended with time_limit.","result":"fail"}
- 2026-12-26 — regression {"requirement":"specs/008-allegro-platform-hardening/contracts/voice-session.md#server-control-messages","test":"code/backend/tests/integration/test_voice_session_end.py::test_a_stop_decides_the_end_when_another_task_finishes_with_it","revision":"snapshot:ec796df8186cca7a2b52f3bb538218bccc5672e5dd47be6bd36943a28ed3a3e0","expected":"A caller who stops a voice call receives ended with code stopped, and the call is not recorded as a failure.","actual":"A caller who stops a voice call receives ended with code stopped, and the call is not recorded as a failure.","result":"pass"}
- 2026-12-26 — T002: with the fix both cases pass; tests/integration, test_voice_endpoint.py and test_voice_task_order.py give 269 passed with no existing test changed; Ruff and mypy pass.
- 2026-12-26 — T003: docs/conversation-endpoints.md states that a handled stop always gives stopped; read against the plan's result order, it promises nothing else.
- 2026-12-26 — T004: with 4 busy processors, test_remarks_fill_the_wait_and_stop_at_the_answer passed 50 of 50 runs with the fix (quickstart step 3); test_voice_wait_feedback.py is unchanged against origin/main
- 2026-12-26 — T005 stays open: the full backend tests pass (1156 passed), but ci.py check fails at Offline secret detection on spec.md line 19, as the Q3 approval expected, and stops there. Every other hook passes; run separately, the environment, Terraform structure and product name checks pass, and code/tools/tests gives 1466 passed, 9 skipped. In a throwaway tree with [#343](https://github.com/PerfectThymeTech/allegro/pull/343) merged, the secret scan passes.
- 2026-12-26 — blocked: T005 needs the scan fix of #343 on main. Converge has not started and no pass is counted: it may not compare with an open task, and it needs every check to pass. Waiting for a maintainer to merge #343; then @copilot continue merges main, finishes T005 and runs the converge pass.
- 2026-12-26 — regression {"requirement":"specs/008-allegro-platform-hardening/contracts/voice-session.md#server-control-messages","test":"code/backend/tests/integration/test_voice_session_end.py::test_a_stop_decides_the_end_when_another_task_finishes_with_it","revision":"snapshot:26c95d0ecc8776d7afd40810f3308a043540d58d855c3244d0b57deb0b7e9ed4","expected":"A caller who stops a voice call receives ended with code stopped, and the call is not recorded as a failure.","actual":"A caller who stops a voice call receives ended with code stopped, and the call is not recorded as a failure.","result":"pass"}
- 2026-12-26 — resumed: T005 and one converge pass, as asked in [this comment](https://github.com/PerfectThymeTech/allegro/pull/339#issuecomment-8083039204). Scope reassessed: issue #329, the voice session contract and the design are unchanged since 80e5b8d6 (only task ticks differ); main is merged with #343, and the diff holds the fix, its regression, one documentation sentence and this feature's artifacts. No gate reopens.
- 2026-12-26 — T005: on e1b97c94 the full backend tests pass (1156 passed), and ci.py check passes from start to end: every hook including Offline secret detection, the environment, Terraform structure and product name checks, and code/tools/tests (1467 passed, 9 skipped).
- 2026-12-26 — regression {"requirement":"specs/008-allegro-platform-hardening/contracts/voice-session.md#server-control-messages","test":"code/backend/tests/integration/test_voice_session_end.py::test_a_stop_decides_the_end_when_another_task_finishes_with_it","revision":"snapshot:d35677db804460de33a4ec4e6d45c55692bca6061015935d4ac1cf8974c9a8ee","expected":"A caller who stops a voice call receives ended with code stopped, and the call is not recorded as a failure.","actual":"A caller who stops a voice call receives ended with code stopped, and the call is not recorded as a failure.","result":"pass"}
- 2026-12-26 — implementation complete
- 2026-12-26 — converge pass 1 started: full; approval authenticated against [Q3: A](https://github.com/PerfectThymeTech/allegro/pull/339#issuecomment-8081694041) at 80e5b8d6, no design drift.
