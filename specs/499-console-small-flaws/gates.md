---
feature: 499-console-small-flaws
issue: 499
awaiting: agent
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: passed
analyze_passes: 1
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: in-progress
converge: pending
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-28
---

# Gate ledger: 499-console-small-flaws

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

- 2026-12-28 — scope: #483 is still open, so main at 1c8f62ea doesn't contain it. Merge main again before the first code change, as issue 499 asks.
- 2026-12-28 — agent decision (visual): the seven corrections keep the existing elements; issue 499 names the look and wording of each, so no visual question is open.
- 2026-12-28 — clarify passed after 0 round(s): a full scan found no open choice. Issue 499 decides the outcomes, wording, exclusions and tests; specs 132, 138 and 146 settle the ended session, the details and reading by itself. Assumptions, to be confirmed with the approval: the replay confirmation loses its 30 days too, and focus moves to New session if the session ends while the person is in the field.
- 2026-12-28 — scope rechecked after merging main at dde52b5d (#483): it changes none of the code files in the plan, and in docs/management-frontend.md only sections about drafts; issue 499 and the design are unchanged, so no gate reopens.
- 2026-12-28 — analyze passed after 1 pass(es): no findings. T001 and T002 cover FR-001 to FR-007, the quoted code and texts exist as described, no constitution conflict, size within limits; waiting for approval (Q1)
- 2026-12-28 — Q1: A, spec, plan and tasks at a8fb9b1 approved in https://github.com/PerfectThymeTech/allegro/pull/501#issuecomment-8157633160: decided by Copilot under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from the account of marvinbuss as principle XI allows since version 8.1.0, not a personal decision of his. It includes the choices listed under Q1, not merging.
- 2026-12-28 — scope reassessed before T001: main has no newer commit than the merged dde52b5; issue 499, specs 132, 138 and 146 and the design at a8fb9b1 are unchanged, and no code differs from main. Same scope.
- 2026-12-28 — reproduction {"requirement":"specs/138-releases-history/spec.md#FR-003","test":"code/management/tests/browser/test_releases.py::test_selecting_a_revision_shows_what_it_changed","revision":"snapshot:8445d7524288f1eac7d714e5590f99081b1e2bf1279fa263d59fb496e10285ac","expected":"Release details name the day; revision titles line up; opening the bell reads the list; the Test Lab field is off after a session and says so; texts about test conversations name no period; Lifecycle is offered only to agents that belong there; the sign-in logo is centered.","actual":"The details of R24 say Published 17:05 UTC, without the day. The other four new or extended browser tests fail as planned too: the bell opened again lacks R5, the message field is only read-only after the end, and the focus stays in it.","result":"fail"}
- 2026-12-28 — T001: five browser tests fail for the approved reasons, and ci.py check passes. The end of the session is confirmed late by holding the real answer of the service, so the person can be back in the field when it arrives.
- 2026-12-28 — scope reassessed before T002: issue 499, the linked specs and the approved design at a8fb9b1 are unchanged; the diff to main has only this feature directory, the reproducers of T001 and the corrections that T002 names. Same scope.
- 2026-12-28 — regression {"requirement":"specs/138-releases-history/spec.md#FR-003","test":"code/management/tests/browser/test_releases.py::test_selecting_a_revision_shows_what_it_changed","revision":"snapshot:e1f65bdb1edb255c39347e432acda6d24fbb77aa04ea1b24ad4332c0201e7c0b","expected":"Release details name the day; revision titles line up; opening the bell reads the list; the Test Lab field is off after a session and says so; texts about test conversations name no period; Lifecycle is offered only to agents that belong there; the sign-in logo is centered.","actual":"Release details name the day; revision titles line up; opening the bell reads the list; the Test Lab field is off after a session and says so; texts about test conversations name no period; Lifecycle is offered only to agents that belong there; the sign-in logo is centered.","result":"pass"}
- 2026-12-28 — correction to T001: the test that hands over the focus failed there for a second reason, because its relay passed on the close of the socket while it held the message. The relay now holds both. With the old composer the test fails because the focus stays in the field, with the correction it passes.
- 2026-12-28 — T002: all seven corrections are in. The five tests of T001 pass, and ci.py check passes. Measured in both themes with 25 revisions: all titles start at the same pixel, the middle of the logo is 0.2 px from the middle of its card, and Lifecycle is offered only for the three agents that belong there. While the tab is hidden the field stays read-only and turns off when the person is back, because New session can take the focus only then.
- 2026-12-28 — regression {"requirement":"specs/138-releases-history/spec.md#FR-003","test":"code/management/tests/browser/test_releases.py::test_selecting_a_revision_shows_what_it_changed","revision":"snapshot:e568c9ea69598e5bb11759415b405e14e104e2944c621ae24ce32a592ab1beb8","expected":"Release details name the day; revision titles line up; opening the bell reads the list; the Test Lab field is off after a session and says so; texts about test conversations name no period; Lifecycle is offered only to agents that belong there; the sign-in logo is centered.","actual":"Release details name the day; revision titles line up; opening the bell reads the list; the Test Lab field is off after a session and says so; texts about test conversations name no period; Lifecycle is offered only to agents that belong there; the sign-in logo is centered.","result":"pass"}
- 2026-12-28 — T002, page tests: 1959 passed and one failed, test_lab_send_button_accepts_exact_utf8_limit. T002 caused it: the shorter text notice takes one line less, so after sending the button sits 6 px lower than before and the second press of a double click lands in the empty part of the composer, which took the focus from the field. That test passes without T002, where the press met the edge of the button by less than a pixel. Fixed in the composer: a press on its empty part leaves the focus where it is, as a press on the button already did. The approved wording and the test stay unchanged. Same scope and design.
- 2026-12-28 — T002, after that fix: the failed test, four neighbouring Test Lab tests and the reproducer pass. The other page tests were not repeated; those of the replay and the older test page ran while the composer was briefly swapped for a comparison, so quick and CI have to confirm them.
- 2026-12-28 — T002: ci.py check passes on the pushed code, 1504 passed and 9 skipped. CodeQL gave no result, because it skipped the analysis for the size of its database. Still to do: ci.py quick, the scope check against the final diff and the converge pass.
- 2026-12-28 — paused after T002: session time budget
