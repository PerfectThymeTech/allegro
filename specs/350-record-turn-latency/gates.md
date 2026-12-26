---
feature: 350-record-turn-latency
issue: 350
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 1
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-26
---

# Gate ledger: 350-record-turn-latency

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

- 2026-12-26 — clarify round 1: 3 question(s) posted
- 2026-12-26 — resumed: answers to clarify round 1. Scope compared: issue 350, its linked issues and the design are unchanged; the answers and the plan guidance stay inside the issue. High-risk evidence stays
- 2026-12-26 — spec changed by the answers to clarify round 1 (P350-C1); plan and later gates stay pending
- 2026-12-26 — clarify Q1 to Q3: A. Copilot decided them under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted them [from the account of @marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/410#issuecomment-8105378543); they aren't his personal decisions
- 2026-12-26 — clarify round 1: 3 answered, 0 deferred
- 2026-12-26 — agent decision Q4 (FR-010): in a text conversation from before this change, only the turns after it count — the issue leaves out older times, and those turns were never stored
- 2026-12-26 — agent decision Q5 (FR-005): the summary takes at most 1 KiB of the room for single events — the fixed part of a record can already fill its own reserve, and the 32 KiB limit must hold
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan created. High-risk track (records keep waiting times; an older runtime can't read a record with timing). The deferral of the privacy design review to #287 is only proposed; it needs an explicit decision at approval
- 2026-12-26 — tasks created: 8 tasks in 4 phases
- 2026-12-26 — plan and tasks completed before analysis: threat, failure and cost table (Principle X), exact data model fields cited in the tasks, edge cases of mixed conversations, truncated records and side-by-side replicas
- 2026-12-26 — analyze pass 1 at 87c6a9b: no findings; 12 of 12 requirements, 5 of 5 success criteria and 6 of 6 constrained fields have tasks; 8 tasks in 4 phases, no size limit exceeded
- 2026-12-26 — analyze passed after 1 pass(es); waiting for approval (Q6)
- 2026-12-26 — proposed deferral (Constitution X), effective only with the approval: the independent privacy design review of waiting times in conversation records moves to https://github.com/PerfectThymeTech/allegro/issues/287, before recording is first switched on. Rationale: recording is off in every environment, so nothing is collected, stored or returned. Planned proof: T003, T004 and T008 show no write and unchanged 503 answers while recording is absent, off or misconfigured, also after upgrade and rollback, and that no environment file switches recording on. Owners: the independent privacy owner reviews; the owner of the activation decision in #287 tracks it. Undo: revert the pull request. Not covered: the reviews of this pull request. #287 doesn't mention this review yet
- 2026-12-26 — Q6 answered A at https://github.com/PerfectThymeTech/allegro/pull/410#issuecomment-8106154374: spec, plan and tasks at 87c6a9b are approved for implementation, including agent decisions Q4 and Q5. Decided by Copilot under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685 and posted from the account of marvinbuss, as principle XI allows since version 8.1.0. Not a personal decision of marvinbuss. Merging and switching recording on are not covered
- 2026-12-26 — deferral accepted with the same approval and decided the same way: the independent privacy design review moves to https://github.com/PerfectThymeTech/allegro/issues/287 and must be done before recording is first switched on. The approver adds the entry there
- 2026-12-26 — check of the tasks changed by the approval comment: after each task the quick mode of ci.py and the changed test files; the complete test run happens in CI on the finished work. The same comment asks for as many tasks as the session allows, so the limit of one phase for each session does not apply
- 2026-12-26 — scope compared before T001: issue 350, the approved design at 87c6a9b, the branch and main at fee27db agree; no application code changed yet; scope unchanged
- 2026-12-26 — implement session: T001 to T008, as many as the time allows
- 2026-12-26 — T001: 13 histogram tests pass; the module was missing before; the largest error is 9.41 percent and both kinds full take 874 bytes
- 2026-12-26 — T001 was committed as c70d8d6 with the generic message of the push tool; pushed history stays as it is
- 2026-12-26 — T002: the changed test files pass; the largest record with both kinds full stays within 32 KiB; an old document keeps its exact form
- 2026-12-26 — T003 done: completed turns are counted in the turn timing and travel with the existing record writes; the named check passes with 239 tests, ruff and mypy are clean; tests failed first because nothing was counted
- 2026-12-26 — T004 done: contract 1.1.0 published, record and list return latency only for the preference turn-latency; four cases failed first because the values and the new contract were missing; named check passed with 71 tests, lint, format and types clean
- 2026-12-26 — T005 done: buckets and totals return p50, p95 and p99 on request; two cases failed first because totals had no latency; named checks passed with 77 tests, and the seven-day read passed its existing limits with timing in all 16,800 records
- 2026-12-26 — T006 done: the console record client asks for latency on every read and checks it strictly; against the unchanged client two cases failed, for the missing header and the unknown field; named check passed with 156 tests, lint, format and types clean
- 2026-12-26 — T007 done: docs/conversation-endpoints.md describes the header, the values, which turns count, the accuracy, the release order and going back. verify_docs.py passed with 589 documents and 134 rendered diagrams
- 2026-12-26 — T008 done: ci.py check passed on the finished code, with 1,939 tools tests; ci.py quick passed on the T006 commit, with 1,691 backend tests and the management quick tests; the inactivity and feature tests passed with 384, the voice endpoint tests with 287 and the console record client tests with 100
- 2026-12-26 — T008 inactivity: records_enabled is false in the int environment and no other file in code/infra/environments sets it; with recording off or misconfigured no store call happens
- 2026-12-26 — T008 not run here: the whole ci.py test. The approval in PR comment 8106154374 lets ci.py quick and the changed test files count as the check of the tasks and leaves the whole run to CI on the finished work
- 2026-12-26 — implementation complete: T001 to T008
- 2026-12-26 — converge pass 1 started; scope compared again with issue 350, the approved design at 87c6a9b and the whole diff: unchanged, all approved evidence kept
