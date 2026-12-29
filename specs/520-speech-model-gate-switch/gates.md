---
feature: 520-speech-model-gate-switch
issue: 520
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
updated: 2026-12-29
---

# Gate ledger: 520-speech-model-gate-switch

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

- 2026-12-28 — agent decision (visual): no new visuals and no diagram: two optional values, no page or flow changes
- 2026-12-28 — clarify round 1: 3 question(s) posted
- 2026-12-28 — clarify round 1: 3 answered, 0 deferred (all A, @marvinbuss, https://github.com/PerfectThymeTech/allegro/pull/522#issuecomment-8167718406)
- 2026-12-28 — agent decision Q4 (FR-007): the checks refuse the gate also with the older console — it has no drafts, so it would refuse to start after the deployment
- 2026-12-28 — scope compared on resume: issue, spec and diff to main match; the answers settle FR-005, FR-007 and FR-008 and add no impact
- 2026-12-28 — clarify scan 2: nothing left to ask
- 2026-12-28 — plan created or updated
- 2026-12-28 — tasks created or updated
- 2026-12-28 — plan updated before analysis: names the two deferred reviews and their owner; tasks updated: full field names and two more documents
- 2026-12-28 — analyze pass 1: 3 findings. I1 HIGH, no choice in it: the plan must name exactly the missing condition of the gate, as FR-007 and the answer to Q2 say (https://github.com/PerfectThymeTech/allegro/pull/522#issuecomment-8167718406), so each condition gets its own validation
- 2026-12-28 — agent decision Q5 (U1, LOW): the contract also names the refusal of a gate value other than true or false — the file check refuses it for every other switch
- 2026-12-28 — agent decision Q6 (C1, LOW): T001 cites docs/development-setup.md for the Terraform check — docs/testing.md doesn't name that command
- 2026-12-28 — plan and tasks updated with the fixes of pass 1
- 2026-12-28 — agent decision Q7 (I2, LOW): the rollout and the documents of T001 also name the platform review before the model is switched on — the plan makes it due, and the operator reads the runbook
- 2026-12-28 — analyze pass 2: 1 finding, fixed; plan and tasks updated
- 2026-12-28 — analyze pass 3: no findings, on design revision 6acfb49; 2 tasks, no size limit exceeded
- 2026-12-28 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-28 — approval requested for design revision 6acfb49 (Q8), with the deferral of a security and a platform review to #273
- 2026-12-28 — approved for implementation: Q8 A for the spec, plan and tasks at 6acfb49, with the agent decisions Q4 to Q7, the visual decision and the fix of I1. Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/522#issuecomment-8168028438 as principle XI allows since version 8.1.0; not a personal decision of his. It doesn't cover merging
- 2026-12-28 — deferral granted with the approval: the security review of the gate in the real console and the platform review of the deployment move to https://github.com/PerfectThymeTech/allegro/issues/273, owner marvinbuss, who names the reviewers. They are due before the gate and before the model is selected. For int with one person and made-up data an independent review agent may do them (decided in issue 514, constitution change in issue 524); a person still reviews before anybody else gets access. Reason: no environment gets a value here, and taking the lines out undoes each. Proof: the tests without the values in T001 and T002
- 2026-12-28 — scope compared before T001: issue 520 without new comments, the design at 6acfb49, the constitution and the diff to main, which holds only this feature directory. Unchanged; main had nothing new to merge
- 2026-12-28 — T001 done: its tests failed before the change for the missing value, setting, status entry and deletion, and pass after it (tools 419, backend, console status 37). verify_terraform passed with 205 mocked tests and ci.py check passed. No environment file changed. One test more than planned covers the way from the setting to the status in test_live_composition.py
- 2026-12-28 — scope before T002: compared the issue, the answers Q1 to Q8, the approved spec, plan and tasks at 6acfb49 and the full diff with T001. Scope and impacts are unchanged
- 2026-12-29 — T002 done: the new tests failed first for the missing behavior and pass now; the four tools test files 426 passed, console settings and draft tests 130 passed, verify_terraform check passed with 210 native tests, ci.py check passed with 1582 tests, no file below code/infra/environments changed
- 2026-12-29 — scope at the end: compared the issue, the answers Q1 to Q8, the approved design at 6acfb49 and the full diff to main. Scope and impacts are unchanged
- 2026-12-29 — implementation complete
- 2026-12-29 — converge pass 1 found one small point and fixed it in the same pass as asked in the approval: the runbook now also names the default prompts command for the gate
