---
feature: 491-console-account-limits
issue: 491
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
updated: 2026-12-28
---

# Gate ledger: 491-console-account-limits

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

- 2026-12-28 — agent decision (visual): no change on any page; a page over the limit is refused as at today's total limit — the issue asks only for the refusal
- 2026-12-28 — clarify round 1: 1 question(s) posted
- 2026-12-28 — resumed for the answer to P491-C1; issue 491 (text unchanged, no comments), the standing instruction in issue 176, spec, ledger and diff to main compared: scope unchanged, no code yet, answer verified against comment 8156438796 and reconciled with decisions.py
- 2026-12-28 — clarify round 1: 1 answered, 0 deferred; Q1 A (https://github.com/PerfectThymeTech/allegro/pull/493#issuecomment-8156438796), decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss, not a personal decision of the maintainer
- 2026-12-28 — agent decision Q2 (FR-010): the oldest sign-in is the one that was finished first, even if it is still in use — it is the plain meaning of the answer and needs no record of use
- 2026-12-28 — assumption about runs corrected during the rescan: they keep answers, conversations and reasons that can repeat content of a removed item; FR-009 already asks the runbook to name them
- 2026-12-28 — agent decision Q3 (FR-003, FR-004): the console forgets closed pages when the next page connects, once they had no connection for the time Reflex keeps a state and Reflex no longer has their state — no timer is needed, and work in the background can renew a state after the page was closed
- 2026-12-28 — agent decision Q4 (FR-001, FR-007): an unfinished sign-in keeps only the data of its flow and builds the sign-in client again when it is finished — measured about 16 MB instead of 100 MB for 10,000 entries, for one more request to the same sign-in service per finished sign-in
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — plan created or updated
- 2026-12-28 — tasks created or updated
- 2026-12-28 — analyze pass 1 at c6d51c6: no CRITICAL or HIGH finding, 1 MEDIUM (A1), 3 LOW (A2, A3, A4)
- 2026-12-28 — agent decision Q5 (A1, MEDIUM; A2, A3, A4, LOW): the tests also cover where a dropped sign-in leads, that open pages keep working at the limit and that a forgotten page frees a place, and the plan names the unchanged limit of 4 requests to the sign-in service — wording and test cases only
- 2026-12-28 — plan and tasks updated for Q5, no change to the design
- 2026-12-28 — analyze passed after 2 pass(es) at 03a8f76, no accepted risk; waiting for approval
- 2026-12-28 — approval requested as Q6 for the spec, plan and tasks at 03a8f76
- 2026-12-28 — approved for implementation: Q6 A for the spec, plan and tasks at 03a8f76, with the agent decisions listed there (https://github.com/PerfectThymeTech/allegro/pull/493#issuecomment-8156885522). Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss, not a personal decision of his. It stays Standard and does not cover merging
- 2026-12-28 — scope compared with issue 491 (text unchanged), the approval, 03a8f76 and the diff before T001: unchanged, no code yet, main has nothing new. The approval changes only the order: T001 starts without waiting for 483, T003 may read the runbook from the branch of 482, and ci.py quick once at the end replaces ci.py test here, because the full suite runs in CI
- 2026-12-28 — T001 done: scope unchanged against the issue, the approval and 03a8f76. The two new tests failed first because the router had no clock to set and an account had no limit of its own. Now 10,000 unfinished sign-ins are kept and the oldest one makes room, an unfinished sign-in keeps only its flow data, and the 21st finished sign-in ends the first one of the same account. The tests of both named files pass, except the one that compiles the frontend: it needs the frontend folder and runs with ci.py quick at the end. ci.py check passes.
- 2026-12-28 — T003 done before T002, as the approval allows, because pull request 483 was not on main yet: scope unchanged against the issue, the approval and 03a8f76. The section stands at the end of the runbook, next to the one for audio clips. Every container, partition, field and ID was compared with adapters/evaluation_store.py and the models, and the times with the branch of pull request 482, which merges cleanly with it. The walk on paper for a made-up archived dataset with three versions, once complete and once stopped after the first delete, ended with an empty result and an unchanged number of other documents. ci.py check passes. The full suite runs in CI, as the approval says.
- 2026-12-28 — T002 done: scope unchanged against the issue, the approval and 03a8f76. The three new tests of the new behavior failed before the change; the one for the totals already passed, since those limits don't change. The named test files pass (114 passed, 1 left out: the compile test, which writes to the checkout and runs in ci.py quick). Seven deliberate breaks of the guard are each caught by a test. ci.py check passes. The pull request 483 is still not on main.
- 2026-12-28 — main merged with 483. One conflict in DraftEventGuard.connect: the split of 483 is kept, with the check on the known pages from T002. LiveDraftGuard needs nothing. The named test files pass on the merge (159 passed).
- 2026-12-28 — implementation complete: 3 of 3 tasks, scope unchanged against issue 491, the approval, 03a8f76 and the full diff to main
