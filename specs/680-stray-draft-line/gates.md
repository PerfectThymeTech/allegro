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
converge: converged
converge_passes: 1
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
- 2026-12-31 — scope before converge pass 1: issue 680, spec 129, the design approved at f8ed6f9f and the full diff agree; no new impact, no gate reopens
- 2026-12-31 — final-reassessment {"type":"full","changes":"Compared the complete diff to main with issue 680, the answer to Q1, the approval with Q2, all requirements, scenarios, success criteria, plan decisions, both tasks and the ten applicable principles. No gap, no new impact, scope unchanged. On this head the 104 tests of the drafts, the frame and the controls passed again. The repository check passed with 1712 passed and 12 skipped, and the docs check, the repeats and the look by hand passed earlier in this session on the same code. The search for names without a style found two more than Q1 named: allegro-voice and caller-login. Both elements carry their look inline and tests find voice cards by the first name, so under FR-005 they are no gap. The CodeQL tool skipped its analysis because the database is too large, so it proves nothing. Project checks is pending in run 5017 for this code. The push of this ledger entry replaces that run, and the new run is the proof before merge.","request":{"selection":{"snapshot":{"feature":"680-stray-draft-line","approval":"commit:b5c830d7a6dcbc4b1f6d1e23d8948da860f10ebc","head":"commit:0dc099e514aea791486fd67d950c3defe3adaaeb","tree":"commit:558e07bb6a29f862db834997326df8ad17286b21","base":"commit:7b21a5887914c6e9bc26ded04ccadb29c2196e3f","inputs":{"spec":"sha256:5ac630b56b4a4d292dc291f4e2a30d6bafae7ac5d4d22ce3a9fa0196610ca6e8","plan":"sha256:f94b707a66369bdc90f107b23456154715bafc76f6fc208c9c23d5fcf33864bb","tasks":"sha256:335ff7fab91fe88fb257aa4261974d154aee628977e03d44b4d63ea5d52812fe","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US1/AC4"],"success":["SC-001","SC-002","SC-003","SC-004"],"plan":["plan:two-texts","plan:one-rule","plan:old-console-pages","plan:tests","plan:documents"],"tasks":["T001","T002"],"constitution":["constitution:security-first","constitution:documentation","constitution:reflex-frontend","constitution:test-first","constitution:specification-before-code","constitution:humans-decide","constitution:one-issue-one-pull-request","constitution:separation-of-duties","constitution:simplicity-and-traceability","constitution:accessible-frontends"],"tests":["test:draft-state-only-in-header","test:loading-only-announced","test:shared-controls"]},"checks":["tests of drafts, frame and controls","five new cases repeated","repository check","docs check","look by hand","Project checks"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"tests of drafts, frame and controls":{"outcome":"success"},"five new cases repeated":{"outcome":"success"},"repository check":{"outcome":"success"},"docs check":{"outcome":"success"},"look by hand":{"outcome":"success"},"Project checks":{"outcome":"pending"}}},"approval":"commit:b5c830d7a6dcbc4b1f6d1e23d8948da860f10ebc","snapshot":"snapshot:074526a01f4461f65fa02abd69ce184cb25aae1faa7ca9137c1738ca72825898","pass":1}
- 2026-12-31 — converged after 1 pass(es); Project checks pending in run 5017
