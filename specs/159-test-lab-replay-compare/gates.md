---
feature: 159-test-lab-replay-compare
issue: 159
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
updated: 2026-12-27
---

# Gate ledger: 159-test-lab-replay-compare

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

- 2026-12-27 — specification created from issue #159
- 2026-12-27 — agent decision (visual): buttons at the end of the Trace tab, comparison in place of the conversation, original left and replay right, one below the other when narrow — the issue's image shows the buttons there, and two columns need the wide card
- 2026-12-27 — clarify round 1: 2 question(s) posted (presentation P159-1)
- 2026-12-27 — resumed: clarify round 1 answers. Scope compared: issue #159, its linked decisions, the spec and the full diff are unchanged since the round was posted (feature artifacts only, no product code), so nothing is reopened
- 2026-12-27 — clarify round 1: 2 answered, 0 deferred. P159-1 Q1-Q2: A, decided by Copilot under @marvinbuss's standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from his account (https://github.com/PerfectThymeTech/allegro/pull/447#issuecomment-8119564256); not a personal decision by him. The same comment confirms the points under Good to know and gives directions for the plan
- 2026-12-27 — agent decision Q3 (clarify, FR-010): New session, Revision and Voice are off with a reason while a comparison is shown — they would end or replace the session behind it
- 2026-12-27 — agent decision Q4 (clarify, FR-009): a caller turn above 4 KiB isn't sent, its place says so, and the replay goes on — several spoken parts can exceed the existing message limit
- 2026-12-27 — agent decision Q5 (clarify, FR-008): agents and tools are compared only when the steps of both turns are complete, otherwise the turn says so; a voice answer without an agent counts as no agent — incomplete steps would mark differences that don't exist
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — plan written: replay as a second text test in the page, one pairing function, no runtime change; Enhanced (X), privacy and page owner reviews due or deferred with the approval
- 2026-12-27 — analyze pass 1: 3 findings (F1, F2, F3; all LOW), no CRITICAL or HIGH
- 2026-12-27 — agent decision Q6 (F1, LOW): the three tasks form one phase for US1 and US2 — both stories share the replay, and the size check needs a phase
- 2026-12-27 — agent decision Q7 (F2, LOW): the turn that was waiting at Stop says that it was stopped, later turns say Not replayed — it was reached, so FR-009 doesn't cover it
- 2026-12-27 — agent decision Q8 (F3, LOW): T002 also traces FR-011, and T001 names the existing test that refuses a draft with an owner — no second test for the same rule
- 2026-12-27 — analyze pass 2 on 1da1631f: no findings; 3 tasks in 1 phase, within the size limits
- 2026-12-27 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-27 — approval asked as the single question Q9, with the deferral of the privacy and page owner reviews to #298
