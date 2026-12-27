---
feature: 158-save-test-cases
issue: 158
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
updated: 2026-12-27
---

# Gate ledger: 158-save-test-cases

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

- 2026-12-27 — agent decision (visual): the issue's images and one dialog read from source, turns, expectations and dataset to confirmation — it follows the order in which an editor checks a case
- 2026-12-27 — clarify round 1: 4 question(s) posted
- 2026-12-27 — correction: clarify round 1 has 3 questions (P158-C1), not 4; the question about renaming or archiving a dataset was dropped before it was published, because #130 left both out
- 2026-12-27 — resumed: clarify round 1; merged main (#443); scope compared with issue #158 and its links: unchanged since the specification, nothing approved yet
- 2026-12-27 — clarify round 1: 3 answered, 0 deferred (P158-C1 Q1: B, Q2: A, Q3: A) — decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from @marvinbuss's account, not his personal decisions: https://github.com/PerfectThymeTech/allegro/pull/451#issuecomment-8122433313
- 2026-12-27 — merged main (#436, account preferences); scope compared with issue #158, its links and the answers of round 1: unchanged
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — planned disabled increment (constitution X), not yet approved: both buttons need the v2 shell (#297) and the evaluation setting (#273), both off everywhere, so merging activates nothing. Proof: step 5 of quickstart.md. Undo: leave either unselected or revert. Deferred: the independent privacy and security review of saving test sessions, due before the evaluation setting is first switched on. Owner: @marvinbuss, who adds it to #273
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
