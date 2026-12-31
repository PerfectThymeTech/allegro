---
feature: 672-know-other-teams
issue: 672
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 5
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 1
converge_gap_passes: 0
updated: 2026-12-31
---

# Gate ledger: 672-know-other-teams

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

- 2026-12-31 — scope compared: the issue asks that an agent knows what other teams do. The handover contract of feature 007 describes Routing only by the names of the communities, so the intent changes. Access stays as it is. Interface and data depend on Q1
- 2026-12-31 — agent decision (visual): only the wording of the note under the handover description changes, no diagram — the note would otherwise name too few readers
- 2026-12-31 — clarify round 1: 3 question(s) posted
- 2026-12-31 — scope compared on resume: the issue is unchanged and no product code exists. The answers settle the two open facts. Interface is no, because the choice not sure exists only between the service and the model. Data is yes, because a stored text conversation can keep an unfinished handover with not sure. No later gate had passed, so none is reopened
- 2026-12-31 — clarify round 1: Q1 A, Q2 A and Q3 A answered by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/676#issuecomment-8255357579, with directions: one more choice next to the names, well below the limit in R16, and a small change
- 2026-12-31 — clarify round 1: 3 answered, 0 deferred
- 2026-12-31 — agent decision Q4: after not sure Routing stays limited to these teams as long as after a named team today, also if it asks the caller a question — the answer to Q1 names no end, and one rule for both is the smallest change
- 2026-12-31 — agent decision Q5: a request that would be too large gets the handover exactly as today, so without not sure — nothing that fits today can then become too large
- 2026-12-31 — agent decision Q6: the description of a connected team keeps its length, and the text about its agents is added as far as it fits — shortening it would tell an agent less than today
- 2026-12-31 — agent decision Q7: the shipped platform rule about naming a community stays — published revisions have their own copy, so the handover has to explain not sure in any case
- 2026-12-31 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-31 — plan done: standard track with research, data model and quickstart; no contract, because no interface of the service changes
- 2026-12-31 — tasks done: 4 tasks, the first one reproduces the fault
- 2026-12-31 — analyze pass 1: an independent review agent reported 5 findings and a remark about design step 5. It rated F1 CRITICAL and F2, F3 and F4 HIGH. The implementing agent rates F2, F3 and F4 MEDIUM after checking the code: F2 needs a community ID that Agent Studio never creates, F3 is how the text ends today, and F4 is a place in the code and no conflict between requirements
- 2026-12-31 — analyze F1: agent decision Q6 is withdrawn. It could leave the agents of a connected team out, but the answer to Q3 asks for the same text. The answer is now followed as written
- 2026-12-31 — agent decision Q8 (F2, MEDIUM): not sure isn't offered if a community has the same ID — the stored value then always has one meaning, also for the previous version
- 2026-12-31 — agent decision Q9 (F3, MEDIUM): if the names alone are longer than 1,000 characters, the text ends there as today — the answer to Q2 sets this limit, and every community can still be chosen
- 2026-12-31 — agent decision Q10 (F4, MEDIUM): not sure is a flag next to the list of communities, not an entry in it — the examples shared with Agent Studio then stay as they are
- 2026-12-31 — agent decision Q11 (F5, MEDIUM): the quickstart gets a manual check of an unsure agent with the stored platform rules — tests can't show what the real model chooses
- 2026-12-31 — gates reopened from clarify, because the spec changed. A fresh clarify scan found no remaining questions
- 2026-12-31 — clarify, plan and tasks closed again with the corrected design
- 2026-12-31 — analyze pass 2 at the design commit 063bf4eb: the same review agent confirmed that F1, F4 and the remark about design step 5 are fixed, and raised no objection to MEDIUM for F2 and F4
- 2026-12-31 — analyze pass 2: 3 finding(s) posted as questions. F2, F3 and F5 came back after their first fix, so a person decides them. The review agent rates F3 CRITICAL, because agent decision Q9 may contradict the answer to Q2
- 2026-12-31 — scope compared on resume: the issue is unchanged, main has nothing new that is needed, and no product code exists. The answers to Q12 to Q14 change the spec and the plan, not the impacts
- 2026-12-31 — analyze pass 2: Q12 B, Q13 A and Q14 A answered by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/676#issuecomment-8255982823, for the design commit 063bf4eb. The questions are at https://github.com/PerfectThymeTech/allegro/blob/6634e1dbbfdf0a60ef8788f3384b327ef63850e0/specs/672-know-other-teams/questions.md
- 2026-12-31 — Q12 (F3): the text ends at 1,000 characters as today. This corrects the answer to Q2 and confirms agent decision Q9, which it replaces
- 2026-12-31 — Q13 (F2): the own community is stored as the sign for not sure. This replaces agent decision Q8
- 2026-12-31 — Q14 (F5): the manual check counts only with a recorded handover to Routing without a community, in at most three tries, in the next recorded round in int. This replaces agent decision Q11
- 2026-12-31 — directions with these answers: check the design once more, settle wording, MEDIUM and LOW findings without asking, then ask for approval. Record Project checks as pending with the number of its run and don't wait for it
- 2026-12-31 — gates reopened from clarify, because the spec changed
- 2026-12-31 — clarify passed again; a fresh scan of the changed spec found no remaining questions
- 2026-12-31 — plan and tasks done again with these answers; still 4 tasks, and text-history.md is one more document in T004
- 2026-12-31 — analyze pass 3 at the design commit 8124e8b4: a new independent review agent confirmed that F2, F3 and F5 are resolved, and reported F6 HIGH and F7 MEDIUM
- 2026-12-31 — analyze F6 (HIGH): the design expects the handover to Routing for all 4 agents of R16, but the test graph that it names connects Billing directly to Technical Support, so both agents of Billing get no handover to Routing. A run of the present code on that graph confirms it. The rating stays HIGH, because an acceptance criterion can't be met as written, so a person decides
- 2026-12-31 — agent decision Q15 (F7, MEDIUM): a connected community that isn't routable keeps its direct handover and gets the new text — this handover is offered today, and FR-006 keeps who may reach whom
- 2026-12-31 — gates reopened from clarify, because the spec changed for F7
- 2026-12-31 — clarify, plan and tasks closed again; a fresh scan of the changed edge case found no remaining questions, and the plan needs no change
- 2026-12-31 — analyze pass 4 at the design commit 1b041326: the review agent confirmed that F7 is resolved and found nothing new. F6 HIGH is the only open finding
- 2026-12-31 — analyze pass 4: 1 finding(s) posted as questions, Q16 for F6
- 2026-12-31 — Project checks: pending, not waited for, as directed. The run for 8124e8b4 was number 4992 and was cancelled. The run for the last push is named in the pull request comment
- 2026-12-31 — scope compared on resume: the issue is unchanged, main has only a test of Test Lab that is new, and no product code exists. The answer to Q16 changes the test cases and two sentences of the spec, not the impacts
- 2026-12-31 — analyze pass 4: Q16 A answered by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/676#issuecomment-8256339731, for the design commit 1b041326. The question is at https://github.com/PerfectThymeTech/allegro/blob/cab19d824c97734387e8bb16c09414230fc44f2d/specs/672-know-other-teams/questions.md
- 2026-12-31 — Q16 (F6): the 8 cases run without the connection between the teams, and Tech Desk also with it. Q15 is confirmed in the same comment
- 2026-12-31 — directions with this answer: no further check of the whole design, look only at the changed places, settle what is left, then ask for approval
- 2026-12-31 — gates reopened from clarify, because the spec changed for Q16
- 2026-12-31 — clarify, plan and tasks closed again; a fresh scan of the changed sentences found no remaining questions. Still 4 tasks, and T001 has 10 cases
- 2026-12-31 — analyze pass 5 at the design commit 040de78a, limited to the changed places as directed and done by the implementing agent: F6 is resolved, nothing new. A run of the present code confirms that all 4 agents get the handover to Routing without the connection, and only the agents of Technical Support with it
- 2026-12-31 — analyze passed after 5 pass(es); waiting for approval
- 2026-12-31 — Project checks: run 4996 for cab19d82 was cancelled, like the other 11 newest runs of Foundation CI, also of other pull requests. The run for the last push is named in the pull request comment and is not waited for
- 2026-12-31 — approved for implementation by @marvinbuss: Q17 approve, design at 040de78a with the agent decisions Q4, Q5, Q7 and Q10 and the visual decision, https://github.com/PerfectThymeTech/allegro/pull/676#issuecomment-8256561225
- 2026-12-31 — directions given with the approval: Foundation CI of a draft is stopped on purpose until all tasks are ticked, so the cancelled runs are no fault. After T004 a run goes to its end. Project checks is recorded as pending with the number of its run, without waiting for it. The pull request stays a draft until converge is done. marvinbuss checks E2E 09 and the unsure agent in the next recorded round in int
- 2026-12-31 — scope compared: the issue, the approved design at 040de78a and the full diff with main. Only files of this feature differ, and all impacts are unchanged. main has one new commit without a conflict and without a reason to merge it
- 2026-12-31 — the first gate check after the approval failed only because the approval was not committed yet. It passes on the commit of the approval, and no gate was reopened
- 2026-12-31 — scope checked before T001: unchanged. The shared test fixture now reads the connections from a table, as it does for the arrows, and its own tests pass
- 2026-12-31 — reproduction {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#shipped-handover-rules","test":"code/backend/tests/integration/test_know_other_teams.py::test_an_agent_is_told_what_the_other_community_does","revision":"snapshot:7663fb1eec7024be619621ecc794aed21704ffa3db0ae114216e581764ac7c44","expected":"An agent is told what the other communities and their agents do, so a request on another topic reaches the agent that can handle it, in text and in voice.","actual":"All 10 cases fail: the handover to Routing holds only the name of the other community, and neither its routing description nor the names and descriptions of its agents.","result":"fail"}
- 2026-12-31 — scope checked before T002: unchanged. The issue, the approved design and the diff so far agree, and T002 changes only the text of the handover, its shorter form and the measured range.
- 2026-12-31 — regression {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#shipped-handover-rules","test":"code/backend/tests/integration/test_know_other_teams.py::test_an_agent_is_told_what_the_other_community_does","revision":"snapshot:7df71671c32f625a88a55ce0c47d82757b1ebdd8f63a678d77440eaff560438c","expected":"An agent is told what the other communities and their agents do, so a request on another topic reaches the agent that can handle it, in text and in voice.","actual":"An agent is told what the other communities and their agents do, so a request on another topic reaches the agent that can handle it, in text and in voice.","result":"pass"}
- 2026-12-31 — T002 done: tests first, 10 reproducer cases pass, unit, contract, integration and capacity tests pass, quick check passes
- 2026-12-31 — scope checked before T003: unchanged. The issue, the approved design and the diff so far agree, and T003 adds only the choice not sure with its limit at Routing, as approved in Q1, Q4, Q5, Q10 and Q13.
- 2026-12-31 — regression {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#shipped-handover-rules","test":"code/backend/tests/integration/test_know_other_teams.py::test_an_agent_is_told_what_the_other_community_does","revision":"snapshot:37159eaefe483ceac613300ab6830e6df0c8a23d11eaba873e85f47a11b4a24b","expected":"An agent is told what the other communities and their agents do, so a request on another topic reaches the agent that can handle it, in text and in voice.","actual":"An agent is told what the other communities and their agents do, so a request on another topic reaches the agent that can handle it, in text and in voice.","result":"pass"}
- 2026-12-31 — T003 done: 23 new test cases failed on behavior before the change and pass after it; unit, contract, integration and capacity tests pass; the hooks of the quick check pass after a type error was fixed
- 2026-12-31 — scope checked before T004: unchanged. The issue, the approved design and the diff so far agree, and T004 changes only the wording of one note in Agent Studio and the five named documents.
- 2026-12-31 — T004 is written but not ticked: the new browser test failed twice on the old wording; still to run are the frontend build with the new wording, that browser test, the quick check and the docs check
- 2026-12-31 — paused after T003: session time budget
- 2026-12-31 — resumed: T004. Scope checked: unchanged. The issue has no new requirement, spec, plan and tasks match the approved design, and the diff so far holds only the approved changes.
- 2026-12-31 — regression {"requirement":"specs/007-shared-conversation-history/contracts/handover.md#shipped-handover-rules","test":"code/backend/tests/integration/test_know_other_teams.py::test_an_agent_is_told_what_the_other_community_does","revision":"snapshot:567ac7392c6cd5ba0e04a27768bb24979db18fa4f27a6b8374cb9d4bfed819cd","expected":"An agent is told what the other communities and their agents do, so a request on another topic reaches the agent that can handle it, in text and in voice.","actual":"An agent is told what the other communities and their agents do, so a request on another topic reaches the agent that can handle it, in text and in voice.","result":"pass"}
- 2026-12-31 — T004 done: the browser test of the note passes on the new wording with 2 cases, the quick check passes with 1712 tests, and the docs check passes. The five documents were read again
- 2026-12-31 — scope compared on the final diff: the issue, the approved design at 040de78a and all changes agree. The impacts are unchanged, and only planned files differ
- 2026-12-31 — implementation complete
- 2026-12-31 — final-reassessment {"type":"full","changes":"Compared the issue, the approved design at 040de78a with its approval commit 7d21ca4e, the full diff and the working tree. Scope and design are unchanged and there is no gap. On the same code the quick check passes with 1712 tests, the docs check passes, the 10 reproducer cases pass, the 340 tests of the backend files named in the quickstart and of the handover integration files pass, and the 2 browser cases of the note pass. Project checks is pending in run 5030 for b138f72d, https://github.com/PerfectThymeTech/allegro/actions/runs/52993330391, and no job of it had failed when this was written. The push of this record restarts that run. The recorded call of SC-004 and the check of an unsure agent follow after the deployment, as approved.","request":{"selection":{"snapshot":{"feature":"672-know-other-teams","approval":"commit:7d21ca4e66c94ffe7d49f84507221f1881fa160a","head":"commit:b138f72dcf8e3a9faf20ea74906457b086854bfd","tree":"commit:c6f3856396a024775c7df6d2fdded8b21678277a","base":"commit:7b21a5887914c6e9bc26ded04ccadb29c2196e3f","inputs":{"spec":"sha256:2e5a396daff8184188d40e53f25729ed06d39b94585a3975908d68c841ed9c69","plan":"sha256:e0edab92067094ba79b3aab3d94b7b883904df2e2790e75f85d83e1d97d92623","tasks":"sha256:77b42ffea61fa68901009d1daf14cae2006dcecb6c8bc896dc832455919ca73f","constitution":"sha256:491690f56a6658e08c92ac2b1702b9d094d4b358c88e477c4ac7dc51caa3ca9e"}},"sources":{"requirements":["FR-001","FR-002","FR-003","FR-004","FR-005","FR-006","FR-007"],"acceptance":["US1/AC1","US1/AC2","US1/AC3","US2/AC1","US2/AC2","US2/AC3","US3/AC1","US3/AC2"],"success":["SC-001","SC-002","SC-003","SC-004"],"plan":["plan:other-communities","plan:connected-communities","plan:not-sure","plan:routing-after-not-sure","plan:request-too-large","plan:agent-studio","plan:documentation","plan:changed-existing-tests","plan:rollout-and-recovery","plan:known-limits"],"tasks":["T001","T002","T003","T004"],"constitution":["constitution:security","constitution:documentation","constitution:python-and-reflex","constitution:real-time-calls","constitution:monitoring","constitution:test-first","constitution:specification","constitution:simplicity","constitution:accessibility","constitution:agent-behavior"],"tests":["test:know-other-teams","test:unsure-handover","test:handover-paths","test:handover-rules","test:conversation","test:observability","test:handover-capacity","test:studio-inspector","test:handover-vectors"]},"checks":["Quick check","Docs check","Reproducer","Named backend tests","Handover integration tests","Handover capacity test","Instructions note browser test","Project checks"]},"ordinal":1,"open_tasks":[],"gaps":[],"matches":[],"applicable":{"Project checks":{"environment":"merge"}},"results":{"Quick check":{"outcome":"success"},"Docs check":{"outcome":"success"},"Reproducer":{"outcome":"success"},"Named backend tests":{"outcome":"success"},"Handover integration tests":{"outcome":"success"},"Handover capacity test":{"outcome":"success"},"Instructions note browser test":{"outcome":"success"},"Project checks":{"outcome":"pending"}}},"approval":"commit:7d21ca4e66c94ffe7d49f84507221f1881fa160a","snapshot":"snapshot:567ac7392c6cd5ba0e04a27768bb24979db18fa4f27a6b8374cb9d4bfed819cd","pass":1}
- 2026-12-31 — converged after 1 pass(es); Project checks pending in run 5030, not waited for as directed. The push of this entry starts the run that counts
