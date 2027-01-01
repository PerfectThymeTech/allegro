---
feature: 674-varied-first-words
issue: 674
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
converge_passes: 1
converge_gap_passes: 0
updated: 2026-12-31
---

# Gate ledger: 674-varied-first-words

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

- 2026-12-31 — clarify round 1: 4 question(s) posted
- 2026-12-31 — clarify round 1 answered by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/679#issuecomment-8255425965: Q1 A, Q2 A, Q3 A, Q4 B, and an instruction on the length and the examples of the voice text; the spec changed, so every later gate stays pending
- 2026-12-31 — clarify round 1: 4 answered, 0 deferred
- 2026-12-31 — scope comparison on resume: issue 674 is unchanged since the first session, the answers narrow the fourth criterion to versions without a stored text and add a limit for the length, impacts and track stay the same
- 2026-12-31 — agent decision Q5: the fixed list holds English names of mouth, breath and throat sounds, laughter and noise in square brackets — the answer to Q2 asks for a short fixed list and leaves its entries open
- 2026-12-31 — agent decision Q6: a piece that is only a mark counts as no words, like a blank piece today — a cough is no request
- 2026-12-31 — agent decision Q7: when the voice has already answered the only question, the agent asks briefly how it can help — an agent must always answer something, and this repeats nothing
- 2026-12-31 — agent decision (visual): no mockup and no diagram — no page changes, only a default text and the words of a conversation
- 2026-12-31 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-31 — plan created or updated
- 2026-12-31 — tasks created or updated
- 2026-12-31 — analyze pass 1: 2 findings, A1 MEDIUM a planned test repeated an existing one, A2 LOW the voice text did not say that a short sound is the most for a yes-or-no question
- 2026-12-31 — agent decision Q8 (A1, MEDIUM): T003 is merged into T002 — an existing test already covers versions without a stored text, with earlier defaults and with own texts
- 2026-12-31 — agent decision Q9 (A2, LOW): the example for a yes-or-no or follow-up question says only, and the example for a number is shorter to keep the length — FR-003 asks for at most a short word
- 2026-12-31 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-31 — analyze round 2: approval question Q10 posted
- 2026-12-31 — approved for implementation by @marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/679#issuecomment-8255955359: the design of 1f7ce5aa with the agent decisions Q5 to Q9 and the visual decision; Project checks is to be recorded as pending with its run at converge, without waiting
- 2026-12-31 — scope comparison before implementation: issue 674, the approved design and the branch are unchanged since the approval request, impacts and track stay the same
- 2026-12-31 — reproduction {"requirement":"specs/583-natural-voice-texts/spec.md#FR-003","test":"code/management/tests/unit/test_default_voice_rules.py::test_the_voice_reacts_first_and_mentions_checking_only_before_a_lookup","revision":"snapshot:ff509da8e0d4cba75e14b19b9b18317c131a03e0cc85e1cb75db480e33d572ae","expected":"The first words of an answer react to what the caller said, short and varied. Words about checking come only before a lookup, in at most a third of the answers and never twice in a row. The question whether Allegro is an AI is answered once, and the written conversation has no marks for sounds.","actual":"The default voice text has no rule to react first. It asks for the answer first and offers only words about a lookup before it.","result":"fail"}
- 2026-12-31 — the outdated half of the older test in the same file is removed with T001 instead of T002, because the gate wants the whole test file unchanged between the failing and the passing run; the regression failed again on this file for the same reason
- 2026-12-31 — reproduction {"requirement":"specs/583-natural-voice-texts/spec.md#FR-003","test":"code/management/tests/unit/test_default_voice_rules.py::test_the_voice_reacts_first_and_mentions_checking_only_before_a_lookup","revision":"snapshot:a110040e0c8d5582df2e192cbdd409ccb477e01fa482dc14975374c9a8446f5d","expected":"The first words of an answer react to what the caller said, short and varied. Words about checking come only before a lookup, in at most a third of the answers and never twice in a row. The question whether Allegro is an AI is answered once, and the written conversation has no marks for sounds.","actual":"The default voice text has no rule to react first. It asks for the answer first and offers only words about a lookup before it.","result":"fail"}
- 2026-12-31 — regression {"requirement":"specs/583-natural-voice-texts/spec.md#FR-003","test":"code/management/tests/unit/test_default_voice_rules.py::test_the_voice_reacts_first_and_mentions_checking_only_before_a_lookup","revision":"snapshot:2b02113cbef95f55939141a2daeb1f913268263bee623a7f9831ed00416ae570","expected":"The first words of an answer react to what the caller said, short and varied. Words about checking come only before a lookup, in at most a third of the answers and never twice in a row. The question whether Allegro is an AI is answered once, and the written conversation has no marks for sounds.","actual":"The first words of an answer react to what the caller said, short and varied. Words about checking come only before a lookup, in at most a third of the answers and never twice in a row. The question whether Allegro is an AI is answered once, and the written conversation has no marks for sounds.","result":"pass"}
- 2026-12-31 — T004 done: its named check ran 1346 tests, 1343 passed and three failed; two of these pinned the exact instructions of a call and one combined the new note with itself, which no call does; after correcting the three tests, their two files pass with 193 tests; the new test over the connection passed ten times in all 15 cases
- 2026-12-31 — deviation in T005: the limit of a piece in services/conversation.py grows by the length of a held mark, because the start of a mark can come on top of the longest piece; the plan did not name this file for T005
- 2026-12-31 — the pushed commit of T004 has no Refs line, because the push made the commit itself; history is not rewritten
- 2026-12-31 — T005 is written but not ticked: its new tests failed before the wiring and pass now, ten times for those over a connection, and so do the other named files and one of the five variants of the voice endpoint tests; the complete named check, the quick check and the documentation check are still due
- 2026-12-31 — paused after T004: session time budget
- 2026-12-31 — resumed: T005
- 2026-12-31 — Scope compared on resume: the issue text, the approved spec, plan and tasks and the full diff agree. The only differences from the plan are the two already logged for T005. Impacts and the track stay the same, and no gate reopens.
- 2026-12-31 — T005 done on the code of 40e84af0: its complete named check passed with 724 tests, the quick check passed with 1712 tests and 12 skipped in its last part, and the documentation check passed with 177 diagrams after Chromium was prepared
- 2026-12-31 — regression {"requirement":"specs/583-natural-voice-texts/spec.md#FR-003","test":"code/management/tests/unit/test_default_voice_rules.py::test_the_voice_reacts_first_and_mentions_checking_only_before_a_lookup","revision":"snapshot:e6709994f3b90a302ced9d92e560c7e37ac8e63bb5b32a1d0b39cbd7f1c812bc","expected":"The first words of an answer react to what the caller said, short and varied. Words about checking come only before a lookup, in at most a third of the answers and never twice in a row. The question whether Allegro is an AI is answered once, and the written conversation has no marks for sounds.","actual":"The first words of an answer react to what the caller said, short and varied. Words about checking come only before a lookup, in at most a third of the answers and never twice in a row. The question whether Allegro is an AI is answered once, and the written conversation has no marks for sounds.","result":"pass"}
- 2026-12-31 — scope compared before the end of the implementation: issue 674, the approved design and the full diff agree; no new impact, no new follow-up task and no gate reopens
- 2026-12-31 — implementation complete
- 2026-12-31 — final-reassessment {"type":"full","changes":"Compared the complete diff to main with issue 674, the answers to Q1 to Q4, the agent decisions Q5 to Q9, all requirements, scenarios, success criteria, plan decisions, tasks and the applicable principles. No gap, no new impact, scope unchanged. The two known deviations stay as logged: the limit of a piece in the conversation service grows by 17 bytes, and the commit of T004 has no Refs line. Results of this session: the named check of T005 passed with 724 tests, the other backend tests named by T002 and T004 passed with 907 tests on this head, and the 20 tests of the two voice text files in the console passed, the regression included. The repository check passed with 1712 passed and 12 skipped in its last part, and the documentation check passed with 177 diagrams. These two and the 724 tests ran before the tick of T005 and the last ledger lines, with the same code and documentation. SC-001 to SC-003 are not proven here: only the recorded run in int after the merge and before the release can show them, and the maintainer records it. Project checks is pending, and its run starts with the next push. All earlier runs of this branch were cancelled, so no full green run exists for this code yet.","request":{"selection":{"snapshot":{"feature":"674-varied-first-words","approval":"commit:89b1c5bb3e463773365da81869898304b7ba3fe3","head":"commit:ef5da0d7a3cb6716218577c78614766b27d6cfbd","tree":"commit:8099687eda96a9fac96995048a5212d4ce78db68","base":"commit:7b21a5887914c6e9bc26ded04ccadb29c2196e3f","inputs":{"spec":"sha256:10b216f36bdb0cd1c7ed1c5a744f525b8fff04a34ca12619b47ff27378b34ddb","plan":"sha256:df788f780ce528b22d55f88ea4b8dabff07bddbc3a93ab0f71b56c1f8d184594","tasks":"sha256:99509daef851747bcb2b3b9972849aad8b419c9fa6ac43852fc247cac9d6bec5","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010","FR-011","FR-012","FR-013"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US1/AC4","US2/AC1","US2/AC2","US2/AC3","US3/AC1","US3/AC2","US4/AC1","US4/AC2","US4/AC3"],"success":["SC-001","SC-002","SC-003","SC-004","SC-005","SC-006"],"plan":["plan:default-voice-text","plan:words-that-count-as-said","plan:marks-for-sounds","plan:time","plan:check-in-int"],"tasks":["T001","T002","T004","T005"],"constitution":["constitution:security-first","constitution:documentation","constitution:real-time-call-handling","constitution:logging-and-monitoring","constitution:test-first","constitution:specification-before-code","constitution:humans-decide","constitution:one-issue-one-pull-request","constitution:separation-of-duties","constitution:simplicity-and-traceability","constitution:evaluated-agent-behavior"],"tests":["test:default-voice-rules","test:default-prompts","test:modality-defaults","test:live-composition","test:agent-composition","test:ai-introduction","test:conversation-unit","test:sound-marks","test:gpt-live","test:voice-endpoint","test:caller-voice-endpoint","test:wait-feedback","test:idle-question"]},"checks":["T001 regression","voice text tests","agent note tests","sound mark tests","repository check","docs check","Project checks"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"T001 regression":{"outcome":"success"},"voice text tests":{"outcome":"success"},"agent note tests":{"outcome":"success"},"sound mark tests":{"outcome":"success"},"repository check":{"outcome":"success"},"docs check":{"outcome":"success"},"Project checks":{"outcome":"pending"}}},"approval":"commit:89b1c5bb3e463773365da81869898304b7ba3fe3","snapshot":"snapshot:e6709994f3b90a302ced9d92e560c7e37ac8e63bb5b32a1d0b39cbd7f1c812bc","pass":1}
- 2026-12-31 — converged after 1 pass(es); Project checks pending
