---
feature: 396-greeting-first-request
issue: 396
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
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 396-greeting-first-request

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

- 2026-12-28 — source verification: line 42 of specs/006-modality-aware-agents/contracts/voice-live.md at d05196320ad3eed809f2f93272146c002f745abd says the greeting gives way to speech or a delegation; FR-004 of the same feature requires normal handling of the caller's input. Feature 006 is merged but predates the ledger, so the standard track applies
- 2026-12-28 — maintainer decisions: the comment of @marvinbuss on https://github.com/PerfectThymeTech/allegro/issues/396 settles waiting, the skipped greeting, the scope, the test table and the size
- 2026-12-28 — cause confirmed with a throwaway test outside the repository: a delegation during a held greeting request ended with work_busy after 8 ms and the failure line
- 2026-12-28 — clarify scan 1: no open question; the maintainer's comment settles the behavior. The case of a later request while the greeting's request still runs is an assumption in spec.md and goes into the approval question
- 2026-12-28 — analyze pass 1 at ab6c1bfd: 1 finding. A1 (MEDIUM): the wait in _execute would also change text conversations, against FR-005 and the scope of the spec
- 2026-12-28 — agent decision Q1 (A1, MEDIUM): the wait applies only to voice sessions — the spec puts text out of scope and the maintainer limits the repair to this case
- 2026-12-28 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-28 — approval requested as Q2 for the design at c99562da
- 2026-12-28 — correction: the entries above call the points in the comment https://github.com/PerfectThymeTech/allegro/issues/396#issuecomment-8134001132 decisions of the maintainer. Copilot decided them under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685 and posted them from the account of marvinbuss. They are not personal decisions of his. spec.md, research.md and the answer to Q2 now say so; no requirement changed
- 2026-12-28 — approved for implementation as Q2 A at c99562da in https://github.com/PerfectThymeTech/allegro/pull/472#issuecomment-8134834322, with the agent decisions listed under Q2 and the correction above: decided by Copilot under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from the account of marvinbuss as principle XI allows since version 8.1.0, not a personal decision of his. No merge.
- 2026-12-28 — scope reassessed before T001: issue 396, its comment, the contract line and FR-004 of feature 006 and the design at c99562da are unchanged apart from the attribution; main at 4b49b19 is merged; the diff holds this directory only
- 2026-12-28 — reproduction {"requirement":"specs/006-modality-aware-agents/contracts/voice-live.md#L42","test":"code/backend/tests/contract/test_voice_endpoint.py::test_a_request_during_the_greeting_waits_for_its_place","revision":"snapshot:6056a2cf57027a4f191467f2d106afd1c86feabe7f7b1daf84923d9e38e2cc3c","expected":"A voice request that arrives while the greeting's request still runs waits for it within its own 30-second budget and is then answered.","actual":"The request ended at once with work_busy and the caller heard the failure line, both for a greeting that ends in time and for one that outlasts the budget; the rows for an unsent and a spoken greeting passed.","result":"fail"}
- 2026-12-28 — reproduction repeated: the table of T001 now also reads the error message that the browser gets for a failed request, so the final test ran again on the unfixed code before the fix
- 2026-12-28 — reproduction {"requirement":"specs/006-modality-aware-agents/contracts/voice-live.md#L42","test":"code/backend/tests/contract/test_voice_endpoint.py::test_a_request_during_the_greeting_waits_for_its_place","revision":"snapshot:dc52cd473503a57e30a9c7d6f95d59c34eb009b770fccf1c528b7248d13836aa","expected":"A voice request that arrives while the greeting's request still runs waits for it within its own 30-second budget and is then answered.","actual":"The request ended at once with work_busy and the caller heard the failure line, both for a greeting that ends in time and for one that outlasts the budget; the rows for an unsent and a spoken greeting passed.","result":"fail"}
- 2026-12-28 — regression {"requirement":"specs/006-modality-aware-agents/contracts/voice-live.md#L42","test":"code/backend/tests/contract/test_voice_endpoint.py::test_a_request_during_the_greeting_waits_for_its_place","revision":"snapshot:b124510d6b2088aac87d15cb479f6c5b56b79e65915b8b91cceaae7fd0234b51","expected":"A voice request that arrives while the greeting's request still runs waits for it within its own 30-second budget and is then answered.","actual":"A voice request that arrives while the greeting's request still runs waits for it within its own 30-second budget and is then answered.","result":"pass"}
- 2026-12-28 — T002: the voice contract, integration and conversation unit tests passed, 906 in all; ruff and mypy passed
- 2026-12-28 — scope reassessed with the finished T002 diff and before T003: issue, contract line and approved design are unchanged; the code change is in the text adapter and the conversation service as planned, admission and the greeting itself are untouched
- 2026-12-28 — T003: the endpoint guide and both runbooks describe the wait, and each changed sentence was read against the plan; the first draft of these three files was pushed with the T002 commit 373744c by mistake, the final wording and the tick follow in the T003 commit
- 2026-12-28 — scope reassessed before T004: unchanged; the diff holds this directory, the two backend files, the test table and the three documents of the plan
- 2026-12-28 — regression {"requirement":"specs/006-modality-aware-agents/contracts/voice-live.md#L42","test":"code/backend/tests/contract/test_voice_endpoint.py::test_a_request_during_the_greeting_waits_for_its_place","revision":"snapshot:8caf20da0fb0e4034201c7caadb868d4bf8569f022f9e87381e9aed9ad07fd29","expected":"A voice request that arrives while the greeting's request still runs waits for it within its own 30-second budget and is then answered.","actual":"A voice request that arrives while the greeting's request still runs waits for it within its own 30-second budget and is then answered.","result":"pass"}
- 2026-12-28 — T004: on 70b7cab7 the full backend tests passed (2289 passed, the table among them) and ci.py check passed (1959 passed, 9 skipped)
- 2026-12-28 — scope reassessed after the last task: issue, contract line and approved design are unchanged; the final diff holds this directory, the two backend files, the test table and the three documents of the plan
- 2026-12-28 — implementation complete
