---
feature: 660-text-status-lines
issue: 660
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

# Gate ledger: 660-text-status-lines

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

- 2026-12-31 — agent decision (visual): one temporary line with calm dots, the agent and the tool where the answer will appear — it is where the reader looks and leaves no row behind
- 2026-12-31 — clarify round 1: 3 question(s) posted
- 2026-12-31 — clarify round 1: 3 answered, 0 deferred, by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/662
- 2026-12-31 — scope reassessed on resume: issue, linked authority and artifacts are unchanged, no code exists yet, and the answers stay within the recorded impacts
- 2026-12-31 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-31 — plan created or updated
- 2026-12-31 — tasks created or updated
- 2026-12-31 — analyze pass 1: 4 LOW findings, all settled as agent decisions
- 2026-12-31 — agent decision Q4 (F1, LOW): T003 names the voice test data that uses the old section and takes it from the fixture — the voice test keeps what it expects
- 2026-12-31 — agent decision Q5 (F2, LOW): a browser test shows that a voice test has no text cue — voice must stay as it is
- 2026-12-31 — agent decision Q6 (F3, LOW): the comparison of a replay shows no cue and keeps its own words for waiting — it already says that an answer is awaited
- 2026-12-31 — agent decision Q7 (F4, LOW): the automatic move from Welcome to Routing shows like a handover and is left out of the count in SC-001 — it needs no request to the model
- 2026-12-31 — spec and plan changed by the fixes of analyze pass 1; clarify, plan and tasks are checked again
- 2026-12-31 — agent decision Q8 (clarify rescan): the move from Welcome to Routing comes right after the greeting and shows only if a message already waits — this is when the runtime makes the move, and it corrects the wording of Q7
- 2026-12-31 — clarify rescan after the fixes of analyze pass 1: nothing left to ask
- 2026-12-31 — plan and tasks updated and checked again after the fixes of analyze pass 1
- 2026-12-31 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-31 — implementation approval requested as Q9
- 2026-12-31 — approved for implementation by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/662, spec, plan and tasks at 02c45fa5 with the agent decisions Q4 to Q8 and the points in Q9
- 2026-12-31 — directions with the approval: note Project checks as pending with the number of its run and don't wait for it; the pull request stays a draft until converge is done; the manual check in int comes after the next deployment, not before the merge
- 2026-12-31 — scope reassessed on resume: issue, linked authority and approved design are unchanged, the diff has only feature documents, and T001 stays within the recorded impacts
- 2026-12-31 — reproduction {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#quiet-handovers-fr-026-fr-027","test":"code/backend/tests/unit/test_conversation.py::test_a_text_turn_asks_the_model_only_for_handovers_and_the_answer","revision":"snapshot:9802d50eafde649549352e578e0e241195981ed0c4043e127e902ab341da7dc4","expected":"In a text turn with a handover between agents without tools, the model gets only the requests for the handover and for the answer. The application itself shows that an agent is working, which agent took over and which tool is running, and no status line makes the answer later.","actual":"A turn with one handover makes 4 requests to the model instead of 2, a turn without a handover makes 2 instead of 1, and a turn with two handovers makes 6 instead of 3, because each agent first writes a status line.","result":"fail"}
- 2026-12-31 — regression {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#quiet-handovers-fr-026-fr-027","test":"code/backend/tests/unit/test_conversation.py::test_a_text_turn_asks_the_model_only_for_handovers_and_the_answer","revision":"snapshot:107c3729d0302fb576a4cb2d01f355f0b23565fb8d0609fbe41b57b882eb9009","expected":"In a text turn with a handover between agents without tools, the model gets only the requests for the handover and for the answer. The application itself shows that an agent is working, which agent took over and which tool is running, and no status line makes the answer later.","actual":"In a text turn with a handover between agents without tools, the model gets only the requests for the handover and for the answer. The application itself shows that an agent is working, which agent took over and which tool is running, and no status line makes the answer later.","result":"pass"}
- 2026-12-31 — T002 scope compared: the diff stays within the approved plan, step 1 and the added sentence of step 2; the tests that compare the shipped default text pass only with the new default rules of T003, so T001 to T003 are pushed together
- 2026-12-31 — scope comparison before T003: issue 660, the approved design and the diff including uncommitted work match. The default rules lose the progress section and gain one rule in both applications, the earlier shipped text is kept as a fixture. No new impact, scope unchanged
- 2026-12-31 — T003 checked: 739 backend tests and 147 management tests pass, and the quick check passes
- 2026-12-31 — scope comparison before T004: issue 660, the approved design and the diff including uncommitted work match. T004 adds one opt-in setting and one event for text, as the contract says. No new impact, scope unchanged
- 2026-12-31 — T004 checked: the 788 tests of its five named files pass while browser tests run beside them, and the new file passed ten times in a row
- 2026-12-31 — T005 checked: the 17 tests of the new cue file pass ten times in a row, partly under load, and the 225 tests of the existing Test Lab files pass. T005 adds only the cue of step 5 of the plan. No new impact, scope unchanged
- 2026-12-31 — T006 checked: 187 management tests, the 31 end-to-end tests and the quick check pass on the tree with T004 to T006. The new end-to-end test fails when the console does not ask. The stand-in for the tool also needs a stand-in for its review, because no destination is approved in live yet. No new impact, scope unchanged
- 2026-12-31 — regression {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#quiet-handovers-fr-026-fr-027","test":"code/backend/tests/unit/test_conversation.py::test_a_text_turn_asks_the_model_only_for_handovers_and_the_answer","revision":"snapshot:c086f64c743f013570ac980a030fece503f53f794f3b402276a8a0a3cb5ca15c","expected":"In a text turn with a handover between agents without tools, the model gets only the requests for the handover and for the answer. The application itself shows that an agent is working, which agent took over and which tool is running, and no status line makes the answer later.","actual":"In a text turn with a handover between agents without tools, the model gets only the requests for the handover and for the answer. The application itself shows that an agent is working, which agent took over and which tool is running, and no status line makes the answer later.","result":"pass"}
- 2026-12-31 — paused after T006: session time budget
- 2026-12-31 — resumed: final scope check and converge
- 2026-12-31 — final scope comparison: issue 660 and its comments, the approved design at 02c45fa5 and the full diff to main match. Only the ticks in the tasks, the ledger and the question file differ from the approved documents. No new impact, scope unchanged
- 2026-12-31 — implementation complete
- 2026-12-31 — final-reassessment {"type":"full","changes":"Compared the complete diff to main with issue 660, the answers to Q1 to Q9, all requirements, scenarios, success criteria, plan decisions, tasks and the nine applicable principles. No gap, no new impact, scope unchanged. Fresh results for the code of f7f8b54d: quick check passed, 732 backend tests, 133 management tests and 31 end-to-end tests passed. A first quick check stopped only because the ledger was committed while it ran, and the repeat on an untouched tree passed. Project checks is pending in run 4921 without a failed job, https://github.com/PerfectThymeTech/allegro/actions/runs/52890491348. The comparison of times in int for SC-004 and the manual check of the agents follow after the next deployment, as approved.","request":{"selection":{"snapshot":{"feature":"660-text-status-lines","approval":"commit:8c2b33191056eeea279c13173b25de9a7762fd0a","head":"commit:caaf7057a4e2285fb4b64392a9e6cb2f98f893de","tree":"commit:b3caa295605cf762b7d76b5f4d52ab633237fb6e","base":"commit:a8da86c3f58335ced23bd2ca9469a550dd6c55e8","inputs":{"spec":"sha256:261a13d001c98fbb9c9f5ca0e4a6abf5c313edccc67b8423d40654d732ae3e9d","plan":"sha256:b561f9e2408b4df39ef8b51ad7d66679607c763426fbf94b18c097c7d1d92b0b","tasks":"sha256:24b4c525c32ee260541517ab293daf4b68fb968c01897ff849ebbf09fec18eac","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010","FR-011","FR-012","FR-013","FR-014"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US1/AC4","US2/AC1","US2/AC2","US2/AC3","US2/AC4","US2/AC5","US3/AC1","US3/AC2"],"success":["SC-001","SC-002","SC-003","SC-004","SC-005","SC-006"],"plan":["plan:tool-removed-in-text","plan:one-added-sentence","plan:tool-status-event","plan:opt-in-setting","plan:temporary-cue"],"tasks":["T001","T002","T003","T004","T005","T006"],"constitution":["constitution:bounded-services","constitution:security-first","constitution:documentation","constitution:real-time-call-handling","constitution:logging-and-monitoring","constitution:test-first","constitution:simplicity-and-traceability","constitution:accessible-frontends","constitution:evaluated-agent-behavior"],"tests":["test:conversation","test:tool-status","test:default-prompts","test:lab-text-cue","test:live-journey"]},"checks":["quick check","backend tests of the quickstart","management tests of the quickstart","end-to-end tests","Project checks"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"quick check":{"outcome":"success"},"backend tests of the quickstart":{"outcome":"success"},"management tests of the quickstart":{"outcome":"success"},"end-to-end tests":{"outcome":"success"},"Project checks":{"outcome":"pending"}}},"approval":"commit:8c2b33191056eeea279c13173b25de9a7762fd0a","snapshot":"snapshot:c086f64c743f013570ac980a030fece503f53f794f3b402276a8a0a3cb5ca15c","pass":1}
- 2026-12-31 — converged after 1 pass(es); Project checks pending in run 4921
