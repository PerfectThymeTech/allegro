---
feature: 163-studio-prompt-stack
issue: 163
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 1
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-26
---

# Gate ledger: 163-studio-prompt-stack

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

- 2026-12-26 — spec created from issue #163
- 2026-12-26 — clarify round 1: 3 question(s) posted (P163-C1, spec at 44e464c)
- 2026-12-26 — resumed: clarify round 1 answers; issue #163, spec and diff compared, scope unchanged (no product code yet), standard track kept
- 2026-12-26 — clarify round 1: 3 answered, 0 deferred (P163-C1 Q1 A, Q2 A, Q3 A; decided by Copilot under the standing instruction in #176, posted from @marvinbuss's account, not his personal decisions; source PR 407 comment 8104049412)
- 2026-12-26 — agent decision Q4: mark an addition New or Changed against the loaded version — the issue allows it, and the comparison already exists for the inspector's label
- 2026-12-26 — clarify rescan: no questions left; clarify passed
- 2026-12-26 — plan created
- 2026-12-26 — tasks created
- 2026-12-26 — clarify, plan and tasks reopened before analysis: the spec did not say what happens to a text over its own limit
- 2026-12-26 — agent decision Q5: a text over its own limit stays in the draft, counts and says so — this is how editing and publishing work today, and the issue rules out new rules
- 2026-12-26 — clarify rescan: no questions left; plan, data model, research and tasks updated for Q5, with field citations and the missing test row
- 2026-12-26 — analyze pass 1 at cf36610: no findings, no size limit exceeded
- 2026-12-26 — analyze passed after 1 pass(es); waiting for approval
- 2026-12-26 — approval requested as Q6 for the design at cf36610
- 2026-12-26 — approved for implementation: Q6 A for the design at cf36610 with Q4, Q5 and the three small edits outside the tab; posted from the account of marvinbuss (PR 407 comment 8104374278) and decided by Copilot under the standing instruction in issue 176 (comment 8077649685), not his personal decision; merging and switching v2 on are not covered
- 2026-12-26 — scope compared before implementation: issue 163, approved design at cf36610 and the full diff; unchanged, standard track kept, no product code yet
- 2026-12-26 — direction in the approval comment: work through as many tasks as the session allows instead of one phase; after each task run ci.py quick, the changed test files and the Studio browser tests, and leave the whole ci.py test to CI
- 2026-12-26 — implement session: T001 to T006 as far as the time allows
- 2026-12-26 — T001 and T002 done. After each task only the quick tier, the changed test files and the Studio browser tests run, as the approval comment asks. A sentence of 27 letters sends fewer edits than letters. The text that the legacy panel shows below a pre-defined prompt is not repeated, because the header gives the reason
- 2026-12-26 — T003 to T005 done. The Studio browser run found that the wrapped bar pushed the canvas out of the window at 1024 x 768; the bar is more compact now and both page fit tests pass
- 2026-12-26 — merged main at d6fa924 (CI with two jobs, turn timing, Datasets) without conflicts
- 2026-12-26 — T006 done: the keyboard journey passes in both themes at 1440 and 360 px, quick tier 3129 passed, both Studio browser files 38 passed, ci.py check passed. The whole ci.py test is left to CI, as the approval comment asks. The tab, the preview and the bar match the images in layout and character; the bar takes two rows at 1440 with the inspector open
- 2026-12-26 — scope compared after implementation: issue 163, approved design at cf36610 and the full diff against main; unchanged. Outside the tab and the bar only the three approved small edits, the layer split in default_prompts and tests and docs
- 2026-12-26 — implementation complete
- 2026-12-26 — comparison with the code before converge pass 1 found one gap: the two buttons stood above the handover description, but Q1 A puts them below. Fixed under T003 and T004; the keyboard journey now checks the order, failed before the fix and passes after it. Both Studio browser files 38 passed
- 2026-12-26 — paused in converge after pass 0: session time budget
- 2026-12-26 — resumed: converge pass 1, after merging main at fee27db
- 2026-12-26 — scope compared on resume: issue 163, its comments, approved design at cf36610 and the full diff against main; unchanged. Constitution 8.1.0 only says when an answer counts as a person's; the recorded approval still holds
