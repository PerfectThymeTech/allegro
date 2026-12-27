---
feature: 156-try-text-caller
issue: 156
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
implement: in-progress
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 156-try-text-caller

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

- 2026-12-27 — agent decision (visual): the panel sits beside the editor, below it on narrow screens, with a header and a two-sided transcript — it follows the issue's image without its audio parts
- 2026-12-27 — clarify round 1: 4 question(s) posted (P156-C1)
- 2026-12-27 — resumed: clarify round 1 answers; scope compared with the issue, the approved design (none yet) and the diff (artifacts only): unchanged
- 2026-12-27 — clarify round 1: Q1-Q4 decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/pull/446#issuecomment-8119563673), 0 deferred; no person answered them one by one
- 2026-12-27 — agent decision Q5: a caller's message has 1 to 1,000 characters, only the last may be empty — it fits the text endpoint's limit, and customers write short messages
- 2026-12-27 — agent decision Q6: the caller's last message is shown, not sent, and isn't a turn — an answer to it would change nothing
- 2026-12-27 — agent decision Q7: after the last turn the caller is asked once more; goal reached or gave up wins — otherwise a goal reached in the last turn would look like a limit
- 2026-12-27 — agent decision Q8: a conversation that never got its greeting isn't the last conversation — the start was refused and there is nothing to read
- 2026-12-27 — agent decision Q9: Allegro has ended the conversation when the Goodbye agent has answered — the runtime uses the same rule for its records
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — agent decision Q10: the panel asks every 2 seconds with the console's Interval while a conversation runs — main has no page for dataset runs to copy, and #167 describes the same way
- 2026-12-27 — agent decision Q11: only callers with the channel text can be tried, not old ones with both — saving such a caller once asks for one channel, and no environment has any
- 2026-12-27 — plan and tasks written: four tasks, one per push
- 2026-12-27 — analyze pass 1 (scan of fa0007b, F1-F6): 0 CRITICAL, 0 HIGH, 5 MEDIUM, 1 LOW; an independent agent read the design against the code and rated F1 and F2 HIGH; both were checked and are wrong or missing facts in the plan, not a break of the decided behavior; no fix changes the spec, the plan changes reopened tasks
- 2026-12-27 — agent decision Q12 (F1, MEDIUM): a cut call ends the try, but the runtime finishes the turn it has begun, at most 30 seconds; the plan said the slot is free after 10 — every text conversation works so today, and changing it would change the Test page; the approval question names it
- 2026-12-27 — agent decision Q13 (F2, MEDIUM): nothing is stored after an ending, and a running try that no task holds after 12 minutes ends as Error — with two instances during a deployment a late message or a blocked caller was possible; three slots stay the limit, because the runtime works on one turn per technical caller
- 2026-12-27 — agent decision Q14 (F3, MEDIUM): tries have their own IDs, try-<number> — a dataset run is read by its number without a look at its type
- 2026-12-27 — agent decision Q15 (F4, MEDIUM): a turn returns its texts with their agents — one answer can hold text of two agents under one message ID
- 2026-12-27 — analyze fixes without a choice: F5 (MEDIUM), T002 and T003 name the tests for a goal after the last turn, a refused start, a changed or newly saved caller and the polite log; F6 (LOW), the contract says who checks that a try is running
- 2026-12-27 — analyze pass 2 (scan of 55a834f, F7-F10): 0 CRITICAL, 0 HIGH, 4 MEDIUM; the independent agent rated F7 and F8 HIGH; both are gaps of the fixes from pass 1 for two instances at once or a lost task; no fix changes the spec, the plan changes reopened tasks
- 2026-12-27 — agent decision Q16 (F7, F8, MEDIUM), replaces the details of Q13: a message is written in one batch with its run, and a try without a task ends as Error at the next read or start, once the caller's minutes were over for a minute — a check before the write left a gap, and 12 minutes didn't fit a caller with fewer
- 2026-12-27 — analyze fixes without a choice: F9 (MEDIUM), the turn that the runtime finishes takes up to 20 seconds of work, then saving, then up to 10 seconds of cleanup, so the 30 seconds in Q12 were not the whole time; F10 (MEDIUM), the browser journey also reloads while the conversation runs
- 2026-12-27 — analyze pass 3 (scan of 7fb9ec5): 0 CRITICAL, 0 HIGH, 0 MEDIUM, 1 LOW without a fix; F11, rated MEDIUM by the independent agent: a try whose task is lost can be shown as running for up to a minute after its minutes; SC-003 limits the conversation, which has stopped with its task, so nothing contradicts; the approval question names it
- 2026-12-27 — analyze passed after 3 pass(es); waiting for approval (Q17)
- 2026-12-27 — approved for implementation: Q17 A for the design at 7fb9ec5 with the agent decisions Q5 to Q16 (https://github.com/PerfectThymeTech/allegro/pull/446#issuecomment-8121503780). Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from the account of marvinbuss, as principle XI allows since version 8.1.0; not a personal decision of his. The independent security review of the new path and the privacy review of the stored conversations are deferred to #273 and stay due before the evaluation setting is switched on. Doesn't cover merging or switching anything on
- 2026-12-27 — instructions with the approval: times go through components/time_display.py, which is on main now (#436); the shared turn, permit and places move unchanged first, with the existing tests green; after each task ci.py check, the named test files and for T003 the browser tests of the page run, and ci.py quick once at the end; the whole ci.py test is left to CI. This counts as the check of the tasks
- 2026-12-27 — resumed: T001; merged main at cf7fc65; scope compared with issue 156, the design approved at 7fb9ec5 and the diff (artifacts only): unchanged
- 2026-12-27 — T001 done: the named tests pass in both apps and ci.py check passes (1959 tests of the tools). adapters/identity.py needed no change, because its permit check already takes the audience as a parameter; the planned file list stays as it is
- 2026-12-27 — scope comparison before T002: issue 156, the approved design at 7fb9ec5 and the diff with T001 cover the same scope; no obligation added or lost
- 2026-12-27 — T002 done: the shared turn, permit and places moved first and the 95 existing tests of runs and judging passed unmodified; then the try was added. The named tests pass (185) and ci.py check passes (1959 tests of the tools). The tests of a try were written after its code in this task, not before. The tests that a try and a dataset run share three places and that the number of a try is not a dataset run are in test_caller_tries.py instead of test_evaluation_runs.py, because the setup of a try is there
- 2026-12-27 — scope comparison before T003: issue 156, the approved design at 7fb9ec5 and the diff with T001 and T002 cover the same scope; no obligation added or lost
- 2026-12-27 — T003 done: the named tests pass (43, among them the browser tests of Simulated callers) and ci.py check passes (1959 tests of the tools). state/callers.py needed no change, because the state of the panel builds on it; the planned file list stays as it is
- 2026-12-27 — scope comparison before T004: issue 156, the approved design at 7fb9ec5 and the diff with T001 to T003 cover the same scope; no obligation added or lost
- 2026-12-27 — T004 done: ci.py check passed on the documents, including 1959 tests of the tools; a first run failed only because the diagram was edited while it ran. The tests of the quickstart passed, 86 in the runtime and 185 in the management app. The search for the evaluation setting in the infrastructure code and the workflows found nothing, so the feature stays off everywhere. The quick tests of all apps are still running
