---
feature: 126-evaluation-runs
issue: 126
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
converge_passes: 1
converge_gap_passes: 1
review_rounds: 0
updated: 2026-12-26
---

# Gate ledger: 126-evaluation-runs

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

- 2026-12-26 — specified from issue #126; scope compared with the issue, #119, #118 and PR #182 at f5f116c
- 2026-12-26 — clarify round 1: 5 question(s) posted as P126-1
- 2026-12-26 — clarify round 1: Q1-Q5 decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/pull/359#issuecomment-8085955440), 0 deferred; no person answered them one by one
- 2026-12-26 — agent decision Q6: an unreachable runtime counts as full — no conversation has started
- 2026-12-26 — agent decision Q7: check the revision again before an item counts as finished — every finished item belongs to the recorded revision
- 2026-12-26 — agent decision Q8: one audit record for the start and one for the end of a run — one rule for every run
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan and tasks written: high-risk evidence, 6 tasks in 3 phases; phase 3 waits for #182
- 2026-12-26 — analyze pass 1: F1-F5 and F7-F9 (MEDIUM or LOW), F6 (LOW); no CRITICAL or HIGH
- 2026-12-26 — agent decision Q9 (F1-F5, MEDIUM): correct references, phase names, permits and the diagram in plan, tasks and quickstart — the documents must agree; decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
- 2026-12-26 — agent decision Q10 (F6, LOW): cancelling a run that already stopped changes nothing — its running items already end; spec rescanned, no open questions; decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
- 2026-12-26 — agent decision Q11 (F7-F9, MEDIUM): check before every attempt, send nothing while the run can't be stored, and try again only on a 503 of the gateway — no turn starts after a cancel or twice; decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
- 2026-12-26 — analyze passed after 2 pass(es) at c5a2f7a, no findings left; waiting for approval
- 2026-12-26 — approval question Q12 posted as P126-2
- 2026-12-26 — approved for implementation: spec, plan and tasks at c5a2f7a, by @marvinbuss personally in answer to Q12: A (https://github.com/PerfectThymeTech/allegro/pull/359#issuecomment-8088028832); it covers neither merging nor switching anything on
- 2026-12-26 — deferred to #273 by @marvinbuss personally (https://github.com/PerfectThymeTech/allegro/pull/359#issuecomment-8088028832): the independent privacy review (starter's name and ID and the assistant's answers, no expiry yet) and the independent security review (start permits signed for automated callers); he names other reviewers later. Rationale: runs are off and store nothing in every environment, and the change can be undone. Planned proof: T006 tests that without the setting no container is opened, no task starts and the fingerprint is unchanged. Owner: @marvinbuss, activation in #273. Until both are recorded there, nobody sets CALLER_EVALUATION_STORAGE, grants access to evaluation-records or stores data there
- 2026-12-26 — Q1-Q5 confirmed by @marvinbuss as his own answers (https://github.com/PerfectThymeTech/allegro/pull/359#issuecomment-8088028832); Q6-Q11 stay decided by Copilot: he approved the design that contains them, but they weren't listed for him one by one
- 2026-12-26 — resumed: T001; main with #182 (38435e8) merged, so T005 and T006 no longer wait. Scope compared: issue #126 and the approved design at c5a2f7a are unchanged and the branch has no code yet; every evidence item stays
- 2026-12-26 — implement session: T001–T002 (Phase 1: User Story 1 — Start and read runs)
- 2026-12-26 — T001 done: scope unchanged against c5a2f7a. The new tests failed first (the store module was missing). Now 27 tests pass in test_evaluation_runs.py and test_azure_clients.py; ruff and mypy are clean
- 2026-12-26 — T002 done: scope unchanged against c5a2f7a. The new tests failed first (the service module was missing). Now 26 tests pass in test_evaluation_runs.py; ruff and mypy are clean. All management tests without the browser: 3339 pass, 11 fail because this checkout has no generated .web folder; the same 11 fail at d8b9c73, before T001
- 2026-12-26 — Correction to the T002 entry: 10 of the 11 failures come from the missing .web folder. The one in test_audit_privacy.py only reports store_unavailable; its cause isn't confirmed, but it fails the same way at d8b9c73
- 2026-12-26 — paused after T002: Phase 1 done
- 2026-12-26 — resumed: T003; main has nothing new. Scope compared: issue #126, the approved design at c5a2f7a and the full diff (T001, T002) match; only checkboxes and ledger entries changed since the approval, so no gate reopens and every evidence item stays. The CI run of 3cc1cd4 was cancelled while it installed packages; no test failed
- 2026-12-26 — implement session: T003–T004 (Phase 2: User Story 2 — Run the conversations, with cancel and recovery)
- 2026-12-26 — T003 done: scope unchanged against c5a2f7a. The turn function moved out of TextRelay; test_backend_connection.py passes without an edit (46 tests), and so do the other tests of the Test page; ruff and mypy are clean
- 2026-12-26 — T004 done: scope unchanged against c5a2f7a. The new tests failed first (EvaluationTask was missing). Now 60 tests pass in test_evaluation_runs.py; ruff and mypy are clean. Six rules were broken on purpose, one at a time (recovery, the 60-minute floor after a restart, no second try after the first event, the 10 minutes, abandoned items, the check after the last turn) and a test failed each time. All management tests without the browser: 3373 pass; the same 11 fail as at d8b9c73
- 2026-12-26 — T004 details within the approved design: the 60 minutes without a start count from the start of the app at the earliest, so a run continues after a long outage (FR-007); a running item that no worker holds fails as interrupted after 12 minutes, which covers an old instance that stops during a deployment; an unexpected error in the task logs only its type and fails the items it left running
- 2026-12-26 — paused after T004: Phase 2 done. CodeQL finds nothing. CI hasn't tested the code yet: the runs of 3cc1cd4 and 2bb2184 were cancelled without a newer push; who or what cancelled them isn't known
- 2026-12-26 — resumed: T005; main has nothing new. Scope compared: issue #126, the approved design at c5a2f7a and the full diff (T001 to T004) match; only checkboxes, decisions already approved and ledger entries changed since the approval, so no gate reopens and every evidence item stays
- 2026-12-26 — implement session: T005–T006 (Phase 3: User Story 5 — Origin and wiring)
- 2026-12-26 — T005 done: scope unchanged against c5a2f7a and issue #126. Tests failed first because the runtime refused the unknown field and the model had none; now the task's checks pass in both apps, ruff and mypy are clean. The runtime builds the record's source from the verified permit; the default stays console_test. api/test_sessions.py only got a type annotation that mypy needs now.
- 2026-12-26 — T006 done: live.py opens evaluation-records only with the setting, composition.py builds the run service and starts and stops the background task with the app, docs/architecture.md and docs/configuration-guide.md updated. The two wiring tests failed first (container not opened, no task running) and pass now; the entrypoint test passed from the start because issue 119 already handles that setting. Task check: 81 pass and 1 fails (test_local_mode_keeps_the_existing_shell needs a generated .web folder and fails the same without this task); ci.py check passes, after a first attempt failed in backend-types with files modified while other tests ran next to it
- 2026-12-26 — T004 corrected before the implement gate closed: a stream that ends without text.completed was cut off (docs/conversation-endpoints.md), but its item ended as finished. Two new cases in test_evaluation_runs.py failed first; now such an item fails as conversation_broke (FR-004, FR-006). 62 tests pass there; ci.py check passes. No task, spec or plan text changed
- 2026-12-26 — scope reassessed for the end of implementation: issue #126, the approval at c5a2f7a and the full diff against main match. spec, plan, data-model, research, quickstart and contracts are unchanged since then and tasks.md only got its six ticks, so no gate reopens and every evidence item stays
- 2026-12-26 — implementation complete
- 2026-12-26 — converge pass 1 (full, initial) on 23742888: result unsuccessful, next=investigate. Approval 14f937a2 verified, no design drift. All 85 obligations (FR, SC, acceptance, plan, tasks, constitution, tests) were compared with the code and docs; no gap in the feature's code found. Checks, all local: backend full suite passed (1937), ci.py check passed, ci.py e2e passed (6). The management full suite failed with two tests: tests/browser/test_configuration_editor.py::test_large_graph_feedback_stays_fast and tests/browser/test_studio.py::test_editing_with_the_keyboard_only
- 2026-12-26 — investigation of the two failures: both pass when run on their own on 23742888, once without and once with artificial CPU load, and all 3395 management tests outside tests/browser pass in a separate run. The failing run shared the machine with the backend suite and a second management run. The cause isn't confirmed; the assertion texts weren't captured. This feature changes no file of those pages and no browser test. No task appended, because no unmet outcome is known. Next: run the management full suite alone and first, keep its output, and compare with main if one of the two fails again
- 2026-12-26 — paused in converge after pass 1: the management full suite needs a fresh run on an idle machine (about 20 minutes), which doesn't fit in this session's time budget. Foundation CI can't replace it: its test jobs on 23742888 were cancelled without a newer push
- 2026-12-26 — resumed: converge pass 2 (full), management full suite first and alone. Scope compared: issue #126 (unchanged since the approval), the approved design at c5a2f7a and the full diff against main match; since pass 1 only this ledger changed, main has nothing new, no gate reopens and every evidence item stays
