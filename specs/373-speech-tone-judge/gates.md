---
feature: 373-speech-tone-judge
issue: 373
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
updated: 2026-12-29
---

# Gate ledger: 373-speech-tone-judge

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

- 2026-12-29 — agent decision (visual): keep the Judges page and add one row with a microphone icon, the line "Listens to calls · 1 to 5" and the Advisory mark; one sentence replaces the gate switch — it follows the picture of the issue and the existing components
- 2026-12-29 — clarify round 1: 2 question(s) posted
- 2026-12-29 — scope compared with issue 373, the answers and the full diff on resume: unchanged, only feature documents so far. main was merged first
- 2026-12-29 — clarify round 1 (P373-1): 2 answered, 0 deferred: Q1 A with at most three waiting calls, Q2 A (marvinbuss, https://github.com/PerfectThymeTech/allegro/pull/533#issuecomment-8172732000). Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
- 2026-12-29 — agent decision (sound): the agent's sound is sent with 16,000 samples a second, because the model takes files of at most 20 MB and 10 minutes then need 19.2 MB. The limit of the issue stays
- 2026-12-29 — clarify scan 2: nothing left to ask. The sound, its limits, the model, the review and every failure have an answer
- 2026-12-29 — plan created: runtime operation for sound, sound in memory in the console, one kind of judge
- 2026-12-29 — tasks created: 3 tasks, 3 phases
- 2026-12-29 — analyze pass 1 at commit:d32dca518f18717485d17652737871f612d63545: 0 CRITICAL, 0 HIGH, 1 MEDIUM, 3 LOW. F1 MEDIUM: no rule for a request that is under way when the 10 minutes end. F2 LOW: no task tested US3/AC3. F3 LOW: two calls could be sent at once although the runtime takes one. F4 LOW: hashing and encoding 19 MB could pause live calls
- 2026-12-29 — agent decision (F1 to F4): a request under way may finish and keeps its place, no new one is made; US3/AC3 gets a test in T002; the console sends one call at a time; the runtime hashes and encodes outside the event loop. Each closes a gap inside the approved limits and changes no requirement
