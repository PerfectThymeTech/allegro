---
feature: 527-console-wrong-texts
issue: 527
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
updated: 2026-12-29
---

# Gate ledger: 527-console-wrong-texts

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

- 2026-12-29 — agent decision (visual): transcripts look like Test Lab and advisory failures are rows below the others, marked advisory — issue 527 names both and no new element is needed
- 2026-12-29 — clarify round 1: 3 question(s) posted (P527-1)
- 2026-12-29 — resumed: clarify round 1 answers (P527-1, comment 8169521958). Scope compared: issue #527, linked #167, #349 and the spec are unchanged, no code diff; no escalation
- 2026-12-29 — clarify round 1: 3 answered, 0 deferred
- 2026-12-29 — agent decision Q4: without any verdict the list of callers says "no verdict", the last result of a dataset "No verdict", and the pass rate on Quality is "–" — follows from the answer to Q1 and SC-003
- 2026-12-29 — faults 1 and 2 measured in a browser with throwaway code, since removed: on_mount runs once per page visit although the key changes, so the panel never opens for another caller (5 of 5) and the number of callers is never read again (3 of 3)
- 2026-12-29 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-29 — agent decision Q5: a broken conversation without a judge that can block a release isn't counted as not passed; it shows as an error — follows from Q1 and FR-005
- 2026-12-29 — fresh clarify scan after Q5: nothing left to ask
- 2026-12-29 — plan created or updated
- 2026-12-29 — tasks created or updated
- 2026-12-29 — analyze pass 1 on the plan and tasks: F1 (MEDIUM) T001 selects another stored caller before New caller, so it would fail earlier than it says; F2 (MEDIUM) T002 is pushed without ci.py check; F3 (LOW) a long line in FR-006
- 2026-12-29 — agent decision Q6 (F1, F2, F3; at most MEDIUM): T001 starts with New caller, T002 also runs ci.py check, FR-006 is wrapped — the reproducer must fail for the reason it names and each push needs its check
- 2026-12-29 — analyze pass 2 at 8d37645: no findings, every requirement has a task
- 2026-12-29 — analyze passed after 2 pass(es); waiting for approval (Q7)
- 2026-12-29 — approved for implementation by marvinbuss (Q7: A, design 8d37645, with Q4 to Q6 and the visual decision): https://github.com/PerfectThymeTech/allegro/pull/529#issuecomment-8170023938 — decided by Copilot under the maintainer's standing instruction and posted from the account of marvinbuss, see principle XI; it doesn't cover merging
- 2026-12-29 — scope compared before T001: issue 527, design 8d37645 and the diff, which holds only the feature artifacts; the approval keeps the scope and adds working directions only; unchanged
- 2026-12-29 — scope compared before T001: issue 527, the answers to Q1 to Q7, the approved spec, plan and tasks and the diff with test files only; unchanged
- 2026-12-29 — reproduction {"requirement":"specs/156-try-text-caller/spec.md#FR-013","test":"code/management/tests/browser/test_callers.py::test_a_new_caller_can_be_tried_without_a_reload","revision":"snapshot:22896feb5346015cb581571556af44206218ab1b8146f5290059c87673da5a0f","expected":"A new simulated caller says that it has had no conversation yet and can be tried right after it is saved; the number of callers, transcripts, quality numbers, failed conversations, the Quality step of a draft and the agents of draft conversations say what is true.","actual":"After New caller the panel Last conversation stays on Loading and never says that the caller has had no conversation yet.","result":"fail"}
- 2026-12-29 — reproducer repeated on the unfixed code with the final test file, because the other tests in it now also check the formatted answers; the reproducer itself is unchanged
- 2026-12-29 — reproduction {"requirement":"specs/156-try-text-caller/spec.md#FR-013","test":"code/management/tests/browser/test_callers.py::test_a_new_caller_can_be_tried_without_a_reload","revision":"snapshot:c773d426f712691c2ca6e06d34d8dcc1069b444b42a1f4a6fbd476f8a43c0882","expected":"A new simulated caller says that it has had no conversation yet and can be tried right after it is saved; the number of callers, transcripts, quality numbers, failed conversations, the Quality step of a draft and the agents of draft conversations say what is true.","actual":"After New caller the panel Last conversation stays on Loading and never says that the caller has had no conversation yet.","result":"fail"}
- 2026-12-29 — scope compared before T002: issue 527, the answers and the approved design with the full diff; unchanged. Reflex puts all shared components into one module, so the moved script is a var instead of a function; no design change
- 2026-12-29 — regression {"requirement":"specs/156-try-text-caller/spec.md#FR-013","test":"code/management/tests/browser/test_callers.py::test_a_new_caller_can_be_tried_without_a_reload","revision":"snapshot:979cebd12a707e4b7d05682f65b000275982cc49e0e0411982e04679d384b696","expected":"A new simulated caller says that it has had no conversation yet and can be tried right after it is saved; the number of callers, transcripts, quality numbers, failed conversations, the Quality step of a draft and the agents of draft conversations say what is true.","actual":"A new simulated caller says that it has had no conversation yet and can be tried right after it is saved; the number of callers, transcripts, quality numbers, failed conversations, the Quality step of a draft and the agents of draft conversations say what is true.","result":"pass"}
- 2026-12-29 — T002 done: unit tests of callers, formatted text and Test Lab, browser tests of callers and formatting, and ci.py check pass. The dialog of a run has formatted answers too; Test Lab needed only the call of the moved script
- 2026-12-29 — scope compared before T003: issue 527, the answers in comments 8169521958 and 8170023938, the approved spec, plan and tasks and the diff since main; unchanged
- 2026-12-29 — T003 verified: unit tests and quality gate tests 3732 passed; browser tests of Quality, Releases, draft review and Conversations passed; ci.py check passed. One new browser test for advisory judges. components/run_view.py needed no edit because its label already shows the mark and names it on the button. test_release_card.py got one line for the step Quality. Draft conversations checked once in a browser with temporary made-up records: live names, and Agent of a draft for an agent that is not live
- 2026-12-29 — regression {"requirement":"specs/156-try-text-caller/spec.md#FR-013","test":"code/management/tests/browser/test_callers.py::test_a_new_caller_can_be_tried_without_a_reload","revision":"snapshot:197eb6e70ec811b47780b5b0a7da15946679f8e48ef3c184136b4286ae2b886e","expected":"A new simulated caller says that it has had no conversation yet and can be tried right after it is saved; the number of callers, transcripts, quality numbers, failed conversations, the Quality step of a draft and the agents of draft conversations say what is true.","actual":"A new simulated caller says that it has had no conversation yet and can be tried right after it is saved; the number of callers, transcripts, quality numbers, failed conversations, the Quality step of a draft and the agents of draft conversations say what is true.","result":"pass"}
- 2026-12-29 — scope compared on the final diff before closing implementation: issue 527, the answers Q1 to Q3 and Q7, the spec and plan approved at 8d37645 and the full diff against main at 8b22ecb match. No new obligation and no gate reopens. The merge of main brought only backend and other feature files
- 2026-12-29 — implementation complete
- 2026-12-29 — main changed the test file of the reproduction (#516). The failing run is repeated on the merged test file with the app of main, and the fix comes back in the next commit
- 2026-12-29 — reproduction {"requirement":"specs/156-try-text-caller/spec.md#FR-013","test":"code/management/tests/browser/test_callers.py::test_a_new_caller_can_be_tried_without_a_reload","revision":"snapshot:b204163c1b256c0396b956c250a8f0a590327718d84afaa3554ba937b9cc0cb1","expected":"A new simulated caller says that it has had no conversation yet and can be tried right after it is saved; the number of callers, transcripts, quality numbers, failed conversations, the Quality step of a draft and the agents of draft conversations say what is true.","actual":"After New caller the panel Last conversation stays on Loading and never says that the caller has had no conversation yet.","result":"fail"}
- 2026-12-29 — regression {"requirement":"specs/156-try-text-caller/spec.md#FR-013","test":"code/management/tests/browser/test_callers.py::test_a_new_caller_can_be_tried_without_a_reload","revision":"snapshot:f7e1a62d03d36a87895bf5734604b8bf9c2f676cf9b6d541d98aade2117ad3e5","expected":"A new simulated caller says that it has had no conversation yet and can be tried right after it is saved; the number of callers, transcripts, quality numbers, failed conversations, the Quality step of a draft and the agents of draft conversations say what is true.","actual":"A new simulated caller says that it has had no conversation yet and can be tried right after it is saved; the number of callers, transcripts, quality numbers, failed conversations, the Quality step of a draft and the agents of draft conversations say what is true.","result":"pass"}
- 2026-12-29 — scope compared again after the merge of main at 93e4211, by reading the full diff against FR-001 to FR-012 and plan steps 1 to 8. The earlier scope entry was written before that reading was done. Result: no new obligation, no gap found by reading and no gate reopens
- 2026-12-29 — paused in converge after pass 0: session time budget. The quick suite was stopped at about 22 percent because the merge of main outdated it, and ci check was stopped too. Both still have to run on this code before the pass can finish
- 2026-12-29 — resumed: converge pass 1. The maintainer asked on 2026-12-29 to run ci check and the test files of T002 and T003 once on the merged code and not the quick suite. The full suite runs in CI once he marks the pull request ready
- 2026-12-29 — regression {"requirement":"specs/156-try-text-caller/spec.md#FR-013","test":"code/management/tests/browser/test_callers.py::test_a_new_caller_can_be_tried_without_a_reload","revision":"snapshot:226a7c579a6f751db911a81f115340e07c43956158c20335bfe00a24d3fc1ab4","expected":"A new simulated caller says that it has had no conversation yet and can be tried right after it is saved; the number of callers, transcripts, quality numbers, failed conversations, the Quality step of a draft and the agents of draft conversations say what is true.","actual":"A new simulated caller says that it has had no conversation yet and can be tried right after it is saved; the number of callers, transcripts, quality numbers, failed conversations, the Quality step of a draft and the agents of draft conversations say what is true.","result":"pass"}
- 2026-12-29 — checks of converge pass 1 on 4264ece, which contains main at 0d3a1a0: ci check passed; all unit tests of the management application and integration/test_quality_gate.py, 3760 passed and 2 skipped; the browser files test_callers, test_test_console_formatting, test_quality, test_draft_review and test_release_card, 47 passed. The first start of the browser files failed before any test ran because this session had no Chromium; it was installed and the files ran once. Not run here, as the maintainer directed: the quick suite and the full suite. They run in CI once he marks the pull request ready
- 2026-12-29 — scope compared on the final diff for converge pass 1: issue 527, the answers Q1 to Q3 and Q7, the design approved at 8d37645 and the full diff against main at 0d3a1a0; unchanged, no gap and no gate reopens. One detail differs in wording only: the copies of a draft are recognized by the prefix test-copy- and not by the absence of revision-, because existing unit tests use other IDs; the behavior is the planned one. The themes of the advisory run and the Quality step were checked by the browser tests, not by hand
- 2026-12-29 — correction to the scope entry above: the browser tests cover the Quality step in both themes, but the advisory run only in the default theme. The advisory run and its dialog were therefore opened in the light and the dark theme with a temporary script outside the repository, which passed the accessibility check of the page and the dialog and the contrast check of the sections; the screenshots match the approved visual decision
