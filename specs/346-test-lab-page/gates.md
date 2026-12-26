---
feature: 346-test-lab-page
issue: 346
awaiting: agent
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 4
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

# Gate ledger: 346-test-lab-page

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

- 2026-12-26 — scope: compared issue #346, #132 FR-001 to FR-009 and the current code; standard track (interaction and intent change), no access, data or interface change
- 2026-12-26 — clarify round 1: 3 question(s) posted (P346-1, spec at 39936cd0)
- 2026-12-26 — clarify round 1: 3 answered, 0 deferred (P346-1, comment 8083566006)
- 2026-12-26 — scope recheck: issue #346 unchanged; #142 now owns agent names for editors; standard track kept
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan created or updated
- 2026-12-26 — tasks created or updated
- 2026-12-26 — analyze cycle started; no earlier approval exists
- 2026-12-26 — analyze pass 1 at 91869600: F1 (HIGH) needs a human; F2 (LOW) settled
- 2026-12-26 — agent decision Q5 (F2, LOW): name the parts later issues add as expected differences in the visual check — Q1 already settled which parts are left out
- 2026-12-26 — analyze pass 2 at d5657e33: F1 (HIGH) still needs a human; F3 (MEDIUM) settled
- 2026-12-26 — agent decision Q6 (F3, MEDIUM): require ci.py check after every task — ci.py test does not run types, lint or code/tools/tests
- 2026-12-26 — analyze pass 3 at 0c80ee6a: 1 finding(s) posted as questions (F1, HIGH, as Q4 in P346-2)
- 2026-12-26 — scope recheck: issue #346 unchanged; #299 comment 7907602708 asks for a stricter recording check before activation, now named in the spec; standard track kept
- 2026-12-26 — analyze round 3: Q4 A (P346-2, comment 8083949397), decided by Copilot under the standing instruction and confirmed by @marvinbuss in comment 8088023425: keep today's recording rule; spec changed, so clarify and later gates reopened
- 2026-12-26 — clarify passed after 1 round(s); fresh scan after Q4 found no remaining questions
- 2026-12-26 — plan updated: Q4 settled, #299 recording check and threats named
- 2026-12-26 — tasks rechecked against the updated spec and plan; T001 to T004 unchanged
- 2026-12-26 — analyze passed after 4 pass(es) at a6658be4; waiting for approval
- 2026-12-26 — approval (Q7) and the separate review deferral to #299 (Q8) asked in round 4; nothing is deferred for the product page yet
- 2026-12-26 — approved for implementation by @marvinbuss: Q7, decided by him personally, design at a6658be4 (https://github.com/PerfectThymeTech/allegro/pull/348#issuecomment-8088023425)
- 2026-12-26 — review deferral Q8 A, decided by @marvinbuss personally (Constitution X, disabled increment; https://github.com/PerfectThymeTech/allegro/pull/348#issuecomment-8088023425): the privacy and security review and the management page owner review of the product page are deferred to #299. Owners: the privacy and security reviewer, and the management page owner. Rationale: the page merges and ships in the package but no environment selects v2. Planned proof: T004 and quickstart step 4. Due before v2 is first switched on (#297) or any affected live work, whichever comes first; findings must be fixed by then. Does not cover merging or activation
- 2026-12-26 — Q1 to Q4 confirmed by @marvinbuss personally (https://github.com/PerfectThymeTech/allegro/pull/348#issuecomment-8088023425). Q5 and Q6 stay Copilot's decisions: he approved the design that contains them, but they were not listed for him one by one
- 2026-12-26 — scope recheck after merging main (#182, #193, #320, #321, #335, #339): issue #346, #132 FR-001 to FR-009, the design approved at a6658be4 and the full diff compared; intent, scope and evidence obligations unchanged. The merge adds the v2 Channels switch next to _test, in the shape the plan uses; today's test page, live audio, test state and the test-session API are unchanged
- 2026-12-26 — implement session: T001 to T004 and converge. @marvinbuss asked for all tasks in one session (https://github.com/PerfectThymeTech/allegro/pull/348#issuecomment-8088023425), beyond the usual one phase; the time budget still applies
- 2026-12-26 — T001 seen failing before the move: the unit test (no module management_app.pages.test_lab) and the v2 rollback case for TST, INT, DEV and PRD ("Behind the scenes" missing). The changed browser expectations were not run before the move
- 2026-12-26 — T001 done: tests/browser/test_test_page.py passes unchanged; the recording case is now test_lab_denies_tester_only_but_answers_availability (tester-only answer per Q4). ci.py check passes (1935 tool tests, 9 skipped). ci.py test did not pass as one local command: it stopped in the backend at the latency case test_paired_latency_and_caller_parity[delayed] (median 3.87 ms against 3 ms) while other suites ran beside it. The backend equals main; the case passed in 2 of 3 reruns under load and on a quiet machine. The management tests ran separately: 149 browser and 3590 others passed; 11 failed because that run skipped the reflex init of ci.py, and their files pass in the ci.py workspace. CI on the pushed head has to confirm the single command
- 2026-12-26 — T002 done: 17 selected cases pass. In a scratch copy five rules were broken one at a time, and the matching cases failed each time. The management half of ci.py quick passes on the final code and ci.py check passes. The backend half was stopped after five minutes for time: the backend equals main, and all its tests had passed in the T001 runs, the latency case on rerun
- 2026-12-26 — T003 done: docs/management-frontend.md, docs/configuration-guide.md and docs/testing.md describe the product page, v2 off everywhere, Agent until #142 and #299 before v2 is switched on; diagram unchanged. ci.py check passes in full (1935 tool tests passed, 9 skipped)
- 2026-12-26 — T004 partial, step 4: management_shell defaults to legacy in Terraform and in the app settings; the only environment file and the management image do not select v2; container_apps.tf sets v2 only when management_shell is v2. management_app/api, code/infra and the shared test console files equal the base. Reverting T001 to T003 in a scratch worktree gives code and docs identical to the base. Page and invalid-selection tests pass on this branch (T002); still open: run them on the base
- 2026-12-26 — T004 partial, step 3: text session compared with the images in both themes at 1440 and 1180 px; header, session bar, thread, composer and side panel match in structure. Differences step 3 does not list: microphone right of the composer instead of a round button on the left, no keyboard hints or placeholder, a visible Message label and storage note, a framed thread, plainer avatars and bubbles. They come from the approved #132 page. T004 stays open until @marvinbuss accepts them or asks for changes; an agent must not settle this. Voice state not captured
- 2026-12-26 — paused after T003: session time budget
- 2026-12-26 — resumed: T004, then converge (https://github.com/PerfectThymeTech/allegro/pull/348#issuecomment-8088913016)
- 2026-12-26 — T004 answer A, decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not a personal decision of @marvinbuss (https://github.com/PerfectThymeTech/allegro/pull/348#issuecomment-8088913016): the look taken over from #132 is accepted and its differences from the images in #346 do not block the merge. They are now part of #142. A comparison of the voice session is not needed for this pull request. This replaces the earlier T004 note that only @marvinbuss could settle them
- 2026-12-26 — T004 step 3 done: accepted differences: (1) the microphone button is at the right of the composer instead of a round button at the left; (2) no keyboard hints and no placeholder, but a visible Message label and a storage note; (3) a framed thread with plainer avatars and bubbles. Everything else matches in the text session, both themes, 1440 and 1180 px, apart from the parts step 3 lists. Voice state not compared, as decided. Both screenshots are in the pull request
- 2026-12-26 — T004 step 4 done: v2 is off on main at 38435e83, on this branch at ce97d4a and after a trial revert (code and docs identical to main). On main its own 31 selection, rollback and registry cases pass; test_local_mode_keeps_the_existing_shell first failed there and here because a direct pytest run skips the web skeleton of ci.py, and passed on main once that was created. The nine cases from this branch for no selection (today's page) and invalid selections (start refused) pass against the code of main too. On this branch the other 38 pass directly; the local-mode case is left to ci.py test
- 2026-12-26 — scope recheck before closing implement: issue #346, the design approved at a6658be4 and the full diff to main at 38435e83 compared. spec.md and plan.md are unchanged and tasks.md differs only in four ticks. The moved page and script differ from the #132 copies only in imports, descriptions, types and line wrapping. Backend, infrastructure, management API, today's test page, its state and its audio engine equal main. No new impact and nothing outside the approved scope
- 2026-12-26 — ci.py test on f1a5b9f, its two halves run one after the other: backend 1929 passed. The first management run failed because this sandbox had no Chromium; after installing it, 3758 passed. Latency case test_paired_latency_and_caller_parity[delayed]: failed earlier at 3.87 ms against 3 ms while other suites ran beside it, passes in the backend run alone. ci.py check passes
- 2026-12-26 — implementation complete: T001 to T004
- 2026-12-26 — converge pass 1, initial, full: 45 keys compared on f1a5b9f with main at 38435e83. ci.py test, ci.py check and the v2-off comparison pass; the keyboard-only check fails. One gap, HIGH, FR-002 (also SC-001): every time the window regains focus, the page reloads although sign-in and roles are unchanged, which ends a running test and clears the thread. Seen with real Tab presses past the end of the page in a text and a voice test, and with a focus event while idle and live. Cause: lab_audio_js.py:567-575 compares the user with callerSessionStore, but the build holds one copy of that store per compiled module and the copy the script reads is still empty, so the comparison always fails. The #132 fixture has the same handler; its tests send focus only after a role change. next=repair, new task T005
- 2026-12-26 — paused in converge after pass 1: T005 needs its own session (failing test, fix, full management run); main at 38435e83 has nothing new to merge
- 2026-12-26 — resumed: T005, then converge pass 2 (https://github.com/PerfectThymeTech/allegro/pull/348#issuecomment-8089862615)
- 2026-12-26 — scope recheck on resume: issue #346, the design approved at a6658be4 and the full diff to main at 38435e83 compared. spec.md and plan.md are unchanged; tasks.md differs in ticks and the added T005 only. T005 restores approved behavior (FR-002) in the moved script. No new impact; main has nothing new to merge
- 2026-12-26 — T005 test first: test_lab_window_focus_reloads_only_for_another_user (focus while idle, in a text and a voice test run with the keyboard only, and after End; then a changed user) fails in both cases on the script of 779e8a1, because the page reloads and the test ends; the changed-role case passes there. My first version expected a fresh page after a user change; the page shows Unavailable instead, because the server ties a browser tab to its first user (ReflexEventGuard). The test now expects that
- 2026-12-26 — T005 fix: the script remembers the user it was opened for and compares with that. Both new cases and all 38 cases of test_test_lab.py pass; a changed role and a changed user still close the page. If the first session read fails, the next focus reloads the page, as it cannot prove the user is unchanged
- 2026-12-26 — ci.py check passes with T005. ci.py test, its two halves run side by side: backend 1929 passed, including the latency case of test_record_capacity.py, so no separate run was needed; management 3760 passed
- 2026-12-26 — implementation complete: T001 to T005
