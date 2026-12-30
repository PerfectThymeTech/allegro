---
feature: 581-caller-talks-over
issue: 581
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
converge: in-progress
converge_passes: 1
converge_gap_passes: 1
updated: 2026-12-30
---

# Gate ledger: 581-caller-talks-over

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

- 2026-12-30 — agent decision (visual): no new visual and no diagram — no page or flow between parts is added
- 2026-12-30 — clarify round 1: 3 question(s) posted
- 2026-12-30 — resumed with the answers of round 1; compared the issue, the linked specs 363 and 155, the artifacts and the diff: only feature documents exist, scope and evidence stay unchanged
- 2026-12-30 — clarify round 1: 3 answered, 0 deferred, by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/588#issuecomment-8206826550
- 2026-12-30 — agent decision Q4: the agent is speaking from the first to the last sound of its answer, pauses under 1 second included — the same border as the parts of the transcript
- 2026-12-30 — agent decision Q5: new words wait until the voice has finished the dropped ones — otherwise the caller would say the dropped words first
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — plan created or updated
- 2026-12-30 — tasks created: 4 tasks
- 2026-12-30 — analyze pass 1: 3 findings (F1 MEDIUM, F2 LOW, F3 LOW), no size limit exceeded
- 2026-12-30 — agent decision Q6 (F1 MEDIUM, F2 LOW): T001 and T002 also run the integration tests of voice calls, and T004 also changes the architecture document — they use the same double and describe the same rule
- 2026-12-30 — agent decision Q7 (F3, LOW): a caller that chose to wait has nothing to drop — it has no words
- 2026-12-30 — plan and tasks updated for pass 1
- 2026-12-30 — correction for pass 1: it read tasks.md from the working tree, because commit 4a1d0d89 was pushed without that file; pass 2 repeats the whole scan on a commit that has every artifact
- 2026-12-30 — analyze pass 2: no finding, 4 tasks, all requirements covered, on commit 847d1b66
- 2026-12-30 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-30 — clarify round 1 as presented is kept in https://github.com/PerfectThymeTech/allegro/blob/847d1b6647c6645102c0e3fec0ef40f6510269c6/specs/581-caller-talks-over/questions.md
- 2026-12-30 — approved by marvinbuss for commit d1ed679e in https://github.com/PerfectThymeTech/allegro/pull/588#issuecomment-8207311354 ; all agent decisions confirmed. He reports from run 21 that the voice answered its own words instead of saying them, which FR-004 and T003 already cover
- 2026-12-30 — scope compared at the start: issue 581, the approved design and the diff against main are unchanged; the report from run 21 confirms fault 2 and adds no requirement
- 2026-12-30 — reproduction {"requirement":"specs/363-voice-callers/spec.md#FR-005","test":"code/management/tests/unit/test_voice_conversation.py::test_the_caller_listens_when_the_agent_goes_on_first","revision":"snapshot:2e9f9257e08f10221d45b068a269fe67e2eb545786f408b7da11c71723b76b2e","expected":"A simulated caller interrupts only on purpose and says only the words given to it, and a short listening sound while the agent speaks breaks no turn-taking rule and is no turn that waits for an answer.","actual":"In all three cases the caller said its old words over the second part of the agent, and in the case with a goodbye the call also ended.","result":"fail"}
- 2026-12-30 — regression {"requirement":"specs/363-voice-callers/spec.md#FR-005","test":"code/management/tests/unit/test_voice_conversation.py::test_the_caller_listens_when_the_agent_goes_on_first","revision":"snapshot:a339b8d06cbbb54c8ad9f863c46e9492836606fed71a398497e0d012171bc28c","expected":"A simulated caller interrupts only on purpose and says only the words given to it, and a short listening sound while the agent speaks breaks no turn-taking rule and is no turn that waits for an answer.","actual":"A simulated caller interrupts only on purpose and says only the words given to it, and a short listening sound while the agent speaks breaks no turn-taking rule and is no turn that waits for an answer.","result":"pass"}
- 2026-12-30 — T002 done: the unchanged regression passes, also ten times and beside other tests, and so do the four contract tests of the drop, which failed before the change. The tests for interruptions on purpose are unchanged. Compared with the approved design at the approval: no change of scope
- 2026-12-30 — T003 done: the voice gets the words as text to read exactly, part by part. Ten changed or new expectations failed before the change; afterwards 36 tests passed, and the timed ones passed ten times and beside each other. The repository check passed. Scope compared with the issue, the approved design and the diff: unchanged. The comment with the approval adds a second observation of the same fault and no new requirement.
- 2026-12-30 — T004 done: the judge and the slowest answer leave out the listening sounds of a caller while the agent speaks. Five table rows failed before the change; afterwards all 36 tests of the judge passed, and the word list matches the data model. The repository check passed. Scope compared with the issue, the approved design and the diff: unchanged.
- 2026-12-30 — Final scope comparison after all four tasks: the issue, the answers, the approval and the design at d1ed679e against the full diff. Nothing outside the plan was changed and every obligation is kept. The unchanged regression of T001 passed again on the final code, with 147 management tests and 36 backend tests.
- 2026-12-30 — regression {"requirement": "specs/363-voice-callers/spec.md#FR-005", "test": "code/management/tests/unit/test_voice_conversation.py::test_the_caller_listens_when_the_agent_goes_on_first", "revision": "commit:5f02f15a536aee218eb4b5f756e55d9e319b4fd8", "expected": "A simulated caller interrupts only on purpose and says only the words given to it, and a short listening sound while the agent speaks breaks no turn-taking rule and is no turn that waits for an answer.", "actual": "A simulated caller interrupts only on purpose and says only the words given to it, and a short listening sound while the agent speaks breaks no turn-taking rule and is no turn that waits for an answer.", "result": "pass"}
- 2026-12-30 — implementation complete
- 2026-12-30 — Converge pass 1, full, on 5f02f15a: one gap, next step repair with T005. The journey of a simulated caller through both real apps times out on the current code, in both variants, because its stand-in for the voice model knows only the old way to give words (FR-004, HIGH). A first run of that suite had passed, but it had used installed copies of both apps from before the change, so it counts for nothing. No gap was found in the code of the drop, the exact reading, the listening sounds or in the documents. Project checks were still pending.
- 2026-12-30 — T005 done: with both apps newly installed from this checkout, both variants of the journey failed before the change with a timeout and passed after it. A drop was also tried once through both real apps with a temporary copy of the journey: the dropped words were not in the transcript, the caller asked again and reached its goal. Scope compared with the issue, the approved design and the diff: unchanged, only a test stand-in follows the approved exact reading.
- 2026-12-30 — regression {"requirement":"specs/363-voice-callers/spec.md#FR-005","test":"code/management/tests/unit/test_voice_conversation.py::test_the_caller_listens_when_the_agent_goes_on_first","revision":"commit:fb55e87124f6921dd5e456521cbf6b00eeb1e4bd","expected":"A simulated caller interrupts only on purpose and says only the words given to it, and a short listening sound while the agent speaks breaks no turn-taking rule and is no turn that waits for an answer.","actual":"A simulated caller interrupts only on purpose and says only the words given to it, and a short listening sound while the agent speaks breaks no turn-taking rule and is no turn that waits for an answer.","result":"pass"}
- 2026-12-30 — implementation complete, with T005 from converge pass 1
- 2026-12-30 — converge pass 2 started but not counted: reading the code, tests and documents again showed no further gap. The checks it needs have no result yet. CI for the head was still waiting for runners. The local full suite was stopped at 28 percent without a failure, and the local documentation check ran into a limit of two minutes. CodeQL skipped its analysis because the database is too large
- 2026-12-30 — paused in converge after pass 1: session time budget
