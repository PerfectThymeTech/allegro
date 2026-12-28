---
feature: 488-records-switch
issue: 488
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
implement: in-progress
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 488-records-switch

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

- 2026-12-28 — agent decision (visual): the runbook starts with one table of the four combinations of the two values — one look shows what each value does
- 2026-12-28 — clarify round 1: 2 question(s) posted (R488-1)
- 2026-12-28 — resumed: main merged (1c8f62e, framework 2.4.0). Scope compared with issue #488, constitution X and the published spec: unchanged, high-risk
- 2026-12-28 — correction: the published text of Q1 offered another answer in up to five words, but its record left the option out; added as Short
- 2026-12-28 — clarify round 1: 2 answered, 0 deferred. Q1: agent review before int, another person's review before other people or real callers. Q2: A. Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss (https://github.com/PerfectThymeTech/allegro/pull/489#issuecomment-8155890972). Not a personal decision of his
- 2026-12-28 — agent decision Q3 (clarify): the agent's review comes before the first of the two values — the storage value already grants access and can't be taken back
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — plan and two tasks written; the design was tried on a copy with mocked providers first (research.md, R1)
- 2026-12-28 — analyze pass 1, with an independent agent: 0 CRITICAL, 0 HIGH, 4 MEDIUM. C1: no automated test showed that only the runtime app changes; C2: T002 missed sentences in three documents that say nothing is provisioned while recording is off; C3: the deferral of the reviews wasn't in this ledger; C4: the tests of the evaluation storage would fail as soon as int has both values on
- 2026-12-28 — agent decision Q4 (C1 to C4, MEDIUM): fixed in plan, research, tasks and quickstart — each closes a gap in the proof or the documents and changes no behavior; tried on a copy with both values on in the file of int, 100 of 100 Terraform tests passed. Plan changed, so tasks and analyze were reopened and checked again
- 2026-12-28 — deferral under constitution X (disabled increment), for the approval to confirm. Why: the reviews need the finished design, and the maintainer wants to try the pages in int with made-up data. How it stays inactive: both values are off by default, no environment file sets either, and the check refuses them outside int. How to undo it: revert before the first use. Proof planned: the tests of T001. Deferred: the independent agent's review of privacy and security before either value is set in int, and the reviews by another person before other people or real callers use an environment with records. Owner: @marvinbuss. Activation issue: https://github.com/PerfectThymeTech/allegro/issues/287
- 2026-12-28 — analyze pass 2, fresh and over all files: 0 findings; 2 tasks, nothing over the size limits
- 2026-12-28 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-28 — approval asked as Q5 for the design at b645021, with the agent decisions (visual), Q3 and Q4 and the deferral of both reviews to issue 287
- 2026-12-28 — approved for implementation: Q5 A for the spec, plan and tasks at b645021, with the agent decisions (visual), Q3 and Q4 and the deferral of both reviews to issue 287 with their due dates. Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss (https://github.com/PerfectThymeTech/allegro/pull/489#issuecomment-8156698486) as principle XI allows since version 8.1.0; not a personal decision of his. It covers neither merging nor setting the values
- 2026-12-28 — scope compared with issue 488, the approval and the diff before T001: unchanged. main has nothing newer than 1c8f62e; 482 and 483 aren't merged yet
- 2026-12-28 — T001 done, tests first: 8 cases and the records plans failed before the change, 336 tests of the named files and test_cosmos_contract.py pass after it, verify_terraform.py check passes with 175 native tests and ci.py check passes. The mocked Azure IDs of evaluation.tftest.hcl, with the added role, moved to tests/apply_mocks so that both files share them. Once in scratch copies: the plan and outputs with both values missing are identical on main and here (58 objects); taking the storage back after an apply is refused with Instance cannot be destroyed; with both values on in the file of int, verify_terraform.py check and the 316 named tests pass
- 2026-12-28 — T002 done: the runbook starts with the two values and covers switching on, checking, switching off and going back. All 8 links to its headings in docs and code/infra resolve, no sentence is left that says every environment is off or that recording off means no storage, access or alert, and ci.py check passes (1528 tests). On the maintainer's request ci.py quick runs once at the end of the session and the full suite runs in CI, instead of ci.py test here
