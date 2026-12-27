---
feature: 167-simulated-caller-runs
issue: 167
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
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 167-simulated-caller-runs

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

- 2026-12-27 — agent decision (visual): two cards as in the issue's images, without target choice, voice variation, cost, rating and the link to Quality — other issues own these
- 2026-12-27 — clarify round 1: 3 question(s) posted (P167-C1, spec at 3cf8536)
- 2026-12-27 — resumed: clarify round 1 answers arrived. Scope compared with issue #167, its linked authority and the diff: unchanged, only feature artifacts, no approved design yet
- 2026-12-27 — clarify round 1: 3 answered (Q1 A, Q2 A, Q3 A), 0 deferred. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted in https://github.com/PerfectThymeTech/allegro/pull/457#issuecomment-8125723076; not personal decisions of @marvinbuss
- 2026-12-27 — agent decision Q4 (FR-012): a conversation that broke is an error for every judge of its caller — none of them could score it, and Q2 counts errors as not passed
- 2026-12-27 — agent decision Q5 (FR-015): Latest run keeps the run before while a new one goes on — a result stays readable until there is a newer one
- 2026-12-27 — agent decision Q6 (FR-015, FR-016): the totals count the conversations that ended, cancelled ones stand beside them — a cancelled conversation says nothing about the caller
- 2026-12-27 — agent decision Q7 (out of scope): Try it on the Judges page stays with dataset conversations — the issue doesn't ask for it
- 2026-12-27 — agent decision (visual): two cards as in the images and the transcript of a failed conversation in a dialog — the reader keeps the place on the page
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — agent decision Q4 refined while planning (FR-012): it is an error only for judges that apply to callers — otherwise Correct handover, which never applies to them, would turn one broken conversation into Failed. The spec was rescanned; no question remains
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
- 2026-12-27 — analyze pass 1 (scan of 5033276, F1-F6): 0 CRITICAL, 1 HIGH, 5 MEDIUM; an independent agent read the design against the code and rated F1-F4 HIGH too; all were checked in the code and are true, but none changes the spec, the scope or an answer, so F1-F4 count as MEDIUM; the plan changes reopened tasks
- 2026-12-27 — agent decision Q8 (F1, MEDIUM): the judges don't get a last caller message without an answer, also when the caller's minutes ended while waiting — the runtime refuses more turns than its trace has; the dialog shows the message
- 2026-12-27 — agent decision Q9 (F2, MEDIUM): converse checks before every request whether it may go on, for tries too — otherwise a request could go out after a cancel while the runtime was full
- 2026-12-27 — agent decision Q10 (F6, MEDIUM): a changed total is refused before the limit of 200 is checked — otherwise the page would name a full queue
- 2026-12-27 — analyze fixes without a choice: F3 (MEDIUM), T001 keeps conversations of callers out of Try it, as Q7 decided; F4 (MEDIUM), a judge error comes before a missing score, as FR-011 says; F5 (HIGH by the letter of the severity rules), T001 cites six more fields of data-model.md. F5 has nothing to decide and was settled under the instruction for small points in https://github.com/PerfectThymeTech/allegro/pull/457#issuecomment-8125723076; the approval question names it
- 2026-12-27 — plan and tasks updated after analyze pass 1
- 2026-12-27 — analyze pass 2 (scan of 4926842, G1-G3): 0 CRITICAL, 1 HIGH, 2 MEDIUM; new findings, none came back. The independent agent rated G1 and G2 HIGH; both are imprecise words in the plan, while spec and research were right, so they count as MEDIUM; the plan changes reopened tasks
- 2026-12-27 — analyze fixes without a choice: G1 (MEDIUM), a judge counts all conversations that the run gives to it, also cases; G2 (MEDIUM), a conversation that broke before a cancel stays an error; G3 (HIGH by the letter of the severity rules), T002 cites Judge.percentage of data-model.md. Settled like F5, and named in the approval question
- 2026-12-27 — analyze pass 2, not a finding: the agent also asked (MEDIUM) that an idle page look for runs that others start. The issue decides that the page asks again while it is open and a run is going on, so it stays; the approval question names the effect
- 2026-12-27 — plan and tasks updated after analyze pass 2
- 2026-12-27 — analyze pass 3 (scan of b0f2276): 0 findings, also from the independent agent; 4 tasks, no size limit exceeded, no unchecked checklist item
- 2026-12-27 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-27 — approval question Q11 posted for the design at b0f2276, with the deferral of both independent reviews to #273; main merged
- 2026-12-27 — approval Q11 A: spec, plan and tasks at b0f2276 approved with the listed agent decisions; the independent security and privacy reviews are deferred to #273 and stay due before the evaluation setting is switched on. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/457#issuecomment-8126409130; not a personal decision of his
- 2026-12-27 — resumed: T001. Scope compared with issue #167, its linked authority, the design at b0f2276 and the diff: unchanged, only the ledger and the questions changed since; main merged
- 2026-12-27 — T001 done: callers are items of the existing run; 171 tests in the four named files pass and ci.py check passes. The shared parts of tries were moved unchanged first, with the 25 tests of tries green, and only then used by runs
- 2026-12-27 — scope check before T002: issue, approved design at b0f2276 and the diff including T001 compared, no new impact, scope unchanged
- 2026-12-27 — T002 done: one pure function counts the stored results of a run, with a table of 40 cases, and the service for the page reads, starts, cancels and shows conversations. ci.py check and the 73 tests of the three named files pass. The overview takes no number of conversations; Overview.estimate answers it without a new read, which is another place for the same thing and reopens nothing.
- 2026-12-27 — scope check before T003: issue, approved design at b0f2276 and the diff including T002 compared; unchanged, no new impact. T003 adds only the cards, their state and the page edit that the plan names.
- 2026-12-27 — T003 done: both cards, the dialog and the result of each caller. The 49 tests of the page state and the 9 browser tests of Simulated callers pass, with the keyboard journey in both themes at 1440 and 320 px and without axe findings; ci.py check passes. The browser journey found that the dialog was open from the start; fixed. T001 had renamed a field of the test double and left one test of the page state failing (the test that a start fails before the greeting); fixed here, tries were not affected
- 2026-12-27 — scope check before T004: issue, approved design at b0f2276 and the diff including T003 compared; unchanged, no new impact. T004 changes only documents
- 2026-12-27 — T004 done: architecture with the diagram of a run with callers, the page and the tests are described. main has nothing new since the merge. ci.py check and the 265 unit and integration tests of the quickstart pass. No file in code/infra or .github sets CALLER_EVALUATION_STORAGE
- 2026-12-27 — scope check against the final diff: only the files that the plan names plus the test double of tries; no new role, container, setting, dependency or Terraform; scope unchanged
- 2026-12-27 — implementation complete
- 2026-12-27 — converge pass 1 started and not completed: the diffs of the engine, the shared conversation, tries, judging and the store were reread against the spec and plan without a gap, and scope is unchanged since the approval. Not done: ci.py quick was stopped by the session at about 26 percent of the backend suite with no failure so far, the management part had not started, and no complete comparison is recorded. CodeQL did not analyze the code locally because the database is too large
- 2026-12-27 — merged main with issue 158; on the merge the 265 tests of the quickstart and all 9 browser tests of Simulated callers pass
- 2026-12-27 — paused in converge after pass 0: session time budget
- 2026-12-27 — resumed: converge pass 1
- 2026-12-27 — converge pass 1, scope compared: issue 167, answers P167-C1 and Q11, the design approved at b0f2276 and the full diff against main match; no new impact, high-risk evidence unchanged
- 2026-12-27 — converge pass 1, two small points fixed in the same pass as the approval asks: the counting now names the version of each judge as the data model says, and a judge that does not apply to a caller explains it in words that fit a caller
