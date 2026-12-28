---
feature: 486-console-protections
issue: 486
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

# Gate ledger: 486-console-protections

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

- 2026-12-28 — agent decision (visual): a plain link in the place of the image, with the look of the other links in a reply — the issue asks for a link like every other one
- 2026-12-28 — clarify round 1: 1 question(s) posted
- 2026-12-28 — clarify round 1: 1 answered, 0 deferred (decided by Copilot under the standing instruction, not a personal decision of the maintainer)
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — plan created or updated
- 2026-12-28 — tasks created or updated
- 2026-12-28 — analysis started
- 2026-12-28 — analyze pass 1 at 11481c5: no CRITICAL or HIGH finding, 3 LOW (E1, F1, F2)
- 2026-12-28 — agent decision Q2 (E1, LOW): the refusal before the start and a long address at 320 px are checked inside the planned tests — same proof without more tests
- 2026-12-28 — agent decision Q3 (F1, F2, LOW): T001 says that two startup tests change only their way into the app, and the quickstart names ci.py test — wording only
- 2026-12-28 — analyze passed after 2 pass(es) at 258e68d, no accepted risk; waiting for approval
- 2026-12-28 — approval question Q4 posted
- 2026-12-28 — approved for implementation: Q4 A for the spec, plan and tasks at 258e68d, with the agent decisions listed there (https://github.com/PerfectThymeTech/allegro/pull/487#issuecomment-8147073689). Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss, not a personal decision of his. It does not cover merging
- 2026-12-28 — scope compared with issue 486, the approval and the diff before T001: unchanged, no code yet. main at 05c76e1 is merged and only removes CI tooling
- 2026-12-28 — T001 done: scope unchanged against the issue, the approval and 258e68d. Both new tests failed first for the missing headers. The page, API, file and redirect rows run in local mode, the error row is the refusal of the live app before its start. The three named test files pass except test_local_mode_keeps_the_existing_shell, which needs the prepared frontend folder, fails the same way without this change and passes when the compile step is skipped; ci.py quick at the end covers it. ci.py check passes. The image check runs in CI.
- 2026-12-28 — T002 done: scope unchanged against the issue, the approval and 258e68d. Eight new or changed cases failed first, because images still arrived and showed as images; links with their own text already behaved as wanted. The browser test covers both consoles with one table and also sees that nothing is requested and nothing is wider than the page at 320 px. The three named test files pass with 143 tests, and ci.py check passes after ruff formatted one test file.
- 2026-12-28 — T003 done: scope unchanged against the issue, the approval and 258e68d. The new test failed first, because Reflex logged the text of the browser for both ways of reporting; the same test sees that text when the handler is taken out. The test enters the registration context of its own app, as live mode does, because Reflex looks up the handler there. The two named test files pass with 47 tests and ci.py check passes. In place of ci.py test the approval asks for ci.py quick once at the end; the full suite and the image test run in CI.
