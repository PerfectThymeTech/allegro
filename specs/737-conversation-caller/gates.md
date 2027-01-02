---
feature: 737-conversation-caller
issue: 737
awaiting: human
clarify: passed
clarify_rounds: 1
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
updated: 2027-01-02
---

# Gate ledger: 737-conversation-caller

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

- 2027-01-02 — agent decision (visual): Calls as next to Revision in the Test Lab header, name and level in words in the bar above the thread, one line in the details; it follows the existing choices
- 2027-01-02 — clarify round 1: 4 question(s) posted
- 2027-01-02 — clarify round 1: 4 answered, 0 deferred
- 2027-01-02 — scope compared with the issue and the comment of the maintainer with the answers: same outcome, plus a stored form for 761, 730 and 738, a limit of 350 lines and an independent review before the approval
- 2027-01-02 — agent decision Q5: a later text message with another caller has no effect instead of a refusal — an older start can then never undo a level that 761 raised
- 2027-01-02 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2027-01-02 — clarify reopened: the independent review found that the spec said no name is kept while records are off, but a text conversation keeps its caller for 1 day
- 2027-01-02 — agent decision Q6: a text conversation keeps its caller as long as its messages, today 1 day, also while records are off; it can go on after a pause, and this is how stored messages work today
- 2027-01-02 — clarify passed: fresh scan of the corrected spec found no remaining questions
- 2027-01-02 — plan created or updated
- 2027-01-02 — trial counted again: 348 new and 30 removed lines of product code in 24 files, limit 350
- 2027-01-02 — independent security and privacy review of the design: 1 high, 3 medium and 4 low findings, all closed after the fixes, verdict acceptable
- 2027-01-02 — tasks created or updated
- 2027-01-02 — analyze pass 1 at b7102e89: 4 findings, F1 and F2 medium, F3 and F4 low, all settled as agent decisions
- 2027-01-02 — agent decision Q7 (F1, MEDIUM): the plan names owner, planned proof and activation checkpoint 176 for the deferred reviews, and that the feature has no switch of its own — constitution X asks for it
- 2027-01-02 — agent decision Q8 (F2, MEDIUM): both applications test the signed caller against the same data in code/contracts/permit_vector.py — they cannot import each other
- 2027-01-02 — agent decision Q9 (F3, LOW): the test of the signed start also looks at the audit record — FR-012 names it
- 2027-01-02 — agent decision Q10 (F4, LOW): the plan no longer counts the finished tasks of 729 — the number goes out of date
- 2027-01-02 — plan created or updated
- 2027-01-02 — tasks created or updated
- 2027-01-02 — analyze pass 2 at 4de20e4d: clean, 0 findings
- 2027-01-02 — analyze passed after 2 pass(es); waiting for approval
- 2027-01-02 — approval question Q11 posted for the design at 4de20e4d; the code starts only after 729 is merged
