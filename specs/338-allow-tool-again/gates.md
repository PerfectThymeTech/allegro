---
feature: 338-allow-tool-again
issue: 338
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 3
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-30
---

# Gate ledger: 338-allow-tool-again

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

- 2026-12-30 — clarify round 1 posted with four questions about running conversations, reading the blocks, two page texts and the security review
- 2026-12-30 — agent decision (visual): no new page element, only two sentences may go away - the display of blocks is out of scope
- 2026-12-30 — clarify round 1: 4 answered, 0 deferred, see https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216364063
- 2026-12-30 — scope compared before applying the answers: the issue, the spec and the diff agree. The answers change one acceptance criterion for changed tools (Q1), add a read of the blocks (Q2) and keep the scope otherwise
- 2026-12-30 — agent decision Q5: the audit record of a lift is kept as long as that of setting a block - audit records have a reviewed retention and are never permanent
- 2026-12-30 — agent decision Q6: the audit record of a lift does not name the lifted blocks - the same as for setting a block, and naming them needs new fields for both actions
- 2026-12-30 — clarify rescan after round 1: one gap fixed (a scenario for the read of the blocks), nothing left to ask
- 2026-12-30 — clarify passed after 1 round
- 2026-12-30 — plan written with research, data model, contract, quickstart and threat analysis; the owner chose in Q4 that an independent review agent reviews the design for security before the approval, see https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216364063
- 2026-12-30 — constitution X: Enhanced track; rationale is a changed security rule, planned proof is T001 before any code change, the review by people is deferred with owner marvinbuss and issue #297, and it is due before others get access, before tools run on real data and before any other environment
- 2026-12-30 — tasks written: 3 tasks, the proof comes first
- 2026-12-30 — scope compared before the analysis: the issue, the spec, the plan and the diff agree, and only feature documents have changed
- 2026-12-30 — analyze pass 1: 4 findings (F1 MEDIUM, F2 LOW, F3 LOW, F4 LOW), no size limit exceeded, on commit 9dcb03f4
- 2026-12-30 — agent decision Q7 (F1, MEDIUM): T003 also tests that the application as deployed refuses to publish a tool and refuses its calls after a lift - constitution X asks for this proof before the merge
- 2026-12-30 — agent decision Q8 (F2 LOW, F3 LOW): T001 also tests another connection or destination, and T002 a conversation that started while the tool was off - both are in the spec and had no test
- 2026-12-30 — agent decision Q9 (F4, LOW): the plan names the image tags pinned for int as the checkpoint for the activation - merging deploys nothing
- 2026-12-30 — tasks checked against the changed plan: still 3 tasks, each with one more test
- 2026-12-30 — analyze pass 2: no finding, 3 tasks, all requirements covered, on commit f5b7dc55
- 2026-12-30 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-30 — approval asked as Q10; before it, the independent review agent that the owner starts reviews the design for security (Q4). The list of clarify round 1 stays in commit 9dcb03f4
- 2026-12-30 — independent security review of the design at commit 86fdc8eb: acceptable with changes, 2 MINOR findings (T11, mixed versions), nothing blocks, see https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216907976
- 2026-12-30 — human decision Q6 by marvinbuss on the design at commit 86fdc8eb: the audit record of a lift names the lifted tools, connections and assignments - this replaces the agent decision Q6 above, see https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216930193
- 2026-12-30 — answer to Q10 by marvinbuss: B, two additions (Q6 and tests with a runbook step for mixed versions), with the approval of the design once they are in, see https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216930193
- 2026-12-30 — scope compared after the reply: the issue is unchanged, the additions change FR-007, FR-011 and SC-005 only, and the recorded scope facts and evidence stay the same
- 2026-12-30 — clarify rescan after the additions: nothing left to ask
- 2026-12-30 — analyze pass 3 on the two additions: no finding, 3 tasks, all requirements covered, on commit 5c6f3009
- 2026-12-30 — analyze passed after 3 pass(es)
- 2026-12-30 — approved for implementation by marvinbuss: spec, plan and tasks with exactly the two additions of commit 5c6f3009, including Q5 and Q7 to Q9, see https://github.com/PerfectThymeTech/allegro/pull/610#issuecomment-8216930193
- 2026-12-30 — scope compared before T001: the issue, the approved design and the diff agree, and only feature documents have changed
- 2026-12-30 — T001 done: 70 tests of the two files pass on the unchanged code. Each case is refused with empty lists, for a new and an earlier conversation, and a publication between check and admission makes the gateway check again, so the design holds
- 2026-12-30 — scope compared before T002: the issue, the approved design and the diff match; no new impact
- 2026-12-30 — T002 done: publishing keeps the stored blocks and adds none. The new tests first failed on the old code and pass now, 207 tests in the named non-browser files and the 7 browser tests about tools, and the quick check passes
- 2026-12-30 — scope compared before T003: the issue, the approved design with its two additions and the diff match; no new impact
- 2026-12-30 — T003 done: managers can read the blocks and lift chosen ones, and the audit record of a lift names them. The tests came first: before the code 66 of 248 failed, afterwards all 248 pass in the six named files. The quick check passes; its type check found one mistake in the new code, which is fixed
- 2026-12-30 — Mixed versions, checked once with the real code of main: its reader and its delivery refuse the audit record of a lift and store nothing, while the record of a set block still goes through as a control
- 2026-12-30 — implementation complete: all three tasks are done
