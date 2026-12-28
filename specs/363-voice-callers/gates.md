---
feature: 363-voice-callers
issue: 363
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 6
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 363-voice-callers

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

- 2026-12-28 — agent decision (visual): the panel of #156 stays, with a Listen in switch in its header and a note about what is kept — it follows the issue's image without the message field, microphone, channel switch and players, which nobody can use here
- 2026-12-28 — clarify round 1: 3 question(s) posted (P363-C1)
- 2026-12-28 — resumed: clarify round 1 answers (https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8156439504). Scope compared: issue 363 and its links unchanged, no approved design yet, diff holds only this feature's artifacts; no obligation added or lost
- 2026-12-28 — clarify round 1 answered: Q1 A, Q2 B, Q3 A (https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8156439504). Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss. Not a personal decision of his
- 2026-12-28 — agent decision Q4: Once interrupts at the first number after the greeting, at the latest in the third answer; Often every second answer; an answer that ends first doesn't count — makes Q1 countable and keeps once per call when no amount is named
- 2026-12-28 — agent decision Q5: a part ends after one second of silence, its times are those of the played sound, and a part cut by the end of the call isn't kept — nothing is stored after an ending, as in #156
- 2026-12-28 — agent decision Q6: a caller that is asked to wait stays silent without using a turn and decides again after 15 seconds of silence — agents often announce a lookup before they answer
- 2026-12-28 — agent decision Q7: the runtime's limit for silence shows as Ended by Allegro — Allegro says goodbye, and #156's endings stay the same
- 2026-12-28 — agent decision Q8: the caller gets the first generated voice that the live version doesn't use — a listener can tell the sides apart, and no field is added
- 2026-12-28 — clarify pass 2: fresh scan of scope, users, data, flow, limits, failures, roles, privacy and terms found nothing left to ask
- 2026-12-28 — agent decision Q9: the words with which the caller reaches its goal or gives up are spoken, then the call ends without an answer, and they aren't a turn — same as #156, and a listener hears why it ended. Spec changed, clarify reopened
- 2026-12-28 — clarify pass 3: fresh scan after Q9 found nothing left to ask
- 2026-12-28 — analyze pass 1 at commit:ea06038dee565b5542ca9ce48114d44034152400: an independent agent read the design against the code. Inventory F1 to F9: F1 to F4 HIGH (words and sound, agent and sound, silence limit of the caller's side, ten minutes), F5 to F9 MEDIUM. F5 was reported as HIGH and is MEDIUM, because Terraform allows exactly one replica of the app (code/infra/terraform/modules/container-app/variables.tf:75-95). Size: 5 tasks, 3 stories, within the limits
- 2026-12-28 — agent decision Q10 (F5, MEDIUM): the call checks every second whether another instance ended it, and listening works only where the call is held — a second instance exists only during a deployment
- 2026-12-28 — agent decision Q11 (F6, MEDIUM): the clock catches up by at most 100 ms, then the call moves on later, and times are those of the real playing — stays within the runtime's credit and keeps the times true
- 2026-12-28 — agent decision Q12 (F7, MEDIUM): turn takes up to 64 KiB with at most 48,000 bytes of heard words — a long answer always fits, and nothing is cut silently
- 2026-12-28 — agent decision Q13 (F8, MEDIUM): a number counts when the transcript has it in digits; the third answer stays the fallback — works in every language without word lists and still gives exactly one interruption
- 2026-12-28 — agent decision Q14 (F9, MEDIUM): T001 names observability.py and code/contracts/README.md — new log events are refused unless they are listed there, and the examples are described there
- 2026-12-28 — clarify pass 4 after agent decision Q13: nothing left to ask in the spec; plan and tasks updated with it
- 2026-12-28 — agent decision Q14 completed (F9, MEDIUM): T005 names the management app's observability.py for the new route, and the refusal on an instance that doesn't hold the call
- 2026-12-28 — analyze pass 2 at bc9117249b9da353dec2189822dd677ba20304d4: the implementing agent reread all artifacts. F5 to F9 are fixed and nothing new was found. F1 to F4 (HIGH) remain and need a person: Q15 to Q17, presentation P363-A1. Q1 to Q3 were checked against their comment and still apply
- 2026-12-28 — resumed: answers to P363-A1 (https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8157436282). Scope compared: issue 363 and its links unchanged, no approved design yet, diff to main holds only this feature's artifacts; no obligation added or lost. main merged with #483, which changes nothing in the design; #482 hasn't merged
- 2026-12-28 — analyze round 1 answered: Q15 A, Q16 A, Q17 A (https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8157436282). Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss as principle XI allows since version 8.1.0. Not a personal decision of his
- 2026-12-28 — spec, plan and tasks changed with Q15 to Q17 (F1 to F4, HIGH): clarify and all later gates reopened
- 2026-12-28 — agent decision Q18: a goodbye that the runtime played to its end is kept as a finished part, also without a second of silence after it — the runtime closes the call half a second after the goodbye, so it would always be lost
- 2026-12-28 — agent decision Q19: the app sends a ping every 3 seconds on the caller's side, and the runtime gives its voice model silence as input — that side gets no sound, and the runtime drops a connection after 10 seconds without a message
- 2026-12-28 — agent decision Q20: a change of the agent ends a part at the next pause of 0.3 seconds — each part names one agent, and the Goodbye agent's part can end the call
- 2026-12-28 — clarify pass 5: fresh scan of scope, users, data, flow, limits, failures, roles, privacy and terms after Q15 to Q20 found nothing left to ask
- 2026-12-28 — analyze pass 3 at commit:abceedeb08d6a9383e512401fcd8968a8e49293b: an independent agent read the design against the code. F1 to F4 are fixed. New: A1 and A2 MEDIUM, A3 and A4 LOW; no CRITICAL or HIGH
- 2026-12-28 — agent decision Q21 (A1, MEDIUM): Q15 stays, and the design says that words run ahead of the sound if the voice model sends faster than real time; #273 measures it before switching on — times aren't affected, and the measurements in specs/004 disagree. The approval question names it
- 2026-12-28 — agent decision Q22 (A2 MEDIUM, A3 and A4 LOW): the new path picks the caller's voice from the runtime's list as in Q8, the runtime's own goodbye names the Goodbye agent, and T002 names evaluation_talk.py — each closes a gap without a new message or task
- 2026-12-28 — plan and tasks changed with Q21 and Q22: plan and later gates reopened; the spec is unchanged
- 2026-12-28 — analyze pass 4 at commit:621ee5080d85e04615f8cbb97d5a22f2f3408d73: a second independent agent read the whole design against the code. A1 to A4 are fixed. New: B1 LOW, a caller's text full of quotation marks can exceed 16 KiB in the first message
- 2026-12-28 — agent decision Q23 (B1, LOW): the first message can have 64 KiB like turn, and T001 tests the longest caller — a saved caller can always be started
- 2026-12-28 — contract and T001 changed with Q23: plan and later gates reopened; the spec is unchanged
- 2026-12-28 — analyze pass 5 at commit:b53137c5ac86ad0157d00a4ee795dbff834fbbee: the implementing agent reread all artifacts after Q23. B1 is fixed; every requirement has a task, the values agree and no principle is violated. No finding is left to fix; the word risk of Q21 is put to a person with the approval. Size: 5 tasks, 3 stories, within the limits
- 2026-12-28 — analyze passed after 5 pass(es); waiting for approval (Q24)
- 2026-12-28 — Q24 answered with A and six changes for the design at b53137c, decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (issue 176, comment 8077649685), posted from the account of marvinbuss as principle XI allows since version 8.1.0, not a personal decision of his. Source: pull request 494, comment 8158350941. It doesn't cover merging
- 2026-12-28 — the six changes are in the design: calls are possible in int first, with rollback and conditions for more people; two of the three evaluation places; no agent work on the caller's side; who may listen; four refused permits; recording refused with the new permit field. An independent review agent had read the design and found nothing critical or high
- 2026-12-28 — analyze pass 6: the implementing agent reread all artifacts after the six changes. Requirements, tasks and contract agree, no principle is violated, and there are still five tasks
- 2026-12-28 — scope compared on resume: issue 363, the approved design, the comment and the full diff agree. The impacts and the evidence are unchanged, because the changes narrow the design; the product code is not started
- 2026-12-28 — T001 scope comparison: issue 363, the approval comment 8158350941 and the design at 396da48 match, no product code yet, no new impact, all approved evidence kept
- 2026-12-28 — T001 done: 122 backend tests for the new path, the permits, the routes and the error contract pass, 45 management permit tests pass, and ci.py check passes with 1504 tests. The caller side has no capability client, delegation update or work loop, and a delegation event has no effect. The existing voice suite runs alongside and its result follows with T002.
- 2026-12-28 — scope before T002: issue, approved design and diff compared, no new impact; all approved evidence kept
- 2026-12-28 — T001 follow-up evidence: the existing voice suite tests/contract/test_voice_endpoint.py passed with 327 tests
- 2026-12-28 — T002 done: 34 tests in test_voice_conversation and test_voice_calls passed on the final code; the named check with test_caller_tries and test_live_composition passed with 92 tests before two more cases (words cut off by an interruption, a slow moment) were added; ci.py check passed with 1504 tests and 9 skipped; the secret scan found nothing. The tests found that a refusal by the runtime was reported as busy, because BackendRefusal is an OSError; fixed. Open for converge: a test that voice needs the evaluation setting, and one that active storage requests no recording
- 2026-12-28 — merged main with 482; on the merged code ci.py check passed with 1534 tests and 9 skipped, and the named check of T002 passed with 94 tests. The CodeQL tool skipped its analysis because the database is too large, so this session has no CodeQL result; CI has to give it
- 2026-12-28 — paused after T002: session time budget. Next is T003
- 2026-12-28 — resumed: T003. Scope before T003: issue, linked decisions, approved design and full diff compared, no new impact; all approved evidence kept; main had nothing new
- 2026-12-28 — T003 done: an editor starts and ends a voice call in the panel, and a tester reads it. Checks: test_callers_state and the try journey in test_callers passed in both themes and at 320 px with a stand-in; ci.py check passed 1534
- 2026-12-28 — noted: evaluation-records now expires after 30 days on main, so stored calls expire too and the row of the plan that says otherwise is outdated; the design needs no change
- 2026-12-28 — scope before T004: issue, linked decisions, approved design and full diff compared, no new impact; all approved evidence kept
- 2026-12-28 — T004 done: the caller interrupts by its setting. The named check with test_caller_tries passed with 69 tests, ci.py check passed with 1534 tests and 9 skipped, the secret scan found nothing. The integration tests found that the setting was read from the wrong place of the saved caller, which would have failed every call; fixed, and the unit test now uses the real shape. The stand-in now drops sound from before an interruption, as the runtime does
- 2026-12-28 — scope before T005: issue, linked decisions, approved design and full diff compared, no new impact; all approved evidence kept
- 2026-12-28 — T005 done: Listen in with a stand-in for the voice model. The named check passed (77 tests, also in the browser in both themes and at 320 px) and ci.py check passed (1534 tests). A listener needs one of the two roles, and doubled origin or cookie headers are refused before the number is looked up.
- 2026-12-28 — implementation complete: 5 of 5 tasks. Merged main with #498. A composition test shows that active storage for recordings requests none for a call; without the evaluation setting the existing test shows that no try service exists
- 2026-12-28 — scope before converge pass 1: issue, linked decisions, approved design and full diff compared after the merge of main, no new impact; all approved evidence kept
- 2026-12-28 — before converge pass 1: the first quick run failed in the older tests of the written caller, because T001 built the shared model client too early for their stand-in; it is built with the routes again. A separate review agent found that a call ended by Allegro itself was kept as failed when storage was slower than one step of sound; fixed, with a stand-in that closes like the runtime, and a test that failed before the fix
