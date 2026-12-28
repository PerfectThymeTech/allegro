---
feature: 396-greeting-first-request
issue: 396
awaiting: human
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: passed
analyze_passes: 2
accepted_risks: 0
approval: pending
approved_by:
implement: pending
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
