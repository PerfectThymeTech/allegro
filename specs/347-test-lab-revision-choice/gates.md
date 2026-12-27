---
feature: 347-test-lab-revision-choice
issue: 347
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

# Gate ledger: 347-test-lab-revision-choice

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

- 2026-12-27 — agent decision (visual): the issue's header image without the buttons of 158 and 160, Revision like Voice, list with own draft, live, then earlier — it is the image the issue supplies and matches 142
- 2026-12-27 — clarify round 1: 4 question(s) posted as P347-1
- 2026-12-27 — scope compared on resume: issue 347 text unchanged; the four answers settle open points and add none. No product code exists. main has nothing new to merge
- 2026-12-27 — clarify round 1: 4 answered, 0 deferred. P347-1 Q1-Q4: A, decided by Copilot under @marvinbuss's standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from his account (https://github.com/PerfectThymeTech/allegro/pull/419#issuecomment-8109674654); not a personal decision by him
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — plan done: permit names id and fingerprint, server-made copies, one new runtime read endpoint; reviews proposed for deferral to #299 and #298
- 2026-12-27 — tasks created or updated
