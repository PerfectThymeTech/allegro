---
feature: 144-datasets-coverage
issue: 144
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
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 144-datasets-coverage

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

- 2026-12-26 — specified from issue #144; no earlier feature directory or approved design
- 2026-12-26 — clarify round 1: 5 question(s) posted
- 2026-12-26 — resumed: scope compared with issue #144, #176 and the full diff; unchanged, no approved design yet
- 2026-12-26 — clarify round 1: 5 answered, 0 deferred (P144C1, PR comment 8105676313; decided by Copilot under the standing instruction in #176, not personally by @marvinbuss)
- 2026-12-26 — agent decision Q6: suggest up to 50 scenarios that contain the typed text — typing reaches every one and the list stays short
- 2026-12-26 — agent decision Q7: save the typed spelling while the scenarios can't be read — adding a case keeps working and the card still groups both
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan created or updated
- 2026-12-26 — tasks created or updated
- 2026-12-26 — analyze pass 1 on c81f351 (with two corrections that were not yet pushed): F1 (MEDIUM, no planned proof that the page stays off), F2 (LOW, the query's filter was not named), F3 (MEDIUM, no named test for a slow read or the card's states), F4 (LOW, known names were dropped during a reload, against FR-009); every requirement has a task, no size limit exceeded
- 2026-12-26 — agent decision Q8 (F1, MEDIUM): name the existing tests that prove the page stays off, instead of writing new ones — they already cover it (constitution X); 167 and 2 passed on this branch
- 2026-12-26 — agent decision Q9 (F2, LOW): select the latest versions by document id with IN — Azure documents IN as an index seek
- 2026-12-26 — agent decision Q10 (F3, MEDIUM): name the slow read in T001 and the card's states in T002, without a browser test for a failed read — the issue asks that the table keeps working, and the state tests cover the failure
- 2026-12-26 — agent decision Q11 (F4, LOW): keep using the known names while the card reloads — otherwise a second spelling could be saved right after a change
- 2026-12-26 — correction before pass 1 was recorded: T001 also names the CaseScenarios fields; they have no constraints in data-model.md, so this is a reference only
- 2026-12-26 — tasks checked against the changed plan and updated with it
- 2026-12-26 — analyze pass 2 on 15e314e: F1 to F4 are fixed; F5 (LOW, the card had no state for a failed dataset list and would say that there are no cases); every requirement has a task, no size limit exceeded
- 2026-12-26 — agent decision Q12 (F5, LOW): show no card when the dataset list fails — the page's own message is enough, as in the spec's edge case for a missing list
- 2026-12-26 — analyze pass 3 on 3583f75, with an independent read-only review: F5 is fixed; F6 (MEDIUM, a typed scenario with spaces around it would miss the known spelling), F7 (MEDIUM, no planned test for which spelling is shown), F8 (MEDIUM, no planned test for the wide layout)
- 2026-12-26 — agent decision Q13 (F6, MEDIUM): remove surrounding spaces before looking up the known spelling — otherwise a stray space brings back the second spelling
- 2026-12-26 — agent decision Q14 (F7, MEDIUM): add unit cases for the most common spelling and for a tie — taking the first spelling found would pass otherwise
- 2026-12-26 — agent decision Q15 (F8, MEDIUM): check the wide layout by widening the window in the same browser test — it proves the answer to Q1 without a second browser test
- 2026-12-26 — analyze pass 4 on 4059af1, with a second independent read-only review: F6 to F8 are fixed and nothing new was found
- 2026-12-26 — analyze passed after 4 pass(es); waiting for approval
- 2026-12-26 — implementation approval requested as Q16 for the design at 4059af1
- 2026-12-26 — Q16 answered: approve, for the design at 4059af1 including agent decisions Q6 to Q15 (pull request 412, comment 8106197687) — decided by Copilot under the standing instruction in issue 176, comment 8077649685, posted from the account of marvinbuss as principle XI allows since version 8.1.0, not a personal decision of his; it covers neither merging nor switching evaluation storage or v2 on
- 2026-12-26 — scope reassessed before T001: issue 144, the approval comment, spec, plan and tasks at 4059af1 and the diff agree; no application code changed yet, main has nothing new; scope unchanged
- 2026-12-26 — implement session: T001–T003 (Phases 1 and 2); the approval comment asks for all tasks in one session, so the limit of one phase does not apply; task checks are ci.py quick, the changed test files and the Datasets browser tests, as that comment decides
- 2026-12-26 — T001 done: the changed unit test files, the Datasets browser tests (188 together), mypy and ci.py quick (exit 0, about 9 minutes) passed. The new tests were written before the code but were first run with it, so no failing run was observed. The whole ci.py test was not run, as the approval says; CI runs it.
- 2026-12-26 — scope reassessed before T002: issue 144, the approval comment, spec, plan and tasks at 4059af1 and the diff agree; main has nothing new; scope unchanged
- 2026-12-27 — T002 done: 189 unit and Datasets browser tests, ci.py check and ci.py quick (both exit 0) passed. The card was looked at in both themes at 320 px and in a wide window next to the images of the issue; its column colours were then matched to them. The whole ci.py test was not run, as the approval says; CI runs it.
- 2026-12-27 — scope reassessed before T003: issue 144, the approval comment, spec, plan and tasks at 4059af1 and the diff agree; main has nothing new; scope unchanged
- 2026-12-27 — T003 done: 195 unit and Datasets browser tests, mypy, ci.py check and ci.py quick (both exit 0) passed; five new tests failed before the code existed. Limit: the keys that Playwright sends do not reach the list the browser itself draws, so the browser test checks that cards is offered, types CARDS and sees one more case in the same row. The pick itself was checked once by hand-made run, not in CI: real key presses in a visible Chromium picked cards with Down and Enter in the Scenario field, in both themes. The whole ci.py test was not run, as the approval says; CI runs it.
- 2026-12-27 — implementation complete
- 2026-12-27 — converge pass 1 started, not completed: the comparison with the issue, spec, plan, tasks and full diff at 48c6af2 found no gap and unchanged scope; 195 unit and Datasets browser tests, the stays-off tests and ci.py quick passed. The fresh ci.py check ended with exit 1: the Terraform hook verified everything but reported modified files. Probable cause, not proven: this ledger was staged while the hook ran. No final proof is recorded; next session repeats ci.py check on an untouched checkout and then finishes the pass
- 2026-12-27 — paused in converge after pass 0: session time budget
- 2026-12-27 — resumed: converge pass 1 on the branch with main merged (harness 2.2.0 and issue 142). Scope reassessed: issue 144, the approval comment 8106197687, spec, plan and tasks as approved, and the full diff against main agree; scope unchanged
