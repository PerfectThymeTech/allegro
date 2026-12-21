---
feature: 129-per-user-drafts
gate: analyze
round: 3
status: answered
---

# Intent approval after analysis pass 3

## Q1: Synthetic-only drafts and review timing

**Question:** Do you approve the spec, plan and 13 tasks at 8b45fce for the disposable synthetic host only, with explicit Constitution X deferrals for identity/security, data/privacy and management/platform design reviews? All three reviews remain due before first activation or any affected live operation, whichever comes first.

**Answered A:** [@marvinbuss approved the synthetic-only increment and explicitly
deferred the three design reviews](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7897677535)
on 2026-12-21. The [approved revision](https://github.com/PerfectThymeTech/allegro/commit/8b45fce38c02372833e96771268df18ca42f5e78)
covers one owner-only draft per environment across both editors, restore and
discard, accessible change review, conflict-safe update and publication, and
metadata-only audit. No Releases work, shipped opt-in, live binding, real
data, permission or retention change, deployment, activation or merge.

**Recommended:** Option A only for this reversible test-host scope. Keep all shared-writer, disabled parity, upgrade and rollback proof and independent PR reviews mandatory before merge.

- **Before merge:** [T005/T009 and T013](tasks.md) must prove atomicity
  including maintenance races, unchanged shipped behavior and operation counts
  by default and in every environment, and fixture cleanup. Stop if isolation
  or reversibility is uncertain.
- **Deferred reviews:** the Console drafts owner tracks the [three independent
  decisions](plan.md#isolation-and-review-checkpoints) in [#298](https://github.com/PerfectThymeTech/allegro/issues/298).
  Each review, evidence and blocker resolution must cover the exact resulting
  revision before the deadline above, including before affected live planning,
  provisioning, deployment or qualification. No live action is authorized.

| Option | Reply on [PR #290](https://github.com/PerfectThymeTech/allegro/pull/290) |
| --- | --- |
| A | `@copilot approve synthetic-only intent at 8b45fce and explicitly defer the three named design reviews as proposed in pass 3 under Constitution X` |
| B | `@copilot Q1: B` and describe changes or require the reviews before approval. |

## History: answered analysis pass 2

[Maintainer response](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7897505028)
to [pass 2 at 09e76ff5](https://github.com/PerfectThymeTech/allegro/blob/09e76ff5494b539a1e7b5718cc11561cc05d1a8f/specs/129-per-user-drafts/questions.md):
Q1 A links [#298](https://github.com/PerfectThymeTech/allegro/issues/298)
under #129. This supplies the handoff, not review evidence, a deferral or
implementation approval.

## History: answered analysis pass 1

Design revision [d18e263](https://github.com/PerfectThymeTech/allegro/commit/d18e26341fff82c5745ce7d945da758de576de38).
[Maintainer response](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7897217742):
Q1 B narrows the design to an isolated, reversible synthetic increment;
Q2 A requires the same repository check for all writers, including maintenance.
Neither answer grants a review deferral, retention period, access or approval.

### Pass 1 Q1: Independent reviews for the disabled increment

**Question:** Who will provide the independent identity/security, data/privacy and management/platform decisions for this design before intent approval? (A1, HIGH)

Why it matters: [The design](plan.md#constitution-check) requires current authority
and a fixed approved retention limit. Existing session roles cannot establish
immediate revocation, and audit retention is not a draft policy. Synthetic
tests cannot establish either live control. [Constitution X](../../.specify/memory/constitution.md#x-specification-before-code)
requires independent review for sensitive data. No exception was requested.

**Recommended:** Option A: Obtain revision-linked owner decisions on revocation, expiry and backups, audit recovery, transaction safety and cost. Keep live bindings absent and fail closed without reviewed inputs.

| Option | Description |
| --- | --- |
| A | Name the independent owners and link their decisions on this PR. Record evidence in the ledger and resolve findings before approval. Naming owners alone leaves this open. |
| B | Request a narrower design for independent review, identifying the affected boundary. No new permission, retention period or deferral is implied. |

### Pass 1 Q2: Publication outside the editor

**Question:** How should a maintenance publish racing the first save or an update participate in the live-version check? (A2, HIGH)

Why it matters: [The version marker](data-model.md) works only if every
publisher advances it. [Default prompt maintenance](../../code/management/management_app/services/apply_default_prompts.py)
constructs its own repository and calls `publish` outside the web application
(lines 62, 92–94). [T005 and T009](tasks.md) do not explicitly test that
independent path. An editor could otherwise finish an update against stale live
state even though the final publish would be blocked.

**Recommended:** Option A: Make participation a repository invariant for an enabled store. Race maintenance against save and update in synthetic tests; require reload on mismatch and no extra operations in disabled stores.

| Option | Description |
| --- | --- |
| A | Clarify marker initialization and enforcement in the data model and T005/T009. Include `tests/integration/test_apply_default_prompts.py` alongside the publication tests. Do not wire a live policy. |
| B | Require maintenance to be excluded while the capability is active. Specify and test a server-enforced exclusion and safe recovery before considering activation. |

## History: answered clarification round 1 after the #129 rewrite

The [original five questions](https://github.com/PerfectThymeTech/allegro/blob/fa040b679a5c51ffada08c89280f84e79a9a0ed4/specs/129-per-user-drafts/questions.md)
were superseded, not answered.

[Maintainer response](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7896975436):
Q1: A, Q2: A, Q3: A. Recorded in the [specification](spec.md#clarifications).
Clarification only; no implementation, activation, deployment or merge approval.

### Clarify Q1: Draft privacy and overlap warnings

**Question:** Should only the owning editor see draft content, and what should another editor see when their changes overlap? (FR-003, FR-007)

Why it matters: Editors need a warning without gaining access to a colleague's unpublished work.

**Recommended:** Option A - Keep content owner-only and flag the shared targets in each editor's own draft without identifying the other editor. This is enough to locate the overlap.

| Option | Description |
| --- | --- |
| A | Each owner sees which of their own targets overlap, not the other editor's identity or values. |
| B | Each owner sees only that an overlap exists, without specific targets or names. |
| C | Also name the other editor on the shared targets, subject to explicit identity-disclosure review. |

All choices keep the warning advisory and within the environment. No peer draft,
diff or audit access, new role or change to existing audit permissions is granted.

### Clarify Q2: Lifetime and role removal

**Question:** Within approved retention limits, how long should a saved draft remain recoverable if the editor stops working on it or loses the role? (FR-002)

Why it matters: Losing access should not silently destroy work or allow sensitive data to be kept indefinitely.

**Recommended:** Option A - Revoke access immediately on role loss. Keep the draft until publish, discard or the approved retention limit, whichever comes first, without deleting it just because the role changed.

| Option | Description |
| --- | --- |
| A | No additional inactivity expiry. The same owner can resume if access is restored while the draft is retained. |
| B | Apply a shorter inactivity limit as well. Specify the duration in your reply. |

Both choices immediately deny former editors access. Neither extends existing
retention or changes audit retention. An unconfirmed policy is not permission
to store drafts indefinitely.

### Clarify Q3: From draft status to review

**Question:** Should the top bar show the provisional revision and count beside Review and publish, leading to one small dialog for review and any required update? (FR-006–008)

Why it matters: Editors should see how much work is pending and whether they can publish, even on a narrow screen or with a keyboard.

**Recommended:** Option A - Follow the issue's layout: a status pill followed by Review and publish in the existing shell slots, both opening the same interim dialog. Show any update requirement before the publish action.

| Option | Description |
| --- | --- |
| A | Show “Draft R14 · 4 changes” then “Review and publish”; either opens review with the count, warnings, update path and publish action. |
| B | Keep the same order but make the pill a non-interactive status. Only “Review and publish” opens the dialog, giving one keyboard stop. |

In both flows hide empty controls, shorten the pill on narrow screens while
keeping the count and action accessible, and show a sidebar badge only when
Releases exists. The examples do not prescribe copy or pixel measurements.
