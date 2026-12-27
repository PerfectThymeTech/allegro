---
feature: 416-publish-shown-draft
issue: 416
awaiting: agent
clarify: pending
clarify_rounds: 0
plan: pending
tasks: pending
analyze: pending
analyze_passes: 2
accepted_risks: 0
approval: pending
approved_by:
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 416-publish-shown-draft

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

- 2026-12-27 — clarify passed after 0 round(s): issue #416 settles the outcome, the ID and version, the reload, the names and the exclusions; spec 154 (edge case on a draft that ended elsewhere) settles what the page shows when the draft is gone, and spec 166 (FR-003, FR-009) the note and the refused publish. Nothing visual is new, so no question is open.
- 2026-12-27 — agent decision (visual): the message for a changed draft appears where the card already says why an action did nothing; no new element, and the sentence is announced there already.
- 2026-12-27 — agent decision Q1 (F1, MEDIUM): the contract, plan and T001 say 403 for an unknown query field and allow the two new fields for the check only; that is what the existing access check does and it stays strict.
- 2026-12-27 — agent decision Q2 (F2, LOW): T001 also covers the draft replaced between check and Publish on the page; acceptance scenario 2 had only a server test.
- 2026-12-27 — analyze pass 1: 2 findings (F1, F2), both fixed. Pass 2 at 000880ad: every requirement FR-001 to FR-005, both stories and SC-001 and SC-002 are covered by T001 to T004; plan, contract and code agree; no constitution conflict; size within limits; no findings.
- 2026-12-27 — waiting for approval (Q3) of spec, plan and tasks at 000880ad.
- 2026-12-27 — Q3: A, spec, plan and tasks at 000880ad approved in https://github.com/PerfectThymeTech/allegro/pull/452#issuecomment-8122424458: decided by Copilot under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from the account of marvinbuss as principle XI allows since version 8.1.0, not a personal decision of his. It includes the visual decision and the agent decisions Q1 and Q2, not merging or switching drafts on.
- 2026-12-27 — scope reassessed before the first code change, after merging main at e71833f: changed. Issue 416 and specs 154 and 166 are unchanged, but the approved spec and contract say that only one page uses the check request. The Overview of 173 (pull request 443) also reads it, without an ID or a version, so requiring them would break its draft summary. The design had missed this caller, although it was on main before. No code was written; clarify, plan, tasks, analyze and approval reopened.
