---
feature: 500-records-off-state
issue: 500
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

# Gate ledger: 500-records-off-state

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

- 2026-12-28 — agent decision (visual): one existing empty state per page, on the Overview in place of all cards that need records and of the time range; issue 500 names the pattern of Quality and asks to say it once
- 2026-12-28 — scope: specs 147 FR-005 and 148 FR-008 ask for an error with Retry when records aren't set up; issue 500 replaces that part, so intentChanged is yes
- 2026-12-28 — clarify passed after 0 round(s): the full scan found no open choice, because issue 500 decides behavior, code and status
- 2026-12-28 — analyze pass 1: two LOW findings, fixed by the agent: T002 named a condition that doesn't apply (the aggregate and live tests cover only store failures), and T003 and the quickstart missed test_overview_kpis_state.py
- 2026-12-28 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-28 — approval requested for the design at f16f239
- 2026-12-29 — Q1: A, spec, plan and tasks at f16f239 approved in https://github.com/PerfectThymeTech/allegro/pull/526#issuecomment-8168530640: decided by Copilot under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from the account of marvinbuss as principle XI allows since version 8.1.0, not a personal decision of his. It includes the choices listed under Q1, not merging.
- 2026-12-29 — scope reassessed before T001: main has no newer commit than 65c1d83, which this branch contains; issue 500, specs 147, 148 and 174 and the design at f16f239 are unchanged, and no code differs from main. The approval comment names the insights flaw, which T001 and T002 already cover. Same scope.
- 2026-12-29 — reproduction {"requirement":"specs/174-conversation-insights/spec.md#FR-010","test":"code/management/tests/unit/test_conversation_insights.py::test_a_possibly_incomplete_page_gives_no_finding_and_is_not_kept","revision":"snapshot:0c0f62be3296ed0b050d2aab20a6cac4cc687137afff90bc520be8a67bc43496","expected":"With records switched off, Overview and Conversations each show one empty state without Retry; with records on but unreadable they show today's errors; insights from possibly incomplete records fail like any other failure and aren't kept.","actual":"A page that says it may be incomplete still gives findings: InsightsUnavailable isn't raised. The four other planned failures are in place too: the runtime answers records_unavailable without a store, and the client turns records_off with 503 into records_unavailable.","result":"fail"}
- 2026-12-29 — T001: the insights test, three cases of the reading client and the runtime test fail for the planned reasons only. The unedited tests in these files pass. T001 is pushed together with T002.
- 2026-12-29 — scope reassessed before T002: issue 500, its linked specs and the approved design at f16f239 are unchanged, main has nothing new, and the diff holds only the tests of T001 and steps 1 to 4 of the plan. Same scope.
- 2026-12-29 — regression {"requirement":"specs/174-conversation-insights/spec.md#FR-010","test":"code/management/tests/unit/test_conversation_insights.py::test_a_possibly_incomplete_page_gives_no_finding_and_is_not_kept","revision":"snapshot:4145c63cd3a0dc3562983fbbd787b533b8d284017d69c63392810ffa273f7a07","expected":"With records switched off, Overview and Conversations each show one empty state without Retry; with records on but unreadable they show today's errors; insights from possibly incomplete records fail like any other failure and aren't kept.","actual":"With records switched off, Overview and Conversations each show one empty state without Retry; with records on but unreadable they show today's errors; insights from possibly incomplete records fail like any other failure and aren't kept.","result":"pass"}
- 2026-12-29 — T002: step 1 of the quickstart passes, 55 runtime and 140 console tests, and so does ci.py check. The tests for a store that can't be read are unedited.
- 2026-12-29 — scope reassessed before T003: issue 500, its linked specs and the approved design at f16f239 are unchanged, main has nothing new, and the diff holds only T001 and T002. Same scope.
- 2026-12-29 — T003: both page tests failed before the change and pass with it; quickstart steps 2 to 4 pass (169 unit and browser tests, both pages looked at in both themes at 1440 and 320 px without horizontal overflow, ci.py check green). The shared LISTEN test helper also hears text that changes in place, as a screen reader does. Existing tests of failed reads are unedited; only the exact list of browser fields in test_live_now.py gained off
- 2026-12-29 — merged main twice without conflicts, ca54125 (WCAG check of all pages) and 6309169 (settings of int, docs, one tools test). ci.py quick ran once, before both merges: 1917 runtime tests and the console part pass, exit 0. On the code with ca54125, 311 page, unit, client and WCAG tests pass; 6309169 changes nothing they read
- 2026-12-29 — scope reassessed after T003: issue 500, specs 147, 148 and 174 and the approved design at f16f239 are unchanged. The full diff holds only steps 1 to 8 of the plan, their tests and docs. The two commits of main bring no new requirement or impact. Same scope
- 2026-12-29 — small limit, left as it is: when Conversations is opened for the first time with records off, the insights card can show its error for a moment until the list learns that records are off
- 2026-12-29 — regression {"requirement":"specs/174-conversation-insights/spec.md#FR-010","test":"code/management/tests/unit/test_conversation_insights.py::test_a_possibly_incomplete_page_gives_no_finding_and_is_not_kept","revision":"snapshot:e901086fec25dfa4ec53510b03c923a2079a8d61935384eb78f9d1b83981fb27","expected":"With records switched off, Overview and Conversations each show one empty state without Retry; with records on but unreadable they show today's errors; insights from possibly incomplete records fail like any other failure and aren't kept.","actual":"With records switched off, Overview and Conversations each show one empty state without Retry; with records on but unreadable they show today's errors; insights from possibly incomplete records fail like any other failure and aren't kept.","result":"pass"}
- 2026-12-29 — implementation complete
