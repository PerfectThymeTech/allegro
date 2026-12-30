---
feature: 605-fast-routing-model
issue: 605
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
implement: in-progress
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-30
---

# Gate ledger: 605-fast-routing-model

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

- 2026-12-30 — agent decision (visual): one labeled choice below the name and community of an agent, in both Studio pages, no mockup because it uses existing controls
- 2026-12-30 — clarify round 1: 3 questions posted as P605C1, about the default, a failed request and the deletion
- 2026-12-30 — scope reassessed on resume: the issue is unchanged, only specs were pushed, and the reply adds the reuse number to the log, which is recorded in FR-018 before any plan
- 2026-12-30 — clarify round 1: 3 answered, 0 deferred, option A for Q1, Q2 and Q3 by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/638#issuecomment-8229318517
- 2026-12-30 — clarify passed: a fresh scan of the whole spec with the three answers found no open question and no marker
- 2026-12-30 — plan created or updated
- 2026-12-30 — tasks created or updated
- 2026-12-30 — analyze pass 1: 1 MEDIUM and 3 LOW findings, no CRITICAL or HIGH
- 2026-12-30 — agent decision Q4 (F1, MEDIUM; F4, LOW): name two missing tests in the second task, a draft with a choice in the Test Lab and the recorded hash of a fast request — both follow from the spec and the design
- 2026-12-30 — agent decision Q5 (F2, LOW; F3, LOW): name two missing places in the guides, the new setting beside the voice settings and choosing Thorough before the model is taken out — the spec asks for both
- 2026-12-30 — analyze pass 2: 1 MEDIUM and 1 LOW finding, no CRITICAL or HIGH
- 2026-12-30 — agent decision Q6 (F6, MEDIUM; F5, LOW): a request that follows at once does not wait for the connection and may open a second one, and one link is corrected — waiting would add time to a handover, and FR-014 asks for reuse only where a connection is available
- 2026-12-30 — tasks updated after the correction of the plan
- 2026-12-30 — analyze pass 3: 1 HIGH finding posted as Q7 in P605A3, about waiting for an open connection, because the fix of Q6 conflicts with SC-003
- 2026-12-30 — scope reassessed on resume: the issue is unchanged, only specs were pushed, and the reply adds one yes or no value to the log and a wait of at most 50 ms, both recorded in FR-014 and FR-018 before the plan changes
- 2026-12-30 — analyze round 3: Q7 answered with option A by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/638#issuecomment-8229803291, which replaces the connection part of agent decision Q6
- 2026-12-30 — clarify passed again: a fresh scan of the whole spec with the answer to Q7 found no open question and no marker
- 2026-12-30 — plan updated with the wait, the first connection of a voice call and how to read the new log value; a trial showed that only the first handover of a conversation tells whether the wait helps
- 2026-12-30 — tasks updated: the wait and the start of a call in T006, the new log value in T007; no task was added or removed
- 2026-12-30 — analyze pass 4: no findings; all requirements, edge cases, tasks, checks, the size and the constitution were read again
- 2026-12-30 — analyze passed after 4 pass(es); waiting for approval
- 2026-12-30 — approval requested as Q8 for the design with the answer to Q7; nothing is implemented before a reply
- 2026-12-30 — scope reassessed on resume: the issue, the design at 7fc46f45 and main are unchanged, and only specs were pushed so far
- 2026-12-30 — Q8 answered with option A by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/638#issuecomment-8230117410 for the design at 7fc46f45, with the agent decisions of Q8; the platform review is deferred to issue 273, with marvinbuss as owner, and is due before any environment gets a second text model
- 2026-12-30 — approved for implementation by @marvinbuss
- 2026-12-30 — T001: scope compared with the issue, the approved design and the full diff, unchanged. The runtime takes the fast deployment from its setting and reports it, and the console accepts the entry. The named tests failed before the change and pass after it, and the quick check passes with 1960 tests
- 2026-12-30 — T002 scope comparison: issue, linked authority, approved design and the full diff compared before the commit; same scope, no new impact. The new runtime tests and the console files named by the task passed, and one quick check run on its own passed.
- 2026-12-30 — T003 done: the choice for each agent is in Agent Studio, shown only with a second model. The new tests failed before the change and pass now, both browser files passed with 53 tests, the new browser tests passed 10 times beside unit tests, and the quick check passed. Scope compared with the issue, the approved design and the full diff: unchanged.
- 2026-12-30 — T004 tests written first and seen failing, because the setting and the second deployment did not exist yet.
- 2026-12-30 — T004 done: an environment can name a second text model. The Terraform check passed with 247 native tests, the three named test files passed with 416 tests and the quick check passed. No file below the environments changed. The module also got an output with the name of the new deployment, which the setting needs; the task does not name that file. Scope compared with the issue, the approved design and the full diff: unchanged.
- 2026-12-30 — T005 done: the delivery accepts that only the fast text deployment is deleted, once the file no longer names it. Two of the new cases failed before the change; the file now passes with 245 tests and the quick check passed. A trial plan with the pinned Terraform showed the values of the file where the check reads them. Scope compared with the issue, the approved design and the full diff: unchanged.
- 2026-12-30 — T006 is written but not finished, so it stays unticked. The 14 new connection tests passed, also 10 times beside the quick check in a copy, and the files test_early_answer, test_text_models, test_conversation and test_admission passed unchanged. The file test_voice_endpoint gave no result within more than two minutes, so whether it is only slow or hangs because of this change is open: run it first, also without the change to compare. The quick check for T006 has not run.
- 2026-12-30 — Main has the harness upgrade of pull request 639, which changes the rules of the agents: merge main first in the next session. Neither 613 nor 634 is in it.
- 2026-12-30 — paused after T005: session time budget
- 2026-12-30 — resumed: T006 and T007, after a continue comment of the maintainer
- 2026-12-30 — merged main up to 7ac583e0 into the branch without a conflict, because the agent rules changed with pull request 639 and the maintainer asked for pull request 612 first; neither 613 nor 634 is in it
- 2026-12-30 — correction of the last session: the voice endpoint tests did not hang, all 342 passed in 7 minutes 38 seconds with the change of T006, before the merge of main
- 2026-12-30 — T006 done: requests of a conversation share their open connections. On the state merged with main, the named tests passed with 528 tests and the voice endpoint file passed with 342 tests in 7 minutes 40 seconds. The quick check passed except for the Terraform hook, which reported a changed file because this ledger was edited during the run; run again alone, the hook passed. Scope compared with the issue, the approved design and the full diff: unchanged.
- 2026-12-30 — merged main up to c8ace095 with pull request 613, which already uses schema 2.4.0: the model of an agent moves to 2.5.0, the next free number, as the plan says. The order test now compares the beginning only for the first request, because its instructions end with the request to say that it is an AI. 634 is not in main yet
- 2026-12-30 — T007 done: each request of an agent has one log entry with the model, the time, the reused number and whether it used an open connection. The new tests failed before the change, because the event did not exist. On the state merged with main at c8ace095 the quick check passed, with 1663 tests of the tools and the Terraform checks; the named runtime files passed with 368 and 422 tests, the console files with 420, the inspector in the browser with 31, and the 140 voice tests about greetings and goodbyes. The full voice endpoint file last ran before that merge; Project checks runs it again. No file below the environments changed
- 2026-12-30 — added within the scope of FR-010: the end-to-end test of a text conversation also runs with a fast Routing, from the publication in the console to the request of the runtime. The whole end-to-end file passed with 29 tests
- 2026-12-30 — T007 scope comparison: issue 605, the approved design at 7fc46f45 and the full diff to main compared; same scope, no new impact, and the design files are unchanged since the approval
