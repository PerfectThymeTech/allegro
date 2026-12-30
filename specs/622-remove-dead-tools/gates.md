---
feature: 622-remove-dead-tools
issue: 622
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
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-30
---

# Gate ledger: 622-remove-dead-tools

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

- 2026-12-30 — agent decision (visual): no visual and no diagram — text is only deleted and one list step becomes shorter
- 2026-12-30 — clarify round 1: 4 question(s) posted
- 2026-12-30 — scope reassessed on resume: issue, approved history, artifacts and diff agree; main moved by one commit that touches two guides we also change, without a conflict
- 2026-12-30 — clarify round 1: 4 answered, 0 deferred, all as recommended, by marvinbuss in https://github.com/PerfectThymeTech/allegro/pull/636#issuecomment-8228192841
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — plan created or updated
- 2026-12-30 — measured which behavior only the removed tests protect: only the recording that goes too, plus one untested branch that gets a new test
- 2026-12-30 — tasks created or updated
- 2026-12-30 — analyze pass 1: 3 findings, none HIGH or CRITICAL; the plan steps were rehearsed in a scratch copy
- 2026-12-30 — agent decision Q5 (F1, MEDIUM): the note goes through the escaping that the docs check already has, with a test — a link in a spec is free text and could otherwise act as a log command in Actions
- 2026-12-30 — agent decision Q6 (F2, LOW): the note stays within two formatted lines or is left out, and its event is called spec_link_gone — this is the limit from the answer to Q1
- 2026-12-30 — agent decision Q7 (F3, LOW): the sentence about the earlier profiles below goes, too — the profiles it means are deleted
- 2026-12-30 — agent decision Q5 superseded before any approval: finding F1 was wrong, because the Markdown parser already encodes brackets in links; the planned escaping and its test are out again, and the data model names the encoding
- 2026-12-30 — plan created or updated
- 2026-12-30 — tasks created or updated
- 2026-12-30 — analyze pass 2 at a89b5bb3: no findings; the corrected docs check was rehearsed with eight link cases and gave the six expected notes
- 2026-12-30 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-30 — approval question Q8 posted for the design at a89b5bb3; it lists the current agent decisions and names the deletion of the shared workflow file
- 2026-12-30 — approved for implementation by marvinbuss at 4be01ec3, with the agent decisions of Q8 and the deletion of the release workflow, in https://github.com/PerfectThymeTech/allegro/pull/636#issuecomment-8228715806
- 2026-12-30 — scope reassessed on resume: issue, approved design and artifacts agree, no code changed yet; main moved by 628, 608 and 635, without a conflict and without a new use of the removed names
- 2026-12-30 — T001 done, scope unchanged: the two new cases failed before the change and pass now; the quick check passes, the docs check renders all 171 diagrams and prints no note
- 2026-12-30 — T002 done. Scope comparison: issue, approved design and diff agree, nothing added. The new rollback test failed before the guide changed, because step 2 had no pull line, and passes now. The quick check passes with 1867 tests, and the link part of the docs check prints the five expected notes for spec 113. The diagrams are unchanged, so the full docs check with all diagrams runs once at the end, in T006.
- 2026-12-30 — T003 done, after merging main as the approval asked. Scope comparison: issue, approved design and diff agree, nothing added. The new test for the listed reason passed on the old code, failed when the condition in serving_detail was forced to true, and passes after the removal. No other remaining test changed. The quick check passes with 1776 tests and the link part of the docs check is unchanged.
- 2026-12-30 — T004 done. Scope comparison: issue, approved design and diff agree, nothing added. The configuration persistence tests pass with 64, the quick check passes with 1758 tests, and the link part of the docs check prints the expected sixth note, for the release workflow in spec 192.
- 2026-12-30 — T005 done. Scope comparison: issue, approved design and diff agree, nothing added. In the two acceptance records only links became plain text. The quick check passes with 1629 tests, the link part of the docs check prints the six expected notes, and the search for the old names finds only four files in docs/acceptance.
- 2026-12-30 — T006 done. Quickstart steps 1 to 5: the names are left only in specs and four old acceptance records. 26 files changed with 109 lines added and 6711 removed. The files that must not change have no difference. The full docs check passed with all diagrams and exactly six notes, for specs 113 and 192. Roll back reads complete, and both images that int uses now were pulled with an empty Docker configuration.
- 2026-12-30 — implementation complete
- 2026-12-30 — Scope compared before pass 1: the issue, the answers, the approved design and the full diff agree. main has not moved since the merge before T003, so a second merge had nothing to bring in. Nothing was added to the scope.
