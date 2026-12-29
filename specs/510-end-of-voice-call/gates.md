---
feature: 510-end-of-voice-call
issue: 510
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 1
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 1
converge_gap_passes: 1
updated: 2026-12-29
---

# Gate ledger: 510-end-of-voice-call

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

- 2026-12-29 — clarify round 1: 3 question(s) posted
- 2026-12-29 — resumed: scope reassessed before the answers. Issue 510 and the cited requirements of 363 are unchanged, main at 0d3a1a0 is merged, and the diff holds only feature artifacts
- 2026-12-29 — clarify round 1 answered in https://github.com/PerfectThymeTech/allegro/pull/530#issuecomment-8171293277 (Q1: A, Q2: A, Q3: A): 3 answered, 0 deferred. Decided by Copilot in the maintainer's local Allegro Project under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from the account of marvinbuss as principle XI allows; not personal decisions of his
- 2026-12-29 — clarify passed after 1 round: decisions.py settled Q1 to Q3 and a fresh scan of the updated spec found no remaining question. Two limits follow from Q2 without a new stored field and are named as edge cases: End call through another instance, and a live version that is unknown at the end
- 2026-12-29 — requirement source corrected to FR-007 of the approved spec 363: the gate verifies one numbered requirement, not a chapter. The scope is unchanged
- 2026-12-29 — agent decision Q4 (time of the end with slow storage): the time at which the call ended, not the time at which the storage answered — the panel and the transcript then agree, and no stored field changes
- 2026-12-29 — agent decision Q5 (storage is slow before the greeting is stored): as today, the call has not begun, keeps nothing and holds its places until the start is refused after at most a minute — otherwise a refused start would leave a conversation behind
- 2026-12-29 — analyze pass 1 at 6b10c4b: every requirement, scenario and success criterion has a task and a test, the citations match the code, and no principle is violated. No finding needs a decision. The conditions of the advance approval hold: one piece of work in services/voice_conversation.py and the code that stores its parts, their tests and the documentation, without a new setting, route or stored field
- 2026-12-29 — analyze passed after 1 pass(es) at 6b10c4b
- 2026-12-29 — approved for implementation in advance for the design at 6b10c4b, including Q4 and Q5, in https://github.com/PerfectThymeTech/allegro/pull/530#issuecomment-8171293277. Decided by Copilot in the maintainer's local Allegro Project under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from the account of marvinbuss; not a personal decision of his. Merging is not covered
- 2026-12-29 — reproduction {"requirement":"specs/363-voice-callers/spec.md#FR-007","test":"code/management/tests/integration/test_voice_calls.py::test_the_first_reason_stays_the_result_while_the_last_parts_are_stored","revision":"snapshot:2acb9ecc3fa7f57fef74f001877cd26dbf4db5dc4b3c046790db641901a31006","expected":"The first reason that ends a voice call is its result, whatever happens while the last parts are stored. What was heard until the end of the call is kept in the transcript, and spec, documentation and code say so.","actual":"The result is error, cancelled and error instead of minute_limit when an error, End call or a new live version follows while the last parts are stored.","result":"fail"}
- 2026-12-29 — regression {"requirement":"specs/363-voice-callers/spec.md#FR-007","test":"code/management/tests/integration/test_voice_calls.py::test_the_first_reason_stays_the_result_while_the_last_parts_are_stored","revision":"snapshot:05269d36143964056cc4746cb3e28b374b6ae7e0ac84a7fdac9e11d695261baa","expected":"The first reason that ends a voice call is its result, whatever happens while the last parts are stored. What was heard until the end of the call is kept in the transcript, and spec, documentation and code say so.","actual":"The first reason that ends a voice call is its result, whatever happens while the last parts are stored. What was heard until the end of the call is kept in the transcript, and spec, documentation and code say so.","result":"pass"}
- 2026-12-29 — scope compared with the issue, the approved design and the full diff after main with 517 was merged: unchanged, no gate reopened; two small fixes in the approved files, nothing plays after the end and a run still says not stored
- 2026-12-29 — paused after T002 and the merge of main: session time budget; check and the six named test files pass; open: quick, a new regression line, converge pass 1
- 2026-12-29 — regression {"requirement":"specs/363-voice-callers/spec.md#FR-007","test":"code/management/tests/integration/test_voice_calls.py::test_the_first_reason_stays_the_result_while_the_last_parts_are_stored","revision":"snapshot:102763166756082a78ba1dbbb2e2b46add84f0e610c4a4bc73b9415b65b52acb","expected":"The first reason that ends a voice call is its result, whatever happens while the last parts are stored. What was heard until the end of the call is kept in the transcript, and spec, documentation and code say so.","actual":"The first reason that ends a voice call is its result, whatever happens while the last parts are stored. What was heard until the end of the call is kept in the transcript, and spec, documentation and code say so.","result":"pass"}
- 2026-12-29 — paused after new regression evidence: session time budget; open: quick in full and converge pass 1
- 2026-12-29 — paused after new regression evidence: session time budget; the merge of 517 changed the test file, so the red run needs a new record with the merged test file on the code without the fix, then the green run; do this after the last merge of main; open after it: quick in full and converge pass 1
- 2026-12-29 — resumed: record the failing and the passing run again, then converge pass 1; asked for in https://github.com/PerfectThymeTech/allegro/pull/530#issuecomment-8172367888. main has not moved, so nothing was merged
- 2026-12-29 — scope compared on resume with issue 510, the cited requirements of 363, the approved design at 9fef33fa and the full diff including uncommitted changes: unchanged, no gate reopened
- 2026-12-29 — converge pass 1 at 9f0be089: one gap, HIGH, FR-001 and FR-003, belongs to T002. A call of a quality run that reaches its minutes in the middle of an answer ended as not stored instead of Limit of minutes, because a run stored its parts with the time that the call had left. A probe showed it on this branch and not on main. The approved design, storing the parts beside the call, now also applies in services/evaluation_runs.py; code that only lives in another file reopens no gate
- 2026-12-29 — reproduction {"requirement":"specs/363-voice-callers/spec.md#FR-007","test":"code/management/tests/integration/test_voice_calls.py::test_the_first_reason_stays_the_result_while_the_last_parts_are_stored","revision":"snapshot:86e50df963b5ba7181435365ee416fcca3cb388e7ce31611703e8ea5e6d59ae9","expected":"The first reason that ends a voice call is its result, whatever happens while the last parts are stored. What was heard until the end of the call is kept in the transcript, and spec, documentation and code say so.","actual":"The result is error, cancelled and error instead of minute_limit when an error, End call or a new live version follows while the last parts are stored.","result":"fail"}
- 2026-12-29 — regression {"requirement":"specs/363-voice-callers/spec.md#FR-007","test":"code/management/tests/integration/test_voice_calls.py::test_the_first_reason_stays_the_result_while_the_last_parts_are_stored","revision":"snapshot:98c8f6ee2bd7623fb091f6fbe681670c248cbbf7da09baaad2d23ac21fb3ce72","expected":"The first reason that ends a voice call is its result, whatever happens while the last parts are stored. What was heard until the end of the call is kept in the transcript, and spec, documentation and code say so.","actual":"The first reason that ends a voice call is its result, whatever happens while the last parts are stored. What was heard until the end of the call is kept in the transcript, and spec, documentation and code say so.","result":"pass"}
