---
feature: 172-quality-new-failures
issue: 172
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

# Gate ledger: 172-quality-new-failures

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

- 2026-12-28 — scope: spec records the issue and the notes in its first comment, decided by Copilot under the standing instruction; read against the code of copilot/feature-console-v2-run-single-case at 0b70d1e
- 2026-12-28 — agent decision (visual): one small text label in each row of today's list, the live pass rate beside the draft's numbers, one sentence instead of labels without a live run, expected outcome and link above the conversation — the issue asks for today's list and dialog, and its image shows only the idea
- 2026-12-28 — clarify round 1: 1 question(s) posted (P172-C1)
- 2026-12-28 — resumed with the answer to Q1; scope compared: issue unchanged, branch holds only this feature's artifacts, main at fb88d14 without #471; the answer adds the choice of the target to the page, which is recorded in the spec with the same impacts
- 2026-12-28 — clarify round 1: 1 answered, 0 deferred; Q1 is A, decided by Copilot in the maintainer's local Allegro Project under his standing instruction (issue 176, comment 8077649685) and posted by his account in pull request 475, comment 8137325301; Principle XI 8.1.0 counts it, and it isn't a personal decision of his
- 2026-12-28 — agent decision Q2: the sentence about the comparison shows only when a conversation failed, because it belongs to the list of failures
- 2026-12-28 — agent decision Q3: while a run goes on there is no choice, as in the dialog of Run this case
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — plan created: standard, no contract and no diagram; written against main at fb88d14 and pull request 471 at 0b70d1e
