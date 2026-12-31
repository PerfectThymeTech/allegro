---
feature: 659-return-to-own-team
issue: 659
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

# Gate ledger: 659-return-to-own-team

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

- 2026-12-31 — scope compared: the issue asks for a handover that features 007 and 587 allowed only along an arrow, so the intent changes. Access is marked yes, because a missing arrow no longer keeps an agent away from its entry agent
- 2026-12-31 — agent decision (visual): one locked row for the entry agent in the Handovers tab, no change to the graph and no diagram — the tab already explains fixed handovers this way
- 2026-12-31 — clarify round 1: 2 question(s) posted
- 2026-12-31 — scope compared on resume: the answers add one outcome, an answer instead of an error when agents passed a request on until the limit. The impact facts are updated, access and intent stay as they were. No later gate had passed, so none is reopened
- 2026-12-31 — clarify round 1: Q1 and Q2 answered by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/661#issuecomment-8241086938
- 2026-12-31 — clarify round 1: 2 answered, 0 deferred
- 2026-12-31 — agent decision Q3: once a request has come back to an agent that already had it, the last part of its time is kept for the answer — a slow loop would otherwise still end in an error, and other requests keep their full time
- 2026-12-31 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-31 — plan created or updated
- 2026-12-31 — tasks created or updated
- 2026-12-31 — analyze pass 1 on commit 08be6312: 6 findings (1 critical, 2 high, 2 medium, 1 low), posted as questions Q4 to Q8 with the ID R659-A1. An independent review agent without a part in the design read it. It found the access checks sound and reported four of the six findings. The record of clarify round 1 is in questions.md at commit 08be6312
- 2026-12-31 — scope compared on resume: the answers to Q4 to Q8 remove the rule about the time and add no outcome. Intent, access and all other impacts stay as they were, and no product code has changed. FR-001 and FR-010 changed, so clarify and all later gates are open again
- 2026-12-31 — analyze pass 1: Q4 A, Q5 C, Q6 A, Q7 A and Q8 A answered by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/661#issuecomment-8241477969. With Q5 he replaces the agent decision Q3: no rule about the time, only the rule about the steps. The time gap is a known limit
- 2026-12-31 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-31 — plan created or updated
- 2026-12-31 — tasks created or updated
- 2026-12-31 — analyze pass 2 on commit 762b9722: 3 findings (2 medium, 1 low), all settled as agent decisions. An independent review agent without a part in the design reported the two medium ones
- 2026-12-31 — agent decision Q9 (F7, LOW): the number of agents left out is remembered per agent — FR-001 requires the log entry, and Routing with the same number just before would hide it
- 2026-12-31 — agent decision Q10 (F8, MEDIUM): the task names one more existing test whose model double looks for a tool in step 7 — no tool is offered there, and its checks stay. An observed run of the existing tests found no further test that has to change for this rule
- 2026-12-31 — agent decision Q11 (F9, MEDIUM): FR-001 and FR-009 name the last step as an exception — they contradicted FR-010, and the design doesn't change
- 2026-12-31 — scope compared after pass 2: FR-001 and FR-009 only name an exception that FR-010 already required. No outcome, access or other impact changed, and no product code exists. Clarify and all later gates were opened again for the new wording
- 2026-12-31 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-31 — plan created or updated
- 2026-12-31 — tasks created or updated
- 2026-12-31 — analyze pass 3 on commit 997ff28f: no findings. The independent review agent read all documents again and found nothing. The observed run now covers all contract tests too and found no further test that has to change
- 2026-12-31 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-31 — approved for implementation by @marvinbuss: Q12 approve, design at 997ff28f with the agent decisions Q9 to Q11 and the visual decision, https://github.com/PerfectThymeTech/allegro/pull/661#issuecomment-8242169096
- 2026-12-31 — deferred review (constitution X, Enhanced, disabled increment), as marvinbuss decided with Q4 and confirmed with the approval in https://github.com/PerfectThymeTech/allegro/pull/661#issuecomment-8242169096. Why: callers can reach more agents and their tools, the change can be reverted, and one person uses int with made-up data. Merging activates nothing: int runs the images whose tags are pinned in code/infra/environments/int/int.tfvars.json, this pull request does not change that file or anything else in code/infra, and the Terraform workflows that deploy allegro start only by hand. The workflow azure.yml can start after CI, but it needs a folder infra at the top of the repository, which does not exist here, and GitHub lists no run of it. These repository facts were checked on 2026-12-31. Undo before activation: revert this pull request. Activation checkpoint: the separate change of these image tags. Deferred review for it: access and behavior of the finished code, by an independent review agent that had no part in the design or the code. Its result is recorded against the revision in https://github.com/PerfectThymeTech/allegro/issues/273. Planned proof before the merge: the tests of T001 to T003 and the unchanged pins. Owner: marvinbuss. The reviews by people, before anybody else gets access, are tracked in https://github.com/PerfectThymeTech/allegro/issues/297
- 2026-12-31 — directions given with the approval: if pull request 662 is on main before converge, main is merged first. Project checks is recorded as pending with the number of its run, without waiting for it. The pull request stays a draft until converge is done. The Test Lab check of SC-004 comes after the next deployment, not before the merge
- 2026-12-31 — scope compared: the issue, the approved design at 997ff28f and the full diff with main. Only files of this feature differ, intent, access and all other impacts are unchanged. main has two new commits without a conflict and without a reason to merge them, and pull request 662 is still open
- 2026-12-31 — reproduction {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#shipped-handover-rules","test":"code/backend/tests/integration/test_handover_return.py::test_an_agent_returns_to_the_entry_agent_of_its_community","revision":"snapshot:d6aa0151064217580b29d1f3c1b4c45dad369342f81f235a269f7d53fd374d5a","expected":"After an answer from an agent that isn't the entry agent of its community, a question on another topic reaches the entry agent of that community, in text and in voice, without an arrow.","actual":"In all four cases (both communities, text and voice) the agent that answered is offered no handover to the entry agent of its community, so the request stays with it.","result":"fail"}
- 2026-12-31 — T001 is pushed as 9d1a01eb. Its message lacks the final line with the issue reference, because the push tool made the commit itself; a pushed commit isn't rewritten
- 2026-12-31 — scope check before T002: issue, approved design and the diff so far (one new test) agree; nothing new
- 2026-12-31 — T002 done: 1715 unit tests, 1062 contract tests and 743 integration and capacity tests of the backend pass, and 51 unit and 32 browser tests of the inspector in the management application. The first quick check found one lint, one type and three format faults; after the fix the hooks for all changed files pass
- 2026-12-31 — the further tests that T002 and T003 name for the integration file are in a new file next to it, test_handover_way_back, because the gate accepts the reproduction only while the reproducing file is unchanged. Only the location differs from the plan, so no gate reopens
- 2026-12-31 — regression {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#shipped-handover-rules","test":"code/backend/tests/integration/test_handover_return.py::test_an_agent_returns_to_the_entry_agent_of_its_community","revision":"snapshot:4b8dcbbc64c97a5d14155532c64194eb90d69bd2578ee9accb99eda95569c57b","expected":"After an answer from an agent that isn't the entry agent of its community, a question on another topic reaches the entry agent of that community, in text and in voice, without an arrow.","actual":"In all four cases (both communities, text and voice) the agent that answered is offered the entry agent of its community, hands over, and the entry agent answers.","result":"pass"}
- 2026-12-31 — scope check before T003: issue, approved design and the diff so far agree. domain/configuration.py changes too, although the plan does not name it: the size check of a published version must not count the new sentence, or a version at the limit would be refused. Nothing in intent, access or data changes
- 2026-12-31 — regression {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#shipped-handover-rules","test":"code/backend/tests/integration/test_handover_return.py::test_an_agent_returns_to_the_entry_agent_of_its_community","revision":"snapshot:00926dae9be59e38d41ea961a36ca1f7f8129231d6f0358ccc4c49ed5d68e338","expected":"After an answer from an agent that isn't the entry agent of its community, a question on another topic reaches the entry agent of that community, in text and in voice, without an arrow.","actual":"In all four cases (both communities, text and voice) the agent that answered is offered the entry agent of its community, hands over, and the entry agent answers.","result":"pass"}
- 2026-12-31 — T003 done: 1775 tests pass, which are the unit tests, the four integration files for handovers and the capacity test. Before the change 14 of its new tests failed, because the sentence, the reserved last steps and the end of an open transfer were missing
- 2026-12-31 — T003 note: the full quick check passed every hook for all files, except that the secret scan stopped because the ledger was edited while it ran. All hooks passed in a second run over the files of T003
- 2026-12-31 — the text of T004 is in all five documents, but T004 stays open: its full quick check and the last read for sentences that contradict the way back are still to do. main is ahead by a few commits, and pull request 662 was not among them at the last fetch
- 2026-12-31 — paused after T003: session time budget
- 2026-12-31 — resumed: T004, automatic continuation 1
- 2026-12-31 — scope compared on resume and before T004: the issue is unchanged, the design files equal the approved revision 997ff28f, tasks.md differs only in three ticks, and the diff contains only this feature. main has four more commits, no conflict and no changed agent rules, and pull request 662 is still open, so nothing is merged. The CI run of the last push, 52894812545, was cancelled after seconds; no test failed in it
- 2026-12-31 — regression {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#shipped-handover-rules","expected":"After an answer from an agent that isn't the entry agent of its community, a question on another topic reaches the entry agent of that community, in text and in voice, without an arrow.","test":"code/backend/tests/integration/test_handover_return.py::test_an_agent_returns_to_the_entry_agent_of_its_community","revision":"snapshot:f58fe213045f52600b2bce6b6837baf37e6af2d6a28b3cde8d9da929978d5490","actual":"In all four cases (both communities, text and voice) the agent that answered is offered the entry agent of its community, hands over, and the entry agent answers.","result":"pass"}
- 2026-12-31 — T004 done: the full quick check passes, with 1672 tests in its test part. The last read found one sentence in the runbook for communities that contradicted the way back, and it now names the exception
- 2026-12-31 — scope compared after the last task, against the full diff: the issue is unchanged, the design files equal the approved revision 997ff28f, tasks.md differs only in four ticks. Intent, interaction and access are the only impacts, as approved, and pull request 662 is still open
- 2026-12-31 — regression {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#shipped-handover-rules","expected":"After an answer from an agent that isn't the entry agent of its community, a question on another topic reaches the entry agent of that community, in text and in voice, without an arrow.","test":"code/backend/tests/integration/test_handover_return.py::test_an_agent_returns_to_the_entry_agent_of_its_community","revision":"snapshot:f58fe213045f52600b2bce6b6837baf37e6af2d6a28b3cde8d9da929978d5490","actual":"After an answer from an agent that isn't the entry agent of its community, a question on another topic reaches the entry agent of that community, in text and in voice, without an arrow.","result":"pass"}
- 2026-12-31 — the last regression entry repeats the run before the T004 commit: 4 tests pass on the same code. Its result now uses the exact wording of the expected outcome, which the gate requires
- 2026-12-31 — implementation complete
- 2026-12-31 — scope compared for converge pass 1, against the full diff and the working tree: the issue is unchanged, the design files equal the approved revision 997ff28f, tasks.md differs only in four ticks, and only intent, interaction and access are affected, as approved. main now also has the harness upgrade 2.11.0. It landed during this session, doesn't conflict and doesn't change how the ledger is judged, so nothing is merged. Pull request 662 is still open
- 2026-12-31 — final-reassessment {"type":"full","changes":"Compared the issue, the approved revision 997ff28f, the full diff and the working tree. Scope and design are unchanged and there is no gap. On the same code the quick check passes with 1672 tests, the unit tests, the handover integration tests and the capacity test of the backend pass with 1775 tests, and the 51 unit tests of the Handovers tab pass. Project checks is pending in run 52896356147 for 3cb1ddc4, and no job of it had failed when this was written. It also covers the contract tests and the browser tests. The Test Lab check of SC-004 and the access review follow after the merge and before the image tags of int change, as approved.","request":{"selection":{"snapshot":{"feature":"659-return-to-own-team","approval":"commit:2055997e88019b0f1c29c894781475d08cb47c4c","head":"commit:3cb1ddc4cc3da9320802304e829308279878474f","tree":"commit:1f64126f9012690b551d091e7109351d025562a1","base":"commit:a8da86c3f58335ced23bd2ca9469a550dd6c55e8","inputs":{"spec":"sha256:5c9e315a6eeee3fecdf76c0a0f787f3cae49e9b78506c112d13d0e02ba771c99","plan":"sha256:c30d002f5ec4798330528b83836e06228b5ee3244b0aa54d017009d9f0e0e02f","tasks":"sha256:432a480a5f19f3cef4cfd4ea8d4e7a16a761219909ef95e341f99bcdc1907a18","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007","FR-008","FR-009","FR-010"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US2/AC1","US2/AC2","US3/AC1","US3/AC2"],"success":["SC-001","SC-002","SC-003","SC-004"],"plan":["plan:way-back","plan:entry-agent-description","plan:passed-on-request","plan:last-step-answers","plan:handovers-tab","plan:documentation","plan:changed-existing-tests","plan:rollout-and-recovery","plan:known-limits"],"tasks":["T001","T002","T003","T004"],"constitution":["constitution:security","constitution:documentation","constitution:python-and-reflex","constitution:real-time-calls","constitution:monitoring","constitution:test-first","constitution:specification","constitution:simplicity","constitution:accessibility","constitution:agent-behavior"],"tests":["test:handover-return","test:handover-way-back","test:handover-boundaries","test:handover-paths","test:handover-rules","test:conversation","test:agent-composition","test:handover-vectors","test:handover-rows","test:studio-inspector","test:handover-capacity"]},"checks":["Quick check","Backend unit tests","Backend handover integration tests","Handover capacity test","Handovers tab unit tests","Project checks"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Quick check":{"outcome":"success"},"Backend unit tests":{"outcome":"success"},"Backend handover integration tests":{"outcome":"success"},"Handover capacity test":{"outcome":"success"},"Handovers tab unit tests":{"outcome":"success"},"Project checks":{"outcome":"pending"}}},"approval":"commit:2055997e88019b0f1c29c894781475d08cb47c4c","snapshot":"snapshot:f58fe213045f52600b2bce6b6837baf37e6af2d6a28b3cde8d9da929978d5490","pass":1}
- 2026-12-31 — converged after 1 pass(es); Project checks pending in run 52896356147. The push of this entry starts it again for the same code
