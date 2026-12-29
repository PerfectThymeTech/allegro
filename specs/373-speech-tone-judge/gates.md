---
feature: 373-speech-tone-judge
issue: 373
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
- 2026-12-29 — analyze pass 2 at commit:a70fda3e1a6e0bbb0ed4014bc830562606642a5f: F1 to F4 are resolved, no finding left. All 17 requirements, the scenarios, the edge cases, the plan and all tasks were read again
- 2026-12-29 — approval for implementation of the design at commit:a70fda3e1a6e0bbb0ed4014bc830562606642a5f, given in advance with the answers of P373-1 (https://github.com/PerfectThymeTech/allegro/pull/533#issuecomment-8172732000). Decided by Copilot, in the maintainer's local Allegro Project, under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), and not a personal decision of his. It includes the agent decisions about sound with 16,000 samples a second, a permit that is opened before the body is read, a judge that isn't part of a run without a speech model, and F1 to F4. It doesn't cover merging
- 2026-12-29 — conditions of the approval checked: 3 tasks, one kind of judge and one operation; no new setting, container, role or Azure resource; identity, own one-time permit and size are checked before the body is read; sound is never stored or logged and is dropped once the result is stored; only the agent's side is sent, apart from the instructions
- 2026-12-29 — scope compared before T001 with the issue, the answers of P373-1 and the approved design: unchanged
- 2026-12-29 — T001: the named tests pass (61). A request with 10 minutes of sound took under 2 seconds in the test, and the event loop paused at most 0.13 seconds, including the stand-in that decodes the request in the same loop. The checks found one import order, which is fixed; the client of #531 was not on main, so this feature has its own
- 2026-12-29 — scope compared before T002: the issue, the approval in comment 8172732000, the approved design and the full diff agree; no new impact, no gate reopened
- 2026-12-29 — T002 done: 225 tests of its seven test files pass and ci.py check passes; the runtime service of T001 is named services/speech_judging.py because services/listening.py is an unrelated existing file; no design change
- 2026-12-29 — scope compared before T003: issue, approved spec, plan and tasks, and the full diff agree; no new impact, no gate reopened; main has nothing newer
- 2026-12-29 — T003 done: the 55 state tests and 12 browser tests of its two files pass, the new one at 320 px in both themes and at 1280 px in the dark theme; ci.py check passes; no design change
- 2026-12-29 — scope compared after the last task: the issue, the approval in comment 8172732000, the approved design and the full diff with main and 529 merged agree. No new setting, container, role or Azure resource, one judge type, one operation, three tasks. No gate reopened
