---
feature: 764-tool-failure-goes-on
issue: 764
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: pending
analyze_passes: 0
accepted_risks: 0
approval: pending
approved_by:
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2027-01-02
---

# Gate ledger: 764-tool-failure-goes-on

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

- 2027-01-02 — specified from issue 764. Its start condition is met, because issue 723 is merged. Issue 170, the tools that change something, is still open
- 2027-01-02 — clarify round 1: 3 questions posted as P764C1, about the time kept free for the answer, the kinds of failure that are covered, and reading after an unclear change
- 2027-01-02 — scope compared on resume: issue 764 is unchanged, the branch holds only this specification. The answers widen the covered failures to refused calls and unusable inputs and raise the size limit to 250 lines. No impact changes, the track stays standard
- 2027-01-02 — clarify round 1: 3 answered, 0 deferred. All recommendations accepted in https://github.com/PerfectThymeTech/allegro/pull/776#issuecomment-8312193895
- 2027-01-02 — agent decision Q4 (FR-004): only failed calls count towards the limit of two equal calls in one answer — the issue limits how often a failure is repeated, and a call that worked already has its result
- 2027-01-02 — clarify passed after 1 round; fresh scan found no remaining questions
- 2027-01-02 — plan done: every failed call is told to the agent, failed reads are closed beside the answer, 133 of 250 product lines counted in a trial outside the repository, and a three-way merge with pull request 757 has no conflict
- 2027-01-02 — tasks done: a regression with the real client, the fix with its tests, and the documents
