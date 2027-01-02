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
converge: in-progress
converge_passes: 0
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
