---
feature: 670-replay-end-test-wait
issue: 670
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
updated: 2026-12-31
---

# Gate ledger: 670-replay-end-test-wait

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

- 2026-12-31 — agent decision (visual): no visual change and no diagram, because only tests change
- 2026-12-31 — trial in a scratch copy, nothing committed: with the confirmation held back, the three variants of the keyboard test and the voice test failed on the focus check. With a wait for the page to close the connection of the replay, these four and a trial of the early return passed once with all 4 CPUs busy
- 2026-12-31 — clarify round 1: 1 question(s) posted
- 2026-12-31 — clarify round 1: 1 answered, 0 deferred, in https://github.com/PerfectThymeTech/allegro/pull/671#issuecomment-8248065283. Q1 adds the voice test with three rounds, and allows 10 rounds for the keyboard test if the time gets short
- 2026-12-31 — agent decision Q2 (LOW): the new test runs in the same rounds as the keyboard test, so 10 rounds can be enough for it too. It takes about two seconds
- 2026-12-31 — scope compared on resume: the issue is unchanged, the only change is the voice test that Q1 adds, still tests only. No impact changes
- 2026-12-31 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-31 — trial of the planned design in a scratch copy, nothing committed: with the confirmation held back and two endless loops per CPU, the three variants of the keyboard test, the new test and the voice test passed once in 4 minutes
- 2026-12-31 — analyze pass 1 of the design at f76a0751: 2 findings, F1 and F2, both settled as agent decisions
- 2026-12-31 — agent decision Q3 (F1, MEDIUM): prove the upper limit by dropping the message once — if it is only not sent on, the page closes the connection itself after 10 seconds and the wait would pass
- 2026-12-31 — agent decision Q4 (F2, MEDIUM): both tests release the confirmation right after Replay finished — holding it during the comparison checks could fail on a very slow machine after 10 seconds
- 2026-12-31 — analyze passed after 2 pass(es), clean at ee43bdb6; waiting for approval, asked as Q5
- 2026-12-31 — approved for implementation by marvinbuss at ee43bdb6, with the agent decisions Q2 to Q4: https://github.com/PerfectThymeTech/allegro/pull/671#issuecomment-8253145315
- 2026-12-31 — marvinbuss asked for 10 rounds of the keyboard test from the start, because the held confirmation is the proof; SC-002 allows 10. Also: record Project checks as pending with the number of its run, do not wait for it, and keep the pull request a draft until converge is done
- 2026-12-31 — scope compared before T001: the issue, the approved design and the branch agree. The differences from the issue are the voice test and 10 rounds instead of 20, both decided by the maintainer. main has one new backend change without a conflict and with the same agent rules, so it is not merged
- 2026-12-31 — T001: with the confirmation held back, all four cases fail as planned, each on the focus check after Back to session: the three variants of the keyboard test and the voice test, in 140 seconds. The button is still disabled then, and gets no focus when it is enabled later. This proves the cause (SC-001). The quick check passes with 1712 tests. Scope compared, unchanged
- 2026-12-31 — T002: with the confirmation let through right after Replay finished., all four cases pass in 94 seconds. With a temporary change of the helper that drops the message, the keyboard test failed in release after its limit of about 10 seconds; the change is undone. The diff of the two tests against main removes no check. The quick check passes with 1712 tests. Scope compared, unchanged
- 2026-12-31 — T003: with a temporary change of the page that leaves out the move of the focus to the conversation, the new test failed on its focus check (SC-003); the change is undone. All 17 tests of the file pass in 97 seconds, the documentation check passes with 177 diagrams, and the quick check with 1712 tests. No file of the application differs from main (SC-004). Scope compared, unchanged
- 2026-12-31 — T004: with one endless loop for each of the 4 CPUs, the voice test passed 3 times in a row in 246 seconds, then the keyboard test and the new test passed together 10 times in a row, 4 tests in each round, in 903 seconds. No round failed or was repeated. 10 rounds instead of 20 as the maintainer asked (SC-002)
- 2026-12-31 — Project checks: run 4963 for c61de7e1 was cancelled after 18 seconds, before any test ran, and not by a later push; the cause is unknown. Its Project checks job is red only because of that. The next push starts a new run, so converge records the state of that one: https://github.com/PerfectThymeTech/allegro/actions/runs/52963419276
- 2026-12-31 — paused after T004: session time budget
