---
feature: 180-wcag-22-aa-check
issue: 180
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

# Gate ledger: 180-wcag-22-aa-check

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

- 2026-12-28 — scope: compared issue #180, its four scope comments and the standing instruction on #176 with the spec; new intent and interaction, so standard evidence. Cloud sessions may not decide under that instruction, so a person answers
- 2026-12-28 — agent decision (visual): keep the look; only size, distance and scroll margin change in shared parts — the issue allows nothing else, and Q1 asks about the one possible new control
- 2026-12-28 — clarify scan 1: measured the ten pages as loaded at 1440 and 320 px in the light theme; no focused control completely covered, small controls close to others only on the Studio canvas
- 2026-12-28 — clarify round 1: 5 question(s) posted
- 2026-12-28 — clarify round 1: 5 answered (Q1 A, Q2 A, Q3 A, Q4 B as an open point of #297, Q5 A), 0 deferred; source: PR #509 comment 8162999294, posted from marvinbuss's account, decided by Copilot under the standing instruction on #176
- 2026-12-28 — agent decision (visual): the row of four Move buttons sits below the name and labels and above the tabs of the inspector, with the look of the small icon buttons; Q1 sets the buttons and their place in the inspector — always visible there and no new pattern
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions. The status needs the full Git history: in a shallow clone it reports a malformed scope
- 2026-12-28 — plan created: one shared check of all pages, the covered focus under the session warning, Move buttons and the outline; a trial found that a dragged card jumps back on the next selection, which the plan corrects
- 2026-12-28 — tasks created: three tasks, one per pushed change
