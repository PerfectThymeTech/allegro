---
feature: 598-lab-microphone-name
issue: 598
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
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-30
---

# Gate ledger: 598-lab-microphone-name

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

- 2026-12-30 — agent decision (visual): nothing visible changes — the issue is about what a screen reader says
- 2026-12-30 — clarify round 1: 1 question(s) posted
- 2026-12-30 — scope compared on resume: issue 598 is unchanged; the maintainer limits the change to the name of the large button and its tests, because issue 603 changes the playback in the same files
- 2026-12-30 — clarify round 1: 1 answered, 0 deferred. The reply names no presentation ID; P598C1 is the only list ever posted, the reply came after it and says the decision in its own words: https://github.com/PerfectThymeTech/allegro/pull/607#issuecomment-8216148766
- 2026-12-30 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-30 — plan created or updated
- 2026-12-30 — tasks created or updated
- 2026-12-30 — agent decision Q2 (F1, LOW): check the name also before, after and in the voice test after a muted one, in the existing restart test (T002) — the spec names these cases, no task tested them, and it needs no new test
- 2026-12-30 — plan and tasks updated for Q2; analyze pass 1 found 1 finding, F1, fixed
- 2026-12-30 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-30 — approval requested as Q3 for the design at commit b813a7b
- 2026-12-30 — approved for implementation by @marvinbuss for the design at commit b813a7b, with both small additions: https://github.com/PerfectThymeTech/allegro/pull/607#issuecomment-8216622645
- 2026-12-30 — scope compared on resume: issue 598, the approved design at b813a7b and the diff match; only feature documents changed so far, main has nothing newer, and the impacts stay the same
- 2026-12-30 — reproduction {"requirement":"specs/132-test-lab-conversation/spec.md#FR-004","test":"code/management/tests/browser/test_test_lab.py::test_lab_voice_controls_are_local_and_playback_stays_paced","revision":"snapshot:218615f7061a87143d0b781452618e3a5e1e10695fcdafaf1b1d9ddcb13b33d7","expected":"During a voice test, a screen reader names the microphone button Mute the microphone while the microphone is on and Unmute the microphone while it is off.","actual":"In a running voice test with the microphone on, the button is named Listening and reports pressed.","result":"fail"}
- 2026-12-30 — The restart checks of T002 are in the same test file as the test of T001, and the evidence covers the whole file. So they were added before the fix and the failure was reproduced again with that file. The test of T001 is unchanged. The restart test fails on the old code too: the name is Listening after muting
- 2026-12-30 — reproduction {"requirement":"specs/132-test-lab-conversation/spec.md#FR-004","test":"code/management/tests/browser/test_test_lab.py::test_lab_voice_controls_are_local_and_playback_stays_paced","revision":"snapshot:22cbdd9db44b11fb9c356ae7b3fefb34f28db62d55fed8d22323e986ffe34757","expected":"During a voice test, a screen reader names the microphone button Mute the microphone while the microphone is on and Unmute the microphone while it is off.","actual":"During a voice test, a screen reader names the microphone button Listening.","result":"fail"}
- 2026-12-30 — regression {"requirement":"specs/132-test-lab-conversation/spec.md#FR-004","test":"code/management/tests/browser/test_test_lab.py::test_lab_voice_controls_are_local_and_playback_stays_paced","revision":"snapshot:324d1bdbd4cb14ea33f69225fbecd0ca3a8f6de3df5010996169eea30f49680e","expected":"During a voice test, a screen reader names the microphone button Mute the microphone while the microphone is on and Unmute the microphone while it is off.","actual":"During a voice test, a screen reader names the microphone button Mute the microphone while the microphone is on and Unmute the microphone while it is off.","result":"pass"}
- 2026-12-30 — T002: the test of T001 and the restart test pass with the fix. The five test files of the task pass, 229 tests, and so does ci.py check. The changed browser tests passed 10 times alone and 3 times while the unit tests ran. In that unit run 3 startup tests failed because this checkout has no prepared frontend; they fail the same way without the change
- 2026-12-30 — Scope compared before converge: the issue, the approved design at b813a7b and the full diff match. Only the name, pressed and the style mark of the large button changed, with their tests and two documents. No new impact
- 2026-12-30 — implemented T001 and T002
