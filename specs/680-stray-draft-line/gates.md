---
feature: 680-stray-draft-line
issue: 680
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
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-31
---

# Gate ledger: 680-stray-draft-line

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

- 2026-12-31 — agent decision (visual): nothing is added, the two stray texts go away, because the header already shows the state of the draft
- 2026-12-31 — reproduction in the browser: with a draft open the line was visible in all 18 combinations of three pages, two themes and three window widths, and the title stood 24 pixels too low; the word Loading was visible on all 5 pages checked in the new and in the old console
- 2026-12-31 — design trial, discarded: with the usual way of hiding text alone, Loading stayed visible on Dashboard and Test of the old console, because these two pages do not have that style; with the style added there, both texts were hidden everywhere and stayed available to a screen reader
- 2026-12-31 — clarify round 1: 1 question(s) posted as P680C1
- 2026-12-31 — scope comparison on resume: issue, linked spec 129, artifacts and diff compared; the answer to Q1 narrows nothing but FR-005, no application code is changed, still a repair and no other impact
- 2026-12-31 — clarify round 1: 1 answered, 0 deferred; Q1 is A, by marvinbuss in comment 8255831761 on pull request 681
- 2026-12-31 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-31 — clarify reopened: a second discarded design trial showed that SC-001 could not hold at 320 pixels, because the header itself is 20.5 pixels higher there with a draft
- 2026-12-31 — agent decision Q2: the distance from the header to the title is measured, and the higher header at 320 pixels stays as it is — the stray line does not cause it and the issue does not ask for it
- 2026-12-31 — clarify passed again: a fresh scan after agent decision Q2 found no remaining questions
- 2026-12-31 — plan created or updated
- 2026-12-31 — tasks created or updated
- 2026-12-31 — second design trial, discarded: without the repair both planned tests failed because the texts take visible space; with it both passed in both themes, the title stayed 36 pixels below the header at all three widths, and all other tests of the two browser files passed; three unit tests failed for a missing prepared frontend, the same as without the trial
- 2026-12-31 — analyze passed after 1 pass(es) with no findings; waiting for approval, asked as Q3
- 2026-12-31 — approved for implementation by marvinbuss: spec, plan and tasks at commit f8ed6f9f with agent decision Q2 and the visual decision, https://github.com/PerfectThymeTech/allegro/pull/681#issuecomment-8256348022
- 2026-12-31 — directions with the approval: record Project checks as pending with the number of its run and don't wait for it; the pull request stays a draft until converge is done
- 2026-12-31 — scope before T001: issue 680, linked spec 129, the design approved at f8ed6f9f and the diff agree; the task only adds two browser tests, so no gate reopens
- 2026-12-31 — reproduction {"requirement":"specs/129-per-user-drafts/spec.md#FR-006","test":"code/management/tests/browser/test_drafts.py::test_the_draft_state_shows_only_in_the_header","revision":"snapshot:e887594dc83ffea8444278fb873465eb7bd3315896d7f96df41a67b5bd5174a5","expected":"With an open draft, only the header shows its state; the line above the page title takes no visible space and stays available to a screen reader. The word Loading is hidden in the same way.","actual":"In the light theme and a window 1440 pixels wide, the state of the draft above the page title takes 139.6 by 17 pixels instead of at most 1 by 1.","result":"fail"}
- 2026-12-31 — T001 done: the test of the draft and the four cases for Loading, old and new console in both themes, all failed because the text is larger than 1 by 1 pixel; Loading takes 57 by 24 pixels; the quick check passed
- 2026-12-31 — scope before T002: issue 680, linked spec 129, the design approved at f8ed6f9f and the diff agree; the task gives two texts the existing hiding class and two old pages its one rule, so no gate reopens
- 2026-12-31 — regression {"requirement":"specs/129-per-user-drafts/spec.md#FR-006","test":"code/management/tests/browser/test_drafts.py::test_the_draft_state_shows_only_in_the_header","revision":"snapshot:074526a01f4461f65fa02abd69ce184cb25aae1faa7ca9137c1738ca72825898","expected":"With an open draft, only the header shows its state; the line above the page title takes no visible space and stays available to a screen reader. The word Loading is hidden in the same way.","actual":"With an open draft, only the header shows its state; the line above the page title takes no visible space and stays available to a screen reader. The word Loading is hidden in the same way.","result":"pass"}
- 2026-12-31 — T002 checked: the 104 tests of the drafts, the frame and the controls pass, the quick check and the documentation check pass, and the old class is gone from code and docs. The five new cases passed 6 times alone and 5 times beside the unit tests. By hand with an open draft, Channels, Agent Studio and Overview show nothing between header and title in both themes at 1440, 950 and 320 pixels
- 2026-12-31 — scope after T002: the full diff matches the approved design; only the two texts, their one rule, two tests and two documentation pages changed, so no gate reopens
- 2026-12-31 — implementation complete
