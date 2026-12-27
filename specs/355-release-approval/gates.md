---
feature: 355-release-approval
issue: 355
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
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 355-release-approval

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

**Constitution X:** granted with the approval of the design at e3be1dd
([Q19 A](https://github.com/PerfectThymeTech/allegro/pull/435#issuecomment-8115971347)),
decided by Copilot under the standing instruction. It follows
[P355-C1 Q1 A](https://github.com/PerfectThymeTech/allegro/pull/435#issuecomment-8115612160),
decided by Copilot under the standing instruction.

- **Rationale:** the change is a reversible pre-production increment that works
  only in the disposable test host of #129.
- **Why it is inactive everywhere:** only the synthetic composition mounts draft
  routes. A deployed console refuses to start if approval is required, no
  environment file names the approver role, and nobody has it.
- **How to undo it:** revert the change and destroy the test host. No deployed
  draft can hold a request or decision before #298.
- **Deferred reviews:** security (who may decide on a colleague's draft, and the
  check in the publish path) and data and privacy (names and the free-text reason).
- **Owner and activation issue:** the Console drafts owner, in
  [#298](https://github.com/PerfectThymeTech/allegro/issues/298), before drafts
  are first activated or any affected live operation, whichever comes first.
- **Planned proof before merge (not deferred):** tests that every deployed
  composition serves none of the draft, request and decision routes, refuses the
  approval setting, and publishes as before with the settings absent. Pull request
  reviews are not deferred.

## Accepted risks

<!-- One bullet per accepted finding: `- <ID> (<SEVERITY>) <summary> — accepted by @user on YYYY-MM-DD: <reason>` -->

## History

- 2026-12-27 — agent decision (visual): Approval section between checks and release note; approver's card in the same right column — follows the issue's image and the existing layout
- 2026-12-27 — clarify round 1: 4 question(s) posted (P355-C1)
- 2026-12-27 — resumed: answers P355-C1; scope compared with issue #355, artifacts and full diff — unchanged, high-risk evidence kept; merged main
- 2026-12-27 — clarify round 1: 4 answered, 0 deferred (P355-C1 Q1-Q4: A) — decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from @marvinbuss's account, not his personal decisions
- 2026-12-27 — agent decision Q5 (audit): an open request ended by a change gets the same record as a lost approval — Q3 treats both alike
- 2026-12-27 — agent decision Q6 (rejection): it stays visible until the owner asks again — the owner needs the reason while fixing the draft
- 2026-12-27 — agent decision Q7 (visibility): every editor sees status and reason on a colleague's draft, only approvers get actions — the issue makes the reason visible to editors
- 2026-12-27 — agent decision Q8 (setting off): open requests have no effect and new requests and decisions are refused — publishing then works as with #166
- 2026-12-27 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-27 — clarify reopened before the plan: the code of #146 and the user card showed three gaps in the spec
- 2026-12-27 — agent decision Q9 (names): notifications keep the person's name for 30 days, as #146 decided — only the draft's own record can go with the draft
- 2026-12-27 — agent decision Q10 (user card): the approver role is listed only together with the editor role — alone it has no effect
- 2026-12-27 — agent decision Q11 (live moved on): an approver can still decide — publishing needs Update draft anyway, which ends an approval, so no extra rule is needed
- 2026-12-27 — clarify passed again; fresh scan of the changed spec found no remaining questions
- 2026-12-27 — agent decision Q12 (notification address): events can also address one person and leave one out — the issue asks that the owner gets the result, which a role alone can't do
- 2026-12-27 — agent decision Q13 (Terraform): only the role name is passed, and #297 adds the setting that requires approval — every deployed console refuses it until drafts are on
- 2026-12-27 — agent decision Q14 (page opened before a decision): a save gets the existing 409 and keeps the edits — otherwise it would end an approval the owner never saw
- 2026-12-27 — plan created or updated
- 2026-12-27 — tasks created or updated
- 2026-12-27 — analyze started: gates reset
- 2026-12-27 — analyze pass 1: 7 findings (1 CRITICAL, 3 MEDIUM, 3 LOW); no size finding; A1 (CRITICAL, missing Constitution X record) fixed as P355-C1 Q1 A directs: https://github.com/PerfectThymeTech/allegro/pull/435#issuecomment-8115612160
- 2026-12-27 — agent decision Q15 (A2, MEDIUM): a start without the role gets its own code approval_needs_role — the spec asks that the refusal names the setting
- 2026-12-27 — agent decision Q16 (A3, MEDIUM): T002 also proves that no deployed console serves the request and decision routes — the deferral needs that proof
- 2026-12-27 — agent decision Q17 (A4, MEDIUM): a decision can change only the approval part, and the approver never gets the draft's version or owner ID — keeps today's rule for colleagues' drafts
- 2026-12-27 — agent decision Q18 (A5, A6, A7, LOW): add docs/architecture.md, two field citations and api/drafts.py to plan and tasks — they were missing
- 2026-12-27 — tasks updated after analyze pass 1
- 2026-12-27 — analyze pass 2 on e3be1dd: no findings, no size finding, remediations of pass 1 verified
- 2026-12-27 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-27 — approval requested as Q19 for the design at e3be1dd; the clarify answers P355-C1 stay in spec.md and in questions.md at e3be1dd
- 2026-12-27 — approved for implementation (Q19 A) for the design at e3be1dd, with agent decisions Q5 to Q18 and the review deferral to #298 — decided by Copilot under the standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of marvinbuss as principle XI allows, not his personal decision: https://github.com/PerfectThymeTech/allegro/pull/435#issuecomment-8115971347
- 2026-12-27 — resumed: T001; merged main (#422); scope compared with issue #355, approved design and full diff — unchanged
- 2026-12-27 — T001 checked: scope unchanged against the approved design; 111 tests of the changed files pass, ruff and mypy are clean, and the management half of ci.py quick passes. The backend half did not finish in 400 seconds in this sandbox; no backend file changed. test_audit_privacy.py live composition case fails the same way without this change. The unit file is named test_release_approval_rules.py because pytest cannot collect two files with one name
- 2026-12-27 — T002 done: every publish passes one check in the configuration repository; one test sends page, access token, default prompts and drafts in each state, with the setting on and off. The tests failed before the change and pass after it, with the drafts, settings, live composition and settings contract tests, ruff, mypy and the management half of quick. The plain checkout still misses a generated frontend file for one entrypoint test, which passes in the workspace. The refused starts are tested through settings, fingerprint tool and live composition. Scope compared with issue, approved design and diff: unchanged.
- 2026-12-27 — T002 addition: the first run of quick failed on the sentence for the new rule. The sentence now also says what to do, and the wording test reads the rules of the repository too. Refused starts of console and prompts command open no Azure client. The management half of quick passes after that.
- 2026-12-27 — T003 done: the identity script creates the optional approver role, Terraform passes its name, and one stored notification reaches every approver except the owner; the result reaches only the owner. 23 tests failed before the change for the expected reasons; the Pester, Terraform and tools tests were first run after it. Now 206 console tests and 290 tools tests of the changed files, 36 Pester tests, the Terraform check, ruff, mypy and the management half of quick pass. Scope compared with issue 355, approved design and full diff: unchanged
- 2026-12-27 — T004 done: 98 unit tests in three files, 16 browser tests in five Releases and draft files, the management half of the quick checks, ruff and mypy pass; the keyboard journey passes in both themes. Scope compared with the issue, the approved design and the full diff: unchanged
- 2026-12-27 — T004 notes: the journey is in test_release_approval_page.py because pytest can't collect two files with one basename; smoke.py passes the approval option on to the fixture. The contrast helper reads flat colours only and can't measure the gradient of the shared primary button, so the approver's card with that button has the axe check, and the contrast check runs on the owner's page and on the approver's narrow page. The page was looked at in the light theme and in the dark theme when narrow, but not compared with the issue's image, which couldn't be downloaded here. The backend half of the quick checks didn't finish here; no backend file changed
- 2026-12-27 — T005 written but not ticked: the six guides are changed as the task lists them; the documentation check was still rendering diagrams when the session budget ended, and the quick checks haven't run on the guides. Next: run both, tick T005, then converge
- 2026-12-27 — paused after T004: session time budget
- 2026-12-27 — T005: the documentation check has now passed with 751 documents and 141 diagrams. Only the quick checks on the guides are open before the tick
- 2026-12-27 — paused after T004: session time budget
- 2026-12-27 — resumed: T005 quick checks, then converge. Scope compared with the issue, the approved design at e3be1dd and the full diff: unchanged, only ticks differ
- 2026-12-27 — T002 completed after a CI failure: the image job on 5cfbf30 timed out because the repository double in the image probe did not take the new approval setting, so the console refused to start. Production code was not affected. The rollback test fails without the change and all 6 image tests pass with it, run here against a locally built image
- 2026-12-27 — T004 completed: the comparison with the approved visual decision found parts missing on the page although T004 was ticked: the shield icon, the chip 1 required, an icon on each status and who asked on the approver card. All are added. The journey first failed on the missing name and then passed in both themes. 2 journey tests, 62 card and state tests, ruff and mypy pass
- 2026-12-27 — T005 done: documentation check passed with 751 documents and 141 diagrams. Quick checks passed: 1760 backend tests and the management half with 3807 collected tests, the latter rerun on the final page code
- 2026-12-27 — implementation complete. The ticks and the page fix were pushed before these entries because two steps ran at once
- 2026-12-27 — note: the messages of two commits are swapped. 20801be, titled docs, holds the page fix; 7d3da50, titled fix, holds the tick of T005
