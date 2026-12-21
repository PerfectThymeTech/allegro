---
feature: 132-test-lab-conversation
issue: 132
awaiting: agent
clarify: passed
clarify_rounds: 2
plan: done
tasks: done
analyze: passed
analyze_passes: 2
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: converged
converge_passes: 3
converge_gap_passes: 1
review_rounds: 3
updated: 2026-12-21
---

# Gate ledger: 132-test-lab-conversation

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

- 2026-12-20 — Specified the single-channel Test Lab candidate for #132 under #176. Enhanced track: review post-End display and tester-only name access before intent approval.
- 2026-12-20 — clarify round 1: 5 question(s) posted
- 2026-12-20 — Specification rewrite requested in [PR #294](https://github.com/PerfectThymeTech/allegro/pull/294#issuecomment-7896798002) against [#132](https://github.com/PerfectThymeTech/allegro/issues/132) as updated 2026-12-20 23:34 UTC. Invalidated clarify through converge, cleared approval and superseded all five open questions from 91cd7d2 without answers. History, decisions and completed round counts retained.
- 2026-12-20 — clarify round 1: 2 question(s) posted after fresh scan of 6b2d34d: confirm visual structure and decide tester-only name disclosure. No answers, new permissions or approval recorded.
- 2026-12-20 — clarify round 1: 2 answered, 0 deferred. [@marvinbuss on PR #294](https://github.com/PerfectThymeTech/allegro/pull/294#issuecomment-7896975645) chose Q1 A and Q2 A against 3248555: panel right then below at ≤1180 px; no new tester disclosure. Clarification only.
- 2026-12-20 — clarify round 2: 1 question posted. FR-006 and SC-002 need a screen-reader announcement boundary because timed voice fragments do not identify completed turns.
- 2026-12-21 — clarify round 2: 1 answered, 0 deferred. [Q1 A on PR #294](https://github.com/PerfectThymeTech/allegro/pull/294#issuecomment-7897162907) sets the display-only one-second boundary and earlier speaker-change/end flush. No approval.
- 2026-12-21 — clarify passed after 2 round(s); fresh scan found no remaining questions. All three human decisions recorded, requirements checklist 16/16.
- 2026-12-21 — plan created or updated. Enhanced: post-End visibility needs independent privacy/security and management review before intent approval. Local fixture binding only; no review deferral or activation. See plan.md and quickstart.md for recovery and proof.
- 2026-12-21 — tasks created or updated: 11 unchecked tasks across six phases. Test first within each green push; synthetic fixtures only.
- 2026-12-21 — analyze passed after 1 pass(es); waiting for approval. Design b11eec0: 9/9 FR and 3/3 SC mapped to 11 tasks, 10/10 constrained fields cited; no unresolved findings or accepted risks. Checklist 16/16. This is artifact consistency, not domain review or implementation evidence.
- 2026-12-21 — Open approval question for b11eec0. Await independent privacy/security and management page owner review evidence before intent approval (Constitution X–XI). No deferral, implementation or rollout authorized.
- 2026-12-21 — Analyze pass 1 at bb3260d: [@marvinbuss Q1 B](https://github.com/PerfectThymeTech/allegro/pull/294#issuecomment-7897505061) requests design changes only. Reopen analysis for a reversible synthetic fixture and proposed review timing. No intent approval or deferral; spec and clarification decisions unchanged.
- 2026-12-21 — Plan updated; tasks, analysis and approval reset. Enhanced (X–XI), proposal only: unlike shared code, the synthetic test host and candidate are outside release packages, use no live data and can be removed without migration. Before merge require [tests and configuration comparisons](quickstart.md#inactivity-before-merge) for every registry and environment including the int shell, missing/invalid settings, upgrade and rollback, unchanged effects and verified teardown.
- 2026-12-21 — No deferral granted. Only with explicit fixture intent approval could the independent privacy/security owner (visibility, consent and purge) and independent management page owner (access, cleanup, replacement and rollback) review later. Test Lab page owner tracks both resulting-revision decisions and blocker resolution in [#299 under #132](https://github.com/PerfectThymeTech/allegro/issues/299) before first activation or any affected live operation, whichever comes first. If isolation or reversal is uncertain, require reviews before approval; stop on changed evidence. PR reviews remain mandatory.
- 2026-12-21 — Tasks updated for c02a04d: 11 stable IDs, all unchecked. Pin release baselines before fixture opt-in, confine candidate code to tests, require negative controls, package and environment comparisons and rollback evidence before merge.
- 2026-12-21 — Analyze passed after 2 passes; waiting for approval. Revision 1517320: 9/9 FR, 3/3 SC, 10/10 constrained fields covered across 11 unchecked tasks; checklist 16/16. No unresolved findings or accepted risks. This checks design consistency, not inactivity, domain review or qualification. The spec’s pre-approval review rule stands unless the human explicitly grants the proposed X exception for this fixture only.
- 2026-12-21 — Pass 2 Q1 open for design 1517320: one fixture intent and explicit deferral decision. A bare approval is not deferral. No approver, implementation, live binding, recording, deployment, activation or merge authorized.
- 2026-12-21 — Pass 2 Q1 A: [@marvinbuss approved](https://github.com/PerfectThymeTech/allegro/pull/294#issuecomment-7897734046) the fixture-only spec, plan and T001–T011 at 1517320553b36d49ce33b76c5732f80c24e93d16 (checklist 16/16). Explicit Constitution X deferral of privacy/security and management page-owner design reviews only: the reversible local synthetic host and candidate stay outside release packages. Preserve one-second display timing, tester restrictions, confirmed cleanup and purge.
- 2026-12-21 — The Test Lab page owner must record both independent reviewers’ resulting-revision decisions, redacted evidence and blocker resolution in [#299](https://github.com/PerfectThymeTech/allegro/issues/299) before first activation or any affected live operation, whichever comes first. Before merge require [isolation and teardown proof](quickstart.md#inactivity-before-merge), unchanged shipped registries and every environment including int through upgrade and rollback, CI and independent PR reviews. Stop and reassess if isolation or rollback is uncertain. No live binding, recording, deployment, activation or merge.
- 2026-12-21 — implement session: T001–T002 (Phase 1: preserve the shipped baseline)
- 2026-12-21 — T001: disposable frame, entrypoint and status suites passed. Tested RELEASE/LEGACY/V2, synthetic INT/DEV/TST/PRD, missing and invalid display, mismatched fingerprints and restored console. Project check passed on stable rerun (1246 passed, 5 skipped). Full test: backend passed; browser failures before Chromium setup. Frontend preparation and targeted editor browser and five-slot retries passed. Full rerun pending; final package and environment proof remains T010.
- 2026-12-21 — T002: all eight role/switch cases covered for ticket, socket and unbound availability, plus configuration GET/PUT and switch withdrawal before socket upgrade. Focused contracts, project check (1246 passed, 5 skipped) and full test rerun (1154 backend passed, management including Chromium passed) succeeded. No shipped code or environment changes.
- 2026-12-21 — Baseline distinction for T004/T006: the existing unbound browser availability probe returns no-store 200 with available=false for tester alone even with the switch off. This is not admission or proof of FR-001 for the candidate. At fixture opt-in, require the server to deny that case before any simulated availability lookup; verify both switch settings. Preserve shipped behavior and stop if a shared change is needed.
- 2026-12-21 — paused after T002: Phase 1 done. Baselines 003a42db and 74355909; resume T003 in the isolated fixture only.
- 2026-12-21 — resumed: T003 from 8bd48429
- 2026-12-21 — implement session: T003 (Phase 2: Foundation — isolated, accessible mount)
- 2026-12-21 — T003 against 4dea47dd: both new tests failed before tests.lab_page existed. All 100 frame and entrypoint tests passed with disposable PostCSS setup. Verified v2 copy, legacy refusal, unchanged shipped bindings and redirect, guarded idle markup, notices, control order and 1180 px grid rule. Only unit tests import the unselected candidate; no host or engine wiring. Frontend preparation, check (1246 passed, 5 skipped; complete Git history restored for publication check) and full test (1154 backend passed, management including Chromium passed) succeeded. Candidate browser journeys and final isolation proof remain pending.
- 2026-12-21 — paused after T003: Phase 2 done. Fixture 9f7ec2f0 is unselected. Resume T004 with opt-in and keyboard Text tests; keep the fixture-only availability guard requirement from T002.
- 2026-12-21 — resumed: T004 from 1ffb2b7d
- 2026-12-21 — implement session: T004–T005 (Phase 3: US1 — keyboard Text)
- 2026-12-21 — T004 against 1ffb2b7d: missing opt-in failed first. All 53 smoke tests and three Chromium journeys passed: denied probe before lookup, idle reload, IME and keyboard input, UTF-8 boundaries, one ticket and submit after ready, no mic, double-click focus and exit notice. Check passed (1252 passed, 5 skipped), full Test passed (1154 backend and disposable management suite including plain v2). No shipped binding changed.
- 2026-12-21 — T005 against ec84c21c: first run failed on missing bubbles, completion mutations and scroll preservation. 94 focused tests passed including live fixture greeting, interleaved replies, hostile formatting, progress and condensation, bounded overflow, handover clock and purge. The existing snapshot supplies IDs only: neutral Agent, no configuration lookup. Verified DOM mutations, not screen-reader speech. Check passed (1252 passed, 5 skipped); full Test passed (1154 backend plus management including Chromium).
- 2026-12-21 — paused after T005: Phase 3 done. Keyboard Text in the local synthetic fixture only (ec84c21c, 654b44b6); main current, local draft SDD check passed, CodeQL Python clean. Resume T006–T007 for simulated Voice. Final isolation, rollback, CI and independent reviews remain required; no activation.
- 2026-12-21 — resumed: T006 from 0c81b256
- 2026-12-21 — implement session: T006–T007 (Phase 4: US2 — Voice and local controls)
- 2026-12-21 — T006 against 0c81b256: three new journeys initially failed on disabled Voice. 98 focused tests passed with synthetic media, permission denial to Text, discarded late tracks, failed probe, fresh opt-in, keyboard device fallback and independent mutes with audio.played. The synthetic runtime confirmed no recording. Check passed (1252 passed, 5 skipped); full Test passed (1154 backend plus management including Chromium).
- 2026-12-21 — T007 against 22b64582: four failing clock/PCM cases before implementation. 201 focused tests passed including 1499/1500 ms, late callbacks at 1000 and 1500 ms, handover, speaker change, service goodbye, departure suppression, transcript limit and the compiled #128 clip with at most 120 normalized bars. Checked consent reset synchronously before pagehide could unmount the switch. DOM mutations only, not device or screen-reader qualification. Check passed (1252 passed, 5 skipped), full Test passed (1154 backend plus management including Chromium).
- 2026-12-21 — paused after T007: Phase 4 done. Synthetic Voice only (22b64582, a4129248); main current, draft SDD check passed and CodeQL Python clean. Resume T008–T009 for confirmed End, purge and fresh replacement. No shipped binding or recording activation. Isolation and rollback proof, CI and independent reviews still required.
- 2026-12-21 — resumed: T008
- 2026-12-21 — implement session: T008–T009 (Phase 5: US3 — review End and start fresh)
- 2026-12-21 — T008: eight red cases before implementation; 209 focused tests passed after the fixture End and receipt fence, prompt media disposal and read-only/purge changes. Check passed (1252 passed, 5 skipped); Test passed (1154 backend plus management). No shipped change.
- 2026-12-21 — T009: chooser journey failed first; 211 focused cases passed with both directions, fresh IDs and consent, Cancel/Escape, duplicate confirmations and delayed/missing receipts. Check passed (1252 passed, 5 skipped); Test passed (1154 backend plus management). Synthetic host only.
- 2026-12-21 — Phase 5 complete (7cacd0f8, fddcaec9). Main current, draft SDD check passed. Secret scans clean; CodeQL skipped test-only changes. T010–T011 still require isolation and rollback proof including int, guidance and full verification. No shipped activation; CI and independent reviews remain required.
- 2026-12-21 — paused after T009: session time budget
- 2026-12-21 — resumed: T010
- 2026-12-21 — implement session: T010–T011 (Phase 6: Cross-cutting verification and guidance)
- 2026-12-21 — T010 · SC-001–003: reproduced stale idle draft after tester-only withdrawal; removed the fixture-only session-ID guard on focus. 342 focused tests passed, including 20 theme/motion/width combinations, keyboard/dialog/tabs, private marker checks (URLs, storage, Reflex transport and logs), simulated ten-minute expiry and host teardown. Frontend, Quick, Check (1252 passed, 5 skipped) and Test (1154 backend plus management) passed.
- 2026-12-21 — T010 · Inactivity evidence for Test Lab page owner (#299): archived 4dea47dd → 9eed406c → 4dea47dd; T010 changes only fixture/tests and ledger/tasks. Byte-identical management wheels (SHA-256 prefix d4b73ec87267; 93 application files, 3 metadata) and release route manifests (3732e28d1df1). All three compiled builds contained Start published test and no lab markers. Docker inputs exclude tests; unchanged application, assets, locks, backend, contracts and infrastructure (tree 3a96157c), including every int binding (only environment, tree c17c0292). No new shipped selector, permission, resource, recording, storage or live effect.
- 2026-12-21 — T010 · Settings/entry point/frame tests: 148 → 157 → 148 passed. Eight matching browser checks passed on each leg (sign-in, aliases, roles, Text, Stop and departure). Default RELEASE = LEGACY; plain V2, including synthetic INT, retained the published console without fixture opt-in. Missing/partial/invalid/valid labels and mismatched reviews exercised with existing safe refusals or baseline console. Local comparisons only; repeat on packaging/base change. Independent PR reviews and CI remain merge gates; #299 domain decisions still required before activation or affected live work.
- 2026-12-21 — T011: verified 323 documents and rendered all 113 Mermaid diagrams. Checked the three guides distinguish shipped Stop from fixture End, describe cleanup, retry, privacy and rollback without activation steps, and assign actual device and screen-reader checks to the page owner before release.
- 2026-12-21 — implementation complete
- 2026-12-21 — Convergence pass 1 at 438fd5c4: checked FR-001–009, SC-001–003, three journeys and T001–T011. F1 (high, partial): status() rejects a service ending notice at the row or byte limit; finish() catches it while the fixture keeps the thread and shows only Ended. Appended T012 for a fixture-only regression and bounded fallback.
- 2026-12-21 — paused in converge after pass 1: Phase 6 done; T012 in Phase 7 requires a fresh implement session. Main remains 4dea47dd. CodeQL: no Python alerts. CI and independent reviews remain required; no live action authorized.
- 2026-12-21 — resumed: T012
- 2026-12-21 — implement session: T012 (Phase 7: Convergence)
- 2026-12-21 — T012: both new ending cases failed independently before the fix, while four normal endings passed. The fixture now shows the existing reason in its status hint only when the thread cannot add it. Focused browser and unit suites passed, including purge after replacement and departure. Frontend passed; Check passed (1252 passed, 5 skipped); Test passed (1154 backend plus management). Shared engine, packaging and environment inputs unchanged.
- 2026-12-21 — implementation complete
- 2026-12-21 — Convergence pass 2 at a1d1639a: F1 closed. No remaining gaps across FR-001–009, SC-001–003, three journeys and T001–T012. Repeated Check and Test passed; CodeQL found no Python alerts. T010 isolation evidence remains applicable (base 4dea47dd, no packaging or environment change). CI and independent PR reviews required before merge; both deferred reviews in #299 remain due before activation or affected live work.
- 2026-12-21 — converged after 2 passes; tests green
- 2026-12-21 — review round 1: 1 applied, 0 rejected, 0 escalated
- 2026-12-21 — review fixes a13e8f28 (neutral Agent attribution unless authorized; stale names cleared in bar, bubbles and announcements) and 80c82947 (T009 server-ended replacement race), merged main 598b3461 in 010ae84e. Local Windows: tests/browser/test_test_lab.py 37/37 passed; mutation reverting the SERVER_ENDS replacement restart failed the 3 complete-cleanup race cases as expected; test_test_console_formatting.py 25/25 passed; ci.py check hooks all passed, code/tools/tests 1247 passed and 1 load-timing flake (test_real_renderer_deadline_reaps_hanging_launcher_and_child) passed twice on isolated rerun; verify_docs 333 documents, 113 diagrams passed. Full ci.py test left to PR CI.
- 2026-12-21 — converged after 3 pass(es); tests green
- 2026-12-21 — review round 2: 1 applied, 0 rejected, 1 escalated
- 2026-12-21 — review round 3: 1 applied, 0 rejected, 0 escalated. Rechecked landed T009 regression 80c82947: maintainer reported 62/62 browser tests passed at 2c404fde, including all six race cases (PR #294, discussion_r5006777090). Git verified the runnable tree is unchanged; only this ledger differs. No browser rerun in triage.
