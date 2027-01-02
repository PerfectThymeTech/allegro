---
feature: 733-pronunciation-style
issue: 733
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
converge: converged
converge_passes: 2
converge_gap_passes: 1
updated: 2027-01-02
---

# Gate ledger: 733-pronunciation-style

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

- 2027-01-02 — spec created from the issue
- 2027-01-02 — agent decision (visual): two cards below the voice as the issue describes them, a plain table and one text field with three examples; no diagram, because the flow of a call does not change
- 2027-01-02 — clarify round 1: 2 question(s) posted
- 2027-01-02 — scope compared on resume: the issue, main and the agents' rules are unchanged, and the diff has only this feature directory; the reply adds a limit of about 400 new product lines for the plan, which the issue already names
- 2027-01-02 — clarify round 1: 2 answered by the maintainer marvinbuss, both A, 0 deferred
- 2027-01-02 — agent decision Q3: every entry counts with the room of a full Latin one, and with its real size if that is more — the number then stays steady while typing, and the list of what the agents can do keeps its full room
- 2027-01-02 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2027-01-02 — plan created or updated: 410 new product lines counted in a draft, 410 to 430 expected, and what could be left out
- 2027-01-02 — tasks created or updated: six tasks, one for each part of the plan
- 2027-01-02 — agent decision Q4 (F1, MEDIUM): in the recordings both made-up names have no language and stand in the greeting and in an answer, because SC-001 asks for that in both languages
- 2027-01-02 — agent decision Q5 (F2, MEDIUM): T002 also tests a draft, an earlier version and a change during a call, because the spec has these edge cases and no task covered them
- 2027-01-02 — agent decision Q6 (F3, LOW): the tasks say that the research already answers FR-019, so every requirement has its place
- 2027-01-02 — agent decision Q7 (F4, LOW): the plan and T001 describe the line in the visibility module and the length of the style correctly. The plan changed only in wording, so the tasks stay
- 2027-01-02 — analyze pass 1: 4 findings, all settled as agent decisions Q4 to Q7
- 2027-01-02 — analyze passed after 2 passes on the design at 71eeece9; waiting for approval as Q8. Pull request 725 must be in main before the first task
- 2027-01-02 — approved by the maintainer marvinbuss in a comment on pull request 750: https://github.com/PerfectThymeTech/allegro/pull/750#issuecomment-8311180262, with a limit of 430 new lines of product code
- 2027-01-02 — merged main with pull request 725; scope compared: the issue, the approved design and the fields of a version are as the plan expects, 2.7.0 belongs to 723 and 2.8.0 is free, so the plan stays. The export of 720 is in main, so T006 tests it
- 2027-01-02 — T001 done: version 2.8.0 was refused by three new tests before the change, and 171 named tests, the quick check and the docs check pass after it. Scope compared with the issue and the approved design: unchanged
- 2027-01-02 — T002 done: six new tests failed without the block for the voice, and the 158 named tests pass with it. Two mistakes in the new tests were corrected first: the order of the imports in one file, and a race in the test of a running call, which moved the clock while the agents still worked. That test then passed 14 times in a row, 8 of them under load. The quick check passed before this last correction, and only the linter ran again after it; the quick check of T003 covers it. The docs check passes. Scope compared with the issue and the approved design: unchanged
- 2027-01-02 — T003 done: without the change 29 of its tests fail and the new test file cannot be loaded, because both fields are unknown; with it all 423 named tests and the quick check pass. The three examples of the style now have exactly the texts of FR-005. Scope compared with the issue and the approved design: unchanged
- 2027-01-02 — T004 done: the card Pronunciation works on Channels. 38 state tests and 30 browser tests pass; 6 of the state tests failed without the code. The two new tests that depend on focus passed ten times, five of them while other tests ran. The quick check first failed on a type error in remove_word, which is fixed, and then passed; the documentation check passed. Product code so far is 372 new lines. Compared with the issue and the approved design, the scope is unchanged.
- 2027-01-02 — paused after T004: session time budget. Drafts of T005 and T006 are committed but both tasks stay open. Open for T005: run the browser tests of the speaking style, the quick check and the documentation check. Open for T006: both checks. Found while drafting T006: new fields of the configuration need a higher format of the exported file, so the format becomes 2 and files in format 1 can still be read. The plan did not name this file. Export is part of FR-014 and of the issue, so the scope is unchanged.
- 2027-01-02 — resumed: T005. A maintainer confirmed format 2 of the version file, raised the limit to 470 new lines of product code as room for fixes only, and asked to merge pull request 774 once it is in main and keep both changes. Compared the issue, the approved design and the full diff: the scope is unchanged.
- 2027-01-02 — T005 done: the card Speaking style works on Channels. 39 state tests and all 33 browser tests pass, and the three new browser tests of the card passed ten times in a row, five of them under load. Screenshots showed one mistake: at 320 px the examples were cut off in their buttons and repeated below. They now wrap, and the width test failed before this fix and passes after it. The quick check and the documentation check pass. Product code is 434 new lines; the limit is 470. Scope compared with the issue and the approved design: unchanged
- 2027-01-02 — T006 done: the list of changes names every entry, and both settings go through publishing, going back, export and import. The tests that the task names pass, also those of the version file. A search for affected tests found two tests of the command palette that had failed since T003, because the palette now also lists the two new settings; their expected numbers are corrected and they pass. 1426 other console tests and 464 runtime tests from that search passed, and 27 browser tests of the palette, the older Settings page and the version file. One run of all console tests without the browser reached a time limit of 400 seconds and gave no result, so Project checks has to show that. The quick check and the documentation check pass. Product code is 434 new lines; the limit is 470. Scope compared with the issue and the approved design: unchanged
- 2027-01-02 — paused after T006: session time budget. Open: merge pull request 774 once it is in main, with a conflict to expect in docs/version-file.md only, keep format 2 and the tests of both sides, then start converge with the result of Project checks
- 2027-01-02 — resumed: converge. Pull request 774 is in main and merged; the only conflict was in docs/version-file.md, and the sections of both sides stay. Format 2 stays, and the merge needed no change of product code. Compared the issue, the approved design and the full diff: the scope is unchanged.
- 2027-01-02 — converge pass 1 on 727869fe against main 35607e4d: every requirement, scenario, plan decision and task compared, one gap. F1, MEDIUM, FR-003: each application proves its side alone, but no test publishes a list and a style in the console and starts a call with them in the runtime. Next: repair with the new task T007, a test only, without product code. Scope compared with the issue and the approved design: unchanged
- 2027-01-02 — T007 done: a new test publishes a list and a style in the console and starts one voice test in German and one in English in the runtime, and it passes together with the other 34 tests of the journey. It fails without the block of the brand in the runtime. The first runs used older installed copies of both applications and did not count; the task now installs them again. No product code changed. Scope compared with the issue and the approved design: unchanged
- 2027-01-02 — final-reassessment {"type":"full","changes":"Converge pass 2 on fd912533 against main 35607e4d: every requirement, scenario, success criterion, plan decision and task compared with the full diff, no gap. F1 of pass 1 is closed by T007. Scope compared with the issue and the approved design: unchanged. Two differences that reopen nothing: the field that the spec calls Say it like is called How to say it on the page, as in the plan, and the version file has format 2, which a person confirmed. The recorded calls of FR-018 and SC-001 follow the merge, as the spec, the plan and the tasks say. Product code is 434 new lines, the limit is 470, and none changed in this session. Evidence on the merged code: quick check and documentation check pass; 244 and 85 runtime tests, 953 console tests, 37 browser tests of Channels and the version transfer, 148 tests of the version file and the transfer and 35 tests of the journey through both applications pass. The last full run on a119380a was cancelled as a whole without a failed test, https://github.com/PerfectThymeTech/allegro/actions/runs/53335986302. Project checks is pending for the new head.","request":{"selection":{"snapshot":{"feature":"733-pronunciation-style","approval":"commit:3492c6b9170352ef14daaa2fa3b608c99fbeaccf","head":"commit:fd91253370688560fd8096d16854dcf4d6924905","tree":"commit:89d625266d3fa01d0057ab50087e0f127ce86537","base":"commit:35607e4d95ccda8fcbc06d84c818ce7b723d8458","inputs":{"spec":"sha256:2195e5e774020b5ea7b54a0b28926607eee66eb642d4fe5db00dc49911667725","plan":"sha256:980102e5d69858b10e4869bf7f8aa3a7e3db3b02b61c7a38fcfbe8a34e533889","tasks":"sha256:c6989ed1a19ccfe14da6c8436ec42480e5ff275ba403856de3d1b8f78c38ced5","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010","FR-011","FR-012","FR-013","FR-014","FR-015","FR-016","FR-017","FR-018","FR-019"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US1/AC4","US1/AC5","US2/AC1","US2/AC2","US2/AC3","US3/AC1","US3/AC2","US3/AC3","US4/AC1","US4/AC2","US4/AC3","US4/AC4"],"success":["SC-001","SC-002","SC-003","SC-004"],"plan":["plan:order-of-instructions","plan:room-of-the-list","plan:the-page","plan:contract-2.8.0","plan:size"],"tasks":["T001","T002","T003","T004","T005","T006","T007"],"constitution":["constitution:security-first","constitution:documentation","constitution:bounded-services","constitution:test-first","constitution:specification-before-code","constitution:one-issue","constitution:simplicity","constitution:accessible-frontends"],"tests":["test:brand-voice","test:live-composition","test:channels-page","test:version-file","test:live-journey"]},"checks":["Project checks","quick check","documentation check","runtime tests of the feature","live composition","console tests of the feature","browser tests of channels and version transfer","version file and transfer tests","journey through both applications"]},"ordinal":2,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"quick check":{"outcome":"success"},"documentation check":{"outcome":"success"},"runtime tests of the feature":{"outcome":"success"},"live composition":{"outcome":"success"},"console tests of the feature":{"outcome":"success"},"browser tests of channels and version transfer":{"outcome":"success"},"version file and transfer tests":{"outcome":"success"},"journey through both applications":{"outcome":"success"}}},"approval":"commit:3492c6b9170352ef14daaa2fa3b608c99fbeaccf","snapshot":"snapshot:d986ed1bf63d22acb5c15afc2928bf05497d8135ff2c0f393ee53b2905dacd36","pass":2}
- 2027-01-02 — converged after 2 pass(es); Project checks pending
- 2027-01-02 — spec review after converge, 3 findings: the list of changes now quotes the two texts of a word, so a bracket never looks like the language (fixed, with a test); the contract now says when an entry for a language outside the catalog is still used (the behavior stays: the call keeps its expected language); a pasted style of several lines still becomes one line on the page, but blanks inside a line stay (the server refuses line breaks as before)
