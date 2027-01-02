---
feature: 762-slow-database-calls
issue: 762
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
converge: converged
converge_passes: 1
converge_gap_passes: 0
updated: 2027-01-02
---

# Gate ledger: 762-slow-database-calls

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

- 2027-01-02 — scope check: issue 762, feature 709 as the linked authority and the new spec agree; no product code has changed
- 2027-01-02 — clarify round 1: 3 questions posted
- 2027-01-02 — clarify round 1: 3 answered, 0 deferred; marvinbuss answered A to all three in pull request comment 8308307179 and confirmed both assumptions
- 2027-01-02 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2027-01-02 — plan created or updated
- 2027-01-02 — trial outside the branch adds 118 lines and holds five calls with the slower database; numbers are in research.md
- 2027-01-02 — agent decision: the start of a call keeps reading first, because a state up to 5 seconds old could refuse a call although there is room; listed for the approval
- 2027-01-02 — tasks created or updated
- 2027-01-02 — the wider tests on the trial found one fault, words at the moment the call starts were not stored; it is corrected and the trial still adds 118 lines
- 2027-01-02 — analyze pass 1 with an independent check found two HIGH faults, F1 and F2, and two small ones in the heading of phase 3 and in step 2 of the quickstart
- 2027-01-02 — agent decision Q6 (F3 and F4, LOW): name the user story in the heading of phase 3 and the two missing test files in the quickstart — the size check and the plan need them
- 2027-01-02 — the trial with the corrections for F1 and F2 adds 120 lines; a test for each fails without its correction and passes with it
- 2027-01-02 — analyze pass 2: 2 finding(s) posted as questions Q4 and Q5; both are HIGH, so a person decides
- 2027-01-02 — analyze round 2: marvinbuss answered A to Q4 and Q5 in pull request comment 8309220651, raised the limit to 140 added lines and approved spec, plan and tasks with both corrections, if nothing else above MEDIUM comes up
- 2027-01-02 — resumed; the issue, feature 709 and the facts of the scope are unchanged, the branch holds documents only; gates reopened because the answers change spec, plan and tasks
- 2027-01-02 — clarify rescan of the changed spec found no open question; the three changes are the words of the person
- 2027-01-02 — analyze passed after 3 pass(es) with no finding at design revision 2c486586; Q4 and Q5 are in spec, plan and tasks
- 2027-01-02 — approved for implementation by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/768#issuecomment-8309220651, with Q4 and Q5 in the same answer, for design revision 2c486586; nothing else above MEDIUM came up; the approval includes the design for the runtime and its security
- 2027-01-02 — scope reassessed before T001: the issue, feature 709 and the approved design are unchanged, and the branch holds no code yet
- 2027-01-02 — reproduction {"requirement":"specs/709-slow-state-read/spec.md#FR-005","test":"code/backend/tests/integration/test_slower_database.py::test_sound_never_waits_during_constant_writes","revision":"snapshot:e2f28e9acdab5505410e8f2a24f2dae98c2da5bdca2d8731bd856e8773c4ee19","expected":"With a slower database and a write always going on, no piece of sound waits for a read while a confirmed state younger than 5 seconds is known, and failed writes of the silence clock don't end a call whose caller speaks.","actual":"With a write always going on, 5 of 60 pieces of sound waited for a read of 0.1 seconds, although a younger confirmed state was known.","result":"fail"}
- 2027-01-02 — regression {"requirement":"specs/709-slow-state-read/spec.md#FR-005","test":"code/backend/tests/integration/test_slower_database.py::test_sound_never_waits_during_constant_writes","revision":"snapshot:0d6c8887ba1209672e6eba8c62b2c9e14478312ce378fa927a0f48deb8da2165","expected":"With a slower database and a write always going on, no piece of sound waits for a read while a confirmed state younger than 5 seconds is known, and failed writes of the silence clock don't end a call whose caller speaks.","actual":"With a slower database and a write always going on, no piece of sound waits for a read while a confirmed state younger than 5 seconds is known, and failed writes of the silence clock don't end a call whose caller speaks.","result":"pass"}
- 2027-01-02 — T002: the admission service adds 82 lines and removes 114; the reproducer, test_admission.py with 173 cases, 50 cases of the slow state and slot release files and the quick check with 1712 tests pass; only the setups named in the plan changed, and one test got a new name because two writes of one copy no longer overlap
- 2027-01-02 — scope reassessed before T003: issue 762, the approved design and the full diff agree; T003 only adds tests, so no obligation and no impact is new
- 2027-01-02 — T003: 13 new cases for late answers, refusals, repeated reads, turns, a start that reads first and the limit of the sweep. They passed ten times while other tests ran, and four deliberate faults in the code each made one of them fail. No fault of T002 was found. The quick check passes.
- 2027-01-02 — scope reassessed before T004: issue 762, the approved design and the full diff agree; T004 follows point 4 of the design in the same product file, so no obligation and no impact is new
- 2027-01-02 — T004: the admission service now adds 134 lines and removes 144 in total, of 140 allowed. The new cases passed ten times while other tests ran, and five deliberate faults each made one fail. 194 cases of test_admission.py, 34 of the slow state limits, the other files the change touches and the quick check with 1712 tests pass. One test outside the list of the plan needed a new setup: a request during the greeting waits for its place. It held back the read after a write, which the approved design removes. Now it holds back the answer of the write. Its rule and its checks stay, and it passed ten times under load.
- 2027-01-02 — scope reassessed for T005: issue 762, the approved design and the full diff agree; T005 only adds a test, so no obligation and no impact is new
- 2027-01-02 — T005: five calls with a store that is 0.1 seconds slower hold for 30 seconds. Recorded run alone on a cloud runner with 4 processors, AMD EPYC 7763: 5 of 5 held, sound in 1 / 2 / 4 ms late, sound out 5 / 6 / 9 ms late, for half / 90 / 99 percent. It passed ten times with five runs at once, 99 percent at most 101 ms late. An earlier draft failed once in ten such runs, because its client sent more sound at once after a stall than the runtime accepts; now the client keeps to that limit. The draft failed on the code of main. The test has its own file, test_five_slower_calls.py, because the logged reproduction covers the whole file test_slower_database.py. Product code: 134 lines added, limit 140. The quick check with 1712 tests passes. 753 is not merged, so its capacity test still has to run by hand on the final code.
- 2027-01-02 — paused after T005: session time budget
- 2027-01-02 — resumed: T006, by the comment of marvinbuss of 15:33, who read the changed product code, found nothing to correct and agreed with the changed greeting test
- 2027-01-02 — scope reassessed before T006: issue 762, the approved design and the full diff agree; T006 only describes the rules in three documents, so no obligation and no impact is new. The run of 5, 10 and 20 calls that the comment asks for is a measurement only.
- 2027-01-02 — T006: the three documents state the new rules and no page says that sound waits for the store for 0.3 seconds. The docs check passes with 1787 documents and 178 diagrams.
- 2027-01-02 — scope reassessed before T007: issue 762, the approved design and the full diff agree; reading every document against FR-010 showed that the capacity page still names one write per turn for the words of the caller. T007 adds this fourth document, so no obligation and no impact is new
- 2027-01-02 — measured with the capacity tool of pull request 753 on the product code of this branch plus its 14 added product lines, which only make the limit of five calls changeable. AMD EPYC 7763, 4 processors, runtime limited to 0.5 processors and 1024 MB. Five calls, 30 seconds, store 0.1 seconds slower: 5 of 5 held, sound in 1, 2 and 3 ms and sound out 1, 2 and 3 ms at half, 90 and 99 percent. SC-001 is met. The time added to an answer was 543, 1628 and 2109 ms, for which this issue sets no limit
- 2027-01-02 — measured the same way with the normal store for 120 seconds per step, as a measurement only. 5 calls: 5 held, sound in at most 2 ms at 99 percent. 10 calls: 10 held, 4 ms. 20 calls: 20 held, sound in 19, 279 and 330 ms, with the runtime at 0.48 of its 0.5 processors. One copy carries 10 calls by the limits of the tool
- 2027-01-02 — T007: the capacity page names at most one write every 2 seconds for each call, and no other page in docs names a rate for it. The docs check passes with 178 diagrams
- 2027-01-02 — regression {"requirement":"specs/709-slow-state-read/spec.md#FR-005","test":"code/backend/tests/integration/test_slower_database.py::test_sound_never_waits_during_constant_writes","revision":"snapshot:41a2f697dad8c4c4f504ca4a27864e83ff31363bf606fd4f58b278603f9fed2c","expected":"With a slower database and a write always going on, no piece of sound waits for a read while a confirmed state younger than 5 seconds is known, and failed writes of the silence clock don't end a call whose caller speaks.","actual":"With a slower database and a write always going on, no piece of sound waits for a read while a confirmed state younger than 5 seconds is known, and failed writes of the silence clock don't end a call whose caller speaks.","result":"pass"}
- 2027-01-02 — scope reassessed after T007: issue 762, the approved design and the full diff agree. T007 corrects one page that FR-010 covers, so no obligation and no impact is new
- 2027-01-02 — implementation complete
- 2027-01-02 — final-reassessment {"type":"full","changes":"Pass 1 compared code commit 050d141b with issue 762, the approved design and the full diff with main. The product code follows the four points of the plan, every wait has a limit, and every rule has a test. The only gap found on the way was one stale page, fixed as T007 before this pass. Scope and design are unchanged, and no gap is left. Run on this code: the repository check with 1712 passed and 12 skipped, and 1061 tests of the feature, including the admission, voice, text, slow state and slot release files. The documentation check with 178 diagrams ran on the same documents shortly before the pass. The capacity tool of pull request 753 held 5 of 5 calls with the slower store, with sound at most 3 ms late at 99 percent, so SC-001 is met. Product code has 134 new lines of 140. Nothing ran against the real store. Project checks is pending, because its run for this code has not finished; no full run on this branch has failed so far","request":{"selection":{"snapshot":{"feature":"762-slow-database-calls","approval":"commit:ffab992e0e46779034f71e59746660286d51bcbc","head":"commit:050d141ba6826128bfca9c37047b12ceb704d9ff","tree":"commit:c695060165ea53e29b1400b2990b4e91039d4261","base":"commit:b85d670625c2b4af1864839971464e55b932aa5b","inputs":{"spec":"sha256:18ca994393203a6b74ae6887972eeb042bb22dd5c4f39217f242bd8a735996c4","plan":"sha256:906e986ad0baf3f47b69e84d6da8d863f9c9b56a12fa4cbe865123d8e02bdfc2","tasks":"sha256:a9e23af36feb03fd6a381dea7354a8e4477883c037fa1d481229b084dcb4a185","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US2/AC1","US2/AC2","US2/AC3","US3/AC1","US3/AC2"],"success":["SC-001","SC-002","SC-003","SC-004","SC-005","SC-006"],"plan":["plan:newest-state-wins","plan:sound-does-not-wait","plan:one-change-at-a-time","plan:silence-clock","plan:start-reads-first","plan:sweep-limit","plan:size","plan:rollout"],"tasks":["T001","T002","T003","T004","T005","T006","T007"],"constitution":["constitution:II","constitution:III","constitution:VI","constitution:VII","constitution:IX","constitution:X","constitution:XI","constitution:XIII","constitution:XIV","constitution:XVI"],"tests":["test:constant-writes","test:newest-state","test:refusals","test:turns-and-limits","test:silence-clock","test:five-calls","test:feature-709"]},"checks":["Project checks","ci.py check","feature tests","documentation check"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Project checks":{"outcome":"pending"},"ci.py check":{"outcome":"success"},"feature tests":{"outcome":"success"},"documentation check":{"outcome":"success"}}},"approval":"commit:ffab992e0e46779034f71e59746660286d51bcbc","snapshot":"snapshot:41a2f697dad8c4c4f504ca4a27864e83ff31363bf606fd4f58b278603f9fed2c","pass":1}
- 2027-01-02 — converged after 1 pass(es); Project checks is pending
- 2027-01-02 — review of ef422e27: a read whose answer is older than what this copy already knows now returns the newer state, so the work that asked sees a refusal at once; test_a_late_answer_of_an_older_read_does_not_bring_back_a_released_slot covers it and fails on the old code. 136 of 140 new lines; 229 tests around it pass
- 2027-01-02 — review of a6fdb200: the two seconds between two writes of the silence clock count from the write itself and not from the wait for its turn, and each step of a release starts from the result of the step before, so a sweep needs two reads for an abandoned call instead of four; tests first. The maintainer's limit is now 150 new lines of product code for such findings
