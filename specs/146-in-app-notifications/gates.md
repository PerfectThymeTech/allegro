---
feature: 146-in-app-notifications
issue: 146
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
updated: 2026-12-27
---

# Gate ledger: 146-in-app-notifications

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

## Enhanced review decision — proposed

**Constitution X:** granted with the [approval](https://github.com/PerfectThymeTech/allegro/pull/420#issuecomment-8109926497),
decided by Copilot under the standing instruction and posted from @marvinbuss's
account, not his personal decision. It follows [P146-C1 Q3 A](https://github.com/PerfectThymeTech/allegro/pull/420#issuecomment-8109597664).

- **Rationale:** the change is a reversible increment that no environment uses.
- **Why it is inactive everywhere:** it needs the Console v2 and the setting
  `CALLER_NOTIFICATION_STORAGE`. No environment sets it, and the Terraform value
  `data_store.notifications_enabled` is `false` by default. So there is no
  container, access, request, bell or stored event.
- **How to undo it:** revert the change. No data exists before #297.
- **Deferred reviews:** security (roles, reading state for each person, the
  changing request, access to the container) and data and privacy (colleagues'
  names for 30 days plus the backup period, and what a person has read).
- **Owner and activation issue:** @marvinbuss, who names other people as
  reviewers, in [#297](https://github.com/PerfectThymeTech/allegro/issues/297),
  before v2 or notifications are switched on in any environment. The
  approval says that the owner adds the entry there, with the check against a real
  Cosmos DB account.
- **Planned proof before merge (not deferred):** tests with the setting absent and
  invalid, in the older console and after switching off again, and Terraform tests
  that show no change with the value absent. Pull request reviews are not deferred.

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-27 — agent decision (visual): bell after Help with the existing popover, list row and icon tile — the issue names these parts and shows only the bell
- 2026-12-27 — clarify round 1: 3 question(s) posted (P146-C1)
- 2026-12-27 — clarify round 1: 3 answered, 0 deferred — decided by Copilot under @marvinbuss's standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not his personal decisions: https://github.com/PerfectThymeTech/allegro/pull/420#issuecomment-8109597664
- 2026-12-27 — scope compared on resume: issue unchanged; the answers narrow access (no new page for testers) and page-change reads; impacts unchanged, still high-risk
- 2026-12-27 — agent decision Q4: someone with both roles lands on Releases — it is the richer page they may already open
- 2026-12-27 — agent decision Q5: a notification stays after its revision was replaced — it reports what happened, and Releases shows earlier revisions
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
- 2026-12-27 — analyze pass 1: 6 findings, all MEDIUM or LOW — spec claimed that other links ask about unsaved work (they don't); plan left out publishes with an access token for a false reason (such a token needs a delegated scope, so it is a person's) and against P146-C1 Q2; the unsaved-work edge case had no test; T005 was labeled US2; the database query is only tested with a stand-in; the event's target page wasn't a stored field
- 2026-12-27 — spec corrected, gates reopened from clarify; no approval existed
- 2026-12-27 — agent decision Q6: opening a row with unsaved work does what the sidebar links do, without a question of its own — no v2 link asks today, and a new question is outside this issue
- 2026-12-27 — agent decision Q7: publishes with an access token, or without a display name, send 'Published by a colleague' — follows P146-C1 Q2 without changing the sign-in code
- 2026-12-27 — clarify rescan after the correction: no remaining questions
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
- 2026-12-27 — agent decision Q8 (plan): Mark all read covers the unread rows on the screen — one that arrives unseen in that moment stays new
- 2026-12-27 — agent decision Q9 (plan): Releases loads at most ten pages to find a linked revision, otherwise it says so and shows live — an old link can't load the whole history
- 2026-12-27 — agent decision Q10 (plan): one Terraform value adds container, access and setting together — they can't differ
- 2026-12-27 — agent decision Q11 (plan): a notification that can't be stored isn't retried — publishing comes first, and Releases still shows the revision
- 2026-12-27 — analyze passed after 2 pass(es) on 2d70017: no findings; 15 of 15 requirements and 4 of 4 success criteria have tasks, 6 tasks in 3 phases; waiting for approval
- 2026-12-27 — approval question Q12 posted, with the proposed Constitution X deferral to #297
- 2026-12-27 — approval of Q12 on 2d70017, with agent decisions Q4 to Q11 and the review deferral to #297: decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685) and posted from the account of marvinbuss (https://github.com/PerfectThymeTech/allegro/pull/420#issuecomment-8109926497), not a personal decision of his; merging and switching on are not covered
- 2026-12-27 — scope compared on resume: issue, approved design at 2d70017 and artifacts unchanged, no code yet; the approval sets the task checks to ci.py quick, changed tests and the page's browser tests, CI runs the rest
- 2026-12-27 — scope comparison before T001: issue 146, the approved design at 2d70017 and the diff have the same scope; no obligation is lost or new; main is merged at 5f1986f
- 2026-12-27 — T001 done: the new tests failed first because the modules were missing. Now 46 unit and contract tests, the seven extended files and the hooks of ci.py check pass, and send returns before the store is asked. test_local_mode_keeps_the_existing_shell needs a prepared Reflex workspace and is left to ci.py quick
- 2026-12-27 — T002 done: scope compared with the issue, the approved design at 2d70017 and the diff, unchanged. One shared function builds the event for the browser publish and the draft publish. 240 tests of the publish paths pass, with a store that works, fails, hangs and is switched off, and the checks pass.
- 2026-12-27 — T003 done: scope compared with the issue, the approved design at 2d70017 and the diff, unchanged. The new state and frame tests failed first; now 94 pass with the checks. The browser tests of the shell, the frame and the command palette passed before one last style rule, which shortens the page name at 320 px; T006 runs the shell tests again with it.
- 2026-12-27 — T004 done: scope compared with the issue, the approved design at 2d70017 and the diff, unchanged. The 11 state tests failed first and pass now, with the checks and the browser tests of Releases and the shell. A linked revision that isn't in the list is named in a notice, and the live one is selected.
- 2026-12-27 — T005 done: scope compared with the issue, the approved design at 2d70017 and the diff, unchanged. The Terraform and settings tests failed first. Now all 17 tests of the data store module and 87 of the application environment pass with mock providers, and 128 tools tests pass. Absent and false give the same containers, role assignments and settings as before. No environment file sets the value, and nothing was run against Azure.
- 2026-12-27 — T006 done: scope compared with the issue, the approved design at 2d70017 and the diff, unchanged. The keyboard journey passes in both themes, with the browser tests of the shell and the frame. It found that the page name at 320 px was cut to one letter, so the bell now takes less room in the narrow header. The axe and contrast checks cover the bell and the panel; axe on the whole page also names four older frame links and buttons, which this work leaves alone.
