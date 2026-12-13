---
feature: 117-design-tokens-theme
issue: 117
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
converge: converged
converge_passes: 1
converge_gap_passes: 0
review_rounds: 20
updated: 2026-12-13
---

# Gate ledger: 117-design-tokens-theme

This file records the human-gated loops for this feature. Agents update the
front matter with `.specify/extensions/agentic/scripts/python/gates.py`, and
the `SDD gates` CI check reads it before merge. Don't mark a gate as passed
on the human's behalf.

| Key | Meaning |
| --- | --- |
| `awaiting` | Who must act next: `human` (open questions), `agent`, or `none` |
| `clarify` | `passed` only when a fresh clarify scan finds **no** remaining questions |
| `analyze` | `passed` only when a fresh analyze pass reports **no** unresolved findings |
| `accepted_risks` | LOW/MEDIUM analyze findings that the human explicitly accepted (listed below) |
| `approval` | The human approved the plan and tasks for implementation |
| `converge` | `/speckit-converge` reported `Converged` |
| `converge_gap_passes` | Nonconverging passes since the last explicit answer to the converge gate, across sessions |
| `review_rounds` | Rounds of automated review triage on the pull request (decisions are in the PR's triage summary comments) |

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-11 — spec created from issue #117; three NEEDS CLARIFICATION markers from the issue's open questions go to the clarify loop
- 2026-12-11 — clarify round 1: 5 question(s) posted
- 2026-12-11 — clarify round 1: 5 answered, 0 deferred (answers from @marvinbuss in PR comment 7619256737)
- 2026-12-11 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-11 — plan created or updated
- 2026-12-11 — tasks created or updated
- 2026-12-11 — analyze pass 1: 6 finding(s) posted as questions
- 2026-12-11 — analyze pass 1 answers applied (Q1–Q6: A)
- 2026-12-11 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-11 — approved for implementation by @marvinbuss (PR comment 7622885365)
- 2026-12-11 — implement session: T001–T005 (Phase 2: Foundational)
- 2026-12-11 — paused after T005: Phase 2: Foundational done
- 2026-12-11 — resumed: T006
- 2026-12-11 — implement session: T006–T009 (Phase 3: User Story 1)
- 2026-12-11 — paused after T009: Phase 3: User Story 1 done
- 2026-12-11 — resumed: T010
- 2026-12-11 — implement session: T010–T017 (Phase 4: User Story 2)
- 2026-12-11 — paused after T017: Phase 4: User Story 2 done
- 2026-12-11 — resumed: T018
- 2026-12-11 — implement session: T018–T024 (Phase 5: User Story 3)
- 2026-12-11 — paused after T024: Phase 5: User Story 3 done
- 2026-12-12 — resumed: T025
- 2026-12-12 — implement session: T025–T027 (Phase 6: User Story 4)
- 2026-12-12 — paused after T027: Phase 6: User Story 4 done
- 2026-12-12 — resumed: T028
- 2026-12-12 — implement session: T028–T029 (Phase 7: User Story 5)
- 2026-12-12 — paused after T029: Phase 7: User Story 5 done
- 2026-12-12 — resumed: T030
- 2026-12-12 — implement session: T030–T032 (Phase 8: Polish & Cross-Cutting Concerns)
- 2026-12-12 — implementation complete
- 2026-12-12 — converged after 1 pass(es); tests green
- 2026-12-12 — review round 1: 2 applied, 0 rejected, 6 escalated
- 2026-12-12 — review round 2: 3 applied, 0 rejected, 2 escalated
- 2026-12-12 — review round 3: 0 applied, 0 rejected, 1 escalated
- 2026-12-12 — review round 4: 0 applied, 0 rejected, 1 escalated
- 2026-12-12 — review round 5: 1 applied, 0 rejected, 6 escalated
- 2026-12-12 — review round 6: 1 applied, 0 rejected, 1 escalated
- 2026-12-12 — review round 7: 0 applied, 0 rejected, 1 escalated
- 2026-12-13 — review round 8: 1 applied, 0 rejected, 1 escalated
- 2026-12-13 — review round 8: maintainer selected the measured 32-Tab bound; applying it requires an approved SC-006/T029 exception (PR #177 review comment 4904020636)
- 2026-12-13 — review round 9: 0 applied, 1 rejected, 0 escalated
- 2026-12-13 — review round 9: maintainer rejected restoring the 30-Tab bound, citing the reported Chromium measurement of 30 before and 32 after the approved theme button (PR #177 review comment 4904257104). The requested 32-Tab follow-up was not applied: SC-006/T029 still disallow that test edit. The test remains at 40; the spec, plan, tasks, and approval state are unchanged.
- 2026-12-13 — review round 10: 0 applied, 0 rejected, 3 escalated
- 2026-12-13 — review round 11: 2 applied, 1 rejected, 0 escalated
- 2026-12-13 — review round 11: maintainer deferred the early per-view first-paint regression to #180; existing class-history and held-shell checks stay unchanged
- 2026-12-13 — review round 12: 0 applied, 0 rejected, 4 escalated
- 2026-12-13 — SC-006/T029 keyboard-test exception: supersedes the round 9 account of the 40-Tab bound. In [the maintainer decision on PR #177](https://github.com/PerfectThymeTech/allegro/pull/177#discussion_r4904257104), @marvinbuss explicitly accepted the measured Chromium deviation (30 Tabs before and 32 with the approved theme button). Commit `ab85856` (`test(management): bound the keyboard walkthrough at 32 Tabs`) set the current bound to 32 in `code/management/tests/browser/test_frame.py`. The approved spec, plan, tasks, and gate decisions are unchanged.
- 2026-12-13 — review round 13: 2 applied, 2 rejected, 0 escalated
- 2026-12-13 — review round 13: maintainer deferred the rendered Stay signed in check to #180 and kept the real Sign in check; the approved plan stays unchanged, with the as-built focus radius documented in research.md R7.
- 2026-12-13 — review round 14: 0 applied, 0 rejected, 1 escalated
- 2026-12-13 — review round 15: 0 applied, 0 rejected, 2 escalated
- 2026-12-13 — review round 16: 0 applied, 1 rejected, 0 escalated
- 2026-12-13 — review round 16: in [PR #177 review comment 4905798244](https://github.com/PerfectThymeTech/allegro/pull/177#discussion_r4905798244), the maintainer deferred the unrun screen-reader portion of quickstart check 2 (T032) to [#180](https://github.com/PerfectThymeTech/allegro/issues/180#issuecomment-7678768789). The existing aria-label and title assertions remain; they do not verify what a screen reader announces.
- 2026-12-13 — review round 17: 0 applied, 0 rejected, 2 escalated
- 2026-12-13 — review round 18: 1 applied, 1 rejected, 0 escalated
- 2026-12-13 — T018: the literal-colour guard walks ASTs for Python style values, including nested expressions, and retains the embedded CSS and CSSOM checks. The maintainer deferred the Graph Conventions correction to #180.
- 2026-12-13 — review round 19: 0 applied, 0 rejected, 2 escalated
- 2026-12-13 — review round 20: 0 applied, 0 rejected, 2 escalated; both maintainer-approved graph browser tests need Chromium verification that the triage runner cannot perform
