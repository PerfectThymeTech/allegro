---
feature: 673-words-in-right-message
issue: 673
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
updated: 2026-12-31
---

# Gate ledger: 673-words-in-right-message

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

- 2026-12-31 — specified: restores FR-009 of feature 363; the cause was confirmed on made-up sound with the unchanged code
- 2026-12-31 — clarify round 1 asked: four questions about unheard words, a change of the agent without a pause, long pauses, and the recorded run
- 2026-12-31 — clarify round 1 answered by marvinbuss with option A for all four questions; the text of the spec follows the answers
- 2026-12-31 — scope compared with the issue, feature 363 and the approved history: no new impact, the track stays standard
- 2026-12-31 — agent decision Q5: without a pause the new agent starts after a complete sentence and 0.4 seconds without new words — the runtime itself waits 0.5 seconds without words before it lets the next agent speak
- 2026-12-31 — agent decision Q6: after the change is announced, the first pause starts the new agent, as today — nothing in the call tells a second sentence of the first agent apart
- 2026-12-31 — fresh clarify scan found nothing left to ask
- 2026-12-31 — plan and tasks written: a prototype outside the repository passed the existing voice and run tests, and the planned regression failed on the code of today and passed with the design
- 2026-12-31 — analyze started; no earlier approval exists
- 2026-12-31 — analyze pass 1 at 754eb6a: four findings, two MEDIUM and two LOW, all settled by the agent
- 2026-12-31 — agent decision Q7 (F1, MEDIUM): a caller that interrupts is told the words of the phrase being said, as today, but no phrase that still waits — the issue is about the written messages, and the task promised more than the plan builds
- 2026-12-31 — agent decision Q8 (F2, MEDIUM): the second task also runs the tests of background sounds, evaluation runs and quality runs — they use the changed stand-in
- 2026-12-31 — agent decision Q9 (F3 and F4, LOW): the last task replaces both outdated sentences of the architecture document, and the plan names all new limits — both texts were incomplete
- 2026-12-31 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-31 — approved for implementation by marvinbuss at e424b9c, with the agent decisions Q5 to Q9: https://github.com/PerfectThymeTech/allegro/pull/677#issuecomment-8255990424
- 2026-12-31 — the approval includes one reduction of T004: only phrases whose sound never started are left out, no single pieces and no special end of a call; it changes the answer to Q1, needs no new question, and the design is adapted in the same step as T004
- 2026-12-31 — scope compared before T001 with the issue, feature 363 and the approved design: no new impact, the track stays standard
- 2026-12-31 — reproduction {"requirement":"specs/363-voice-callers/spec.md#FR-009","test":"code/management/tests/unit/test_voice_conversation_words.py::test_words_of_the_next_sentence_start_the_next_message","revision":"snapshot:5ffb942e7c39a10cdf911abbef9a7687133dc4e98603a4d56d0e951d99cab192","expected":"Every word of a simulated voice call stands in the message in which it is heard, under the agent that said it, on both sides of the call.","actual":"With the same agent and with a change of the agent, Invoice thirty, stands in the message before, and the next message starts with forty is due.","result":"fail"}
- 2026-12-31 — regression {"requirement":"specs/363-voice-callers/spec.md#FR-009","test":"code/management/tests/unit/test_voice_conversation_words.py::test_words_of_the_next_sentence_start_the_next_message","revision":"snapshot:ed46803bd2e45551d0a191b05505d5ece6298e633aff0046e26942feca798bcf","expected":"Every word of a simulated voice call stands in the message in which it is heard, under the agent that said it, on both sides of the call.","actual":"Every word of a simulated voice call stands in the message in which it is heard, under the agent that said it, on both sides of the call.","result":"pass"}
- 2026-12-31 — T002 done: the tests of the task pass, 454 in all, the new ones ten times in a row, and the repository check passes
- 2026-12-31 — regression {"requirement":"specs/363-voice-callers/spec.md#FR-009","test":"code/management/tests/unit/test_voice_conversation_words.py::test_words_of_the_next_sentence_start_the_next_message","revision":"snapshot:0a1d17a273b451e1dbbdcb035da9fec792fb066d86effa2f6df6b6ccfaf9da72","expected":"Every word of a simulated voice call stands in the message in which it is heard, under the agent that said it, on both sides of the call.","actual":"Every word of a simulated voice call stands in the message in which it is heard, under the agent that said it, on both sides of the call.","result":"pass"}
- 2026-12-31 — T003 done: the four cases for a change without a pause failed before the change, the tests of the task pass, 461 in all, and the repository check passes
- 2026-12-31 — design gates reopened: the reduction of T004 that marvinbuss described in his approval is now written into the spec, the plan and the tasks, in the same step as the code: https://github.com/PerfectThymeTech/allegro/pull/677#issuecomment-8255990424
- 2026-12-31 — regression {"requirement":"specs/363-voice-callers/spec.md#FR-009","test":"code/management/tests/unit/test_voice_conversation_words.py::test_words_of_the_next_sentence_start_the_next_message","revision":"snapshot:509f9ac102b5d81f85ddde84279d1e2029e400eb03116a7af186576ee217b57a","expected":"Every word of a simulated voice call stands in the message in which it is heard, under the agent that said it, on both sides of the call.","actual":"Every word of a simulated voice call stands in the message in which it is heard, under the agent that said it, on both sides of the call.","result":"pass"}
- 2026-12-31 — T004 done: five new cases failed before the change, the tests of the task pass, 467 in all, the timed ones ten times in a row, and the repository check and the documentation check pass
- 2026-12-31 — fresh clarify scan and analyze pass 3 on the reduced design: no question and no finding; the spec, the plan, the tasks and the documents say the same
- 2026-12-31 — approval of marvinbuss recorded again, not given a second time: his comment approved the design with exactly this reduction and said that it needs no new question: https://github.com/PerfectThymeTech/allegro/pull/677#issuecomment-8255990424
- 2026-12-31 — scope compared after T004 with the issue, feature 363, the approved design and the full diff: smaller than approved at first, no new impact, the track stays standard
- 2026-12-31 — final-reassessment {"type":"full","changes":"Compared every requirement, scenario, task and plan point with the full diff to main: no gap. The scope is smaller than approved at first and has no new impact. The recorded run of SC-002 is checked by a person after the merge, as answered in Q4. Passed on this code: 467 voice and run tests, 5 end-to-end call tests with the real console and runtime, the repository check, and the documentation check. Project checks is pending; its run starts with the push of this entry.","request":{"selection":{"snapshot":{"feature":"673-words-in-right-message","approval":"commit:990e3f1ed45cced363a1327537b500050b560174","head":"commit:b058c8faf1b305b63ee8c79f042fc6d0975e581c","tree":"commit:2d25055f626e2d1c8fea41e484b54e1a6ed69d69","base":"commit:7b21a5887914c6e9bc26ded04ccadb29c2196e3f","inputs":{"spec":"sha256:fec69efb9366d10bb7a3f18130d40104d897349437cc2e3012ab8884b6311305","plan":"sha256:26db64424fed9d90608fcf8dd8f106ed608866f7c1ae5ec27d7cad3783119d33","tasks":"sha256:b1bd7d0548714b9f1978489a0666453ffe4bef93fc75fe6feded3b5c4df0c772","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US2/AC1","US2/AC2","US2/AC3","US3/AC1","US3/AC2","US3/AC3"],"success":["SC-001","SC-002","SC-003"],"plan":["plan:words-with-times","plan:phrases","plan:clock-jumps","plan:agent-change","plan:unheard-words","plan:documents","plan:stored-untouched","plan:limits"],"tasks":["T001","T002","T003","T004"],"constitution":["constitution:security-first","constitution:documentation","constitution:test-first","constitution:specification-before-code","constitution:humans-decide","constitution:one-issue","constitution:separation-of-duties","constitution:simplicity"],"tests":["test:regression","test:phrases","test:voice-conversation","test:voice-calls","test:evaluation-and-quality-runs","test:end-to-end-call"]},"checks":["voice and run tests","end-to-end call tests","ci.py check","verify_docs.py","Project checks"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"voice and run tests":{"outcome":"success"},"end-to-end call tests":{"outcome":"success"},"ci.py check":{"outcome":"success"},"verify_docs.py":{"outcome":"success"},"Project checks":{"outcome":"pending"}}},"approval":"commit:990e3f1ed45cced363a1327537b500050b560174","snapshot":"snapshot:509f9ac102b5d81f85ddde84279d1e2029e400eb03116a7af186576ee217b57a","pass":1}
- 2026-12-31 — converged after 1 pass; Project checks pending, its run starts with the push of this entry, and its number is in the reply on the pull request
