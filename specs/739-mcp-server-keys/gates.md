---
feature: 739-mcp-server-keys
issue: 739
awaiting: human
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 7
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: in-progress
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2027-01-02
---

# Gate ledger: 739-mcp-server-keys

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

- 2027-01-02 — scope comparison: new feature, no earlier design; the issue, the decisions in issue 719 and the merged issue 723 match the spec; issue 771 covers the export of servers, so only the kind of sign-in and the name of the key are added here
- 2027-01-02 — agent decision (visual): the existing dialog gets a choice of the sign-in and its fields, and a saved server gets Replace key and Delete key; no mockup
- 2027-01-02 — clarify round 1: 7 question(s) posted
- 2027-01-02 — scope comparison on resume: issue 739 unchanged, no approved design yet, branch has only documents; the answers of the maintainer to Q1 to Q7 and his conditions change the spec, so every later gate stays pending
- 2027-01-02 — the maintainer set the size to at most 650 new lines of product code and asked for an independent security review before the approval
- 2027-01-02 — clarify round 1: 7 answered, 0 deferred
- 2027-01-02 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2027-01-02 — plan created or updated; 616 new lines of product code estimated, limit 650
- 2027-01-02 — gates reset: the independent security review found 11 points, and the corrections changed one edge case of the spec and large parts of the plan
- 2027-01-02 — agent decision Q8 (F7, MEDIUM): the key that is being entered is refused in a name, the address and a detail; other forms can not be recognised there and the spec says so — the spec promised more than the console can do
- 2027-01-02 — clarify passed again: fresh scan of the changed spec found no new question
- 2027-01-02 — plan corrected after two looks of an independent security review, findings and remedies are in research.md; 656 new lines of product code estimated, limit 650
- 2027-01-02 — tasks created: 14 tasks in 4 story phases, client credentials last
- 2027-01-02 — analyze pass 1 on commit 9abc3603: 7 findings; A1 size and A2 vault down go to the maintainer; A3 to A7 are fixed as agent decisions
- 2027-01-02 — agent decision Q11 (A3, MEDIUM): the limits for the logs start only with the setting — the maintainer wants everything behind the setting
- 2027-01-02 — agent decision Q12 (A4, MEDIUM): the plan names the limits of the vault, about 200 tool calls in a second, two seconds for a read and no second try — the constitution asks for targets
- 2027-01-02 — agent decision Q13 (A5, LOW): the page shows who entered or replaced a key and not who deleted it — the deletion is in the audit and FR-003 says the same
- 2027-01-02 — agent decision Q14 (A6, LOW): the page asks for the confirmation before publishing and the server does not enforce it — a call without a key is refused anyway
- 2027-01-02 — agent decision Q15 (A7, LOW): the list of keys without a server says that a draft of somebody else may need a key — the page knows only the own draft
- 2027-01-02 — clarify passed again after the fixes of analyze pass 1: fresh scan found no new question
- 2027-01-02 — plan updated after analyze pass 1; 658 new lines of product code estimated, limit 650
- 2027-01-02 — tasks updated after analyze pass 1, still 14
- 2027-01-02 — analyze pass 2 on commit d83fb260: 4 findings; A1 and A2 stay with the maintainer; B1 and B2 are fixed as agent decisions
- 2027-01-02 — agent decision Q16 (B1, MEDIUM): only reading for a call is limited to two seconds, a change by an editor may take 30 seconds — recovering a deleted name takes longer
- 2027-01-02 — agent decision Q17 (B2, LOW): Cancel keeps a key that the own draft or the live version uses — otherwise cancelling could stop live calls
- 2027-01-02 — clarify passed again after the fixes of analyze pass 2: fresh scan found no new question
- 2027-01-02 — plan updated after analyze pass 2, size unchanged at 658
- 2027-01-02 — tasks updated after analyze pass 2, still 14
- 2027-01-02 — third look of the security agent on commit 315c03f8: ready to approve from a security view, nothing blocks it; two new LOW findings N6 and N7
- 2027-01-02 — agent decision Q18 (N6, LOW): changing a key gets its own time limits and a started change goes on without the page — otherwise a replaced key could stay enabled
- 2027-01-02 — agent decision Q19 (N7, LOW): if the setting stays off, keys that were in use are made invalid at the customer — the log limits end with the setting
- 2027-01-02 — plan and tasks updated after the third look, still 14 tasks; 663 new lines of product code estimated, limit 650
- 2027-01-02 — analyze pass 4 on commit 76e77249: 3 findings; A1 and A2 stay with the maintainer; C1 is fixed as an agent decision
- 2027-01-02 — agent decision Q20 (C1, LOW): T005 and T007 name the section Time, and a slow change is tested on the page — otherwise no task covered the longer wait of the page
- 2027-01-02 — tasks updated after analyze pass 4, still 14
- 2027-01-02 — analyze pass 5 on commit 42ec860a: 2 finding(s) posted as questions; list P739-2 with Q9 and Q10
- 2027-01-02 — resumed by the answers to list P739-2, https://github.com/PerfectThymeTech/allegro/pull/777#issuecomment-8313014262
- 2027-01-02 — scope comparison: the maintainer moved client credentials to an issue of their own and decided that servers without a sign-in never read the vault; everything else of the issue and all impacts stay, track high-risk
- 2027-01-02 — Q9 answered by marvinbuss with A and the limit of 650 lines stays; Q10 answered with B and no read of the vault for a server without a sign-in
- 2027-01-02 — clarify passed again: fresh scan of the changed spec found no new question
- 2027-01-02 — plan updated for Q9 and Q10; 548 new lines of product code estimated, limit 650
- 2027-01-02 — tasks updated: 12 remain, T012 and T013 left with client credentials, and T001 waits for 750
- 2027-01-02 — security look four by the same review agent on commit 9ddb0416: nothing above LOW, N6 and N7 closed, five points of low severity L1 to L5
- 2027-01-02 — analyze pass 6 on commit 9ddb0416 with scan A1 and L1 to L5: A1 MEDIUM, T005 needed the sign-in from T001 for the agents of a key; all corrected, as the maintainer allowed in comment 8313014262 for gaps and contradictions between the documents
- 2027-01-02 — Q21 agent decision: a key whose server is only in the live version is also shown in Keys without a server, because FR-005 wants every key to be found; the maintainer can overturn it
- 2027-01-02 — clarify, plan and tasks checked again after these corrections; no new question
- 2027-01-02 — analyze pass 7 on commit c7b26aa5 with an empty scan: no finding, analyze passed after 7 passes
- 2027-01-02 — approved for implementation by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/777#issuecomment-8313014262, on the condition that the same review agent looks once more and finds nothing above LOW; met by its fourth look on commit 9ddb0416; approved design is c7b26aa5, which also has the corrections L1 to L5, A1 and Q21
- 2027-01-02 — the maintainer approved a second Key Vault with its own role, the identity of the console as the only one with a right to it, and everything off in every environment; the limit is 650 new lines
- 2027-01-02 — implementation started with T002; scope compared with the issue, the approved design and the empty code diff: unchanged
- 2027-01-02 — T002 done: the two test files passed in 10 of 10 runs after the unit test set its log level, and the check of the project passed. Without the protection the marked text was in the log in both cases. New lines of product code: 18 with blank lines, planned were 7, so the count is 18 of 650
- 2027-01-02 — Rewording without a change of meaning: in the table of audit records of data-model.md the two values of changedFields changed places, because the offline search for secrets took the old order for a secret and stopped the check
- 2027-01-02 — T003 done: the four named files, the live composition tests and the settings contract passed, the new test file also in 10 of 10 runs beside other tests. The check of the project and the check of the documents passed. One test of the entrypoint first failed without the change too, because the web skeleton was missing here, and passes since it was created. The lock of the end to end tests changed with the new library, because it depends on the management application
- 2027-01-02 — New lines of product code after T003: 114 for this task with blank lines and the one dependency line, planned were 75. Together 132 of 650, planned were 82. With the plan for the rest this gives about 598. If the rest grows in the same way, 650 is not enough, so the count is compared again after each task
- 2027-01-02 — T004 done: scope compared with the issue, the approved design and the code diff, unchanged. The Terraform check passed with 260 native tests, also after the last correction, which took the vault out of the environment manifest again so that the manifest stays as it was. The tests for the settings contract and the environments passed with 412 tests, the check of the project passed before that last correction, and the check of the documents passed. No file of an environment changed
- 2027-01-02 — New lines of product code after T004: 101 for this task, planned were 61. Together 233 of 650, planned were 143. The plan has 405 lines left, which gives about 638. So far the tasks needed about 1.6 times their plan, and if that continues the total is about 890. Only the maintainer may change the limit or the scope, so he is asked as soon as 650 cannot hold
- 2027-01-02 — paused after T004: session time budget
- 2027-01-02 — resumed: T005. Marvin Buss raised the limit to 850 new lines of product code on the pull request (comment 8314066592) and asked for T005 and T006 with one push each. T001 and the tasks that build on it stay blocked until he says that 750 is in main. Client credentials are issue 779, and 771 is in main. Scope compared with the issue, the approved design and the diff: unchanged apart from the limit, which he decided
- 2027-01-02 — T005 done: scope compared with the issue, the approved design and the code diff, unchanged. The tests were written first and failed because the requests and the service did not exist. The two test files of the task pass with 92 tests, 10 times in a row, also beside other test files. The related test files passed with 646 tests and the check of the project passed. The plan did not name two files that were needed: the composed console only lets through paths that it lists, so the three new paths were added to both lists
- 2027-01-02 — New lines of product code after T005: 327 for this task. Together 560 of 850, so 290 are left for T001 and T006 to T011
- 2027-01-02 — T006 done: scope compared with the issue, the approved design and the code diff, unchanged. The tests were written first and failed because the gateway took no reader of keys and the client no key. The three test files of the task pass with 309 tests, 20 times in a row, 10 of them beside 630 related tests, which pass too. The check of the project passed
- 2027-01-02 — New lines of product code after T006: 140 for this task. The whole diff against main has 691 of 850, without tests, documents and locks. This replaces the sum of the single tasks, which counted lines twice that a later task changed. The plan had 350 lines for the finished part and has about 200 for the rest, so the total is expected between 890 and 1080
- 2027-01-02 — waiting after T006: T001 and the tasks that build on it need pull request 750 in main, which is still open, and Q22 asks the maintainer about the limit of lines
