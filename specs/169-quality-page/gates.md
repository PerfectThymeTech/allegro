---
feature: 169-quality-page
issue: 169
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
updated: 2026-12-27
---

# Gate ledger: 169-quality-page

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

- 2026-12-27 — agent decision (visual): one page with the gate banner, two source cards and the failed conversations below each other; transcripts open in a dialog as on the Simulated callers page — follows the issue's images without the parts of other issues
- 2026-12-27 — clarify round 1: 4 question(s) posted
- 2026-12-27 — resumed: clarify round 1 answers arrived. Scope compared with issue #169, its linked authority and the diff: only feature artifacts and no approved design yet. The answers move FR-023 (label of the publish button) to #465; nothing else changed in scope
- 2026-12-27 — clarify round 1: 4 answered (Q1 A, Q2 B with one change, Q3 A, Q4 A), 0 deferred. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted in https://github.com/PerfectThymeTech/allegro/pull/466#issuecomment-8128383535; not personal decisions of @marvinbuss
- 2026-12-27 — agent decision Q5 (FR-008, FR-017): while a run on someone's draft goes on, another editor learns only that another Quality run is going on — Q2 needs a reason for the refusal, and Q1 keeps everything else with the owner
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — plan created or updated
- 2026-12-27 — FR-021 named what the page shows without the evaluation setting, so clarify and the plan were opened again and checked: no approval existed yet
- 2026-12-27 — agent decision Q6 (FR-021, MEDIUM): without the evaluation setting the page says that it isn't set up here — the Datasets, Judges and Simulated callers pages do the same, and a navigation entry that depends on a setting would need a new mechanism
- 2026-12-27 — clarify passed again; fresh scan of the changed spec found no remaining questions, and the plan matches it
- 2026-12-27 — tasks created or updated
- 2026-12-27 — analyze pass 1: 9 findings. F1 (HIGH) the Conversations page would show conversations of a run on a draft to others, against Q1; F2 (HIGH) CallerRuns reads the store directly and must use the owner rule; F3 (HIGH) the check for a second run must not use the query that leaves Quality runs out; F4 (MEDIUM) the plan didn't say which host has drafts and who reads a copy; F5 (MEDIUM) the shared draft check drops the names of the problems; F6 (MEDIUM) when the copy is deleted and what a failed deletion does; F7 (LOW) the longer life of a copy has no way through the shared check; F8 (LOW) a copy could be deleted although its run was stored; F9 (LOW) wording of the 10 minutes. F1 to F3 follow from the answers Q1 and Q2, so they are fixes and no new questions
- 2026-12-27 — agent decision Q7 (F1): the Conversations page leaves out conversations of runs on drafts for everyone, the owner too; only the total still counts them — Q1 gives them to the owner alone, the record doesn't say who started the run, and the owner reads them on the Quality page
- 2026-12-27 — agent decision Q8 (F4, MEDIUM): the live app offers only the live version until it has drafts — #347 gives it none, and adding them is another change
- 2026-12-27 — agent decision Q9 (F5 and F7, MEDIUM and LOW): the shared draft check also returns the named problems and takes the life of the copy — one check stays for both pages, and Test Lab answers as before
- 2026-12-27 — agent decision Q10 (F6, F8 and F9, MEDIUM and LOW): the copy is deleted only after the run ended, a failed deletion is tried again and never breaks a cancel, and after an unclear start the copy stays until the run ends or it expires — a run never loses its copy while it goes on
- 2026-12-27 — analyze pass 1, one more finding while checking the fixes: F10 (MEDIUM) the spec and the plan said that an unreadable copy is always an error, but the runtime answers upstream_unavailable and the engine waits on it
- 2026-12-27 — agent decision Q11 (F10, MEDIUM): with an unreadable copy a conversation that hasn't started waits, a running one is an error, and the run stops if none can start — these are the rules of the engine, and a short outage doesn't make 200 errors
- 2026-12-27 — clarify passed again after the findings of analyze pass 1; fresh scan of the changed spec found no remaining questions
- 2026-12-27 — plan updated with F1 to F10
- 2026-12-27 — tasks updated: T003 also covers the Conversations page, the shared draft check and the host with drafts; still five tasks
- 2026-12-27 — analyze pass 2 at d3e10d9, merged with main at eb91d9f: no findings; 30 of 30 requirements have tasks, all fields with rules are cited, no size limit exceeded
- 2026-12-27 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-27 — approval question Q12 posted: spec, plan and tasks at d3e10d9, and deferring the security and privacy reviews to #273
- 2026-12-27 — resumed: approval answer Q12 arrived. Scope compared with issue #169, its comments, the design at d3e10d9 and the diff: unchanged, feature artifacts only. The one change asked for removes agent decision Q7
- 2026-12-27 — Q7 superseded by the reply in https://github.com/PerfectThymeTech/allegro/pull/466#issuecomment-8129183475 to the design at d3e10d9: the Conversations page stays as it is and lists conversations of runs on drafts like those of drafts in Test Lab. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss. Removed from the spec, plan, research, contract, quickstart and T003; nothing else changed. Rescan of the smaller design: no new question, every requirement still has its task
- 2026-12-27 — approval Q12 A with one change: spec, plan and tasks at d3e10d9 plus 5eccd11, which only removes Q7, approved with the other listed agent decisions; the independent security review of the copy, the permit and the owner rule and the independent privacy review of the stored conversations with drafts are deferred to #273 and stay due before the evaluation setting is switched on. It does not cover merging or switching anything on. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/466#issuecomment-8129183475 as principle XI allows since version 8.1.0; not a personal decision of his
- 2026-12-27 — the same reply asks to start on the final branch of #457 at eb657810 instead of waiting for main, and for three fixes from the last review of #457 in one commit after T001
- 2026-12-27 — final branch of #457 merged at eb657810; scope compared with the issue, the approval comment and the full diff: unchanged apart from the approved removal of Q7
- 2026-12-27 — T001: shared parts moved into run_reading, run_view of state and components; the tests of #457 are unchanged and green, 94 unit and integration tests and 9 browser tests; ci.py check green
- 2026-12-27 — three points from the last review of the callers pull request, asked for in comment 8129183475: the confirmation cancels only the run it was asked for, a message still being stored when the time ends is not_stored, and the content tests of the runtime also check its spans; the two management tests failed before the fix; 171 affected management tests, 13 runtime contract tests and ci.py check pass
- 2026-12-27 — scope check before T002: issue, plan and tasks unchanged since the approval apart from the removal of Q7 that it asked for; no new impact
- 2026-12-27 — T002 done: a permit may name a run and a copy together, a voice permit may not. The permit, exact content and refusal cases pass in both apps; they were added to test_named_revision.py, whose cases for a missing, late or different copy now also run for a permit of a run, instead of repeating that setup in test_text_endpoint.py
- 2026-12-27 — scope check before T003: issue, plan and tasks unchanged since the approval apart from the removal of Q7 that it asked for; no new impact
- 2026-12-27 — T003 done: 16 new tests in test_quality_runs.py and the six test files of the task pass, 181 tests. ci.py check passes. The doubles of the callers page got the new field of its overview.
- 2026-12-27 — scope check before T004: the issue, the approved design with Q7 removed and the diff agree, no new impact
- 2026-12-27 — T004 done: the Quality page with its state, components, registry entry, docs and tests. Passed: test_quality_runs.py, test_run_summary.py, test_caller_runs.py and test_frame_components.py, and the keyboard journey of test_quality.py in light at 1440 px and dark at 320 px. The browser tests of the callers and the frame were cut off by a time limit after 47 passes without a failure. In the check all hooks passed, but it ended early because a test file was edited while the Terraform hook ran, so T005 runs it again.
- 2026-12-27 — scope check before T005: the issue, the approved design with Q7 removed and the diff agree, no new impact
- 2026-12-27 — T005 in part: the testing guide names the tests of the page, the search of infra and workflows for the storage setting has no hits, and a complete ci.py check passes with exit code 0 before the merge of main. Open in T005: the remaining tests of quickstart.md, with test_callers.py and test_frame.py complete, which were cut off by a time limit in T004
- 2026-12-27 — main merged with #459, and 141 tests of the draft, the Quality runs and the summary pass after it
- 2026-12-27 — paused after the documentation of T005: session time budget
- 2026-12-27 — resumed: T005, asked for in https://github.com/PerfectThymeTech/allegro/pull/466#issuecomment-8130387655
- 2026-12-27 — scope check on resume: the issue, the approved design at d3e10d9 with Q7 removed and the full diff agree, no new impact. main has nothing new and doesn't hold #457 yet, so SDD gates on this pull request still find the directory of #457 beside this one
- 2026-12-27 — T005 done: ci.py check with 1959 tests passed; the management tests without a browser passed as CI runs them; test_quality.py, test_callers.py and test_frame.py passed to their end, 52 tests; the four runtime files of quickstart.md passed, 377 tests. CI had found nine lists of pages and one rule for the browser double that T004 missed; 8c3b180 fixes them. main has nothing new since b16a9d1
- 2026-12-27 — small points of the converge pass, fixed before it: tests for a result that ends with a published draft, for the tools that only the draft allows, and for showing all failed conversations
- 2026-12-27 — implementation complete
- 2026-12-27 — converge, small point fixed: while a run on a draft goes on, the banner names it as the draft and not like a published version; its test failed first and passes now
- 2026-12-27 — converge, small point fixed in docs/architecture.md: two sentences about runs and frozen copies did not know the run on a draft yet. The tests of T002 for the content of a copy are in test_named_revision.py and not in test_text_endpoint.py, because the same cases of Test Lab are there; design unchanged
