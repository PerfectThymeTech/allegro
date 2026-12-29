---
feature: 492-caller-background-noise
issue: 492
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
updated: 2026-12-29
---

# Gate ledger: 492-caller-background-noise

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

- 2026-12-28 — clarify round 1: 3 question(s) posted (presentation C1-492)
- 2026-12-28 — resumed: clarify round 1; scope compared with issue #492, comment 8167675650 and main after #508 and #512: same outcome, interaction is now yes because Q1 adds a line of help, no other new impact
- 2026-12-28 — clarify round 1: 3 answered, 0 deferred (@marvinbuss, comment 8167675650); the reply names no presentation ID, its full sentences were used and C1-492 is the only list ever posted
- 2026-12-28 — clarify passed after 1 round; fresh scan found no remaining questions; no agent decisions in clarify
- 2026-12-28 — plan created or updated
- 2026-12-28 — tasks created or updated
- 2026-12-28 — analyze pass 1 at commit:fd7b0e6afc6776bf9e29742b29d96217cfa241c8: inventory F1 (LOW): the test for the ending by silence uses a stand-in with a scripted ending, so no planned check shows that the runtime ignores noise. The other two places that renew the runtime's clock were read: the caller's own line renews by a timer and never gets the noise, and Allegro's line only while Allegro is busy
- 2026-12-28 — agent decision Q4 (F1, LOW): T001 and the quickstart also run the existing runtime test that only written words of the caller restart the clock — it proves what the stand-in can't, without new code
- 2026-12-28 — analyze pass 2 at commit:19b7c7428c916db7905a21fa94b74415166b4105: fresh full pass, inventory empty; F1 stays fixed
- 2026-12-28 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-28 — approved for implementation: Q5 A for the spec, plan and tasks at 19b7c74, including agent decision Q4 (https://github.com/PerfectThymeTech/allegro/pull/516#issuecomment-8167990791). Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss as principle XI allows since version 8.1.0, not a personal decision of his. It doesn't cover merging. If a review objects that a person must decide, its thread is left to the maintainer
- 2026-12-28 — scope comparison before T001: issue 492, the answers Q1 to Q3 and Q5 and the design approved at 19b7c74 compared with the full diff to main; only the ledger and the questions changed since, no requirement or impact added or dropped; main has no newer commit
- 2026-12-28 — T001 done, tests first: they failed for the missing module before the code. Four management files 93 passed, backend refreshes_idle 1 passed, ci.py check passed. With the caller's parts taken from the noisy sound, 12 tests fail, so the clean times are proven
- 2026-12-28 — T001 sounds measured: step at the seam against the largest step inside is 229 to 1274 (train), 310 to 5288 (street), 885 to 2927 (office); peak at the level of a call 785, 2801 and 2367 of 32767. The murmur of the office is 5.5 dB softer than its hum and is filtered noise from 150 to 450 Hz, no speech. Nobody has listened yet; that happens in int (Q3)
- 2026-12-28 — scope comparison before T002: issue 492, all answers and the design approved at 19b7c74 compared with the full diff to main; T001 stays inside its files, no requirement or impact added or dropped
- 2026-12-29 — T002 done, tests first: the field had no description before the code. test_callers_state and the browser file test_callers 63 passed, with axe and at 320 px; ci.py check passed. A look at the form at 1280 px showed that the line pushed the field beside it down; the row is now aligned at the top and a test compares both fields
- 2026-12-29 — scope comparison after T002: issue 492, all answers and the design approved at 19b7c74 compared with the full diff to main; every changed file is in the plan, no file of runs, no new setting or dependency, no requirement or impact added or dropped
- 2026-12-29 — implementation complete
