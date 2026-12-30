---
feature: 338-allow-tool-again
issue: 338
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
updated: 2026-12-30
---

# Gate ledger: 338-allow-tool-again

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

- 2026-12-30 — clarify round 1 posted with four questions about running conversations, reading the blocks, two page texts and the security review
- 2026-12-30 — agent decision (visual): no new page element, only two sentences may go away - the display of blocks is out of scope
- 2026-12-30 — clarify round 1: 4 answered, 0 deferred, see https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216364063
- 2026-12-30 — scope compared before applying the answers: the issue, the spec and the diff agree. The answers change one acceptance criterion for changed tools (Q1), add a read of the blocks (Q2) and keep the scope otherwise
- 2026-12-30 — agent decision Q5: the audit record of a lift is kept as long as that of setting a block - audit records have a reviewed retention and are never permanent
- 2026-12-30 — agent decision Q6: the audit record of a lift does not name the lifted blocks - the same as for setting a block, and naming them needs new fields for both actions
- 2026-12-30 — clarify rescan after round 1: one gap fixed (a scenario for the read of the blocks), nothing left to ask
- 2026-12-30 — clarify passed after 1 round
- 2026-12-30 — plan written with research, data model, contract, quickstart and threat analysis; the owner chose in Q4 that an independent review agent reviews the design for security before the approval, see https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216364063
- 2026-12-30 — constitution X: Enhanced track; rationale is a changed security rule, planned proof is T001 before any code change, the review by people is deferred with owner marvinbuss and issue #297, and it is due before others get access, before tools run on real data and before any other environment
- 2026-12-30 — tasks written: 3 tasks, the proof comes first
