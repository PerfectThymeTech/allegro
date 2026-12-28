---
feature: 160-session-to-caller
issue: 160
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: in-progress
analyze_passes: 1
accepted_risks: 0
approval: pending
approved_by:
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 160-session-to-caller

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

- 2026-12-28 — agent decision (visual): the button directly after Save to dataset, waiting and errors beside it, and the notice above the filled form — follows the image of the issue and reuses v2 components
- 2026-12-28 — clarify round 1: 2 question(s) posted
- 2026-12-28 — clarify round 1: 2 answered (Q1: A, Q2: A), 0 deferred, and one correction to the issue (judges as for every new caller) — https://github.com/PerfectThymeTech/allegro/pull/474#issuecomment-8136920823 from @marvinbuss's account; decided by Copilot under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685 (Principle XI), not personal decisions of the maintainer
- 2026-12-28 — agent decision Q3 (clarify, LOW): Keep editing on the callers page drops the filled text — no hidden copy of a conversation waits there, and it hardly happens because leaving that page already asks about unsaved changes
- 2026-12-28 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-28 — plan created: a second runtime path beside caller-turn, OwnSessions of #372 for owner and channel, one 30-second limit, and a one-time hand-over to the callers form
- 2026-12-28 — tasks created: four, in order runtime path, form hand-over, service and state, button and journey
- 2026-12-28 — analyze pass 1, own full pass and an independent agent reviewer at 8869f28d: 10 findings, none about the agreed scope. The reviewer rated one CRITICAL and five HIGH; the agent rates all of them MEDIUM, because the wanted result is already in the design and only a mechanism, a check or a wording was missing. The approval question names the difference
- 2026-12-28 — agent decision Q4 (X1, reviewer CRITICAL, agent MEDIUM): T003 and T004 name the checks that prove that the merged feature is inactive, and the record of the deferral is in this ledger before the approval is asked — the constitution asks for the record with the approval, and the maintainer already asked for the deferral, so only the checks were missing
- 2026-12-28 — agent decision Q5 (D1, reviewer HIGH, agent MEDIUM): `saved` of the filled form is the empty new caller, as for a typed one, not an empty document — an empty document breaks choosing a judge and discarding; with this, the question, Save and the checks work unchanged, which is what the answer asks for
- 2026-12-28 — agent decision Q6 (D2, reviewer HIGH, agent MEDIUM): the waiting text itself triggers the question about unsaved changes — an unsaved new caller has the same address, so comparing addresses isn't enough
- 2026-12-28 — agent decision Q7 (D3, reviewer HIGH, agent MEDIUM): the check before the form opens tolerates only an empty list of judges, Save checks everything — the spec and the data model already said so, the plan didn't
- 2026-12-28 — agent decision Q8 (S1, reviewer HIGH, agent MEDIUM): within 30 seconds Test Lab shows an error or starts to open the form; loading the callers page keeps its present limit, and the question about unsaved changes doesn't count — nobody can promise how long a person takes, and the issue's limit is about waiting in Test Lab
- 2026-12-28 — agent decision Q9 (T1, reviewer HIGH, agent MEDIUM): T003 instead of T004 connects the page state in page_registry.py, with its test — an unconnected module would fail ci.py check after T003
- 2026-12-28 — agent decision Q10 (T2 and Q1, MEDIUM): T001 names the route list, the metrics path, the log codes and the existing tests of the old path; the quickstart says that the runtime path exists but is refused without a permit — both follow from the code
- 2026-12-28 — agent decision Q11 (D4, MEDIUM): a reload empties the filled form, a short connection loss doesn't — Reflex runs the same load event for both, so the form remembers which page load opened it
- 2026-12-28 — agent decision Q12 (S2, LOW): a dialog that is open in Test Lab closes when the form opens — it belongs to the test that ends, and Test Lab announces that
- 2026-12-28 — spec changed by agent decisions Q8, Q11 and Q12: clarify, plan, tasks and analyze reopened
- 2026-12-28 — clarify passed again: fresh scan of the whole spec after Q8, Q11 and Q12 found no remaining question
- 2026-12-28 — plan created or updated: plan, data model and quickstart follow Q4 to Q12
- 2026-12-28 — tasks created or updated: T001 to T004 have the missing companions and checks
- 2026-12-28 — correction: commit 747ecca was pushed while files were still being written, so it holds an empty tasks.md and the ledger from before the redone gates; the next commit has the complete files, and analyze pass 2 reads those
