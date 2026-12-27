---
feature: 416-publish-shown-draft
issue: 416
awaiting: agent
clarify: passed
clarify_rounds: 0
plan: done
tasks: done
analyze: passed
analyze_passes: 5
accepted_risks: 0
approval: approved
approved_by: marvinbuss
implement: done
converge: in-progress
converge_passes: 0
converge_gap_passes: 0
updated: 2026-12-27
---

# Gate ledger: 416-publish-shown-draft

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

- 2026-12-27 — clarify passed after 0 round(s): issue #416 settles the outcome, the ID and version, the reload, the names and the exclusions; spec 154 (edge case on a draft that ended elsewhere) settles what the page shows when the draft is gone, and spec 166 (FR-003, FR-009) the note and the refused publish. Nothing visual is new, so no question is open.
- 2026-12-27 — agent decision (visual): the message for a changed draft appears where the card already says why an action did nothing; no new element, and the sentence is announced there already.
- 2026-12-27 — agent decision Q1 (F1, MEDIUM): the contract, plan and T001 say 403 for an unknown query field and allow the two new fields for the check only; that is what the existing access check does and it stays strict.
- 2026-12-27 — agent decision Q2 (F2, LOW): T001 also covers the draft replaced between check and Publish on the page; acceptance scenario 2 had only a server test.
- 2026-12-27 — analyze pass 1: 2 findings (F1, F2), both fixed. Pass 2 at 000880ad: every requirement FR-001 to FR-005, both stories and SC-001 and SC-002 are covered by T001 to T004; plan, contract and code agree; no constitution conflict; size within limits; no findings.
- 2026-12-27 — waiting for approval (Q3) of spec, plan and tasks at 000880ad.
- 2026-12-27 — Q3: A, spec, plan and tasks at 000880ad approved in https://github.com/PerfectThymeTech/allegro/pull/452#issuecomment-8122424458: decided by Copilot under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from the account of marvinbuss as principle XI allows since version 8.1.0, not a personal decision of his. It includes the visual decision and the agent decisions Q1 and Q2, not merging or switching drafts on.
- 2026-12-27 — scope reassessed before the first code change, after merging main at e71833f: changed. Issue 416 and specs 154 and 166 are unchanged, but the approved spec and contract say that only one page uses the check request. The Overview of 173 (pull request 443) also reads it, without an ID or a version, so requiring them would break its draft summary. The design had missed this caller, although it was on main before. No code was written; clarify, plan, tasks, analyze and approval reopened.
- 2026-12-27 — clarify passed again: a fresh scan of issue 416 and specs 154, 166 and 173 leaves no question. Spec 173 already settles what the Overview shows, so FR-006 only keeps it.
- 2026-12-27 — plan and tasks corrected: the check takes the ID and version together or neither, so the request of the Overview stays valid and its code unedited; publish still requires the ID. Rejected: both required for every caller, which would give the Overview one more read and a false error when the draft changes in between. A search of the code found two callers of the check, Releases and the Overview, and one of publish, Releases.
- 2026-12-27 — analyze pass 3, complete: 1 finding. F3 (MEDIUM), tasks.md T001: today the access check refuses the two query fields with 403, so the stated failure of 200 for draft B can't be observed that way.
- 2026-12-27 — agent decision Q4 (F3, MEDIUM): T001 states the failure that the code really gives, 403 instead of 409; otherwise the reproducer would fail for another reason than the approved one.
- 2026-12-27 — analyze pass 4, complete: 1 finding. F4 (LOW), spec.md, security fact: it said that no new request is allowed, but the check accepts two fields that it refuses today.
- 2026-12-27 — agent decision Q5 (F4, LOW): the security fact now says that the two fields only narrow what the check answers. Wording only: no requirement, scope value or answer changes, so clarify and plan stay valid.
- 2026-12-27 — analyze pass 5 at 21b9cfd, after merging main at 9d418da: every requirement FR-001 to FR-006, both stories and SC-001 and SC-002 are covered by T001 to T004; plan, contract and code agree; no constitution conflict; size within limits; no findings.
- 2026-12-27 — analyze passed after 5 pass(es); waiting for approval (Q6) of the corrected spec, plan and tasks at 21b9cfd. The approval in Q3 no longer applies.
- 2026-12-27 — Q6: A, the corrected spec, plan and tasks at 21b9cfd approved in https://github.com/PerfectThymeTech/allegro/pull/452#issuecomment-8122614428: decided by Copilot under the standing instruction https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685, posted from the account of marvinbuss as principle XI allows since version 8.1.0, not a personal decision of his. It includes the visual decision and the agent decisions Q1, Q2, Q4 and Q5, not merging or switching drafts on.
- 2026-12-27 — scope reassessed before T001: main has no newer commit than the merged 9d418da; issue 416, specs 154, 166 and 173 and the design at 21b9cfd are unchanged, and no code differs from main. Same scope.
- 2026-12-27 — reproduction {"requirement":"specs/166-release-publish-card/spec.md#FR-009","test":"code/management/tests/contract/test_drafts.py::test_only_the_shown_draft_is_checked_and_published","revision":"snapshot:aba516731550f631b96e88142db19656bd2a910393932c34c0f69b6b86a7a795","expected":"The card checks and publishes only the draft that the page shows; otherwise nothing is published, the card says that the draft has changed and loads it again. A refused update names the refused item.","actual":"The check with the ID and version of the discarded draft answers 403 instead of 409, because the request cannot name a draft yet. The page requests the check without ID and version and publishes without the ID.","result":"fail"}
- 2026-12-27 — T001 commit: the contract test of T003 is already in it, because the evidence for the reproducer is tied to its whole test file. Existing publish tests in that file name the shown draft, so 17 of them fail until T002; the test of T003 fails until T004.
- 2026-12-27 — scope reassessed before T002: issue 416, linked specs and the approved design at 21b9cfd are unchanged; the diff holds only the tests of T001 and T003 and the ledger, and the planned change is steps 1 and 2 of the plan. Same scope.
- 2026-12-27 — T002: the six shown draft tests pass; of the T002 selection 888 tests outside the browser and 43 in the browser pass, and only the reproducer of T003 fails, as planned until T004. The Overview state and its tests are unedited.
- 2026-12-27 — regression {"requirement":"specs/166-release-publish-card/spec.md#FR-009","test":"code/management/tests/contract/test_drafts.py::test_only_the_shown_draft_is_checked_and_published","revision":"snapshot:e0f2334cd1d27bf16063a4a16529e40b3eeaf086aa5bcaf2a985eaab99477bda","expected":"The card checks and publishes only the draft that the page shows; otherwise nothing is published, the card says that the draft has changed and loads it again. A refused update names the refused item.","actual":"The card checks and publishes only the draft that the page shows; otherwise nothing is published, the card says that the draft has changed and loads it again. A refused update names the refused item.","result":"pass"}
- 2026-12-27 — scope reassessed before T003 and T004: issue 416, linked specs and the approved design at 21b9cfd are unchanged; the diff holds T001, T002 and the contract test of T003, and what follows is step 3 of the plan. Same scope.
- 2026-12-27 — T003 reproduces FR-003 of specs/166-release-publish-card before the fix: the errors of a refused update have no name, and the card names the agent at the same place in the older draft instead of the refused one, also when the server sends no name. The case of a refused name already passes and guards the fix.
- 2026-12-27 — regression {"requirement":"specs/166-release-publish-card/spec.md#FR-009","test":"code/management/tests/contract/test_drafts.py::test_only_the_shown_draft_is_checked_and_published","revision":"snapshot:4bca0b3a61738d2c1778a8c39a5479e751f3cde1f7ee55734dabbf56edda8f63","expected":"The card checks and publishes only the draft that the page shows; otherwise nothing is published, the card says that the draft has changed and loads it again. A refused update names the refused item.","actual":"The card checks and publishes only the draft that the page shows; otherwise nothing is published, the card says that the draft has changed and loads it again. A refused update names the refused item.","result":"pass"}
- 2026-12-27 — T004: the T003 command passes, all 4005 contract and unit tests pass, and ci.py check passes. The code of T004 is in the preceding commit, whose message is a generic push message without the issue reference, because the commit and the push ran at the same time; this commit adds the tick and the evidence.
- 2026-12-27 — scope reassessed against the final diff: issue 416, specs 154, 166 and 173, the design approved at 21b9cfd and the full diff to main at 9d418da agree. Three source files, four test files and one documentation page changed, as planned; no new page, setting, endpoint or stored field, and the Overview is unedited. Same scope and evidence.
- 2026-12-27 — implementation complete
