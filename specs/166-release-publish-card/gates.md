---
feature: 166-release-publish-card
issue: 166
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 1
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-26
---

# Gate ledger: 166-release-publish-card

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

## Enhanced review decision — proposed

**Constitution X:** granted with the [approval](https://github.com/PerfectThymeTech/allegro/pull/401#issuecomment-8103493981),
decided by Copilot under the standing instruction. It follows
[P166-C1 Q3 A](https://github.com/PerfectThymeTech/allegro/pull/401#issuecomment-8103112637).

- **Rationale:** the change is a reversible pre-production increment that works
  only in the disposable test host of #129.
- **Why it is inactive everywhere:** only the synthetic composition mounts draft
  routes and passes a note to the publish path. No setting, environment variable
  or Terraform value turns them on. Deployed consoles learn to read a note but
  can't write one.
- **How to undo it:** revert the change and destroy the test host. No deployed
  revision can have a note before #298.
- **Deferred reviews:** security (the publish path and the check of the note) and
  data and privacy (free text that editors can read and nobody can change).
- **Owner and activation issue:** the Console drafts owner, in
  [#298](https://github.com/PerfectThymeTech/allegro/issues/298), before drafts
  are first activated or any affected live operation, whichever comes first.
- **Planned proof before merge (not deferred):** tests that every deployed
  composition serves none of the draft routes, keeps today's Releases page and
  publishes revisions without a note, with settings absent and invalid. Pull
  request reviews are not deferred.

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-26 — specification written from issue #166
- 2026-12-26 — clarify round 1: 4 question(s) posted (P166-C1)
- 2026-12-26 — resumed: clarify round 1 answers P166-C1 (https://github.com/PerfectThymeTech/allegro/pull/401#issuecomment-8103112637)
- 2026-12-26 — scope compared: issue #166 unchanged, no approved design yet, impacts unchanged (high-risk); the answers narrow reach to the test host and add no impact
- 2026-12-26 — clarify round 1: 4 answered, 0 deferred (Q1 to Q4: A), decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not personal decisions of @marvinbuss
- 2026-12-26 — agent decision Q5 (clarify rescan, LOW): FR-015 also names comparisons with noted revisions as missing in an older console — both read the noted revision, which the older model refuses
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan created or updated
- 2026-12-26 — tasks created or updated
- 2026-12-26 — agent decision Q6 (plan): schemaVersion keeps its values; the issue's "minor version" is the regenerated schema with one more optional field — the runtime refuses unknown values, for a field it never sees
- 2026-12-26 — agent decision Q7 (plan): before going back to an older version, publish once without a note — the older console can't read a live revision with one; earlier ones only lose their details
- 2026-12-26 — agent decision Q8 (plan): the card moves below the review under 1400 px, and everything stacks under 1180 px as today — three columns get too narrow
- 2026-12-26 — analyze passed after 1 pass(es) on b2bde48 (scan: no findings; size 6 tasks, 3 story phases, largest 3); waiting for approval
- 2026-12-26 — approval question posted as Q9
- 2026-12-26 — merged main (5b75ffb, #354): its agent history exposes no note and reads live through the same check; design unchanged
- 2026-12-26 — approval Q9: A in PR 401 comment 8103493981, decided by Copilot under the standing instruction (issue 176 comment 8077649685), not a personal decision of the maintainer; covers the design at b2bde48, Q5 to Q8 and the deferral of the reviews to issue 298; excludes merging and switching on drafts or v2
- 2026-12-26 — scope compared before T001: issue 166 unchanged, spec, plan and tasks unchanged since b2bde48, no code yet, main has nothing new; impacts unchanged (high-risk)
- 2026-12-26 — CI run 52008882930 failed on a full commit SHA in questions.md, which the offline secret scan reads as a secret; links use the short SHA now
- 2026-12-26 — implement session: T001 to T006 as far as the time budget allows, as asked in the approval comment, which goes beyond one phase per session
- 2026-12-26 — T001 done: every validator and detection rule, read from the code, has its own sentence; quickstart unit tests 364 passed and ci.py check passed with 1935 passed and 9 skipped. The wording module was drafted before its unit test, so only the changed state tests were seen failing against the old state code
- 2026-12-26 — scope comparison before T002: issue 166, the approved spec, plan and tasks at b2bde48 and the full diff agree; T002 adds no storage, setting, dependency or endpoint
- 2026-12-26 — T002 done: the full project check ended with exit 0; the browser tests for drafts, draft review and releases passed (12). The moved browser tests found that a second visit closed the draft opened from the top bar; fixed in open_review and in the releases page load
- 2026-12-26 — T003 scope compared with the issue, 395, the approved design and the diff: unchanged
- 2026-12-26 — T003 done: after a discard the page selects live only once the revision list was read again; a failed read says so and offers Retry (issue 395). The new unit test failed first because the stale live revision was selected, then passed. 64 unit tests of the draft review and the card passed, and the full check ended with exit 0.
- 2026-12-26 — scope before T004: unchanged; the issue, the approved design at b2bde48 and the diff agree
- 2026-12-26 — T004 done: the server accepts an optional note with publish, refuses one that is too long, holds a secret or can not be stored, and saves it with the published revision only when there is one. Both hashes stay the same and the note is in no log, audit record, receipt or runtime configuration. The new tests failed first for the missing field, then passed. The full check ended with exit 0 (1935 passed, 9 skipped).
- 2026-12-26 — scope before T005: unchanged; the issue, the approved design at b2bde48 and the diff agree
- 2026-12-26 — T005 done: the card takes an optional note with a character count, keeps it after a refusal, a conflict and an unknown result, and clears it after a publish and when the page is opened again. The revision detail shows the whole note as plain text. The six new unit tests failed first because the field was missing, then passed. The 12 existing browser tests for drafts, draft review and releases passed, and the full check ended with exit 0 after merging main at 21dbfbe. All 561 documents passed the docs checks; of the diagrams only the changed one was rendered here, CI renders the rest.
- 2026-12-26 — note for T006: a temporary run in the dark theme published with a two-line note and read it in the history. In the light theme the shared contrast helper failed on the publish button, because it reads only background colors and the primary button has a gradient; measure that button apart. The light theme is not proven yet.
- 2026-12-26 — correction for T002 to T005: the full project check runs static checks and the tooling tests, not the management tests. So the management contract and integration tests and the quickstart unit tests were run directly after T005 with main merged: 1636 passed and 8 failed. The same 8 fail on main without this change: seven need a built Reflex frontend, and the live composition test in test_audit_privacy.py stops with store_unavailable for a cause not found yet. The CI job for the console has to confirm all of them.
- 2026-12-26 — paused after T005: session time budget
- 2026-12-26 — resumed: T006
- 2026-12-26 — scope compared before T006: issue 166, the standing instruction, the design approved at b2bde48 and the full diff against main after merging 81520d7. Every approved obligation is kept and T006 adds a browser test only, so scope and evidence are unchanged
- 2026-12-26 — implement session: T006–T006 (Phase 3: US3)
- 2026-12-26 — T006 done: the keyboard journey passes in both themes. It found one defect: opening the draft from the top bar put the focus on a status line without text, so the focus was not visible. The focus now goes to the draft card; the changed assertion failed before the fix and passes after it. The note and the card texts also use the small text size of the other cards. Browser tests of the quickstart: 14 passed. Unit tests: 400 passed. Full project check: exit 0. The page was compared with the images of the issue in both themes. The image also shows an icon in the publish button and a sentence below it; the spec asks for that sentence after the publish, where it is shown, so both stay as they are
- 2026-12-26 — cause of the failing live composition test in test_audit_privacy.py: like the other seven it needs the built Reflex frontend, which this sandbox does not have. Contract and integration tests of the quickstart: 336 passed and only this one failed. CI builds the frontend before these tests
- 2026-12-26 — scope compared after T006: issue 166, the standing instruction, the design approved at b2bde48 and the full diff against main. T006 also fixed the focus after opening the draft, which FR-014 and the plan already ask for, so scope and evidence are unchanged
- 2026-12-26 — implementation complete
- 2026-12-26 — converge pass 1 not completed. The comparison of all requirements, plan decisions, tasks and principles with the code of 0f57c4f found no gap. Fresh local checks on that code: project check exit 0; management unit, contract and integration tests 3790 passed, including the eight that failed in the session before because they need generated frontend files; quickstart browser tests 14 passed; nine shared console browser files 252 passed; end-to-end journey 6 passed; frontend export and docs check exit 0
- 2026-12-26 — the backend suite is the missing check: 2072 passed and 1 failed. The failed test is the timing limit test_turn_timing_adds_little_to_a_turn_and_a_frame, 5.5 ms against 3 ms, while browser tests and a code scan ran beside it. Alone it passed. This branch changes no backend code. A full repeat was stopped at 38 percent by the time budget, so no pass is counted
- 2026-12-26 — merged main with 365 and constitution 8.1.0. Its rule on who decided confirms the recorded approval, so no gate changes. After the merge 2676 unit, contract and live composition tests pass and three fail only because direct runs lack the generated frontend files. The merge changed shared console code, so the next session compares again and repeats every check on the new code. It should start with the backend suite alone, which needs about 17 minutes here
- 2026-12-26 — paused in converge after pass 0: session time budget
