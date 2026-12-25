---
feature: 119-evaluation-foundation
issue: 119
awaiting: agent
clarify: passed
clarify_rounds: 3
plan: done
tasks: done
analyze: passed
analyze_passes: 4
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
review_rounds: 0
updated: 2026-12-26
---

# Gate ledger: 119-evaluation-foundation

This file records the human-gated loops for this feature. Agents update the
front matter with `.specify/extensions/agentic/scripts/python/gates.py`, and
the `SDD gates` CI check reads it before merge. Don't mark a gate as passed
on the human's behalf.

| Key | Meaning |
| --- | --- |
| `awaiting` | Who must act next: `human` (open questions), `agent`, or `none` |
| `clarify` | `passed` only when a fresh clarify scan finds **no** remaining questions |
| `analyze` | `passed` only when a fresh analyze pass reports **no** unresolved findings |
| `accepted_risks` | LOW/MEDIUM analyze findings that the human explicitly accepted (listed below) |
| `approval` | The human approved the plan and tasks for implementation |
| `converge` | `/speckit-converge` reported `Converged` |
| `converge_gap_passes` | Nonconverging passes since the last explicit answer to the converge gate, across sessions |
| `review_rounds` | Rounds of automated review triage on the pull request (decisions are in the PR's triage summary comments) |

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-25 — clarify round 1: Q1-Q4 decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), recommended option A each; no person answered them individually
- 2026-12-25 — clarify round 2: clean full rescan; a repeated create or archive and unique names now stated as edge cases and assumptions
- 2026-12-25 — agent decision Q5 (F1, LOW): name a test for the storage failure metric in T005 — new behavior needs a test in the same change; decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
- 2026-12-25 — agent decision Q6 (F2, LOW): add a small diagram of the storage flow in T005 — constitution III asks for one; decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
- 2026-12-25 — analyze passed after 2 pass(es) at 65bed3d5, no findings left; waiting for approval
- 2026-12-25 — Q7 answered A for 65bed3d5 by @marvinbuss: his own decision, given in the Copilot app on 2026-12-25 before any code. He saw a summary with Q1 to Q6, not the full files. Copilot posted the record: https://github.com/PerfectThymeTech/allegro/pull/335#issuecomment-8078177592
- 2026-12-25 — approval of Q7 superseded before use and all gates reopened: the approved spec said privacy: no, but every version stores the editor's name and ID and every audit record the ID, without an expiry. Scope comparison with 65bed3d5: adds the privacy impact, FR-011, the Enhanced risk level, and upgrade and rollback proof; removes nothing. No code was written
- 2026-12-25 — agent decision Q8: correct the spec to privacy: yes, keep the author's name in versions because #130 shows it, and leave the audit expiry to #273; decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685). The deferral of the privacy review is not part of it: only a person decides that
- 2026-12-25 — agent decision Q10 (F3, LOW): recovery also restores the earlier reviewed fingerprint, because the setting changes it; decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
- 2026-12-25 — clarify round 3: clean full rescan of the corrected spec; Q1 to Q4 still apply
- 2026-12-25 — proposed deferral, not yet granted: independent privacy review of the editor data, to https://github.com/PerfectThymeTech/allegro/issues/273 (owner @marvinbuss, who names an independent reviewer). Rationale: reversible pre-production increment without live data. Inactive everywhere: the setting is absent, Terraform doesn't know it and no app identity has a grant. Undo: remove the setting or revert the pull request. Planned proof: T005 (missing and invalid setting, upgrade, rollback, no environment sets it). Until the review is recorded: no switching on, no grant and no data in the deployed evaluation containers
- 2026-12-25 — analyze passed after 4 pass(es) at 73c05ebc, no findings left; waiting for approval
- 2026-12-25 — approved for implementation by @marvinbuss: Q9 answered A for 73c05ebc, his own decision in the Copilot app, posted by Copilot (https://github.com/PerfectThymeTech/allegro/pull/335#issuecomment-8078356339). Confirms Q1 to Q6, Q8 and Q10
- 2026-12-25 — deferral granted with Q9: independent privacy review of the editor's name and ID, to #273 (owner @marvinbuss, reviewer someone else), noted at https://github.com/PerfectThymeTech/allegro/issues/273#issuecomment-8078377666; rationale, inactivity, undo and planned proof as proposed above
- 2026-12-25 — scope comparison before implementation: issue 119, the design approved at 73c05ebc and the diff against main agree; only spec files changed so far, no new impact
- 2026-12-25 — implement session: T001-T005, one phase after the other, in a live session
- 2026-12-26 — gates check: it failed once before the approval commit existed, because it reads the approval from Git history; OK (phase: implement) since then
- 2026-12-26 — T001: scope unchanged against the approved design (models and their tests only). Tests, 23 passed; ruff and mypy clean
- 2026-12-26 — T002 done. Scope compared with issue #119, the plan approved at 73c05ebc and the full diff: unchanged. The new tests failed first, because the store did not exist. Check: 48 passed (store, Azure clients, formats); ruff and mypy clean.
- 2026-12-26 — T003 done. Scope compared with issue #119, the plan approved at 73c05ebc and the full diff: unchanged. A malformed ID raised a raw validation error in a test first and now gives not_found. Check: 22 passed; ruff and mypy clean.
- 2026-12-26 — T004 done. Scope compared with issue #119, the plan approved at 73c05ebc and the full diff: unchanged. The tests failed first (no read methods). Check: 33 passed; ruff and mypy clean.
- 2026-12-26 — Scope compared with issue #119, the plan approved at 73c05ebc and the full diff: unchanged. T005 result: tests seen failing first (9 management, 1 settings contract), then 240 targeted management tests and 5 settings contract tests passed; one existing test needs a compiled frontend that this worktree lacks and is left to CI. ci.py check passed except the publication hook, which fails in worktrees (#307) and runs in CI. All document links are valid and the new diagram renders; CI renders the others.
- 2026-12-26 — implementation complete: T001 to T005 done; scope compared with the issue, the approved plan and the full diff, unchanged
- 2026-12-26 — converge pass 1 started: approval verified against the recorded decision for 73c05ebc, no design drift. Constitution 9.0.0 (#334) arrived with main and keeps existing approvals valid; issue #119 is unchanged. No scope change.
