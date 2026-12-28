---
feature: 363-voice-callers
issue: 363
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: in-progress
analyze_passes: 0
accepted_risks: 0
approval: pending
approved_by:
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 363-voice-callers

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

- 2026-12-28 — agent decision (visual): the panel of #156 stays, with a Listen in switch in its header and a note about what is kept — it follows the issue's image without the message field, microphone, channel switch and players, which nobody can use here
- 2026-12-28 — clarify round 1: 3 question(s) posted (P363-C1)
- 2026-12-28 — resumed: clarify round 1 answers (https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8156439504). Scope compared: issue 363 and its links unchanged, no approved design yet, diff holds only this feature's artifacts; no obligation added or lost
- 2026-12-28 — clarify round 1 answered: Q1 A, Q2 B, Q3 A (https://github.com/PerfectThymeTech/allegro/pull/494#issuecomment-8156439504). Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss. Not a personal decision of his
- 2026-12-28 — agent decision Q4: Once interrupts at the first number after the greeting, at the latest in the third answer; Often every second answer; an answer that ends first doesn't count — makes Q1 countable and keeps once per call when no amount is named
- 2026-12-28 — agent decision Q5: a part ends after one second of silence, its times are those of the played sound, and a part cut by the end of the call isn't kept — nothing is stored after an ending, as in #156
- 2026-12-28 — agent decision Q6: a caller that is asked to wait stays silent without using a turn and decides again after 15 seconds of silence — agents often announce a lookup before they answer
- 2026-12-28 — agent decision Q7: the runtime's limit for silence shows as Ended by Allegro — Allegro says goodbye, and #156's endings stay the same
- 2026-12-28 — agent decision Q8: the caller gets the first generated voice that the live version doesn't use — a listener can tell the sides apart, and no field is added
- 2026-12-28 — clarify pass 2: fresh scan of scope, users, data, flow, limits, failures, roles, privacy and terms found nothing left to ask
- 2026-12-28 — agent decision Q9: the words with which the caller reaches its goal or gives up are spoken, then the call ends without an answer, and they aren't a turn — same as #156, and a listener hears why it ended. Spec changed, clarify reopened
- 2026-12-28 — clarify pass 3: fresh scan after Q9 found nothing left to ask
