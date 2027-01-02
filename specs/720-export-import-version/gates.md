---
feature: 720-export-import-version
issue: 720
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

# Gate ledger: 720-export-import-version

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

- 2027-01-02 — spec created from the issue, with the enhanced evidence because content leaves an environment and a file from outside enters one
- 2027-01-02 — agent decision (visual): the result of the check uses the card on the right of the list, because details and comparisons already appear there and the list of changes needs the room
- 2027-01-02 — clarify round 1: 5 question(s) posted
- 2027-01-02 — scope compared on resume: the issue, its text and main are unchanged, and only the answers of round 1 and the two instructions of the same comment were added
- 2027-01-02 — clarify round 1: 5 answered by the maintainer marvinbuss, all A, 0 deferred; the list of 297 replaces 298
- 2027-01-02 — agent decision Q6 (clarify): a version whose file would be larger than 2 MB is not exported and one sentence says so — the limit protects the import, and only an extreme version reaches it
- 2027-01-02 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2027-01-02 — plan created or updated
- 2027-01-02 — tasks created or updated
- 2027-01-02 — analyze pass 1: every requirement has a task, every constrained field is cited and the line table adds up; one LOW finding, an unclear case for another order, is fixed
- 2027-01-02 — independent security and privacy review of the design by a review agent: nothing CRITICAL or HIGH, 6 MEDIUM and 8 LOW findings, all taken into the design; the gates from clarify on were reset for this
- 2027-01-02 — agent decision Q7 (P1, LOW): the file holds fingerprints of the names of addresses and sign-ins, not the names — an import only needs to know whether one differs
- 2027-01-02 — agent decision Q8 (S3, MEDIUM): while the voices here are not known, the check is not possible and nothing is left out — otherwise every voice would count as missing
- 2027-01-02 — agent decision Q9 (S4, MEDIUM): the confirm must come to the same result as the check — otherwise a part could be left out that was never named
- 2027-01-02 — agent decision Q10 (S8, LOW): an import always ends an approval or open request of the replaced draft — an import is a new draft
- 2027-01-02 — agent decision Q11 (S1, MEDIUM): a new version is refused if input constraints refer to another document — import and publish share their rules, and stored versions still load
- 2027-01-02 — agent decision Q12 (S5, S6, MEDIUM): address and sign-in come from live or else from the approved entry, parts that depend on a missing server go with it, and content above 512 KiB is refused first — safe defaults that an environment already has
- 2027-01-02 — agent decision Q13 (S2, MEDIUM; S7, S9, S10, S11, P2 and P3, LOW): the texts now match how drafts record their audit, the export uses the existing audit service, items are sorted by ID, and recovery covers every open draft — corrections without another outcome
- 2027-01-02 — second look by the review agent: security and privacy acceptable, 13 of 14 findings resolved and 1 partly; 1 MEDIUM about the line count and 5 LOW new findings
- 2027-01-02 — agent decision Q14 (S7 rest, N2, N3, N4, N5, N6, LOW): the result digest leaves out times, the page reads the voices before a check, the synthetic host builds its audit service from its own sink, lists inside an item keep their order, and the check is refused only if unknown voices matter — corrections without another outcome
- 2027-01-02 — finding N1 (MEDIUM): the table now has 611 lines instead of 600 and work stops at 620; the maintainer decides this with the approval
- 2027-01-02 — clarify passed again after the review; fresh scan found no remaining questions
- 2027-01-02 — plan updated after the review
- 2027-01-02 — tasks updated after the review
- 2027-01-02 — analyze pass 2: no open findings; every requirement has a task, the line table adds up to 611, and the commands of the format document ran as written; the line count follows the rule of the maintainer, because the plan names what could be left out
- 2027-01-02 — the documentation check passed on the design that approval is asked for
- 2027-01-02 — analyze passed after 2 pass(es); waiting for approval
- 2027-01-02 — approval question Q15 posted; it names the 611 lines and every agent decision
- 2027-01-02 — approval question without a presentation ID, as the template asks; the answer is a plain approve comment
- 2027-01-02 — approved for implementation by @marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/726#issuecomment-8303492106 for the design at 30c39fd; 611 lines and the decisions Q6 to Q14 are accepted, and the agent review is accepted for int
- 2027-01-02 — scope compared on resume: issue, main and the approved spec, plan and tasks are unchanged; the one direction of the approval, a later field of a server without a new format version, only changes the format document, the data model and decision D7
- 2027-01-02 — scope compared before T001: the issue, the approval comment, the approved spec, plan and tasks and the diff agree; the only addition is the sentence on later fields of a server that the maintainer asked for with the approval; no obligation is lost
- 2027-01-02 — T001 evidence: unit, contract and integration tests of the export pass, also the live drafts and bootstrap audit tests, 82 in total; the quick check passes; the docs check passes with 1748 documents and 177 diagrams. The new tests were written before the product code but not run before it, so there is no observed red run
- 2027-01-02 — T001 deviations: the live host passes an equivalent audit service on the same audit container and retention instead of the existing object; and the secret scan of the tools exempts only whole digest lines of the example in the two documents of the format, with a test, because JSON cannot carry an exception comment. The second one is not named in the plan
- 2027-01-02 — scope compared before T002: issue, approval comment, approved design and the full diff agree; nothing added or lost
- 2027-01-02 — T002 evidence: the new unit tests were run first and failed because the state did not exist; they pass now, with the frame and releases tests, 111 in total. The browser test was written before the page but first run after it; it passed 10 times in a row in both of its cases, 20 passes. The quick check passes. The docs check was last run for T001; after it the guide got two more sentences without a new link, and the docs check still has to run for them
- 2027-01-02 — T002 deviation: the button and its sentences live in the component file of the import instead of the page file, which keeps the page small; product code is at 309 of 611 planned lines after T001 and T002
- 2027-01-02 — notes for T003, 1: read the file in the order size, strict UTF-8, JSON with a hook for duplicate keys, newer format, model, checksum, content limit of 512 KiB, graph. Lone surrogates, too deep nesting and wrong types all count as damaged. Services must not import from the api package. An unknown field of a server makes that server not available and names it; an unknown field anywhere else is damaged
- 2027-01-02 — notes for T003, 2: fit tools to live or else to the approved entry, filter assignments by the catalog of the server, keep an assignment to a tool that is not in the file so that validation blocks it, and use the existing reconcile function with live for order and layout. Unknown conversation limits give status 503
- 2027-01-02 — notes for T003, 3: one shared helper serves the check and the confirmation and gives a result digest; the confirmation goes through execute with a parameter that the normal save never passes. Pass an empty content to after_change for the action draft.import so that an open request or approval always ends
- 2027-01-02 — paused after T002: session time budget
- 2027-01-02 — resumed: T003
- 2027-01-02 — scope comparison before T003: the issue, the approved spec, plan, tasks and contract and the diff so far agree. T003 is the approved server side of the import and adds no obligation.
- 2027-01-02 — T003 done test-first: the new unit, contract and integration tests failed for the missing functions and route, then passed after the code. Import reads, fits and checks a file, and the confirmation makes it the own draft
- 2027-01-02 — checks for T003: the quick check of CI passes with types. All management tests without browser ran once in the copy of the project that CI uses, and one failed: the test of the commands in the format document looked for docs in that copy. Fixed like the existing runbook test and passed alone; the whole run was not repeated
- 2027-01-02 — repair of T002: the list of files that may copy or download lacked the new export. The file of a version holds no times, so the export was added to the list in test_time_source
- 2027-01-02 — deviation avoided in T003: the first version of the publish rule also refused broken input constraints, which an existing test allows. It now refuses only constraints that refer to another document, as approved in Q11
- 2027-01-02 — line count after T003: 601 new lines of product code, planned about 386 for this part. T004 and T005 need about 225 more by the plan, so the limit of 620 would be passed. Work stops and Q16 asks the maintainer
- 2027-01-02 — Q16 answered A by the maintainer in comment 8305086720: at most 950 new lines of product code, everything as approved. The page of the import has three states: checking, result, refused, with one sentence for a refusal. This replaces the 620 in the plan and in T005 and changes no requirement
- 2027-01-02 — resumed: T004. Scope comparison: the issue, the approved spec, plan, tasks and contract and the diff so far agree. T004 is the approved origin and adds no obligation. Main merges without conflict and the rules of the agents are unchanged, so it was not merged
- 2027-01-02 — T004: the origin tests failed first because no origin was kept, then passed. They are in their own file test_version_origin, because the fixtures of two existing test files share a name. Whether an import was changed is decided in the draft repository, where a publish already compares the content. The 19 test files that use the changed code and the quick check pass. Product code is at 700 of at most 950 new lines.
- 2027-01-02 — scope checked for T005: issue, approved design and the full diff compared, unchanged; the import page shows three states as the maintainer asked with the answer to Q16
- 2027-01-02 — correction: T001 to T004 add 685 lines of product code, not 700 as noted before
- 2027-01-02 — correction: unfinished and untested code of T005 was pushed by mistake with commit 667a808c, whose message names only the progress of T004; the task commit completes and tests it
- 2027-01-02 — T005: the browser journey found two mistakes, the focus was set before the card existed, and the check answered without the lines of a change, so the page could not show them; a contract test failed first for the second one, and both are repaired
- 2027-01-02 — agent decision (visual): what is missing here and what this environment sets itself are one list, and a file that a publish would refuse here gets the first reason as its one sentence, because the maintainer asked for few states
- 2027-01-02 — correction: T004 added the origin to the model but not to the published schema in code/contracts, so an existing test failed; the schema and its description have it now
- 2027-01-02 — T005 checked: quick check and docs check pass, 5318 unit and contract tests passed, 1 found the missing schema and passes now, 10 need the prepared frontend and run in CI; 25 affected browser and integration tests pass; the journey by keyboard passed 10 times in both themes, partly while other tests ran; the page was looked at in both themes
- 2027-01-02 — the product code has 950 new lines, as many as the answer to Q16 allows
- 2027-01-02 — implementation complete
- 2027-01-02 — converge pass 1 was begun and not finished, so it isn't counted: no gap found so far in the product diff; the 148 tests of the feature and the quick check pass on the final code. Only editors can open Releases, so its buttons need no check of their own, and the server checks the role for each step. Still open for the pass: the docs check on the final head
- 2027-01-02 — paused in converge after pass 0: session time budget
- 2027-01-02 — resumed: converge pass 1. Scope comparison: the issue, its authority, the approved spec, plan, tasks and contract and the full diff agree, and nothing was added since the approval except the limit of 950 lines from Q16. Main merges without conflict and the rules of the agents are unchanged, so it was not merged
- 2027-01-02 — converge pass 1, full, on commit 826a6805 with the product code of e94ca0ad, all 69 keys compared: one gap, MEDIUM, for US2/AC1. On Releases without an open draft, Import version, then Compare revisions, then Close leaves no version selected, but the page shows the card of a version with the changes of the comparison, and Export and Load into my draft do nothing. The other 68 keys have no gap. Checks: 251 affected tests, the quick check and the docs check pass; Project checks still runs and no job has failed. Next: repair with the new task T006. This corrects the earlier note that no gap was found
- 2027-01-02 — T006 first failing test: closing a comparison that was opened from the import showed no version, expected the newest one; the case with an open draft already passed
- 2027-01-02 — T006 linked fix: when a comparison replaces the import and no draft is open, the newest version is selected; the same test now passes, with 253 affected unit, contract, integration and browser tests and 8 further tests of Releases; 950 new lines of product code, the limit
- 2027-01-02 — final-reassessment {"type":"full","changes":"Converge pass 2 on commit 36a4f49c compared all 70 keys with the issue, the approved design and the full diff, and found no gap. The only product change since pass 1 is T006, and nothing was added to the approved scope. Checks on this commit: 253 affected tests with the browser journey, the quick check and the docs check pass. The repaired path was also clicked once in a real browser: the newest version is selected and its export downloads. Project checks is pending; no job of its last run had failed. CodeQL skipped its analysis here because its database is too large.","request":{"selection":{"snapshot":{"feature":"720-export-import-version","approval":"commit:9a6192d62a2cabab6325169cc67f1dadc65c02ae","head":"commit:36a4f49cff0c85246665b510c32b90378d26c238","tree":"commit:f4c26341addcf7c1f85c33fb9a5150c8c98a45e8","base":"commit:1295b41f389558bf33ee2fea91284fdf7471193e","inputs":{"spec":"sha256:7ff2e410414c82b710cbb9766d4edbae43b9c5b678b8315faa23f9d76ed98fe2","plan":"sha256:877715bcb12d553f86097cd64f80034c5ddc026abfe6d0c4ff03d96398e6e62e","tasks":"sha256:8004a69dd4f24f086d83dd613af494d89f5777db6fbb71276e9dd63ad8274cc0","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010","FR-011","FR-012","FR-013","FR-014","FR-015","FR-016","FR-017"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US1/AC4","US2/AC1","US2/AC2","US2/AC3","US2/AC4","US2/AC5","US3/AC1","US3/AC2","US3/AC3","US4/AC1","US4/AC2","US4/AC3"],"success":["SC-001","SC-002","SC-003","SC-004","SC-005","SC-006"],"plan":["plan:file","plan:draft","plan:origin","plan:api","plan:page","plan:publish-check","plan:lines","plan:recovery","plan:docs"],"tasks":["T001","T002","T003","T004","T005","T006"],"constitution":["constitution:security","constitution:documentation","constitution:test-first","constitution:specification","constitution:human-decisions","constitution:scope","constitution:simplicity","constitution:accessible"],"tests":["test:version-file","test:transfer-state","test:release-card-state","test:releases-state","test:transfer-contract","test:transfer-integration","test:origin-integration","test:configuration-validation","test:browser-journey"]},"checks":["feature-tests","quick-check","docs-check","Project checks"]},"ordinal":2,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"feature-tests":{"outcome":"success"},"quick-check":{"outcome":"success"},"docs-check":{"outcome":"success"},"Project checks":{"outcome":"pending"}}},"approval":"commit:9a6192d62a2cabab6325169cc67f1dadc65c02ae","snapshot":"snapshot:0c68d6322ca6b9b9c3c28d1bd0cd45b2de890f9e765f1d8865939ffddaad5771","pass":2}
- 2027-01-02 — converged after 2 pass(es); the affected tests, the quick check and the docs check pass, and Project checks is pending
- 2027-01-02 — the product code may have at most 960 new lines, see https://github.com/PerfectThymeTech/allegro/pull/726#issuecomment-8306875574. It has 954 after the corrections of the last review: the role is checked again after the comparison and before the page keeps the answer, and a missing MCP server names the agents that use it. No requirement changes
