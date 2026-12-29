---
feature: 356-generated-speech-variants
issue: 356
awaiting: agent
clarify: in-progress
clarify_rounds: 1
plan: pending
tasks: pending
analyze: pending
analyze_passes: 0
accepted_risks: 0
approval: pending
approved_by:
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-29
---

# Gate ledger: 356-generated-speech-variants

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

- 2026-12-29 — agent decision (visual): actions below the cases next to Add case, dialog with the count above Start, progress with Cancel in their place — follows the issue's mockup and the existing v2 components
- 2026-12-29 — clarify round 1: 5 question(s) posted
- 2026-12-29 — clarify round 1: 5 answered, 0 deferred (all Option A, https://github.com/PerfectThymeTech/allegro/pull/531#issuecomment-8171579827)
- 2026-12-29 — scope compared on resume: issue 356, the answers of P356-1 and the full diff; no new impact, no code yet
- 2026-12-29 — agent decision Q6 (FR-002): speeds are slow, normal and fast — the model takes a description, no exact rate
- 2026-12-29 — agent decision Q7 (FR-003): a case too long for one clip keeps Start off — the job would fail after a long wait
