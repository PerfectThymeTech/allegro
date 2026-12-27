---
feature: 400-mute-waiting-audio
issue: 400
awaiting: agent
clarify: passed
clarify_rounds: 0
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
updated: 2026-12-27
---

# Gate ledger: 400-mute-waiting-audio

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

- 2026-12-27 — source verification: FR-004 of specs/132-test-lab-conversation/spec.md at 3f9c96aeacab990b3d52a070664f01bd1283d205 requires mutes that act locally; the feature is approved and merged
- 2026-12-27 — maintainer decisions: https://github.com/PerfectThymeTech/allegro/issues/400#issuecomment-8131227886 by @marvinbuss settles the outcome, the 2-second limit, push to talk, the test table, the contract sentence and an unchanged runtime
- 2026-12-27 — clarify scan 1: no open question; the maintainer's comment settles the behavior, and principle XIII settles that spec.md replaces the contract sentence instead of editing the directory of issue 132
- 2026-12-27 — agent decision Q1 (F1, MEDIUM): audio that a new generation drops from the queue counts as gone, because otherwise the 2-second check would end a healthy test
- 2026-12-27 — agent decision Q2 (F2, LOW): tasks.md says that FR-004 in the task lines is the restored requirement of issue 132, because this spec has its own FR-004
- 2026-12-27 — clarify scan 2 after the added edge case: no open question
- 2026-12-27 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-27 — approval requested as Q3 for the design at 514ac510
- 2026-12-27 — approved for implementation at 514ac510 in https://github.com/PerfectThymeTech/allegro/pull/469#issuecomment-8131579609, with the agent decisions listed under Q3: decided by Copilot under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from the account of marvinbuss as principle XI allows since version 8.1.0, not a personal decision of his. No merge.
- 2026-12-27 — scope reassessed before T001: issue 400, its decisions, FR-004 of spec 132 and the design at 514ac510 are unchanged; main at 292992f is merged and does not touch the voice engine
- 2026-12-27 — reproduction {"requirement":"specs/132-test-lab-conversation/spec.md#FR-004","test":"code/management/tests/browser/test_test_lab.py::test_mute_lets_waiting_audio_leave","revision":"snapshot:ef6f9e3fc3c30761ac75eeeca97e060b564912f19fc62ed8cc287d78e90e4ace","expected":"Mute silences the microphone at once and the voice test goes on; audio recorded before the press may still leave for 2 seconds, and audio recorded after it is never sent.","actual":"With audio waiting, the press ended the voice test as unavailable and left the microphone on; five of six rows failed, and the row with nothing waiting passed.","result":"fail"}
- 2026-12-27 — reproduction repeated: T002 adds the edge cases to the table of T001 and removes a workaround in the same file, so the finished table ran again on the unfixed voice engine before the fix
- 2026-12-27 — reproduction {"requirement":"specs/132-test-lab-conversation/spec.md#FR-004","test":"code/management/tests/browser/test_test_lab.py::test_mute_lets_waiting_audio_leave","revision":"snapshot:f07d66546c80e56e9c6153f27d4c305997f66507ea509f1e63636adb9f134716","expected":"Mute silences the microphone at once and the voice test goes on; audio recorded before the press may still leave for 2 seconds, and audio recorded after it is never sent.","actual":"With audio waiting, the press ended the voice test as unavailable and left the microphone on; nine of ten rows failed, and the row with nothing waiting passed.","result":"fail"}
- 2026-12-27 — regression {"requirement":"specs/132-test-lab-conversation/spec.md#FR-004","test":"code/management/tests/browser/test_test_lab.py::test_mute_lets_waiting_audio_leave","revision":"snapshot:3f45fc3a04746660208cb0865d0b6dd6fa5ae3b378e62c86628837b211751440","expected":"Mute silences the microphone at once and the voice test goes on; audio recorded before the press may still leave for 2 seconds, and audio recorded after it is never sent.","actual":"Mute silences the microphone at once and the voice test goes on; audio recorded before the press may still leave for 2 seconds, and audio recorded after it is never sent.","result":"pass"}
- 2026-12-27 — T002 checks on this code: the complete browser files of Test Lab and test page and the unit tests of the test console pass; ci.py check passes (1959 passed, 9 skipped); ci.py quick passes (1794 passed). Three trial mutations of the fix each made at least one row of the table fail.
- 2026-12-27 — scope reassessed after T002: issue 400, its decisions, FR-004 of spec 132 and the design at 514ac510 are unchanged; the full diff touches the voice engine, its browser tests, two documents and this directory only
- 2026-12-27 — implementation complete
