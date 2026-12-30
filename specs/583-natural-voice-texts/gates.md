---
feature: 583-natural-voice-texts
issue: 583
awaiting: agent
clarify: passed
clarify_rounds: 1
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
updated: 2026-12-30
---

# Gate ledger: 583-natural-voice-texts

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

- 2026-12-30 — clarify round 1: 4 question(s) posted
- 2026-12-30 — clarify round 1: 4 answered, 0 deferred; answers by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/592#issuecomment-8207073807
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — plan created or updated
- 2026-12-30 — tasks created or updated
- 2026-12-30 — analyze pass 1: one LOW finding, F1, the place for the result of the repeated calls was missing
- 2026-12-30 — agent decision Q5 (F1, LOW): link the result of the repeated calls in this pull request or the release record — constitution XVIII names these two places
- 2026-12-30 — plan updated for F1; the tasks still fit and stay as they are
- 2026-12-30 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-30 — approval question Q6 published for the clean design; the answers to Q1 to Q4 are in https://github.com/PerfectThymeTech/allegro/pull/592#issuecomment-8207073807
- 2026-12-30 — approved for implementation by @marvinbuss
- 2026-12-30 — approval of Q6 and Q5 for the design at 70dd8848 is in https://github.com/PerfectThymeTech/allegro/pull/592#issuecomment-8207501198
- 2026-12-30 — scope check before T001: the issue, the approved design and the diff are unchanged; only feature documents differ from main
- 2026-12-30 — reproduction {"requirement":"specs/006-modality-aware-agents/research.md#r2-what-the-speaking-model-is-told","test":"code/management/tests/unit/test_default_prompts.py::test_the_voice_keeps_the_callers_language_and_reads_numbers_digit_by_digit","revision":"snapshot:92b4a1b1acd99ab7409bfb369c8a9cb2cebc8effe3449903903ee5a4765cf815","expected":"With the default texts, the voice stays in the caller's language, acknowledges briefly without a promise, makes short listening sounds, waits after a question, stops at once when interrupted, reads order, invoice and phone numbers digit by digit in small groups, and answers in one or two sentences.","actual":"The voice instructions still say that the conversation continues in another language as soon as the caller speaks it, and they have no rule for reading numbers.","result":"fail"}
- 2026-12-30 — test location: the gate compares the whole file of the reproducer, so any later edit of that file would invalidate the recorded failure. The old language test therefore leaves the file before the fix instead of with it, the failure is recorded again on that final file, and the tests of T003 and T004 go into their own file test_default_voice_rules.py. Only the place of test code changes, so the plan and the tasks stay as approved
- 2026-12-30 — reproduction {"requirement":"specs/006-modality-aware-agents/research.md#r2-what-the-speaking-model-is-told","test":"code/management/tests/unit/test_default_prompts.py::test_the_voice_keeps_the_callers_language_and_reads_numbers_digit_by_digit","revision":"snapshot:55a98ace66cfa30737810ffedcd9795cd4c02bbf8bb89fa4fec6cdf2292da278","expected":"With the default texts, the voice stays in the caller's language, acknowledges briefly without a promise, makes short listening sounds, waits after a question, stops at once when interrupted, reads order, invoice and phone numbers digit by digit in small groups, and answers in one or two sentences.","actual":"The voice instructions still say that the conversation continues in another language as soon as the caller speaks it, and they have no rule for reading numbers.","result":"fail"}
- 2026-12-30 — regression {"requirement":"specs/006-modality-aware-agents/research.md#r2-what-the-speaking-model-is-told","test":"code/management/tests/unit/test_default_prompts.py::test_the_voice_keeps_the_callers_language_and_reads_numbers_digit_by_digit","revision":"snapshot:18c6fc49eccbff7c876fc080bde0e17ac4ea6f2940c2e7ebcc3d81a0d2dc2a72","expected":"With the default texts, the voice stays in the caller's language, acknowledges briefly without a promise, makes short listening sounds, waits after a question, stops at once when interrupted, reads order, invoice and phone numbers digit by digit in small groups, and answers in one or two sentences.","actual":"With the default texts, the voice stays in the caller's language, acknowledges briefly without a promise, makes short listening sounds, waits after a question, stops at once when interrupted, reads order, invoice and phone numbers digit by digit in small groups, and answers in one or two sentences.","result":"pass"}
- 2026-12-30 — scope check before T002: issue, linked authority, approved design and working diff compared; only the approved texts, their tests and the guide change, so the scope and the evidence stay the same
- 2026-12-30 — scope check before T003: unchanged; the new test failed first because the answer rule was missing, then passed together with the equal copies test and the quick check
- 2026-12-30 — regression {"requirement":"specs/006-modality-aware-agents/research.md#r2-what-the-speaking-model-is-told","test":"code/management/tests/unit/test_default_prompts.py::test_the_voice_keeps_the_callers_language_and_reads_numbers_digit_by_digit","revision":"snapshot:f8b0769a75ee0500f83dd1a9c2eb16b586da3c8e4e1b19c2c50e60bda6847b59","expected":"With the default texts, the voice stays in the caller's language, acknowledges briefly without a promise, makes short listening sounds, waits after a question, stops at once when interrupted, reads order, invoice and phone numbers digit by digit in small groups, and answers in one or two sentences.","actual":"With the default texts, the voice stays in the caller's language, acknowledges briefly without a promise, makes short listening sounds, waits after a question, stops at once when interrupted, reads order, invoice and phone numbers digit by digit in small groups, and answers in one or two sentences.","result":"pass"}
- 2026-12-30 — scope check before T004: unchanged; the new test failed first because the listening rules were missing, then passed with the equal copies test and the quick check. The voice instructions grew by 24.9 percent and the voice platform rules by 17.7 percent, and the intro, delegation, progress and handover rules are unchanged
- 2026-12-30 — final scope check: the issue, the approved design at 70dd8848 and the full diff match; only the three named texts, their tests and the guide changed
- 2026-12-30 — implementation complete
- 2026-12-30 — converge comparison for pass 1 not counted yet: all 56 keys of the spec, plan, tasks, constitution and tests compared with the code at 1589ee0, no gap found. Local results on the same code: check passed at the last task, the management tests without the browser passed, 2542 backend tests and 24 end-to-end tests passed. The CI run for that commit was still waiting for runners, so the proof from CI, which a docs change needs, is missing
- 2026-12-30 — paused in converge after pass 0: session time budget
- 2026-12-30 — resumed: converge pass 1; main merged at 097bbf7 without a conflict
- 2026-12-30 — regression {"requirement":"specs/006-modality-aware-agents/research.md#r2-what-the-speaking-model-is-told","test":"code/management/tests/unit/test_default_prompts.py::test_the_voice_keeps_the_callers_language_and_reads_numbers_digit_by_digit","revision":"snapshot:8a5ad23c80f8b5c85df0badd9a1191739e180f0a2a5dadf30072aa1fc4f3e8a7","expected":"With the default texts, the voice stays in the caller's language, acknowledges briefly without a promise, makes short listening sounds, waits after a question, stops at once when interrupted, reads order, invoice and phone numbers digit by digit in small groups, and answers in one or two sentences.","actual":"With the default texts, the voice stays in the caller's language, acknowledges briefly without a promise, makes short listening sounds, waits after a question, stops at once when interrupted, reads order, invoice and phone numbers digit by digit in small groups, and answers in one or two sentences.","result":"pass"}
- 2026-12-30 — scope check on resume: the issue is unchanged, the approved design at 70dd8848 has no drift, and the merge from main touches none of the changed texts, tests or the guide; no new impact
- 2026-12-30 — converge pass 1, not completed: all 56 keys compared again with the code merged with main at 097bbf7, no gap found; ci.py check, the frontend build and 2549 backend tests pass locally and Harness checks is green in https://github.com/PerfectThymeTech/allegro/actions/runs/52672365054; the browser tests, the end-to-end tests and Project checks have no result yet
- 2026-12-30 — paused in converge after pass 0: session time budget
