---
feature: 520-speech-model-gate-switch
issue: 520
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: in-progress
analyze_passes: 0
accepted_risks: 0
approval: pending
approved_by:
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 520-speech-model-gate-switch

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

- 2026-12-28 — agent decision (visual): no new visuals and no diagram: two optional values, no page or flow changes
- 2026-12-28 — clarify round 1: 3 question(s) posted
- 2026-12-28 — clarify round 1: 3 answered, 0 deferred (all A, @marvinbuss, https://github.com/PerfectThymeTech/allegro/pull/522#issuecomment-8167718406)
- 2026-12-28 — agent decision Q4 (FR-007): the checks refuse the gate also with the older console — it has no drafts, so it would refuse to start after the deployment
- 2026-12-28 — scope compared on resume: issue, spec and diff to main match; the answers settle FR-005, FR-007 and FR-008 and add no impact
- 2026-12-28 — clarify scan 2: nothing left to ask
- 2026-12-28 — plan created or updated
- 2026-12-28 — tasks created or updated
- 2026-12-28 — plan updated before analysis: names the two deferred reviews and their owner; tasks updated: full field names and two more documents
