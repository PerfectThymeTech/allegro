---
feature: 355-release-approval
issue: 355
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
updated: 2026-12-27
---

# Gate ledger: 355-release-approval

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

- 2026-12-27 — agent decision (visual): Approval section between checks and release note; approver's card in the same right column — follows the issue's image and the existing layout
- 2026-12-27 — clarify round 1: 4 question(s) posted (P355-C1)
- 2026-12-27 — resumed: answers P355-C1; scope compared with issue #355, artifacts and full diff — unchanged, high-risk evidence kept; merged main
- 2026-12-27 — clarify round 1: 4 answered, 0 deferred (P355-C1 Q1-Q4: A) — decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from @marvinbuss's account, not his personal decisions
- 2026-12-27 — agent decision Q5 (audit): an open request ended by a change gets the same record as a lost approval — Q3 treats both alike
- 2026-12-27 — agent decision Q6 (rejection): it stays visible until the owner asks again — the owner needs the reason while fixing the draft
- 2026-12-27 — agent decision Q7 (visibility): every editor sees status and reason on a colleague's draft, only approvers get actions — the issue makes the reason visible to editors
- 2026-12-27 — agent decision Q8 (setting off): open requests have no effect and new requests and decisions are refused — publishing then works as with #166
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — clarify reopened before the plan: the code of #146 and the user card showed three gaps in the spec
- 2026-12-27 — agent decision Q9 (names): notifications keep the person's name for 30 days, as #146 decided — only the draft's own record can go with the draft
- 2026-12-27 — agent decision Q10 (user card): the approver role is listed only together with the editor role — alone it has no effect
- 2026-12-27 — agent decision Q11 (live moved on): an approver can still decide — publishing needs Update draft anyway, which ends an approval, so no extra rule is needed
- 2026-12-27 — clarify passed again; fresh scan of the changed spec found no remaining questions
- 2026-12-27 — agent decision Q12 (notification address): events can also address one person and leave one out — the issue asks that the owner gets the result, which a role alone can't do
- 2026-12-27 — agent decision Q13 (Terraform): only the role name is passed, and #297 adds the setting that requires approval — every deployed console refuses it until drafts are on
- 2026-12-27 — agent decision Q14 (page opened before a decision): a save gets the existing 409 and keeps the edits — otherwise it would end an approval the owner never saw
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
