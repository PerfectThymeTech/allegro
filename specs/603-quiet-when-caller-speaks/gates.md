---
feature: 603-quiet-when-caller-speaks
issue: 603
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 2
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-30
---

# Gate ledger: 603-quiet-when-caller-speaks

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

- 2026-12-30 — agent decision (visual): nothing visible changes and the status words of issue 585 stay — the feature changes only the volume
- 2026-12-30 — clarify round 1: 4 question(s) posted
- 2026-12-30 — clarify round 1: the reply of marvinbuss (Q1 A, Q2 B, Q3 A, Q4 A) names no presentation ID, so the reconciliation returned all four as reply issues and nothing was applied; presentation P603-1 is unchanged and waits for a confirmation with its ID (https://github.com/PerfectThymeTech/allegro/pull/611#issuecomment-8216207275)
- 2026-12-30 — plan input from the same comment, kept for the plan: a ramp of a few hundredths of a second down and a slower smooth one up, without a click; the level and the times as named constants in one place; the maintainer tests with real loudspeakers after the next deployment to int, which does not block the merge; pull request 607 stays untouched; after the clarification go on with plan, tasks and analysis, then wait for the approval
- 2026-12-30 — clarify round 1: marvinbuss confirmed Q1 A, Q2 B, Q3 A and Q4 A with presentation P603-1, and the notes for the plan still apply; the reconciliation settled all four, so FR-002, FR-004, FR-005 and FR-006 in the spec change and the later gates stay pending (https://github.com/PerfectThymeTech/allegro/pull/611#issuecomment-8216362861)
- 2026-12-30 — clarify round 1: 4 answered, 0 deferred
- 2026-12-30 — agent decision Q5: after the limit of 5 seconds the volume stays full until the caller has been quiet for 0.6 seconds — a steady noise would otherwise make it go down and up all the time
- 2026-12-30 — agent decision Q6: Allegro counts as stopped after 0.6 seconds without sound — the status Speaking of issue 585 uses the same time, and shorter pauses between sentences are common
- 2026-12-30 — agent decision Q7: existing tests keep their expectations, only the stand-in for the browser sound learns a smooth change of the volume — it offers no such function today and would end the made-up call
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — plan created with the notes of the maintainer: quick ramp down without a click, slower one up, all numbers in one place, loudspeaker test after the deployment to int
- 2026-12-30 — tasks created: T001 lowers and raises the volume, T002 covers muting
- 2026-12-30 — analyze pass 1: 2 findings, U1 MEDIUM (no rule and test for a handover while the volume is lower) and I1 LOW (the quickstart left out the replay test)
- 2026-12-30 — agent decision Q8 (U1, I1): a handover that drops the waiting sound counts as the end of the answer, so the next agent starts at full volume, and the quickstart names the replay test — the spec says a handover stays as today
- 2026-12-30 — plan and tasks updated for Q8
- 2026-12-30 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-30 — approval requested as Q9 in round 2
- 2026-12-30 — approved for implementation by @marvinbuss
- 2026-12-30 — source of the approval: https://github.com/PerfectThymeTech/allegro/pull/611#issuecomment-8216690493, for the plan and the tasks at commit 6c0f0162 with the agent decisions Q5 to Q8; Project checks is recorded as pending with its run at the end of converge, and the pull request stays a draft
- 2026-12-30 — scope compared before T001: issue 603, the approved design and the branch match, main has nothing new, only feature artifacts changed so far
- 2026-12-30 — scope comparison before T001 on resume: the issue, the approved spec, plan and tasks and the diff against main are unchanged; T001 stays within them, so no gate reopens
- 2026-12-30 — T001 done: before the change the new tests failed as expected, with the volume still full after 0.2 s; afterwards the 289 tests that the task names and the quick check passed, and the new tests passed in 21 runs in a row, 6 of them while other browser tests ran
- 2026-12-30 — scope comparison before T002: the issue, the approved design and the diff against main are unchanged in scope, and T001 added only what its task names
- 2026-12-30 — T002 done: the two new mute cases failed before the change because the volume stayed at a fifth, and pass after it. The 127 named tests pass, the new test file passed 10 of 10 runs, 5 of them while another test file ran, and the quick check passes
- 2026-12-30 — scope comparison after T002: the issue and the approved design are unchanged, and the full diff against main holds only what T001 and T002 name
- 2026-12-30 — implementation complete
