---
feature: 167-simulated-caller-runs
issue: 167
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

# Gate ledger: 167-simulated-caller-runs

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

- 2026-12-27 — agent decision (visual): two cards as in the issue's images, without target choice, voice variation, cost, rating and the link to Quality — other issues own these
- 2026-12-27 — clarify round 1: 3 question(s) posted (P167-C1, spec at 3cf8536)
- 2026-12-27 — resumed: clarify round 1 answers arrived. Scope compared with issue #167, its linked authority and the diff: unchanged, only feature artifacts, no approved design yet
- 2026-12-27 — clarify round 1: 3 answered (Q1 A, Q2 A, Q3 A), 0 deferred. Decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted in https://github.com/PerfectThymeTech/allegro/pull/457#issuecomment-8125723076; not personal decisions of @marvinbuss
- 2026-12-27 — agent decision Q4 (FR-012): a conversation that broke is an error for every judge of its caller — none of them could score it, and Q2 counts errors as not passed
- 2026-12-27 — agent decision Q5 (FR-015): Latest run keeps the run before while a new one goes on — a result stays readable until there is a newer one
- 2026-12-27 — agent decision Q6 (FR-015, FR-016): the totals count the conversations that ended, cancelled ones stand beside them — a cancelled conversation says nothing about the caller
- 2026-12-27 — agent decision Q7 (out of scope): Try it on the Judges page stays with dataset conversations — the issue doesn't ask for it
- 2026-12-27 — agent decision (visual): two cards as in the images and the transcript of a failed conversation in a dialog — the reader keeps the place on the page
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — agent decision Q4 refined while planning (FR-012): it is an error only for judges that apply to callers — otherwise Correct handover, which never applies to them, would turn one broken conversation into Failed. The spec was rescanned; no question remains
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
