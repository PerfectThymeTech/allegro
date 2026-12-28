---
feature: 160-session-to-caller
issue: 160
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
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
updated: 2026-12-28
---

# Gate ledger: 160-session-to-caller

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

- 2026-12-28 — agent decision (visual): the button directly after Save to dataset, waiting and errors beside it, and the notice above the filled form — follows the image of the issue and reuses v2 components
- 2026-12-28 — clarify round 1: 2 question(s) posted
- 2026-12-28 — clarify round 1: 2 answered (Q1: A, Q2: A), 0 deferred, and one correction to the issue (judges as for every new caller) — https://github.com/PerfectThymeTech/allegro/pull/474#issuecomment-8136920823 from @marvinbuss's account; decided by Copilot under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685 (Principle XI), not personal decisions of the maintainer
- 2026-12-28 — agent decision Q3 (clarify, LOW): Keep editing on the callers page drops the filled text — no hidden copy of a conversation waits there, and it hardly happens because leaving that page already asks about unsaved changes
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — plan created: a second runtime path beside caller-turn, OwnSessions of #372 for owner and channel, one 30-second limit, and a one-time hand-over to the callers form
