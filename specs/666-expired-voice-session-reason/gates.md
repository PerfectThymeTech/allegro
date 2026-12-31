---
feature: 666-expired-voice-session-reason
issue: 666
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
updated: 2026-12-31
---

# Gate ledger: 666-expired-voice-session-reason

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

- 2026-12-31 — specified: the voice relay is the task that can win; forced on the unchanged runtime it gave 4403 seven times and 4502 four times in 11 complete trials, never 4401
- 2026-12-31 — clarify round 1 published as P666-1 with Q1 and Q2; waiting for a person
- 2026-12-31 — resumed with the answers to P666-1; compared issue 666, contract 003, the design in the pull request and the full diff: scope and impacts unchanged, nothing new on the default branch
- 2026-12-31 — clarify round 1: 2 answered, 0 deferred (Q1 A, Q2 A by marvinbuss, https://github.com/PerfectThymeTech/allegro/pull/667#issuecomment-8243939668)
- 2026-12-31 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-31 — planned: three places pass the reason on, tried on a copy; 4 tasks, the first one reproduces the fault
- 2026-12-31 — analyze pass 1 on commit bcc3ae19: 3 findings, F1 MEDIUM, F2 LOW and F3 HIGH; F3 is a call to a customer system that is still running when the session expires, which the plan does not cover
- 2026-12-31 — agent decision Q3 (F1, MEDIUM): the test for words also checks the reason that the relay method passes on — the close code alone is sometimes right by chance before the fix
- 2026-12-31 — agent decision Q4 (F2, LOW): the work raises the expiry after its failure diagnostic and before its failure message — the diagnostic stays, and only the latency event of that request is lost
- 2026-12-31 — analyze pass 2 on commit c26bfd0d: F1 and F2 resolved, 1 finding posted as question Q5 (F3, HIGH) in P666-2; waiting for a person
- 2026-12-31 — answer to P666-2: Q5 A by marvinbuss, https://github.com/PerfectThymeTech/allegro/pull/667#issuecomment-8244648361; the same comment confirms the agent decisions Q3 and Q4, and does not approve the implementation
- 2026-12-31 — plan changed for Q5, so tasks, analyze and approval were reset; issue, contract 003 and scope are unchanged; T003 rewritten to match step 2 of the plan
- 2026-12-31 — analyze pass 3 on commit 4900a5fb: 0 findings, F3 resolved by Q5 A; all callers of the changed relay methods were checked
- 2026-12-31 — analyze passed after 3 pass(es); waiting for approval, asked as Q6
- 2026-12-31 — resumed for the comment with Q5 A, which was already integrated; compared issue 666, contract 003, the design and the full diff: scope unchanged; pull request 662 on the default branch leaves the planned places as they are; Q6 is still open, waiting for a person
- 2026-12-31 — approved for implementation by marvinbuss: spec, plan and tasks at commit 4900a5fb with the agent decisions Q3 and Q4, https://github.com/PerfectThymeTech/allegro/pull/667#issuecomment-8244826688
- 2026-12-31 — resumed: T001; compared issue 666, contract 003, the approved design and the full diff: scope unchanged; the default branch with pull request 662 is merged first, as the approval asks
- 2026-12-31 — T001 started; compared issue 666, contract 003, the approved design and the full diff after the merge of the default branch: scope and impacts unchanged
- 2026-12-31 — reproduction {"requirement":"specs/003-codebase-simplification/contracts/conversation-endpoints.md#L23","test":"code/backend/tests/contract/test_voice_endpoint.py::test_an_expiry_that_the_voice_relay_notices_first_closes_as_expired","revision":"snapshot:e52adf04ba7ab386d771af3e0b753978c7d34f5d2ea1465469597b83a5d81b42","expected":"A voice session that ended because it expired always closes with 4401 and the reason session_expired, whichever part of the runtime notices the expiry first.","actual":"The Test page closes with 4502 and the reason model_unavailable in 30 of 30 runs, because the voice relay replaces the reason.","result":"fail"}
- 2026-12-31 — T001 done: the new test fails in every record variant because the connection closes with 4502 and model_unavailable; the 427 other tests of the file pass
- 2026-12-31 — Scope before T002: the issue, the approved design at 4900a5fb and the diff of the branch agree; the task changes only the voice relay and its tests, so no gate reopens
- 2026-12-31 — regression {"requirement":"specs/003-codebase-simplification/contracts/conversation-endpoints.md#L23","test":"code/backend/tests/contract/test_voice_endpoint.py::test_an_expiry_that_the_voice_relay_notices_first_closes_as_expired","revision":"snapshot:cf7ac6920e8a0bc78aac290ad51d2cb0ec6c212012ccd21b79f70798b6d8b061","expected":"A voice session that ended because it expired always closes with 4401 and the reason session_expired, whichever part of the runtime notices the expiry first.","actual":"A voice session that ended because it expired always closes with 4401 and the reason session_expired, whichever part of the runtime notices the expiry first.","result":"pass"}
- 2026-12-31 — T002 done: before the fix eight new expiry cases fail with 4502 or with the reason of an unavailable voice model, and the first cause cases pass; with the fix the 28 cases of both files pass ten times in a row, one of these runs beside 251 passing tests of conversation, admission and the voice adapter; the first quick check found one line that was too long, and after formatting it passes
- 2026-12-31 — reproduction {"requirement":"specs/003-codebase-simplification/contracts/conversation-endpoints.md#L23","test":"code/backend/tests/contract/test_voice_endpoint.py::test_an_expiry_that_the_voice_relay_notices_first_closes_as_expired","revision":"snapshot:d6cc75f4d8539691cc313dbd56d9a6d3fe7c1524cda96a45ca5e0711940f8a30","expected":"A voice session that ended because it expired always closes with 4401 and the reason session_expired, whichever part of the runtime notices the expiry first.","actual":"The Test page closes with 4502 and the reason model_unavailable in 10 of 10 runs, because the voice relay replaces the reason.","result":"fail"}
- 2026-12-31 — Correction: commit caba669e went out by mistake with the message wip, without the reference to the issue and with T003 tests that failed. The history stays as it is. The next commit takes the relay fix of T002 out so that the unchanged T001 test can be seen failing with the final test file, and the commit after it puts the same fix back
- 2026-12-31 — regression {"requirement":"specs/003-codebase-simplification/contracts/conversation-endpoints.md#L23","test":"code/backend/tests/contract/test_voice_endpoint.py::test_an_expiry_that_the_voice_relay_notices_first_closes_as_expired","revision":"snapshot:06b63c7057018a8d10de57c118781387a449bd56e272e5ee39522e9453e3703c","expected":"A voice session that ended because it expired always closes with 4401 and the reason session_expired, whichever part of the runtime notices the expiry first.","actual":"A voice session that ended because it expired always closes with 4401 and the reason session_expired, whichever part of the runtime notices the expiry first.","result":"pass"}
- 2026-12-31 — T003 code, tests and doc sentence are in place: without the change the work cases close with 4502, with it the 59 cases of the T003 check pass ten times in a row, beside passing unit tests of conversation and admission. T003 stays open because the repository check and the docs check have not run on this code yet
- 2026-12-31 — paused after T002: session time budget; T003 needs only the repository check and the docs check before its tick, then T004 and converge
- 2026-12-31 — resumed: T003; compared issue 666, contract 003, the design approved at 4900a5fb and the full diff against the default branch: scope and impacts unchanged, no gate reopens; the default branch has nothing new
- 2026-12-31 — T003 done: the repository check passes on the final code with 1712 passed and 12 skipped, and the docs check passes
- 2026-12-31 — T003 wording: failed work closes today with two error messages, runtime_unavailable and then model_unavailable, both with 4502. The task names only the second one. The first cause test expects both, so it proves that nothing changed there
- 2026-12-31 — Scope before T004: the issue, the approved design and the diff agree; the task only runs the unchanged test of the issue
- 2026-12-31 — T004 done: the unchanged test of the issue passed 50 of 50 times in a row while all four processor cores were busy; the full diff makes no waiting time longer, in the runtime or in a test
- 2026-12-31 — implementation complete; scope compared again with the final diff: unchanged
