---
feature: 225-streamline-journey-setup
issue: 225
awaiting: agent
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: passed
analyze_passes: 1
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 1
converge_gap_passes: 0
review_rounds: 0
updated: 2026-12-18
---

# Gate ledger: 225-streamline-journey-setup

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

- 2026-12-18 — clarify passed after 0 rounds; fresh scan found no remaining questions. Issue #225 limits the change to journey setup and specifies failure handling, checks and exclusions. No human answers or deferrals required.
- 2026-12-18 — plan created: Compact, dedicated Foundation CI journey change. See research.md for local clean-start and failure evidence at 4855144. No deferrals.
- 2026-12-18 — tasks created: one test-first change keeps workflow, regression checks and rollback instructions together.
- 2026-12-18 — analyze passed after 1 pass; waiting for approval of design 26a71f2. T001 covers FR-001/SC-001 (locked clean journey), FR-002/SC-002 (failures and recovery), FR-003/SC-003 (unchanged checks and rollback). No findings, accepted risks or unchecked checklist items.
- 2026-12-18 — approved for implementation by @marvinbuss: [PR #284 decision](https://github.com/PerfectThymeTech/allegro/pull/284#issuecomment-7849929303) covers spec, plan and T001 at 26a71f2. Only remove Node and full preparation in e2e; retain locked execution, tests, rollback and all required checks. No merge.
- 2026-12-18 — implement session: T001 (Phase 1: Same journey from a clean checkout)
- 2026-12-18 — T001: old workflow failed the new step-count assertion (5 vs 3); after deleting only the two e2e steps, 10 targeted and all 216 static checks passed, including Windows batching and parity. Action pins, Ruff, whitespace, document links and four offline lock checks passed. Project checks accepted five successes and rejected failed, skipped, cancelled and missing results.
- 2026-12-18 — T001: clean export, offline package cache, no infrastructure or general setup: six journey cases passed, only tools and e2e environments created. Missing and malformed locks in either environment failed. A stale e2e manifest failed during offline resolution; a deliberate assertion mismatch returned 1 (one failed, five passed). Restoration passed all six; all four locks unchanged. Hosted CI and independent reviews remain required.
- 2026-12-18 — implementation complete
- 2026-12-18 — converged after 1 pass; tests green at a83f164. FR-001–003, SC-001–003, three acceptance scenarios and T001 verified; no gaps. Clean offline export: 6 journey cases passed; 10 targeted checks, Ruff, action pins, document links and unchanged locks verified.
