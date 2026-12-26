---
feature: 340-cosmos-strong-consistency
issue: 340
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
converge_passes: 0
converge_gap_passes: 0
review_rounds: 0
updated: 2026-12-26
---

# Gate ledger: 340-cosmos-strong-consistency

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

- 2026-12-26 — spec created from issue #340 and its decision; requirements checklist 13/16, the rest wait for FR-004
- 2026-12-26 — clarify round 1: 1 question(s) posted (P340C1). The issue decision settles the account level; Q1 asks about a consequence it does not mention: Session reads on a Strong account lose the client's session token.
- 2026-12-26 — resumed: integrate P340C1 answer (Q1: A). Reassessed scope: issue, decision and diff unchanged; the answer widens FR-004 and replaces 'adapters stay as they are' for Session readers in the management application. Recording-audit reader impact stays internal; standard track unchanged.
- 2026-12-26 — clarify round 1: 1 answered, 0 deferred. Q1: A by @marvinbuss (https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8083331948); FR-004 now covers every management reader that requests Session.
- 2026-12-26 — clarify passed after 1 round(s); fresh scan found no remaining questions
- 2026-12-26 — plan created or updated
- 2026-12-26 — tasks created or updated
- 2026-12-26 — analyze pass 1 at a0cc1122: 3 findings (F1, F2 MEDIUM; F3 LOW); no constitution conflict; size within limits
- 2026-12-26 — agent decision Q2 (F1, MEDIUM): run the recording tests with ci.py test — docs/testing.md forbids management pytest in the tracked project
- 2026-12-26 — agent decision Q3 (F2, MEDIUM): observe the T001 failure with terraform test in the module — verify_terraform.py does not name the failing run
- 2026-12-26 — agent decision Q4 (F3, LOW): T001 states that the failure message names the Strong reads the applications request — US1/AC2 asks for it
- 2026-12-26 — analyze pass 2 at 1338459: 0 findings; every requirement has a task; #335 still open, so evaluation_store.py is not included
- 2026-12-26 — analyze passed after 2 pass(es); waiting for approval
- 2026-12-26 — approval question Q5 posted (round 2) for design revision 1338459
- 2026-12-26 — approved for implementation by @marvinbuss's account (https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8083565556), Q5: A, for design revision 1338459 with agent decisions Q2 to Q4. Decided by Copilot under his standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not a personal review by him. No merge and no Azure access authorized.
- 2026-12-26 — scope reassessed before implementation: issue, decision, linked authority and design at 1338459 unchanged; merging main (#319) changed no file in this scope; #335 still open
- 2026-12-26 — approval for 1338459 reset: once it was recorded, the check reported 'missing evidence: plan' although the plan was unchanged (agentic-engineering#323). As directed in https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8083331948, only the reason in the plan's Evidence line changed, to 'Previously approved full design'. A plan change reopens tasks, analyze and approval. No implementation started.
- 2026-12-26 — tasks rechecked against the corrected plan: no task changes needed
- 2026-12-26 — analyze pass 3 at df71fe6: 0 findings; every requirement has a task and every cited location holds after merging main; #335 still open
- 2026-12-26 — approval question Q6 posted (round 3) for design revision df71fe6
- 2026-12-26 — approved for implementation by @marvinbuss's account (https://github.com/PerfectThymeTech/allegro/pull/345#issuecomment-8083811976), Q6: A, for design revision df71fe6 with agent decisions Q2 to Q4. Decided by Copilot under his standing instruction (https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), not a personal review by him. No merge and no Azure access authorized.
- 2026-12-26 — scope reassessed before implementation: issue, decision, linked authority and design at df71fe6 unchanged; the diff holds feature artifacts only; main has not moved; #335 not on main
- 2026-12-26 — implement session: T001–T003 (Phase 1: Account level)
- 2026-12-26 — reproduction {"requirement":"docs/acceptance/us2.md#L91-L92","test":"code/infra/terraform/modules/data-store/tests/data_store.tftest.hcl::account_supports_the_strong_reads_applications_request","revision":"snapshot:d5e072997fc5188b0998f9c0c2d25758b5394cffffb734dbd7d3138cacf74804","expected":"The data store account is created with Strong consistency, the level its live-authority readers request. The Azure account must actually support Strong consistency; no weaker-consistency fallback is provided.","actual":"terraform test in the module: 10 passed, 1 failed. Only this run failed, because the planned consistency level is Session instead of Strong.","result":"fail"}
- 2026-12-26 — regression {"requirement":"docs/acceptance/us2.md#L91-L92","test":"code/infra/terraform/modules/data-store/tests/data_store.tftest.hcl::account_supports_the_strong_reads_applications_request","revision":"snapshot:d1f1d96ec73dc221fe998bbe59c9698f8fa995bee6c61c3af3ee19748c4c8220","expected":"The data store account is created with Strong consistency, the level its live-authority readers request. The Azure account must actually support Strong consistency; no weaker-consistency fallback is provided.","actual":"terraform test in the module: 11 passed, 0 failed. The unchanged test passes because the planned consistency level is Strong. verify_terraform.py check: 107 native tests and the configuration scan passed.","result":"pass"}
- 2026-12-26 — T003: README matches research R1 to R3. Document and link validation of verify_docs.py passed locally; its diagram rendering needs the prepared Chromium and is left to CI (no diagram changed)
- 2026-12-26 — correction to T003: verify_docs.py doesn't cover module READMEs, here or in CI. The README passed the same document and link validator when run on it directly, and both Microsoft Learn anchors exist
- 2026-12-26 — paused after T003: Phase 1: Account level (User Story 1 and 2, P1) done
- 2026-12-26 — resumed: T004
- 2026-12-26 — scope reassessed before T004: issue, decision, Q1 answer and design at df71fe6 unchanged; the diff is T001 to T003 plus feature artifacts; #335 not on main, so evaluation_store.py is left out
- 2026-12-26 — implement session: T004 (Phase 2: Recording-audit reader)
- 2026-12-26 — regression {"requirement":"docs/acceptance/us2.md#L91-L92","test":"code/infra/terraform/modules/data-store/tests/data_store.tftest.hcl::account_supports_the_strong_reads_applications_request","revision":"snapshot:2729c5e8303a1f2a50846be9314d8c01dd5d5a53c36a373a02dc0f66056123d0","expected":"The data store account is created with Strong consistency, the level its live-authority readers request. The Azure account must actually support Strong consistency; no weaker-consistency fallback is provided.","actual":"terraform test in the module, on the final code with T004 staged: 11 passed, 0 failed. The unchanged test passes because the planned consistency level is Strong.","result":"pass"}
- 2026-12-26 — T004: with only the test double changed, the recording tests failed because the reader still asked for Session. After the reader asked for Strong, those tests, ci.py check and the full ci.py test passed locally, and so did verify_docs.py with its diagrams. No reader in management_app asks for Session and no text describes the account that way
- 2026-12-26 — regression {"requirement":"docs/acceptance/us2.md#L91-L92","test":"code/infra/terraform/modules/data-store/tests/data_store.tftest.hcl::account_supports_the_strong_reads_applications_request","revision":"snapshot:2729c5e8303a1f2a50846be9314d8c01dd5d5a53c36a373a02dc0f66056123d0","expected":"The data store account is created with Strong consistency, the level its live-authority readers request. The Azure account must actually support Strong consistency; no weaker-consistency fallback is provided.","actual":"The data store account is created with Strong consistency, the level its live-authority readers request. The Azure account must actually support Strong consistency; no weaker-consistency fallback is provided.","result":"pass"}
- 2026-12-26 — the record above repeats the T004 regression (11 passed, 0 failed) in the form the gate accepts: a passing record's actual must equal its expected text
- 2026-12-26 — implementation complete
- 2026-12-26 — scope reassessed before converge pass 1: issue, decision, Q1 answer and design at df71fe6 unchanged; the code diff is the account level, its test, the module README, the recording-audit reader, its test double and the runbook; main has not moved; #335 not on main; no new impact
- 2026-12-26 — converge pass 1 not completed, so not counted: comparing all 31 source keys at 502d5ac0 found no gap; validate_environment, check_terraform_structure, verify_terraform check, ci.py check, verify_docs, audit_dependencies and ci.py e2e passed locally; ci.py test had passed its backend part (1154) but its management part was stopped unfinished at the time budget
- 2026-12-26 — the first ci.py e2e run was discarded because code/e2e/.venv held an old copy of the reader; it passed again after both packages were reinstalled from the current source
- 2026-12-26 — next session: start ci.py test first (17 minutes or more here); all checks must run again on the commit being assessed
- 2026-12-26 — paused in converge after pass 0: session time budget
- 2026-12-26 — regression {"requirement":"docs/acceptance/us2.md#L91-L92","test":"code/infra/terraform/modules/data-store/tests/data_store.tftest.hcl::account_supports_the_strong_reads_applications_request","revision":"snapshot:181a7c20e685ad16057f90bd0092b740d006bd13bad7af7d864f38546ca4a991","expected":"The data store account is created with Strong consistency, the level its live-authority readers request. The Azure account must actually support Strong consistency; no weaker-consistency fallback is provided.","actual":"The data store account is created with Strong consistency, the level its live-authority readers request. The Azure account must actually support Strong consistency; no weaker-consistency fallback is provided.","result":"pass"}
- 2026-12-26 — merged main (#321, #339) without conflicts; on the merged code the data-store module tests passed (11) and the recording audit and erasure tests exited 0; no reader asks for Session; #335 not on main
- 2026-12-26 — paused in converge after pass 0: session time budget
- 2026-12-26 — resumed: converge pass 1
- 2026-12-26 — scope reassessed before converge pass 1 on the merged code: issue, decision, Q1 answer and design at df71fe6 unchanged except task ticks and recorded answers; the diff against main is the account level, its test, the module README, the recording-audit reader, its test double and the runbook; #335 not on main; no new impact
