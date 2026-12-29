---
feature: 374-quality-response-time
issue: 374
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 3
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-29
---

# Gate ledger: 374-quality-response-time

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

- 2026-12-29 — agent decision (visual): the numbers stay in place, Response time follows the pass rate, and the Overview's small line stands below each value — the issue asks for exactly this
- 2026-12-29 — clarify round 1: 2 question(s) posted
- 2026-12-29 — scope compared with issue 374, the answers to P374-1 and the full diff on resume: the issue is unchanged and only feature documents exist
- 2026-12-29 — clarify round 1: 2 answered, 0 deferred, Q1 A and Q2 A (https://github.com/PerfectThymeTech/allegro/pull/532#issuecomment-8172640362). Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss as principle XI allows since version 8.1.0, and not as a personal decision of his
- 2026-12-29 — agent decision (texts): a run with calls from before this feature says Not measured, and a live run without calls says No calls. Neither is compared. The spec already asks to say why a value is missing
- 2026-12-29 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-29 — draft correction before analyze pass 1: T001 names the three fields of the data model, no other change
- 2026-12-29 — analyze pass 1 at commit:27f7d4f367b3a496a2800affe604b0a2b59f701f: the implementing agent read all artifacts against each other, the constitution and the code, and an independent review agent read the design against the code. 4 findings. F1: T001 didn't name the fields of the stored object. The skill rates missing field citations HIGH; it had one possible correction and needs no choice, and it was made in this commit. F2 (MEDIUM): sound without understood words has no stored times, which the design didn't say; the review agent rated it HIGH and proposed to store such parts too. F3 (MEDIUM): two instances could store the numbers of a run twice. F4 (MEDIUM): the scope in the spec said that a revert restores the page of today, but the plan says that an older image can't read new runs
- 2026-12-29 — agent decision Q3 (F2, MEDIUM): keep the stored times as the source and say what they leave out. The issue decided on this source, and storing more parts would change the calls and what the judges read
- 2026-12-29 — agent decision Q4 (F3, MEDIUM): a run that is already scored isn't changed again, so the first numbers stay
- 2026-12-29 — agent decision Q5 (F4, MEDIUM): the scope now says the same as the recovery in the plan
- 2026-12-29 — analyze pass 2 at commit:12599fcbcf68d3fc843e6f5f2d900f2acd813913: F1 to F4 are resolved. The implementing agent read all artifacts again in full against the constitution and the code. Every requirement has a task and a test or a document, and nothing contradicts. 0 findings
- 2026-12-29 — approval for implementation of the design at commit:12599fcbcf68d3fc843e6f5f2d900f2acd813913, given in advance with the answers to P374-1 (https://github.com/PerfectThymeTech/allegro/pull/532#issuecomment-8172640362). Its conditions hold: three tasks, one optional stored object on a finished run with the pass rate, the response time and the number of voice turns, no new setting, route, container or index, and the plan says plainly that an older image can't read such a run. Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss as principle XI allows since version 8.1.0, and not as a personal decision of his. It covers the agent decisions about details, here the texts for missing numbers, Q3, Q4 and Q5. It doesn't cover merging
- 2026-12-29 — scope compared before T001 (issue 374, approved design, full diff): unchanged. Main with #523 is merged, no application code yet
- 2026-12-29 — T001: 314 tests of the named files and of the Quality page, the release gate and the calls pass, and ci.py check passes. The new tests were written before the code, but were first run with it, so no failing run was seen for them. The limit of 20 voice turns moved to targets.py, because the model checks it too and doesn't import services. One existing test of the Quality page made a run unscored by hand and now also removes its numbers, because both are stored together
- 2026-12-29 — scope compared before T002 (issue 374, approved design, full diff): unchanged. The commit of T001 lacks the issue reference at its end, because the push tool wrote its message
- 2026-12-29 — T002: tests/integration/test_quality_runs.py passes with 80 tests, and so do the tests of the release gate, the page state and the single run (221 passed, 2 skipped in total); ci.py check passes. The test double repeats the rules of the two new queries and doesn't run their text, so which runs Cosmos DB itself leaves out is checked by reading only. A result that the page knows already takes over the numbers when they are stored after the last score
- 2026-12-29 — scope compared before T003 (issue 374, approved design, full diff with #529 merged): unchanged. No setting, route, container or index was added
- 2026-12-29 — T003 started, not done and not ticked: page, state, texts and documentation are written. Types, lint and the 31 unit tests of test_quality_state pass. ci.py check failed once on types that are corrected since and must run again
- 2026-12-29 — T003 open: the browser journey of test_quality fails. At 1440 px the explanation closes after the focus reaches Response time, probably because the page scrolls, which breaks FR-008; at 320 px it was read. The check for a tester now allows the button with the explanation and has not run since. The last case of the file passes
- 2026-12-29 — paused after T002: session time budget. Next: keep the explanation open on focus, run ci.py check and the two test files of T003, tick it, then ci.py quick and converge
- 2026-12-29 — resumed: T003
- 2026-12-29 — scope compared on resume at commit:4e49721 (issue 374, approved design, full diff, comment https://github.com/PerfectThymeTech/allegro/pull/532#issuecomment-8173628519): the issue is unchanged. The comment changes how the explanation is shown: a visible text below Response time instead of a tooltip, and no ci.py quick in the session. The tooltip can't be kept open simply: the installed part closes on every scroll of an element around its trigger and has no setting for it
- 2026-12-29 — spec, plan, quickstart and T003 change for FR-008 and the checks as the maintainer directed (marvinbuss, https://github.com/PerfectThymeTech/allegro/pull/532#issuecomment-8173628519): clarify and all later gates reopened. T001 and T002 stay as built
- 2026-12-29 — the two new queries of the lines compared with DATASET_RUN as the model, which is in the image that int is pinned to (6a4f3b9) with the same text as here: same container, one partition runs, TOP and no OFFSET LIMIT, ORDER BY c.number DESC, same condition for drafts, and the default index covers it. Three parts differ: TOP 8 instead of 1; the value is a nested number and not the sorted field; and two conditions, IS_NUMBER, which the list of datasets already uses, and a range on the sorted field with a parameter, as the list of waiting receipts has it. No fault found and no text changed. Compared by reading only, not run against Cosmos DB
- 2026-12-29 — clarify passed; fresh scan of the changed spec found no remaining questions. The explanation is visible whenever the page shows Response time, also with Too few voice turns or Not measured
- 2026-12-29 — plan, quickstart and T003 updated for the visible explanation; still three tasks, no other change
- 2026-12-29 — analyze pass 3 at commit:7bf99d7c6c77201e23aa47208e749a3765a3ab9d: the implementing agent read spec, plan, tasks, data model, research and quickstart again in full against each other and the constitution. Only FR-008, its scenario, the matching parts of the plan, quickstart and T003, and the checks changed. Every requirement has a task. 0 findings. No independent agent read this small change
- 2026-12-29 — approval for implementation of the design at commit:7bf99d7c6c77201e23aa47208e749a3765a3ab9d: marvinbuss decided the visible text and asked to continue T003 with it in https://github.com/PerfectThymeTech/allegro/pull/532#issuecomment-8173628519. This covers exactly the change since the design approved before at commit:12599fcbcf68d3fc843e6f5f2d900f2acd813913, which is otherwise unchanged. The same comment confirms the agent decisions Q3 and Q4, the older image and leaving out ci.py quick
- 2026-12-29 — T003: the browser check for the visible text was changed first and seen failing, because the text was hidden, and passes now. tests/browser/test_quality.py passes with 3 tests, at 1440 px light and 320 px dark with axe. The other five test files of the three tasks ran together: 199 passed. ci.py check passes on this code. A tester sees no button in Result again. ci.py quick was left out as the maintainer asked, because CI runs everything once the pull request is ready
- 2026-12-29 — scope compared after T003 (issue 374, approved design at 7bf99d7, full diff): unchanged. The diff has the numbers of a run, the two queries, the Quality page, their tests, the docs and this feature directory. No setting, route, container or index was added
- 2026-12-29 — implementation complete
