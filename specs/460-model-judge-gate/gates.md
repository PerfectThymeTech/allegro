---
feature: 460-model-judge-gate
issue: 460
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
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 460-model-judge-gate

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

- 2026-12-27 — scope: issue #460 decides it. Track standard: intent and interaction change; no security, privacy, access or data impact.
- 2026-12-27 — agent decision (visual): existing chips, the note next to Gate in the list and at the top of the judge — issue #460 asks for no new element
- 2026-12-27 — clarify passed after 0 round(s): issue #460 settles every choice. Two consequences are stated as assumptions instead of questions: the console has no action to copy a judge, so nothing is built for that criterion, and a new simulated caller starts with these judges too, as spec 140 Q4 decided.
- 2026-12-27 — plan created: lift the refusal on the server, reuse the page's question dialog and chips
- 2026-12-27 — tasks created: T001 server, T002 page
- 2026-12-27 — analyze pass 1: no findings in the design at 0fe4b5ec. FR-001 to FR-005 map to T001 and T002, the constitution check holds, and every other place that states the old rule is in a task.
- 2026-12-27 — awaiting implementation approval: Q1 in questions.md for the design at 0fe4b5ec
- 2026-12-27 — correction: the analyzed design and the approval question are at 34af059f, not 0fe4b5ec, which lacks the plan's evidence line
- 2026-12-27 — approved at 34af059f: decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from @marvinbuss's account (https://github.com/PerfectThymeTech/allegro/pull/461#issuecomment-8126262482), as principle XI allows since version 8.1.0; not a personal decision of @marvinbuss. It confirms the listed agent decisions.
- 2026-12-27 — resumed: scope compared with issue #460 (unchanged), the approved design at 34af059f (unchanged) and the diff (feature documents only). main merged before the first code change. #457 asks each judge whether it can block and assumes nothing about its kind, so both changes fit; its files stay untouched.
- 2026-12-27 — T001: scope compared before the start and unchanged (issue #460, the approved design at 34af059f, the diff, and #457, which reads the gate from the judge and assumes nothing about its kind). The changed integration test first failed with EvaluationRefused invalid (gate, unchecked). After the change 115 tests of the two files pass, and ci.py check passes (1959 passed, 9 skipped)
- 2026-12-27 — T002: scope compared before the start and unchanged. The journey and the corrected test first failed on the old text and the disabled switch. The check of the open dialog then found that the shared red button has a contrast of 3.7:1, so this dialog uses the normal accent, because nothing is lost here. A screenshot at 320 px showed the judge's name squeezed to one letter per line (239 px high), so the card can now move its chips below the name. Neither changes the approved design. After the change the 7 browser tests of the page pass, the callers page, which shares the dialog, passes, and ci.py check passes (1959 passed, 9 skipped)
- 2026-12-27 — old rule: one search of the code, documents and help texts corrected docs/architecture.md, docs/management-frontend.md, the explanation under the switch and the text of the New judge dialog, which said that a new judge never blocks a release
- 2026-12-27 — implementation complete
- 2026-12-27 — converge pass 1: ci.py quick on 09024560 failed 1 of 1795 tests, test_pages_and_components_contain_no_literal_colour, because T002 wrote the colour of the shared confirm button in a dictionary. Fixed in the same pass, as the approval comment allows for small points: the button takes the colour as a keyword again. The guard is unchanged and passes. The scope and the design are unchanged
