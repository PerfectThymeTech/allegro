---
feature: 148-overview-kpis
issue: 148
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 4
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: in-progress
converge: pending
converge_passes: 0
converge_gap_passes: 0
review_rounds: 0
updated: 2026-12-26
---

# Gate ledger: 148-overview-kpis

This file records the human-gated loops for this feature. Agents update the
front matter with `.specify/extensions/agentic/scripts/python/gates.py`, and
the `SDD gates` CI check reads it before merge. Don't mark a gate as passed
on the human's behalf.

| Key | Meaning |
| --- | --- |
| `awaiting` | Who must act next: `human` (open questions), `agent`, or `none` |
| `clarify` | `passed` only when a fresh clarify scan finds **no** remaining questions |
| `analyze` | `passed` only when a fresh analyze pass reports **no** unresolved findings |
| `accepted_risks` | LOW/MEDIUM analyze findings that the human explicitly accepted (listed below) |
| `approval` | The human approved the plan and tasks for implementation |
| `converge` | `/speckit-converge` reported `Converged` |
| `converge_gap_passes` | Nonconverging passes since the last explicit answer to the converge gate, across sessions |
| `review_rounds` | Rounds of automated review triage on the pull request (decisions are in the PR's triage summary comments) |

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-26 — clarify round 1: 4 question(s) posted as P148-1 (Q1-Q4)
- 2026-12-26 — clarify round 1: 4 answered, 0 deferred; P148-1 Q1-Q4 option A each, decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), given in https://github.com/PerfectThymeTech/allegro/pull/365#issuecomment-8088888495; not personal decisions of @marvinbuss
- 2026-12-26 — constitution X exception requested for approval: the independent security review of the new access (editors and testers see conversation counts and outcome shares) is deferred to the activation issue #297, to be done before Console v2 is switched on or any affected live operation, whichever comes first; decided by Copilot under the standing instruction in https://github.com/PerfectThymeTech/allegro/pull/365#issuecomment-8088888495, not by @marvinbuss personally; takes effect with the implementation approval
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan created or updated
- 2026-12-26 — tasks created or updated
- 2026-12-26 — analyze pass 1 at 0352699, with an independent review: 4 MEDIUM (F1-F4) and 3 LOW (F5-F7) findings, settled as agent decisions Q5-Q11; the plan changes, so tasks and analyze reopen
- 2026-12-26 — agent decision Q5 (F1, MEDIUM; the independent review rated it HIGH): read one range after the other, so the cards use at most two of the runtime's four record reads — three ranges at once would need six and healthy cards would say unavailable
- 2026-12-26 — agent decision Q6 (F2, MEDIUM): refresh at once when the page is visible again and its figures are old, and build and test the timer in T003 — the spec's edge case needs it and T002 had no test for it
- 2026-12-26 — agent decision Q7 (F3, MEDIUM): time the next refresh by the age of the kept result — a fixed timer can just miss its end and exceed the two minutes of SC-002
- 2026-12-26 — agent decision Q8 (F4, MEDIUM): give the line a short text with its lowest and highest interval for screen readers, after label, value and change — the change compares two periods and doesn't describe the course of this one
- 2026-12-26 — agent decision Q9 (F5, LOW): look for the Retry of Service health inside its section in the existing browser test — the cards add their own Retry
- 2026-12-26 — agent decision Q10 (F6, LOW): name the existing tests that prove v2 is off by default — constitution X asks for that proof before merge
- 2026-12-26 — agent decision Q11 (F7, LOW): a refused user sees the cards as unavailable without figures, and T003 cites the page state — the design did not say it
- 2026-12-26 — analyze pass 1, review findings not taken: figures of the day before for about a minute after midnight UTC follow from the issue ("Keep each result for 60 seconds") and are named in the approval question; the one-second period at exactly 00:00:00 returns the same counts as the empty one
- 2026-12-26 — analyze pass 2 at 6e2db9f, with an independent review: 1 finding (F8, MEDIUM) posted as Q8 in P148-2; F4 reappeared after agent decision Q8, so a person decides and that agent decision no longer applies
- 2026-12-26 — analyze pass 2, review point not taken: at exactly 00:00:00 the one-second period can count a conversation that starts within that second; it did start today, so the figure is true. This corrects the reason logged in pass 1 ("the same counts as the empty one")
- 2026-12-26 — resumed for the reply to P148-2: issue 148, its linked authority, the approved obligations and the full diff are unchanged in scope, main has no new commits, and no evidence is missing
- 2026-12-26 — analyze pass 2 answered: Q8 (F8) option A, the line's text says the first, last, lowest and highest interval in one short sentence, and one value when there is only one or all are the same; decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), given in https://github.com/PerfectThymeTech/allegro/pull/365#issuecomment-8089426582, posted in https://github.com/PerfectThymeTech/allegro/blob/a0ff2ef/specs/148-overview-kpis/questions.md; not a personal decision of the maintainer; replaces agent decision Q8
- 2026-12-26 — same reply: figures of the day before for up to a minute after midnight UTC are accepted, and the deferral of the independent security review to 297 is agreed; the deferral still takes effect only with the implementation approval
- 2026-12-26 — design updated for Q8 in the plan, research, display data and T001-T002; tasks rechecked
- 2026-12-26 — analyze pass 3 at 9e5d5a5, with an independent review: F8 is resolved; 3 new MEDIUM findings (F9-F11), settled as agent decisions Q12-Q14; the plan and the tasks change, so tasks and analyze reopen
- 2026-12-26 — agent decision Q12 (F9, MEDIUM; the independent review rated it HIGH): compose the reader for v2 in T001 instead of T003, and run ci.py check for every task — CI refuses a production module that nothing imports, so T001 alone would have failed
- 2026-12-26 — agent decision Q13 (F10, MEDIUM): give the browser fixture controlled aggregate answers and a fault for them in T003 — it has no conversation records, so the cards could never show figures or a recovery there
- 2026-12-26 — agent decision Q14 (F11, MEDIUM): state that records must be kept at least 14 days for the 7-day comparison, in the record runbook and the page docs — 30 and 90 days are defaults, and a shorter setting would understate earlier figures; int uses the defaults
- 2026-12-26 — design updated for Q12-Q14 in the plan, research and tasks; tasks rechecked
- 2026-12-26 — analyze passed after 4 pass(es); pass 4 at 6a5a7ce, with an independent review, has no findings; waiting for approval
- 2026-12-26 — approval question posted as Q15 for the design at 6a5a7ce; it includes agent decisions Q5-Q7 and Q9-Q14 and the deferred security review
- 2026-12-26 — approved for implementation: Q15 option A at 6a5a7ce, given in https://github.com/PerfectThymeTech/allegro/pull/365#issuecomment-8089862132; spec, plan and T001-T003, including agent decisions Q5-Q7 and Q9-Q14; decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not a personal decision of the maintainer; no merge and no activation
- 2026-12-26 — constitution X exception approved with it: the independent security review of the new access for editors and testers is deferred to 297, where it is listed, and must be finished before v2 is first switched on or used live; decided by Copilot under the same standing instruction, not a personal decision of the maintainer
- 2026-12-26 — scope compared before implementation: issue 148, the approved design and the diff are unchanged, main has no new commits; the reply asks that other uses of Interval keep refreshing or a test shows it, which fits T003
- 2026-12-26 — implement session: T001-T003 (Phase 1)
- 2026-12-26 — T001 done: 39 new cases and the management quick tests pass after the new cases failed on the missing module. The backend half of the quick check was still running at commit time; T001 changes no backend file.
- 2026-12-26 — T002 done: new display and chart cases failed first and pass now. Quick tier: backend 1541 passed, management 2877 passed. The first management run caught a font weight outside the typography tokens, fixed. ci.py check passed before that small fix; ruff and the quick tier passed after it
- 2026-12-26 — scope compared before T003: issue 148, the approved design at 6a5a7ce and the full diff agree; no new endpoint, stored data, setting or dependency; the visibility rule of Interval is an opt-in, so its Studio, Settings, Agent and Channels uses are unchanged
- 2026-12-26 — T003 code review by an independent agent: no critical, high or medium finding. Fixed one low finding, outdated figures in the hidden announcement after a silent refresh, with a unit test that failed first. One low finding is open: when a silent refresh succeeds after a failure, a keyboard user on Retry loses the focus (FR-009)
- 2026-12-26 — T003 test evidence at 50b47f4: ruff clean, 39 browser tests of Overview, Settings, Channels and Studio passed. Before that fix, on 2771dd7, ci.py check passed and CodeQL had no alerts. The full ci.py test run was started before the fix and stopped unfinished for the time budget, with no failure shown until then, so it is not counted and T003 stays open. A separate try to split the browser tests over copies of the repository failed at setup and proves nothing
- 2026-12-26 — paused after T002: session time budget. T003 is pushed but open. Next: fix the focus on Retry with a failing test first, run the full ci.py test on the final code, tick T003, then converge
- 2026-12-26 — resumed: T003, focus on Retry and the full test run
- 2026-12-26 — implement session: T003 (Phase 1). Scope compared again: issue 148, the approved design at 6a5a7ce and the full diff agree; main has nothing new; the open focus fix restores FR-009 and adds no scope
- 2026-12-26 — T003 focus fix: the browser journey first failed because the card was not focused after a refresh replaced Retry; after the fix the seven state tests and the journey in both themes pass, and focus stays on Retry while a refresh fails again
- 2026-12-26 — T003 full test run on 71a67f8, backend and management halves of ci.py test at the same time next to ci.py check: ci.py check passed. Backend 1928 passed and 1 failed, the paired latency test of conversation records, median 3.76 ms over the 3 ms limit, known as issue 369; alone it passed, 5 of 5 cases, and this branch changes no backend file. Management failed in 2 tests. The large graph timing test of Studio passed alone. The keyboard journey of the console frame failed alone too, in both themes, and was caused by this feature
- 2026-12-26 — T003 fix: the frame journey expected Refresh as the first Tab stop of the Overview content. The approved reading order puts the range in the header first, so the test now expects 1 h. Its other steps are unchanged. The 47 browser tests of the frame and the Overview pass. The management half runs again on the fixed commit before T003 is ticked
- 2026-12-26 — T003 image comparison at 1440 px in both themes and 320 px in light: range at the right of the header, label, value, change, then a line across the card, cards stack without overflow. Differences: a plain line instead of the filled area of the image, neutral change of Conversations per Q1, the words better and worse next to the change in points. No advisor share and no Illustrative data label, as the issue asks
- 2026-12-26 — scope compared before the pause: issue 148, the approved design at 6a5a7ce and the full diff agree; spec and plan are unchanged and tasks differ only in ticks; main has nothing new
- 2026-12-26 — paused after T002: session time budget. T003 is pushed but open, because the management half of ci.py test on ce07f2b was still running at the pause. Next: that run in full on the final code, tick T003, then the first converge pass, which needs its own full checks on the ticked commit. Run the halves one after the other, since the timing tests fail on a busy machine
- 2026-12-26 — resumed: T003, record the management result, then the first converge pass
- 2026-12-26 — T003 full test result: the management half of ci.py test passed in full on ce07f2b, run alone, 20 min 26 s. The only later commit changes this ledger, and the code snapshot without this feature directory is the same for both. The one backend failure is the paired latency comparison of issue 369, which passed when run alone; this branch changes no backend file, and the pull request comment 8091760681 accepts it without another full backend run
- 2026-12-26 — scope compared at the end of T003: issue 148, the approved design at 6a5a7ce and the full diff agree. No new endpoint, stored data, setting, Terraform or dependency; spec and plan are unchanged and tasks differ only in ticks; main has nothing new
