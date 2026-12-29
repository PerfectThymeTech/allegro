---
feature: 551-voice-request-check
issue: 551
awaiting: agent
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: passed
analyze_passes: 2
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-29
---

# Gate ledger: 551-voice-request-check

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

- 2026-12-29 — clarify passed after 0 round(s): the full scan found no open choice. Issue 551 decides the behavior, the exclusions, the tests and the documents. Assumptions, to be confirmed with the approval: the start condition for structured output stays, docs/capacity.md also gets a note, and requests that fail before an agent starts keep their log entry
- 2026-12-29 — spec: added the edge case that a very long conversation is still condensed before the agent answers, as in a text chat. A new full scan found no open choice, so clarify stays passed
- 2026-12-29 — plan and tasks written: three tasks. The planned fix was tried in a scratch copy outside the repository; research.md has the results and what the trial did not cover
- 2026-12-29 — analyze pass 1: 1 finding, F1 (MEDIUM). The search in T003 missed the architecture page, where the name of the check is split over two lines, and one sentence of the configuration guide
- 2026-12-29 — agent decision Q1 (F1, MEDIUM): widen the search in T003 so that it finds both places — otherwise the check could pass with the pages unchanged
- 2026-12-29 — analyze passed after 2 pass(es): no open finding, 3 tasks, all requirements covered
- 2026-12-29 — approval requested in Q2 for the design at f4dc74f
- 2026-12-29 — approved for implementation by marvinbuss (Q2: A, design f4dc74f, with agent decision Q1 and the choices that the question names): https://github.com/PerfectThymeTech/allegro/pull/552#issuecomment-8183310960
- 2026-12-29 — scope compared before T001: issue 551, the approval comment, the design approved at f4dc74f and the diff, which holds only the feature artifacts; unchanged. The comment adds working directions only: all tasks and converge in one session, a push after every task, and the pull request stays a draft
- 2026-12-29 — reproduction {"requirement":"specs/007-shared-conversation-history/contracts/voice-live.md#delegation-handling","test":"code/backend/tests/integration/test_conversation.py::test_a_voice_request_reaches_routing_unless_it_has_no_words","revision":"snapshot:a9008b0298bccfa4e21bc7a422f636879511fca4a553d3888f78228eeadfe695","expected":"In a voice call, every request with words reaches the active agent with the shared history and without an extra model call before it. Only a request without words is answered with the request to repeat it, and then no agent runs.","actual":"The only model call for the vague first request was the extra check without streaming. Routing got no request and the log said invalid_input. The case without words passed.","result":"fail"}
- 2026-12-29 — T001 test corrected before T002: one expected text was mistyped, the fixture's prompt is Synthetic routing prompt. The first red run stopped at an earlier assertion, so the mistake showed only with the fix in place. Behavior, cases and all other assertions are unchanged. The corrected test was run again on the unfixed source and fails for the approved reason
- 2026-12-29 — One more test in this file had the check only in its name. It is renamed here, so that the failing and the passing run use the same file
- 2026-12-29 — reproduction {"requirement":"specs/007-shared-conversation-history/contracts/voice-live.md#delegation-handling","test":"code/backend/tests/integration/test_conversation.py::test_a_voice_request_reaches_routing_unless_it_has_no_words","revision":"snapshot:d0ec0ffec217ed37d7ebe63b4ccaa7950b62538ba5c8c38ad1d5887389800d2b","expected":"In a voice call, every request with words reaches the active agent with the shared history and without an extra model call before it. Only a request without words is answered with the request to repeat it, and then no agent runs.","actual":"The only model call for the vague first request was the extra check without streaming. Routing got no request and the log said invalid_input. The case without words passed.","result":"fail"}
- 2026-12-29 — scope compared before T002: issue 551, the approval comment, the approved design at f4dc74f and the staged diff of the runtime, its tests and the ledger; unchanged
- 2026-12-29 — regression {"requirement":"specs/007-shared-conversation-history/contracts/voice-live.md#delegation-handling","test":"code/backend/tests/integration/test_conversation.py::test_a_voice_request_reaches_routing_unless_it_has_no_words","revision":"snapshot:83daba695300170a567788cb32ec4e6fd1a1e379d0f5ff8fe1aa4c9e35884359","expected":"In a voice call, every request with words reaches the active agent with the shared history and without an extra model call before it. Only a request without words is answered with the request to repeat it, and then no agent runs.","actual":"In a voice call, every request with words reaches the active agent with the shared history and without an extra model call before it. Only a request without words is answered with the request to repeat it, and then no agent runs.","result":"pass"}
- 2026-12-29 — T002 checked: the reproduction passed 10 of 10 times with the fix, the named test files passed (191 and 803 tests) and the quick check passed (1679 passed, 12 skipped)
- 2026-12-29 — scope compared before and after T003 on the final diff: issue 551, the approval comment, the approved design at f4dc74f, the runtime, its tests, seven pages in docs and the ledger; unchanged
- 2026-12-29 — regression {"requirement":"specs/007-shared-conversation-history/contracts/voice-live.md#delegation-handling","test":"code/backend/tests/integration/test_conversation.py::test_a_voice_request_reaches_routing_unless_it_has_no_words","revision":"snapshot:5376d93a7bcaa0dfeee491a4e88cba808231a633e14841114c84336dba0cc832","expected":"In a voice call, every request with words reaches the active agent with the shared history and without an extra model call before it. Only a request without words is answered with the request to repeat it, and then no agent runs.","actual":"In a voice call, every request with words reaches the active agent with the shared history and without an extra model call before it. Only a request without words is answered with the request to repeat it, and then no agent runs.","result":"pass"}
- 2026-12-29 — T003 checked: the search in docs finds only the dated acceptance record of the platform hardening, which stays as it is, and the quick check passed (1679 passed, 12 skipped)
- 2026-12-29 — implementation complete
- 2026-12-29 — converge pass 1 compared but not counted: spec, plan, tasks, code, tests and docs of the implementation were read and no gap was found; the quick check passed again on the final text (1679 passed, 12 skipped)
- 2026-12-29 — still missing for pass 1: a green Project checks run for this branch, because the docs check, the browser tests and the full suite did not run here; the next session waits for that run before it pushes, since every push cancels it
- 2026-12-29 — paused in converge after pass 0: session time budget
