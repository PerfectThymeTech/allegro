---
feature: 715-short-silence-no-gap
issue: 715
awaiting: agent
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: passed
analyze_passes: 3
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 1
converge_gap_passes: 0
updated: 2027-01-02
---

# Gate ledger: 715-short-silence-no-gap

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

- 2027-01-02 — specified from issue 715 as a repair of FR-024 of feature 007. A search of the shared history, the log fields and the documents found the places that the rule touches
- 2027-01-02 — clarify passed after 0 round(s): the full scan found no open choice. Issue 715 decides the limit, the wait, the mark, the log and the documents. Assumptions, to be confirmed with the approval: a request without any transcribed word is waited for and counted as today, exactly 1.5 seconds is not marked, and the limit is fixed in the code
- 2027-01-02 — agent decision: no diagram or mock-up, because no page or flow between services changes
- 2027-01-02 — plan and tasks done: standard track, one rule for the wait, the mark and the log, two tasks; the source of the restored behavior is the implemented contract of feature 007
- 2027-01-02 — analyze pass 1: 1 finding, LOW. F1: T002 and the plan move the times of cut-off requests only, but the existing test of words that arrive during the wait also has a gap below the limit
- 2027-01-02 — agent decision Q1 (F1, LOW): T002 moves the times of every test that expects the mark or a wait — otherwise the test of words that arrive during the wait could no longer show a wait
- 2027-01-02 — tasks checked again after the wording change in the plan: still two tasks with the same scope
- 2027-01-02 — analyze pass 2: 1 finding, LOW. F2: the docs check that T002 names stops in a new environment, because no step prepares its browser. F1 is resolved
- 2027-01-02 — agent decision Q2 (F2, LOW): T002 and the quickstart name the step that prepares the browser — with it, the docs check passed on this branch
- 2027-01-02 — analyze passed after 3 pass(es): no open finding, 2 tasks, all requirements covered; waiting for approval
- 2027-01-02 — approval requested in Q3 for the design at 5f73d35e
- 2027-01-02 — approved for implementation by marvinbuss (Q3: A, design 5f73d35e, with the four assumptions and the agent decisions Q1 and Q2): https://github.com/PerfectThymeTech/allegro/pull/716#issuecomment-8298000989
- 2027-01-02 — scope compared before T001: issue 715, the contract of feature 007, the approval comment, the design approved at 5f73d35e and the diff, which holds only the feature artifacts; unchanged. The comment adds one working direction: a red or cancelled Project checks of the draft means nothing before all tasks are ticked
- 2027-01-02 — reproduction {"requirement":"specs/007-shared-conversation-history/contracts/voice-live.md#delegation-handling","test":"code/backend/tests/integration/test_voice_transcript_gap.py::test_a_short_silence_before_the_handover_is_no_gap","revision":"snapshot:ddb496ca283f679c90ec0a0ab2501d1360f6b4c32d4349186dac3ed446089980","expected":"The caller's words count as cut off only if the last transcribed word ends more than 1.5 seconds before the handover. A complete request reaches the agent without the mark and without waiting.","actual":"With a last word 0.7 seconds before the handover, the agent got the words with the mark for a missing rest, with no configured wait and with a wait of 2 seconds","result":"fail"}
- 2027-01-02 — scope compared before T002: issue, linked contract, approval comment, design approved at 5f73d35e and the diff, now with the new test file; unchanged
- 2027-01-02 — regression {"requirement":"specs/007-shared-conversation-history/contracts/voice-live.md#delegation-handling","test":"code/backend/tests/integration/test_voice_transcript_gap.py::test_a_short_silence_before_the_handover_is_no_gap","revision":"snapshot:f88fb1921f42d50b8ad2c2197af22faf7cb3646a72ac5a09b6122244124fd3a6","expected":"The caller's words count as cut off only if the last transcribed word ends more than 1.5 seconds before the handover. A complete request reaches the agent without the mark and without waiting.","actual":"The caller's words count as cut off only if the last transcribed word ends more than 1.5 seconds before the handover. A complete request reaches the agent without the mark and without waiting.","result":"pass"}
- 2027-01-02 — T002 also moved two times in the load test for the handover capacity: its slow transcript had a gap of 50 ms and would no longer have waited. In scope of the re-timed tests, no design change
- 2027-01-02 — scope compared after the last task and before converge pass 1: issue 715, the linked contract, the approval comment, the design approved at 5f73d35e and the full diff agree; only the three named source files, the named tests, the load test, four documents and this directory changed. No new impact, no gate reopens
- 2027-01-02 — implementation complete: 2 of 2 tasks
- 2027-01-02 — final-reassessment {"type":"full","changes":"Pass 1 compared issue 715, the linked contract, the approval comment, the approved design and the full diff to the base: three source files, the named tests, the load test, four documents and this directory. No gap and no scope change. One limit decides the wait, the mark and the logged gap. The regression failed before the fix and passes now. Breaking the rule in three ways (marking at exactly the limit, never waiting without a word, logging an unlimited gap) failed the matching case of the table each time. Local checks on this code: regression, delegation context, conversation, observability and load test 125 passed; the new and re-timed tests passed 10 times in a row with 23 each while unit tests ran alongside; quick check 1712 passed and 12 skipped; docs check passed; session end, settings, shared history and the delegation tests of the voice endpoint 208 passed. The other tests of the voice endpoint were not run locally and are left to Project checks. Project checks is pending: the run on the earlier draft head was stopped on purpose, as the maintainer wrote in the approval comment. SC-003 is a check in int after the rollout and has not been observed; its rule is covered by the automated tests of SC-001 and SC-002.","request":{"selection":{"snapshot":{"feature":"715-short-silence-no-gap","approval":"commit:4f17137c65bcd0377065c81916c73d5fbf306cc0","head":"commit:ea38219e6e6fa9b4520eeb9e9cc1e657ba28c7f9","tree":"commit:719d6893b89831914011f14107186d53f615246c","base":"commit:fe2617687ca4db97fcd8cde7945c6fc96a6ae52f","inputs":{"spec":"sha256:089ee79dbda30de5bf44a2bb8d40898b0c7157e94d9fd790615dc851277b2b5d","plan":"sha256:db644d229936e5d53b6daa0bfb87ce09a341378b71c9782623a9f7fb9891a6b7","tasks":"sha256:cb8ad10eedec7eb1a1f5f2c3fbb5af72052b7e54c609a5bf29180322d78f3bfc","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US2/AC1","US2/AC2"],"success":["SC-001","SC-002","SC-003"],"plan":["plan:rule","plan:wait","plan:mark","plan:log","plan:documents","plan:existing-tests","plan:rollback"],"tasks":["T001","T002"],"constitution":["constitution:II","constitution:III","constitution:VI","constitution:VII","constitution:IX","constitution:X","constitution:XI","constitution:XIII","constitution:XIV","constitution:XVI","constitution:XVIII"],"tests":["test:regression","test:limit-table","test:partial-words","test:cut-off-socket","test:log-field","test:slow-transcript"]},"checks":["Project checks","new tests","new tests repeated","named tests","load test","related tests","quick check","docs check"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"new tests":{"outcome":"success"},"new tests repeated":{"outcome":"success"},"named tests":{"outcome":"success"},"load test":{"outcome":"success"},"related tests":{"outcome":"success"},"quick check":{"outcome":"success"},"docs check":{"outcome":"success"}}},"approval":"commit:4f17137c65bcd0377065c81916c73d5fbf306cc0","snapshot":"snapshot:f88fb1921f42d50b8ad2c2197af22faf7cb3646a72ac5a09b6122244124fd3a6","pass":1}
- 2027-01-02 — converged after 1 pass(es); Project checks pending
