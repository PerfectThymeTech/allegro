---
feature: 154-release-draft-review
issue: 154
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
converge: in-progress
converge_passes: 1
converge_gap_passes: 1
review_rounds: 0
updated: 2026-12-26
---

# Gate ledger: 154-release-draft-review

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

## Enhanced review decision — proposed

**Constitution X:** granted by @marvinbuss personally on 2026-12-26 with the
[approval](https://github.com/PerfectThymeTech/allegro/pull/353#issuecomment-8088024501) of the design at 7675677.

- **Rationale:** the change is a reversible pre-production increment that works
  only in the disposable test host of #129.
- **Why it is inactive everywhere:** only the synthetic composition mounts draft
  routes. No setting, environment variable or Terraform value turns them on.
- **How to undo it:** revert the change and destroy the test host.
- **Deferred reviews:** identity and security (editors read colleagues' drafts,
  only the author changes them) and data and privacy (unpublished prompts and
  sign-in names visible to other editors; replaces 129 FR-003).
- **Owner and activation issue:** the Console drafts owner, in
  [#298](https://github.com/PerfectThymeTech/allegro/issues/298), before drafts
  are first activated or any affected live operation, whichever comes first.
- **Planned proof before merge (not deferred):** tests that every deployed
  composition serves none of the new routes and keeps today's Releases page,
  with settings absent and invalid. Pull request reviews are not deferred.

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-26 — specified from issue #154; compared with specs 129 and 138: high-risk track, because reading colleagues' drafts conflicts with 129 FR-003
- 2026-12-26 — clarify round 1: 7 question(s) posted (P154-C1)
- 2026-12-26 — resumed: clarify round 1 answers (P154-C1, https://github.com/PerfectThymeTech/allegro/pull/353#issuecomment-8085369829)
- 2026-12-26 — scope compared on resume: issue #154, its linked authority (#129, #138, #166, #298, #355) and the branch diff; no approved design exists yet. Impacts unchanged (high-risk). Approval by a second person moved from #166 to #355
- 2026-12-26 — spec 129 stays unedited although the reply asks for it: constitution XIII and the SDD gates check allow one feature directory per pull request. Spec 154 lists the replaced rules instead
- 2026-12-26 — clarify round 1: 7 answered, 0 deferred
- 2026-12-26 — agent decision Q8 (clarify): notices refresh on selection, after each action and with Refresh — 129 FR-006 rules out rapid polling
- 2026-12-26 — agent decision Q9 (clarify): Show more reaches history beyond 20 entries — the issue says the newest 20 show first
- 2026-12-26 — agent decision Q10 (clarify): refuse to load while an editor page has unsaved edits — discarding already does this
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions (agent decisions Q8-Q10)
- 2026-12-26 — plan created or updated
- 2026-12-26 — tasks created or updated
- 2026-12-26 — analyze pass 1 at 8f829ef: 4 findings (D1, U1 MEDIUM; U2, C1 LOW), none CRITICAL or HIGH
- 2026-12-26 — agent decision Q11 (D1, MEDIUM): correct docs/security.md in T002, where reading starts — constitution III asks for it in the same change
- 2026-12-26 — agent decision Q12 (U1, MEDIUM): test in T003 that page events are refused without the draft host — they can be sent without the routes
- 2026-12-26 — agent decision Q13 (U2, LOW): the replace confirmation says that the old draft can't be brought back — the plan promises it
- 2026-12-26 — agent decision Q14 (C1, LOW): run the existing recovery tests too — recovery reads the changed records
- 2026-12-26 — plan.md file list gained docs/security.md (Q11): tasks reopened, rechecked against the plan and closed; analyze pass 2 starts fresh
- 2026-12-26 — analyze pass 2 at e17f256: 2 findings (C2, C3 LOW), none CRITICAL or HIGH
- 2026-12-26 — agent decision Q15 (C2, LOW): test in T004 that a colleague's version can't discard or load — SC-003 covers every attempt
- 2026-12-26 — agent decision Q16 (C3, LOW): check the logs of the read endpoints in T002 — they return prompts and names
- 2026-12-26 — analyze passed after 3 pass(es); waiting for approval
- 2026-12-26 — clarify round 1 answers (P154-C1) stay in spec.md Clarifications and in questions.md at 664f8a4
- 2026-12-26 — approval requested (Q17) for the design at 7675677; awaiting a person
- 2026-12-26 — approved for implementation by @marvinbuss (Q17 A, design 7675677, https://github.com/PerfectThymeTech/allegro/pull/353#issuecomment-8088024501); decided by him personally
- 2026-12-26 — decided by @marvinbuss personally (https://github.com/PerfectThymeTech/allegro/pull/353#issuecomment-8088024501): every editor may read other editors' drafts and see the author's sign-in name, replacing his owner-only choice for #129; the independent identity/security and privacy reviews happen in #298 before activation. Not covered: merging, activating drafts, switching v2 on
- 2026-12-26 — Q8 to Q16 stay agent decisions by Copilot: @marvinbuss approved the design that contains them, but they were not put to him one by one
- 2026-12-26 — scope compared on resume: issue #154 (unchanged), approved design 7675677 (unchanged) and the merge of main (#320 Channels page, #182 conversation records). Impacts unchanged (high-risk). The Channels page has draft editing too, so FR-003's Save draft note is checked there in T006
- 2026-12-26 — implement session: T001–T001 (Phase 1: Foundation — who and which draft)
- 2026-12-26 — T001 evidence: the four new tests in tests/integration/test_draft_review.py failed before the change and pass after it; ci.py quick (1541 passed) and ci.py check pass, including the audit privacy tests. The author's sign-in name is Principal.display_name (the name claim), as in the contract's example and in evaluation items; the account name is never stored or shown.
- 2026-12-26 — paused after T001: Phase 1 done; the next session starts Phase 2 with T002
- 2026-12-26 — resumed: T002 (automatic continuation, https://github.com/PerfectThymeTech/allegro/pull/353#issuecomment-8088438246)
- 2026-12-26 — scope compared on resume: issue #154, approved design 7675677 (spec, plan, tasks and supporting files unchanged except the T001 tick), the T001 diff and origin/main 38435e8 (not moved). Impacts unchanged (high-risk); T002 and T003 are as approved
- 2026-12-26 — implement session: T002–T003 (Phase 2: US1 — review my draft)
- 2026-12-26 — T002: contract tests first failed with 404 (no endpoint), now 15 pass with #129's draft, recovery and privacy tests and both composition tests; ci.py check passes. A full direct pytest run passed 3332 and failed 11; the 11 files' tests pass once .web/postcss.config.js exists, which this checkout lacks. Reading an expired draft writes nothing; a session of another tenant can't be issued.
- 2026-12-26 — T002 correction: only 7 of the 11 failures of that direct run had been traced to the missing .web/postcss.config.js. With the file present, the whole suite without browser tests now passes, 3355 tests, so all 11 had that cause.
- 2026-12-26 — T003: scope compared with the approved design and the full diff: unchanged. The 12 new tests failed first and now pass. Without personal drafts, Releases renders byte for byte as before. The 10 existing Releases and draft browser tests and ci.py check pass; ci.py check doesn't count the new tests, the direct run does. A scratch browser run covered open, compare, refresh, cancel, discard, a discard made stale by a second tab, and publishing with the card open. It found that an ended draft still showed its steps and discard button; fixed. T007 must keep that case.
- 2026-12-26 — paused after T003: Phase 2 done
- 2026-12-26 — resumed: T004 (automatic continuation 2, comment 8089558810)
- 2026-12-26 — scope comparison: issue #154, the approved design at 7675677 and the diff to 9b7f0e8 agree; T004 and T005 add no new impact, all evidence obligations stay (high-risk)
- 2026-12-26 — implement session: T004–T005 (Phase 3: US2 — go back to an earlier revision (P1))
- 2026-12-26 — T004: before the change 9 new cases failed because the action did not exist (422 instead of 200/409, no issue code, action not allowed in a receipt). The other refusal cases already passed, because an unknown action is refused too. The publish-blocker case had a fixture error then, so it was never seen failing for the missing action. All pass after the change. 3380 management tests outside the browser suite and ci.py check pass. A refused load leaves the whole store unchanged, checked for 10 refusals with and without a draft; live changes only on publish.
- 2026-12-26 — T005: before the change 10 tests failed because the load events did not exist; all 20 in the file pass after it. 3389 management tests outside the browser suite, 10 existing Releases and draft browser tests, ci.py check and verify_docs.py (130 diagrams) pass. A temporary browser run, not kept, loaded R2 without a draft, cancelled with Escape, was refused after another tab saved, replaced the draft with R1 and published it as R4; R3 stayed live until then, focus went to the result or back to the button, and nothing overflowed at 320 px. Light theme only; T007 covers both themes.
- 2026-12-26 — paused after T005: Phase 3 done
- 2026-12-26 — resumed: T006 (comment 8090138639 asks for T006, T007 and then converge in one session)
- 2026-12-26 — scope comparison: issue #154, the approved design at 7675677 and the diff to 5c4b0b5 agree; T006 and T007 add no new impact, all evidence obligations stay (high-risk). main (38435e8) was already merged
- 2026-12-26 — implement session: T006–T007 (Phases 4 and 5, at @marvinbuss's request in comment 8090138639)
- 2026-12-26 — T006 evidence: three new state tests failed first (no name on a row, no other-draft notice, colleague's row missing), then passed; 3394 management tests outside the browser suite, the 10 Releases and draft browser tests and ci.py check (1941 passed, 9 skipped) pass. Save draft says it on Agent Studio, the older community page, Settings and also Channels, because FR-003 covers every Save draft button and Channels has one too
- 2026-12-26 — T007 evidence: the keyboard journey passes in both themes with the contrast and axe checks, stacked cards at 1100 px and no overflow at 320 px. It found one defect: after publishing from Releases the list still called the old revision live; a state test and the journey failed first, then passed. It covers the published-draft bug from T003: with that bug put back it fails, because Discard whole draft is still there. Against the issue's images, all five steps now share one row and the discard buttons use the small button font. 3395 management tests outside the browser suite, 12 browser tests (this journey, Releases and drafts) and ci.py check (1941 passed, 9 skipped) pass
- 2026-12-26 — scope comparison: issue #154, the approved design at 7675677 and the full diff to a295022 agree. Spec and plan are unchanged and tasks.md differs only in its ticks. The live revision fix in T007 is inside FR-008 and FR-011. No new impact; all evidence obligations stay (high-risk)
- 2026-12-26 — implementation complete
- 2026-12-26 — converge pass 1 (full, initial; next=repair): head 43355186, tree 5b238695, base 38435e83, approval f178002a. All 60 keys compared (12 FR, 10 acceptance, 5 SC, 6 plan, 7 tasks, 15 constitution, 5 test groups); 2 open gaps, both in scope and matched to T003. Gap 1 (HIGH, partial, US1/AC4): after the author discards the whole draft, live is not selected; discard() in state/draft_review.py leaves the ended message and Show live revision. Gap 2 (LOW, partial, FR-008 with its edge case): when a colleague's draft changes the same item, only one notice at the top names it; the item itself is not marked
- 2026-12-26 — converge pass 1 checks (local): ci.py check exit 0 and verify_docs.py passed (470 documents, 130 diagrams) at 43355186; 3395 management tests outside the browser suite passed at a295022, which differs only in this ledger. The full browser suite was stopped unfinished after about 14 minutes, so it counts as unavailable; the 12 journey, Releases and draft browser tests passed for T007. A first ci.py check run failed only because the tree changed while it ran; the rerun passed
- 2026-12-26 — T003 reopened for the two gaps. Repair: first a failing state test each, then select live after the author's own whole-draft discard (a draft that ended elsewhere keeps its message) and mark the shared item. The next full pass needs the complete browser suite, run alone
- 2026-12-26 — paused in converge after pass 1: T003 repairs wait for a fresh session
- 2026-12-26 — resumed: T003, the two gaps of converge pass 1 (comment 8091028713)
- 2026-12-26 — scope reassessed on resume: issue, approved design at f178002 and full diff against main compared; no design drift, scope unchanged. Both repairs are inside US1/AC4 and FR-008. The history is complete again (fetch --unshallow), main has not moved
- 2026-12-26 — implement session: T003-T003 (Phase 2: US1, review my draft)
- 2026-12-26 — T003 repair 1 (US1/AC4): test_discarding_the_whole_draft_or_its_last_change_selects_live failed first in both cases (selected '' instead of the live revision), then passed. Discarding the whole draft, or its last change, now selects the live revision; its card says 'Draft discarded.' and takes the focus, without a button. A draft that ended elsewhere keeps its message and button
- 2026-12-26 — T003 repair 2 (FR-008): test_an_item_that_another_draft_changes_says_so_and_names_nobody failed first (summary 'Changed' without a mark), then passed. The item's row says that another draft also changes it; the notice at the top is left only for a failed check
- 2026-12-26 — T003 done again: 27 state tests and 12 browser tests (journey in both themes, Releases, drafts) pass; marker and discarded message also looked at in screenshots at 1280 and 320 px
- 2026-12-26 — scope reassessed on the final diff: only draft_review.py, draft_card.py, releases.py, their tests and the two guides changed; no design change
- 2026-12-26 — implementation complete
