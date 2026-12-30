---
feature: 632-stale-queue-runs
issue: 632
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
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-30
---

# Gate ledger: 632-stale-queue-runs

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

- 2026-12-30 — scope compared with the issue, its comment and spec 226: new behavior that changes an approved rule, permissions and security, so nothing is called a repair
- 2026-12-30 — clarify round 1: 3 question(s) posted
- 2026-12-30 — resumed with the answers to round 1; issue, linked rule, artifacts and diff compared: the scope is unchanged and the answers stay inside it
- 2026-12-30 — clarify round 1: 3 answered, 0 deferred
- 2026-12-30 — agent decision Q4: stopped means that an old run holds no runner; no forced second request — on 30 December the runners were free within seconds and only the last short job still waited
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — plan done: a separate workflow from main, no forced second request; constitution checked before and after the design
- 2026-12-30 — tasks done: 4 tasks, the failing tests come first
- 2026-12-30 — independent design review before the analyze pass: four findings; workflow ID, empty fields and more test cases added to the design, the limit of 100 runs kept with a reason
- 2026-12-30 — agent decision Q5 (LOW): read only the 100 newest queue runs — more than a whole busy day, and each new run looks again
- 2026-12-30 — analyze passed after 1 pass(es); waiting for approval
- 2026-12-30 — resumed with the approval; issue, its comments, linked rule, approved design and diff compared: nothing changed since the approval question
- 2026-12-30 — Q6: approved for implementation by marvinbuss, also as owner of the pipeline and its security: https://github.com/PerfectThymeTech/allegro/pull/637#issuecomment-8229317784
- 2026-12-30 — marvinbuss confirmed that no forced second request is needed, and asked converge to record Project checks as pending with its run instead of waiting for it
- 2026-12-30 — T001: the 8 new tests fail because the workflow file for the cleanup does not exist, as expected; the 125 older tests of the file pass
- 2026-12-30 — T002: by mistake the workflow file was already pushed with the commit of T001; the failing tests were seen before the file existed
- 2026-12-30 — T002: one test listed a run that the renamed workflow may rightly stop, so its workflow ID was corrected; then all 133 tests of the file and the quick check passed
- 2026-12-30 — T002: each of 18 single changes to the conditions, errors and rights of the workflow makes a test fail; with the real list of queue runs and a stand-in for GitHub, the step chose exactly the two older runs of pull request 630 and not the two newer ones
- 2026-12-30 — T003: the new test failed while the ruleset still said 60 and passes with 180. The documentation check passes. Of 652 harness tests 648 pass, 2 are skipped and 2 cannot run here, because they need the dependency review action and PSScriptAnalyzer that only the CI job installs.
- 2026-12-30 — T004: the three guides are corrected. The documentation check passes, and no text in the guides says any more that nothing starts the test of the failure handling on Windows. The quick check passes with 1950 tests and 12 skipped.
- 2026-12-30 — scope compared after the last task: the issue, the approved design and the full diff agree. The diff holds the new workflow, its tests, the ruleset value, the guides and this directory. Track and evidence stay unchanged, and spec 226 is untouched.
- 2026-12-30 — implementation complete
