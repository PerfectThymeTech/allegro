---
feature: 642-missing-general-voice
issue: 642
awaiting: agent
clarify: in-progress
clarify_rounds: 1
plan: pending
tasks: pending
analyze: pending
analyze_passes: 0
accepted_risks: 0
approval: pending
approved_by:
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-30
---

# Gate ledger: 642-missing-general-voice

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

- 2026-12-30 — agent decision (visual): a notice above the voice cards names the missing voice, the voice used instead and what to do — it matches the notice for the voice of a language
- 2026-12-30 — reproduced before the spec: the console refuses the published version with a missing general voice, the runtime refuses the whole version too, and a new voice of a language is refused until the status is known
- 2026-12-30 — clarify round 1: 2 question(s) posted
- 2026-12-30 — scope compared on resume: the issue, the cited requirement, the design in the pull request and the diff are unchanged, and no code has changed. The answers stay within the recorded impacts
- 2026-12-30 — clarify round 1: 2 answered, 0 deferred
