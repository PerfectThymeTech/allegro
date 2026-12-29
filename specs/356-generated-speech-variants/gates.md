---
feature: 356-generated-speech-variants
issue: 356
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
converge_passes: 2
converge_gap_passes: 2
updated: 2026-12-29
---

# Gate ledger: 356-generated-speech-variants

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

- 2026-12-29 — agent decision (visual): actions below the cases next to Add case, dialog with the count above Start, progress with Cancel in their place — follows the issue's mockup and the existing v2 components
- 2026-12-29 — clarify round 1: 5 question(s) posted
- 2026-12-29 — clarify round 1: 5 answered, 0 deferred (all Option A, https://github.com/PerfectThymeTech/allegro/pull/531#issuecomment-8171579827)
- 2026-12-29 — scope compared on resume: issue 356, the answers of P356-1 and the full diff; no new impact, no code yet
- 2026-12-29 — agent decision Q6 (FR-002): speeds are slow, normal and fast — the model takes a description, no exact rate
- 2026-12-29 — agent decision Q7 (FR-003): a case too long for one clip keeps Start off — the job would fail after a long wait
- 2026-12-29 — agent decision Q8 (FR-002): variants of earlier jobs count as made and are left out — the answer to Q2 says never the same variant twice
- 2026-12-29 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-29 — plan created or updated
- 2026-12-29 — tasks created or updated
- 2026-12-29 — analyze pass 1: 7 findings (I1, U1, U2, U3, C1, C2 MEDIUM; U4 LOW), none CRITICAL or HIGH; all settled as agent decisions Q9 to Q12
- 2026-12-29 — agent decision Q9 (I1, U1, MEDIUM): a variant is recognized by mark, content and the differences in its name; the accent counts and is shortened to 40 characters in names — names hold 128 characters and can repeat
- 2026-12-29 — agent decision Q10 (U2, U3 MEDIUM, U4 LOW): one more try per case, 10 minutes for an unreachable model, every wait lets test runs go on, a clip finished after a cancel is deleted at once, and the 18-hour limit has its own reason — each limit needs a number and an outcome
- 2026-12-29 — agent decision Q11 (C1, MEDIUM): T001 also covers the route name in the metrics and the route inventory test — otherwise that push fails
- 2026-12-29 — agent decision Q12 (C2, MEDIUM): T004 compares the environment files, and the plan lists the threats with the risks — principle X needs both for a disabled increment
- 2026-12-29 — analyze pass 2: 3 findings (F4, F5 LOW: stale wording on Q8; U5 LOW: accents with the same start); no size limit exceeded; settled as agent decision Q13
- 2026-12-29 — agent decision Q13 (F4, F5, U5, LOW): Q9 alone says how a variant is recognized, and accents that share their first 40 characters count as the same — the name holds no more, and no variant is made twice
- 2026-12-29 — planned deferral, granted only with the approval: the independent security and privacy review moves to https://github.com/PerfectThymeTech/allegro/issues/273, owner marvinbuss, due before the speech model is switched on. For int with one person and made-up data an independent review agent does it (issue 514, option A). Planned proof that nothing is active: tests without the model and the comparison of the environment files in T004
- 2026-12-29 — clarify rescan after the changes for Q9 and Q13: no remaining questions
- 2026-12-29 — analyze pass 3: no findings; 20 of 20 requirements covered, 4 tasks, no size limit exceeded
- 2026-12-29 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-29 — approval requested for design revision 7856254 (Q14), with the deferral of the independent security and privacy review to issue 273
- 2026-12-29 — approved for implementation: Q14 A for the spec, plan and tasks at 7856254, with the agent decisions Q6 to Q13 and the visual decision. Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/531#issuecomment-8171931872 as principle XI allows since version 8.1.0, and not as a personal decision of his. It doesn't cover merging
- 2026-12-29 — deferral granted with the approval: the independent security and privacy review moves to https://github.com/PerfectThymeTech/allegro/issues/273, owner marvinbuss, due before the speech model is switched on; for int with one person and made-up data an independent review agent does it (issue 514, option A)
- 2026-12-29 — directions with the approval (https://github.com/PerfectThymeTech/allegro/pull/531#issuecomment-8171931872): a code without text says which kind of difference the words had; calls of a run come before a speech case; main with 517 is merged before the job task; the simpler rule for earlier variants applies if Q8 and Q9 need more than about 80 lines
- 2026-12-29 — scope before T001: compared the issue, the answers Q1 to Q14, the design at 7856254 and the full diff to main. Only feature documents differ. Scope and impacts are unchanged; the difference code refines FR-005 within FR-013
- 2026-12-29 — T001 done: ci.py check passes (management part 1583 passed, 12 skipped), and the speech, route list and judge tests of the runtime pass (57). The full backend suite runs in CI, as directed with the approval. The difference codes are more_words, fewer_words, number and other_words; the last one was added for as many words with other content
- 2026-12-29 — merged main with 517; scope compared before T002: issue, approved design at 7856254 and the diff since then match, no new impact; calls of runs go before a speech case as the approval comment asks
- 2026-12-29 — T002 done: ci.py check passes after one formatting fix, and the 31 tests of the speech job and the tests of the queue pass. Beyond data-model.md the record keeps the kind of difference as a code (asked for with the approval), the code other_words for text that differs in neither length nor numbers, and the name of who cancelled
- 2026-12-29 — scope compared before T003: issue 356, the approval of 7856254, spec, plan, tasks and the diff with T001 and T002 have the same facts and obligations; T003 adds only the variants that the plan describes
- 2026-12-29 — T003 done: ci.py check passed (exit 0, 1583 tooling tests) and 236 management tests of variants, job, import, voice conversation, caller audio and datasets passed. The variant tests are in tests/unit/test_speech_variants.py, because pytest cannot collect two files named test_evaluation_speech.py; only the name differs from the plan. The rules for finding earlier variants have 56 lines, so Q8 and Q9 stay as approved. The full management suite runs in CI, as the maintainer asked.
- 2026-12-29 — Scope before T004: the issue, the approved design at 7856254, T001 to T003 and the page of T004 compared; nothing changed, all obligations stay.
- 2026-12-29 — T004 done: ci.py check passed on the final code (exit 0, 1583 tooling tests, 12 skipped) and all 11 browser tests of the Datasets page passed, two of them new. The unit tests for a tester, an editor and missing audio storage passed. The speech model was a stand-in in every test. Without audio storage the page now names that as the reason, not the model. Environment files compared: none names a speech model and this branch does not change them, so merging switches nothing on.
- 2026-12-29 — merged main with 523 and 528, no conflicts; the merged code was not tested in this session, CI does that. Still open: converge pass and ci.py quick
- 2026-12-29 — paused after T004: session time budget
- 2026-12-29 — resumed: converge pass 1, asked for by the maintainer in comment 8172986312
- 2026-12-29 — Scope before converge: issue 356, the approved design at 7856254 and the full diff against main at 2cbe4a93 compared. Spec, plan and task wording unchanged since the approval, all obligations stay.
- 2026-12-29 — implementation complete
- 2026-12-29 — converge pass 1: initial, full, at 2cbe4a93 on base c844ae84; all 67 keys compared (15 requirements, 14 acceptance scenarios, 5 success criteria, 4 tasks, 6 plan decisions, 15 constitution principles, 8 test groups). One gap, F1, partial, MEDIUM, source T004: the spec wants the matching button off, with its reason, when the dataset has no text case or no spoken case that is not a variant; the page left the button on and only the dialog gave the reason. Checks were not run for this pass, because the repair changes code. next: repair, T004 reopened
- 2026-12-29 — F1 repaired: the matching button is off and the page shows the reason; the event refuses it too. The new unit test failed in all 4 cases without the fix and passes with it. In the browser test the disabled button and its reason replace the dialog that only gave the reason.
- 2026-12-29 — Scope before converge pass 2: issue 356, the approved design at 7856254 and the full diff against main at 2a47a0a4 compared, with the F1 fix. Spec, plan and task wording unchanged since the approval, all obligations stay.
- 2026-12-29 — checks at 2a47a0a4 on base c844ae84: ci.py check passed (exit 0, 1595 tooling tests, 12 skipped); the backend test files of T001 passed (45), the management unit and integration files of T002 to T004 passed (120), and all 11 browser tests of the Datasets page passed
- 2026-12-29 — converge pass 2: intermediate, full because of the F1 change, at 2a47a0a4 on base c844ae84; all 67 keys compared again, F1 is resolved. One gap, F2, contradicts, LOW, source T004: a refusal by the model arrives as unusable_answer, but the page said that the model said something else; refused means that the runtime or the save refused the request, but the page blamed the model. next: repair, T004 reopened
- 2026-12-29 — F2 repaired: the page now says for unusable_answer that the model twice did not say exactly the text, and for refused that the request for speech or the new version was refused; the runbook says the same. No test was added, because only two sentences changed and the issue asks for no test for each label.
