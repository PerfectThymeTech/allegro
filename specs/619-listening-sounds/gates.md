---
feature: 619-listening-sounds
issue: 619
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
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-30
---

# Gate ledger: 619-listening-sounds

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

- 2026-12-30 — reproduction with the code of today: a 0.4 second mm-hmm of Allegro while the caller speaks fails the judge, and the same sound of the caller over an answer gives a wait of 7.4 seconds on Quality where the call shows 0.5
- 2026-12-30 — design trial, discarded: one rule for both sides corrects both cases; it also showed that the first turn is missing in the response time today, and one open choice for a sound of Allegro that runs past the end of the caller
- 2026-12-30 — agent decision (visual): no visible change, existing results and numbers reused, because only the measurement changes
- 2026-12-30 — clarify round 1: 1 question(s) posted as C619-1
- 2026-12-30 — resumed with the answer to C619-1; scope compared: issue 619, FR-006 and FR-007 of spec 581, the artifacts and the diff against main; the answer stays within the recorded scope, no new impact, no reset, main has not moved
- 2026-12-30 — clarify round 1: 1 answered, 0 deferred; Q1 is A, answered by the maintainer in pull request comment 8218816242
- 2026-12-30 — clarify scan 2: every requirement, edge case and scenario read again after the answer; nothing left to ask, clarify passed
- 2026-12-30 — plan done: the existing rule gets the side as a parameter and the response time uses it; the plan says when the time to the answer of pull request 612 can differ; no constitution violation
- 2026-12-30 — tasks done: two tasks, the failing rows first and then the rule with its documents
- 2026-12-30 — analyze pass 1: every requirement and success criterion has a task, and the constitution holds; two findings in T001, found by running its rows in a discarded copy: F1 (MEDIUM), two sounds at once was listed as unchanged although it fails today when the second sound is Allegro's; F2 (LOW), the row with a short pause passes today with ordinary times
- 2026-12-30 — agent decision Q2 (F1 and F2, MEDIUM): correct both rows in T001 — a row must fail today for the reason it names, and the trial shows which times do that
- 2026-12-30 — analyze pass 2: full rescan of the spec, plan, tasks, code and constitution found nothing open; every row of T001 ran in a discarded copy, today and with the design; 2 tasks in one phase, within the size limit
- 2026-12-30 — analyze passed after 2 pass(es); waiting for approval, asked as Q3
- 2026-12-30 — approved for implementation by marvinbuss at 8ec08039 in https://github.com/PerfectThymeTech/allegro/pull/627#issuecomment-8219161889 with both agent decisions; he also asks for T001 before T002, for one more sentence in the two documents if pull request 612 merges first and conflicts, and for Project checks as pending in the converge pass
- 2026-12-30 — scope compared before T001: issue 619, FR-006 and FR-007 of spec 581, the approved design at 8ec08039 and the diff against main are unchanged; the sentence about the runtime belongs to FR-006 and adds no requirement; pull request 612 is still open
- 2026-12-30 — reproduction {"requirement":"specs/581-caller-talks-over/spec.md#FR-007","test":"code/management/tests/unit/test_run_figures.py::test_listening_sounds_are_neither_answers_nor_turns","revision":"snapshot:86f295afa26f215b5277180e0680e2751ca96ecc27dc987557d5261940749cfe","expected":"A listening sound of Allegro or of the caller, begun while the other side speaks, changes neither the result of the turn-taking judge nor the slowest answer nor the response time on Quality.","actual":"The sound of the caller over an answer adds a wait of 7400 ms to the 500 ms, and the sound of Allegro over the caller removes the wait of 1000, 5000 or 500 ms.","result":"fail"}
- 2026-12-30 — T001: 10 of the 16 new cases fail before the fix, 4 for the response time and 6 for the judge, each for the reason its row names; the 6 cases that stay as today and all 53 existing cases pass
- 2026-12-30 — regression {"requirement":"specs/581-caller-talks-over/spec.md#FR-007","test":"code/management/tests/unit/test_run_figures.py::test_listening_sounds_are_neither_answers_nor_turns","revision":"snapshot:3415e262230a1264bd5af2bcd75507c640411622f2b6ccf40a9f6231bb3176d2","expected":"A listening sound of Allegro or of the caller, begun while the other side speaks, changes neither the result of the turn-taking judge nor the slowest answer nor the response time on Quality.","actual":"A listening sound of Allegro or of the caller, begun while the other side speaks, changes neither the result of the turn-taking judge nor the slowest answer nor the response time on Quality.","result":"pass"}
- 2026-12-30 — T002: all 69 cases of the two test files pass, with the 10 that failed before; 70 more cases of the simulated voice calls pass; the quick check passes with 1720 tests, 12 skipped
- 2026-12-30 — scope compared after T002: the issue, its linked authority and the design at 8ec08039 are unchanged; the diff changes the two services, their two test files and the two documents, as planned; no stored field, runtime file or shared asset changes; main has not moved and pull request 612 is not merged
- 2026-12-30 — implementation complete
