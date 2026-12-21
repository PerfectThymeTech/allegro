---
feature: 287-records-qualification
issue: 287
awaiting: human
clarify: passed
clarify_rounds: 1
plan: done
tasks: done
analyze: passed
analyze_passes: 14
accepted_risks: 0
approval: pending
approved_by:
implement: pending
converge: pending
converge_passes: 0
converge_gap_passes: 0
review_rounds: 0
updated: 2026-12-22
---

# Gate ledger: 287-records-qualification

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

- 2026-12-20 — Enhanced: #287 controls trust in metadata activation. Runtime, infrastructure and security/privacy design reviews pending before intent approval. #118 at 5f12db663b11766a830586b8f1d9ea5ecf90cbf2: T065 still outstanding (https://github.com/PerfectThymeTech/allegro/actions/runs/50660490177/job/156322127012). Retain all merge checks until both replacements are enforced. No live operation authorized.
- 2026-12-20 — clarify round 1: 4 question(s) posted
- 2026-12-20 — Specification rewrite requested in [PR #291](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7896798101) against [#287](https://github.com/PerfectThymeTech/allegro/issues/287) updated 2026-12-20 23:34 UTC. Reset clarify and all later gates; no approval. Superseded all four unanswered questions from 98b5b60 without counting a completed round. Preserve the approved timing change only: retain every check until both controls work on the integrated candidate. T065 remains open; any subsequent handoff requires #118 owner approval and a link.
- 2026-12-20 — clarify round 1 after rewrite 2d8fabb: 1 question posted for confirmation of the short runbook flow (FR-010). The revised issue defines the handoff, rehearsal and candidate identity. No answers, approvals or qualification recorded.
- 2026-12-20 — clarify round 1 after rewrite: 1 answered, 0 deferred. [Q1: A](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7896975450) confirms FR-010 only. No implementation or operational approval.
- 2026-12-20 — clarify passed after 1 round; fresh scan found no remaining questions. Requirements checklist 16/16 before and after.
- 2026-12-20 — plan created or updated: Enhanced design from fe2bb96, separate inactive checks and qualification, evidence contract and offline rehearsal. Independent reviews outstanding; no deferral.
- 2026-12-20 — tasks created or updated: nine unchecked tasks; integrated proof required before cutover.
- 2026-12-20 — analyze pass 1: 2 findings posted as questions against 1f1f47d (A1 HIGH: effective caller audience; U1 HIGH: pinned measurement producer). All 10 FRs and 4 SCs mapped to nine tasks. No risks accepted. Independent runtime, infrastructure/delivery and security/privacy design reviews pending before intent approval. T065 remains outstanding.
- 2026-12-21 — Analysis pass 1: [@marvinbuss answered Q1: A and Q2: A](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7897162613). A1: bind full verified runtime reach at plan and apply; deny unknown or narrower scope and routing drift. U1: fixtures for T006 only; require a reviewed #182 test-only exporter pin and matching passing contract tests for T007 and T009. Plan updated; reset downstream gates for reanalysis. No approval, qualification or change to required checks.
- 2026-12-21 — Updated T006–T009 for both decisions, retaining all nine IDs and unchecked tasks. Repeat analysis on the revised design.
- 2026-12-21 — analyze passed after 2 passes; waiting for approval. [Design 766dcd4](https://github.com/PerfectThymeTech/allegro/tree/766dcd4a7f7eb16bbcb4122b7246ee7c11da2b28/specs/287-records-qualification): A1 and U1 resolved by the recorded human decisions. No unresolved findings or accepted risks; 14/14 FRs and SCs mapped, checklist 16/16. Independent runtime, infrastructure/delivery and security/privacy owner reviews of this revision required before implementation approval. No review deferral, exporter evidence, qualification or operational authorization recorded. T065 outstanding.
- 2026-12-21 — Design reviews of 766dcd4: runtime approve (https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7922546309); infrastructure/delivery changes requested, B1-B3 (https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7922572049); security/privacy changes requested, B1 (https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7922582428). Revising spec, plan and tasks to resolve the blockers; reset clarify and every later gate. No approval, qualification or live operation.
- 2026-12-21 — clarify passed after review revision: fresh scan found no remaining questions; FR-003, FR-004, FR-008, FR-009, FR-010, SC-004, edge cases and key entities carry reviewer-proposed fixes for delivery B1-B3 and security B1. Requirements checklist 16/16.
- 2026-12-21 — plan and tasks updated for the review blockers: proven return to off and no combined provisioning as activation preconditions; activation-candidate commit as the named enabling route with delivery deriving off without a current decision; CODEOWNERS-protected activation policy listing every reach source; audience recheck on every app_environment and bootstrap plan and apply while enabled; environment-wide concurrency group; identity-script refusal (new T010). Nonblocking notes dispositioned in plan.md (applied, plan notes or follow-ups F1-F3).
- 2026-12-21 — analyze pass 3 on 6676deb: 9 findings (0 CRITICAL, 2 HIGH, 3 MEDIUM, 4 LOW), all technical corrections within the reviewers' proposed fixes, no owner decision. Applied per the user's instruction to apply sound reviewer fixes and ask only genuine owner decisions: H1 candidate-relative return-to-off proof (enabled upgrades kept); H2 derived-off runs apply off before any refusal, stop fallback is a reviewed off commit; M1 plan-only verification run; M2 manifest records derived setting and audience, enabled defined; M3 post-apply audience recheck; L1 dispatch inputs only select; L2 every root shares the environment concurrency group; L3 federation script inventoried and covered by principal granularity; L4 receipt fields in Candidate. Owner may object to any correction on the PR.
- 2026-12-21 — analyze pass 4 on c6c62e0: 5 findings (1 HIGH, 2 MEDIUM, 2 LOW); all pass-3 findings resolved. Applied as technical corrections: N1 enabled state follows the runtime's live setting (unreadable counts as enabled), baseline audience from the enabling apply's manifest; N2 shared concurrency group uses queue: max; N3 any mismatch while enabled ends with drift and enters the stop path; N5 one apply-off rule (apply requested and existing plan checks pass). N4 option A applied: the activation policy's trust anchor is merge control on main, recorded in T001; enforced code-owner review (option B, separate ruleset PR) remains available to the owner.
- 2026-12-21 — analyze pass 5 on 917a4bc: 5 findings (1 HIGH, 1 MEDIUM, 3 LOW); all pass-4 findings resolved. Applied as technical corrections: H1 an absent runtime is not enabled (fresh environments and bootstrap-first stay unblocked); M1 the stop step rejects pending reviews and cancels queued runs in the environment group, never a running apply; L1 N4 wording carried into research.md and the T008 runbook list; L2 every root, including state, rechecks the audience while enabled; L3 unreadable reach while enabled enters the stop path and identity changes follow a confirmed derived-off delivery.
- 2026-12-21 — analyze pass 6 on f6f376b: 1 finding (R1 HIGH, regression from the pass-5 baseline wording); all pass-5 findings resolved. Applied as a technical correction: a run carrying the current decision compares the audience with its qualification and authorization, and after apply with its own saved plan; only runs without a decision use the most recent on-apply baseline. T008 tests first activation, re-activation with a new audience and a later bootstrap.
- 2026-12-21 — analyze pass 7 on 4d96bee: 2 findings (F1 MEDIUM regression from R1, F2 MEDIUM); R1 resolved. Applied as technical corrections: F1 an enabled redelivery must also match the baseline, so audience changes go through a stop and re-activation from off (FR-009); F2 the baseline is the most recent apply job that reached terraform apply, counted only if it recorded on and fully succeeded, and a failed enabling apply enters the stop path. T008 and quickstart cover both.
- 2026-12-21 — analyze pass 8 on 734b2c7: 4 findings (2 MEDIUM, 2 LOW); F1 and F2 resolved. Applied as technical corrections, consolidating one enabled-state and baseline rule in plan, contract and data model: A1 every app_environment post-apply check confirms the derived setting serves all traffic and a stop completes only on that confirmation; A2 each run binds its baseline at plan from earlier runs only and confirms no other apply intervened; A3 an on-apply that didn't fully succeed counts as enabled; A4 permit-key rotation while enabled returns recording to off.
- 2026-12-21 — analyze pass 9 on 4b0be3e: 2 findings (M1 MEDIUM, L1 LOW); A1-A4 resolved, no regressions. Applied as technical corrections: M1 the live setting is on when the template or any revision with traffic has it on, or revisions are unreadable or inconsistent, so a failed stop stays enabled; L1 T008 adds the exact-message queue ignore for terraform-deploy.yml in .github/actionlint.yaml, with the shared-group test as substitute check.
- 2026-12-21 — analyze pass 10 on 1160f99 (after merging main beb80d5): 3 findings (D1 MEDIUM, D2 LOW, D3 LOW); M1 and L1 resolved; main's evaluation storage, check_environment and specs/295 changes add no reach source, records resource or conflicting activation path. Applied: D1 option A as a technical correction keeping Constitution VIII drift checks working (a plan-only expect_no_changes run while enabled passes with records-off-pending only when its sole change is the proven return-to-off difference; owner may instead choose documentation-only B); D2 identity changes wait for a reviewed commit turning the checked-in setting off and its confirmed delivery; D3 verify_docs.py for docs changes.
- 2026-12-21 — analyze passed after 11 passes; waiting for approval. Design 0883c70 (https://github.com/PerfectThymeTech/allegro/tree/0883c70cac42ac2160ce3b41d5d69b2bccb7b877/specs/287-records-qualification) resolves the 766dcd4 review blockers; no unresolved findings or accepted risks; 14/14 FRs and SCs mapped to 10 tasks; checklist 16/16. Infrastructure/delivery and security/privacy re-reviews of the delta are required before implementation approval. No approval, qualification or live operation recorded.
- 2026-12-21 — Dependency decision relayed 2026-12-21: @marvinbuss accepted the #182 recommendation (3 ms median paired p95 turn budget, formerly 1 ms; 0.1 ms frame limit, coverage, reliability, loss and parity rules unchanged; production-representative qualification mandatory before activation). Spec FR-006, FR-009, US2, SC-004, assumptions and key entities updated with the decision under Clarifications 2026-12-21; reset clarify and every later gate; approval question for 0883c70 superseded. #182's owner records the #118 amendment. No approval, qualification or live operation.
- 2026-12-21 — clarify passed after the dependency update: fresh scan found no remaining questions (how the production-representative run is performed is #118's owner's follow-up F4; delivery fails closed until the activation policy names it). Plan, contract, data model, research, quickstart and T006-T008 updated to the 3 ms budget and the production-representative prerequisite; checklist 16/16.
- 2026-12-21 — analyze pass 12 on 4d6cf99: 2 findings (P1 MEDIUM, P2 MEDIUM); the 3 ms change itself is clean. P1 applied as a technical correction: #287 builds a refuse-only production-representative gate behind a narrow verifier interface; F4 adds the format-specific verifier with the policy entry. P2 posted as a question (where the production-representative run may enable recording); 1 finding posted as questions.
- 2026-12-22 — Analysis pass 12: @marvinbuss answered Q1: A in the live session. The production-representative run may turn recording on only in an isolated test deployment (Constitution VIII) created by the workflow the activation policy names, never a checked-in environment, binding the candidate's digest and configuration fingerprint as inputs. Applied to spec FR-009 and Clarifications, plan F4 and T001. No approval.
- 2026-12-22 — analyze pass 13 on d4c5126: P1 and P2 resolved, 1 finding (A1 LOW). Applied as a technical correction completing the Q1: A answer: FR-008, SC-004 and the contract's route denial apply to checked-in environments; FR-009's isolated production-representative test deployment is not an enabling route under that rule.
- 2026-12-22 — analyze passed after 14 passes; waiting for approval. Design cb02ed0 (https://github.com/PerfectThymeTech/allegro/tree/cb02ed03c16bf9a146a1aa596713dc8fb23e55c7/specs/287-records-qualification) adopts the 2026-12-21 budget decision and Q1: A; no unresolved findings or accepted risks; 14/14 FRs and SCs mapped to 10 tasks; checklist 16/16. Runtime, infrastructure/delivery and security/privacy re-reviews of the delta are required before implementation approval. No approval, qualification or live operation recorded.
