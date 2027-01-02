---
feature: 735-runtime-call-capacity
issue: 735
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: pending
analyze_passes: 0
accepted_risks: 0
approval: pending
approved_by:
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2027-01-02
---

# Gate ledger: 735-runtime-call-capacity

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

- 2027-01-02 — agent decision (visual): one table with a row for each number of calls and one sentence below it; no diagram, because the result is only numbers
- 2027-01-02 — clarify round 1: 4 question(s) posted
- 2027-01-02 — scope recheck on resume: issue 735 is unchanged, the branch holds only the feature artifacts, and the answers keep the recorded impacts; nothing was approved before
- 2027-01-02 — clarify round 1: 4 answered, 0 deferred
- 2027-01-02 — agent decision Q5 (FR-004, added time): count only the time in which no model was working for the call, including the wait for the database — a trial showed that a deliberate wait for the voice would otherwise look like slowness of the runtime
- 2027-01-02 — agent decision Q6 (FR-004, late sound): from the moment a piece is due until it arrives, for each direction — a piece that waits for permission to be sent is late for the listener too
- 2027-01-02 — trial outside the repository: the real runtime as its own program held five calls with half a processor and 1 GB; it is feasible without a new dependency
- 2027-01-02 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2027-01-02 — plan created or updated
- 2027-01-02 — tasks created or updated
