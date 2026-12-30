---
feature: 587-answer-sooner-voice
issue: 587
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 4
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-30
---

# Gate ledger: 587-answer-sooner-voice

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

- 2026-12-30 — agent decision (visual): one corrected sentence in the Handovers tab of Routing, without a diagram — the list and its layout stay right, only the reach changes
- 2026-12-30 — clarify round 1: 5 question(s) posted
- 2026-12-30 — resumed: merged main with issue 590 without conflicts, and compared the issue, the specification and the diff. Scope and impacts are unchanged
- 2026-12-30 — clarify round 1: 5 answered, 0 deferred. The reply names no presentation ID; P587-C1 is the only list ever posted, the reply came after it and answers every question by its number
- 2026-12-30 — agent decision Q6 (clarify): after a spoken sentence, a tool or a handover starts a new wait with the usual remarks — a slow tool would otherwise leave the caller in silence
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — clarify reopened for decision Q7, before the plan was written
- 2026-12-30 — agent decision Q7 (clarify): the logged time ends at the answer after a tool or a handover, not at a sentence spoken before it — a remark is not an answer, and the time never looks shorter than it is
- 2026-12-30 — clarify passed; fresh scan after decision Q7 found no remaining questions
- 2026-12-30 — plan created or updated
- 2026-12-30 — tasks created or updated
- 2026-12-30 — analyze pass 1: an independent review agent read the design and reported five findings, four of them rated HIGH. Checked against the code, all five hold. Each is an edge case the design left open, with one defensible fix and no change of scope or of an answer, so they are recorded as MEDIUM and settled as agent decisions, which the approval question lists
- 2026-12-30 — agent decision Q8 (F1, MEDIUM): only the size of the request limits what Routing is offered, and the added sentence for a first agent goes when none of its other agents is offered — the size limit is always reached before 128 handovers, and then the request is exactly the one of today
- 2026-12-30 — agent decision Q9 (F2, MEDIUM): an agent that is left out and has no link from its community stays out of reach there, as today, and the notice for editors says so — only a link or fewer agents can change it, and a search step would cost the time this feature saves
- 2026-12-30 — agent decision Q10 (F3, MEDIUM): a first sentence can be withdrawn only at the last check before it is written to the voice; after that it counts as sent and its result is awaited — a cancelled write could already be out and would then be said twice
- 2026-12-30 — agent decision Q11 (F4, MEDIUM): a first sentence counts as the answer only once the agent has finished writing. If the caller interrupts before, the turn counts as interrupted without a time — until then it can still turn out to be a remark, and #602 would show a time that is too short
- 2026-12-30 — agent decision Q12 (F6, F7, LOW): the contract names the live timing event that 602 reads, and one overlong line in the specification is wrapped — the event keeps its fields and their meaning
- 2026-12-30 — analyze finding F5: a short first sentence goes out with the next one, whatever their length together, as the answer to clarify question 2 says. The research asked for five words in total
- 2026-12-30 — clarify passed; fresh scan after decisions Q8 to Q11 found no remaining questions. Plan and tasks updated to match
- 2026-12-30 — analyze pass 2: the same independent review agent confirmed that the five findings of pass 1 are settled and reported three gaps in how the design carries out those fixes, two of them rated HIGH. All three hold in the code. They are recorded as MEDIUM: each has one small fix that carries out an existing decision, and no decision changes. None is an earlier finding that came back
- 2026-12-30 — agent decision Q13 (F8, MEDIUM): a withdrawn first sentence ends its delivery at once, without waiting for its first word and without a second attempt — the delivery of today would wait about four seconds for words that can not come
- 2026-12-30 — agent decision Q14 (F9, MEDIUM): the further agents come after the list of today and are numbered on — sorted in between, they would lengthen the names of the handovers of today, and a request that fits today could become too large
- 2026-12-30 — analyze finding F10 (MEDIUM): a turn counts as answered only if the agent has finished and the first word was spoken. This follows the answer of the maintainer in comment 8216180388 that the answer begins with its first spoken word; the contract named only the first condition
- 2026-12-30 — clarify passed; fresh scan after decisions Q13 and Q14 found no remaining questions. Plan and tasks updated to match
- 2026-12-30 — analyze pass 3: a complete scan of my own and of the independent review agent found nothing open
- 2026-12-30 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-30 — approval question Q15 posted
- 2026-12-30 — approved for implementation by @marvinbuss: Q15 approve, design at 684e66bb with the decisions named in Q15, https://github.com/PerfectThymeTech/allegro/pull/608#issuecomment-8217057286
- 2026-12-30 — resumed: T001. Compared the issue, the approved design and the full diff with main, which has nothing new. Only files of this feature differ, scope and impacts are unchanged
- 2026-12-30 — deferred reviews (constitution X, Enhanced, disabled increment), as marvinbuss decided with the approval in https://github.com/PerfectThymeTech/allegro/pull/608#issuecomment-8217057286. Why: callers can reach more agents, the change can be reverted, and one person uses int with made-up data. Merging activates nothing: int runs the images whose tags are pinned in code/infra/environments/int/int.tfvars.json, this pull request does not change that file or anything else in code/infra, and the deployment workflows start only by hand, by the maintainer. These repository facts were checked on 2026-12-30. Undo before activation: revert this pull request. Activation checkpoint: the separate change of these image tags. Deferred review for it: access and voice behavior of the finished code, by an independent review agent that had no part in the design or the code (One person in int). Its result is recorded against the revision in https://github.com/PerfectThymeTech/allegro/issues/273. Planned proof before the merge: the tests of T001 to T006 and the unchanged pins. Owner: marvinbuss. The reviews by people, before anybody else gets access, before real callers and before any other environment, are tracked in https://github.com/PerfectThymeTech/allegro/issues/297
- 2026-12-30 — T004 done: the tests of the first sentence failed before the code because the function did not exist, then all 37 tests of the file and the quick check passed
- 2026-12-30 — notes for T005, read from the code, not yet built: today the answer is handed over only in _speak, so the early task has to go through _deliver with the wait of _others_spoken before it. _deliver must return at once if the first write was refused, or a withdrawn sentence waits about 4 seconds. A cancelled append_context leaves its acknowledgement entry behind, so a withdrawn task is awaited and not cancelled, and a begun write is awaited without cancelling it at the time limit. A tool settles the sentence before its call and status line, a handover before the policy applies it. The last check of a remark must also refuse while the conversation speaks or an early sentence waits to be sent. The scripted model of the tests needs a new control that pauses in the middle of an answer
- 2026-12-30 — paused after T004: session time budget
- 2026-12-30 — resumed: T005. Compared the issue, the approved design and the full diff with main: only files of this feature differ, scope and impacts are unchanged. main has one new commit with the image pins of int, no conflict and no reason to merge it. The last CI run was cancelled before its application jobs ran, so it says nothing about the code
- 2026-12-30 — T005 done: the first sentence is spoken while the agent writes. All 2774 backend tests and the quick check passed locally. The new test file passed 10 repeat runs under load
- 2026-12-30 — T006 done: the log names the handover, the early answer, the writing time and the pause. The new unit tests failed before the code and passed after it. All 2791 backend tests and the quick check passed locally, and the new integration test passed 10 repeat runs.
- 2026-12-30 — paused after T006: session time budget. All six tasks are ticked. Next is the final check of the implement stage, then converge.
- 2026-12-30 — resumed: fixes from the independent review, then converge. Compared the issue, the approved design and the full diff with main: only files of this feature differ. The requested points stay within the scope and its impacts, so the track is unchanged. No conflict with main and no reason to merge it
- 2026-12-30 — design reset: marvinbuss decided the points of the independent review in https://github.com/PerfectThymeTech/allegro/pull/608#issuecomment-8220144192. They are steps 13 to 19 of the plan and tasks T007 to T012. The spec is unchanged
- 2026-12-30 — analyze pass 4: no unresolved findings. Two small gaps in the new tasks were settled by the agent before it: the heading of phase 3 names its user stories, and T008 names FR-002. The size limits are kept
- 2026-12-30 — approved for implementation by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/608#issuecomment-8220144192: he decided the points himself, asked for them in the plan and as tasks, and wrote that no new approval is needed for them. Details that go beyond his words are named in the reply: a rest that a real word dropped is not given again, and the community name appears only when further agents are offered
- 2026-12-30 — T007 done: a full stop in front of a digit no longer ends a first sentence. Two new cases failed before the change and pass after it
- 2026-12-30 — T008 done: the next step gets a heard sentence as a message of the agent, and the message of the application has fixed text only. The tests for a tool, a handover and a refused handover failed first and pass now
- 2026-12-30 — T010 done, ahead of T009: no first sentence starts once an action was called. The two new tests failed first, which shows that a late start was possible, and pass now
- 2026-12-30 — T009 done: Routing sees the community of each agent it can choose, and a transfer leaves out every destination it can't take. The new tests failed first, among them a transfer with 130 further communities, and pass now
- 2026-12-30 — T011 done: a listening sound of the caller no longer drops the rest of an answer, and both applications share one list; three cases failed first, the quick check and the named contract and integration tests pass
- 2026-12-30 — T012 done: the voice's words show whether the rest of an answer is spoken, and a rest that a listening sound stopped is given once more. Seven new cases failed first; all 2820 unit, contract and integration tests and the quick check pass
- 2026-12-30 — paused after T012: session time budget
- 2026-12-30 — resumed: final check of the implement stage, then converge pass 1. Compared the issue, the approved design at 684e66bb, the eight decisions of the review and the full diff: the scope is unchanged, only files of this feature differ and nothing is left out. main is not merged, as the maintainer asked
- 2026-12-30 — implementation complete
- 2026-12-30 — converge pass 1 started: the comparison of all 92 obligations found no gap, and the quick check, 41 management tests and all backend tests pass. Run 52754151392 was cancelled before the runtime and browser tests ended, so it proves nothing; this push starts a new one for the same code
