---
feature: 349-export-events
issue: 349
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
updated: 2026-12-28
---

# Gate ledger: 349-export-events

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

- 2026-12-28 — specified from issue #349
- 2026-12-28 — agent decision (visual): button at the right of the header as in the images of #133; short confirmation for success; limit and failure stay below the header — they ask the editor to act
- 2026-12-28 — clarify round 1: 3 question(s) posted as P349-C1
- 2026-12-28 — scope reassessed on resume: issue #349 unchanged, main has no new commits, diff holds only this directory; the answers narrow FR-002, FR-004 and FR-009 and add no impact, so the high-risk evidence stays
- 2026-12-28 — clarify round 1: 3 answered, 0 deferred (P349-C1 Q1: A, Q2: A, Q3: own answer): https://github.com/PerfectThymeTech/allegro/pull/496#issuecomment-8156700242. Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss as principle XI allows since version 8.1.0, and not as a personal decision of his. If a review objects that a person must decide, its thread is left to @marvinbuss
- 2026-12-28 — disabled increment exception (constitution X), given with Q3 and to be confirmed with the approval. Rationale: conversation records are off in every environment, so there is nothing to export; the export only reads conversations and appends an audit record. Undo: revert the change. Planned proof: with records off the runtime refuses the read, so tests show that a missing record client and a refused read leave the button disabled, and that a direct request then gives no file and writes no audit record; no setting or environment file changes. Deferred reviews: (1) an independent review agent that had no part in the design reviews security and privacy before records are on in int; (2) another person reviews both before other people or real callers use an environment with records. Owner: @marvinbuss; activation issue: #287. Pull request reviews are not deferred. Decided by Copilot under the standing instruction, not by @marvinbuss personally
- 2026-12-28 — agent decision Q4: the file holds the environment name that the page shows — it is what an editor recognizes
- 2026-12-28 — agent decision Q5: each conversation line keeps the stored fields unchanged and gets one extra field with names by agent and community id — nothing stored is renamed or repeated for each handover
- 2026-12-28 — agent decision Q6: an export fails after 60 seconds and each server runs one at a time — 1,000 long conversations take about 43 MB of a 1 GiB container, and page loads keep most of the runtime's parallel reads
- 2026-12-28 — agent decision Q7: the message adds 'Some may be missing.' — Q2 asks for it but gives no words
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — plan created or updated
- 2026-12-28 — corrected the size behind agent decision Q6: a stored conversation is at most 32 KiB, so 1,000 make about 33 MB plus names, not 43 MB; the decision stays
- 2026-12-28 — tasks created or updated
