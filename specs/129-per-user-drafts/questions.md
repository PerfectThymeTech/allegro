---
feature: 129-per-user-drafts
gate: analyze
round: 4
status: open
---

# Open questions: analyze round 4

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: A, Q3: B`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in ten words or fewer. Write `accept Qn: <reason>` to accept a
LOW or MEDIUM finding as a known risk.

Pass 4 analyzed the FR-009 design-only revision at
[2c2db53e](https://github.com/PerfectThymeTech/allegro/commit/2c2db53e46d25e026f8e7c1414eff401351b7b14):
the [specification](spec.md#session-2026-12-21), [plan](plan.md#fr-009-synthetic-attribution-recovery),
[data model](data-model.md#synthetic-attribution-recovery), contract, research,
quickstart and tasks T016–T021. Nothing is implemented.

- **After you answer,** the agent applies your choices and runs pass 5.
- **Once a pass is clean,** the [independent security review](plan.md#security-review-before-approval-not-deferred)
  of the FR-009 delta is recorded at that exact revision, and only then is the
  approval question asked.
- **These answers are not approval.**

## Q1: Documentation in the same push

**Question:** How should the FR-009 documentation and runbook rows ship with the behavior they describe? (D1, CRITICAL)

Why it matters: [Constitution III](../../.specify/memory/constitution.md#iii-documentation-as-a-deliverable)
requires that changed behavior, contracts and runbooks are documented in the
same change, and [VII](../../.specify/memory/constitution.md#vii-structured-logging-and-monitoring)
requires that every alert has a runbook.

- **The behavior lands first:** T017 pushes the 503 refusal and `overload`, and
  T018 pushes `overrun`, `at_risk` and `unavailable`.
- **The documentation lands last:** all of it waits for T021.
- **In between:** the [runbook](../../docs/runbooks/configuration-updates.md#personal-draft-recovery)
  still tells operators that recovery depends on the owner reloading.

**Recommended:** Option A: each push carries its own documentation, and no push leaves an alert without a runbook row. A constitution conflict can't be accepted as a known risk.

| Option | Description |
| --- | --- |
| A | Fold T021 into the behavior tasks:<br>• T017: the capacity refusal in `docs/security.md` and `docs/configuration-guide.md`, plus an `overload` runbook row.<br>• T018: the host recovery boundary, threat model summary and diagram, the `overrun`, `at_risk` and `unavailable` rows, and the rewritten `pending` and `backlog` row.<br>• T019: the teardown contract, rollback and `docs/testing.md`.<br>T021 then becomes a final link and diagram check. |
| B | Merge T017–T019 and T021 into one task and one push that carries all the documentation. |
| Short | Your own resolution (10 words or fewer) |

## Q2: What one attempt covers

**Question:** Should condition A and the start rule apply to the whole attempt and to the store's effective cutoff, instead of to each call and the raw deadline? (F1, HIGH)

Why it matters: [FR-009](spec.md#functional-requirements) gives each complete
attempt two seconds and forbids starting an attempt that can't finish before
the deadline. As planned, SC-006's six-minute delivery bound can't be proven.

- **Condition A bounds each call:** the [plan](plan.md#parameters-and-invariants)
  defines A per call, so three calls of 0.8 s each satisfy A yet run past the
  2 s attempt.
- **The start rule uses the raw deadline:** [`remaining_ttl`](../../code/management/management_app/services/audit.py)
  rejects once `int(now) >= int(deadline)`, which can be up to 1 s earlier.
  An attempt started with 2 s left can therefore fail by design.

**Recommended:** Option A: it matches the spec's "each complete attempt" and the store's real cutoff, with no spec change.

| Option | Description |
| --- | --- |
| A | In plan.md (Parameters, Mechanism, Guarantees), data-model.md and research.md:<br>• define A as the whole attempt (receipt read, publication metadata read, append and acknowledgement) finishing within `t`;<br>• start an attempt only when `floor(deadline) − now ≥ t`.<br>Then add this cutoff edge to regression 9 and to T018. |
| B | Keep per-call timeouts, but cap each call so their sum stays within `t` (for example 0.5 s), and start only when `floor(deadline) − now ≥ t + 1 s`. |
| Short | Your own resolution (10 words or fewer) |

## Q3: Metadata-only publish delivery

**Question:** How should host recovery build a publish's audit record without reading the revision's configuration? (F2, HIGH)

Why it matters: this step breaks FR-009's "metadata only" rule and widens the
security review's scope.

- **The step:** step 3.2 of the [mechanism](plan.md#mechanism) reads the
  referenced revision "as today".
- **What that read returns:** today's `read_revision` in [configuration_repository.py](../../code/management/management_app/adapters/configuration_repository.py)
  returns and validates the full configuration graph.
- **What the record needs:** the [publish record](../../code/management/management_app/services/audit.py)
  uses only the revision's `id`, `createdAt` and `createdBy`.

**Recommended:** Option A: it keeps the host path metadata-only and gives the security review one narrow read to check.

| Option | Description |
| --- | --- |
| A | Add a host-only `SyntheticPartition` read that returns only a committed revision's `id`, `createdAt` and `createdBy`, and fails closed for anything else. Use it in plan step 3.2, data-model.md, T016 and T018. Test that host recovery never fetches or validates a configuration graph. |
| B | Copy `createdAt` and `createdBy` into the publish receipt at commit, so recovery reads no revision. This changes the receipt shape in data-model.md, T016 and the contract tests. |
| Short | Your own resolution (10 words or fewer) |

## Q4: Where admission runs

**Question:** Where should the capacity check run so that every test store enforces it and a refused publish stays distinguishable? (C1, HIGH)

Why it matters: as planned, the cap goes untested in one store, and a refused
publish can't be counted as `overload` exactly once.

- **One store bypasses the check:** the plan puts admission inside
  `SyntheticPartition._batch`, but `ContainerDouble` in [the persistence tests](../../code/management/tests/integration/test_configuration_persistence.py)
  overrides `_batch`. Those tests would skip the cap.
- **Publish hides the error:** the publish path in [configuration_repository.py](../../code/management/management_app/adapters/configuration_repository.py)
  turns every batch failure into `RuntimeError("configuration_store_unavailable")`,
  which hides the capacity error.

**Recommended:** Option A: one seam keeps both stores identical and makes every refusal observable.

| Option | Description |
| --- | --- |
| A | In plan.md (Admission and idempotency) and T017:<br>• make admission one pre-commit check that both `SyntheticPartition` and `ContainerDouble` call before writing;<br>• keep the typed capacity error through the publish wrapper;<br>• test save, discard, update and publish against both stores, with exactly one `overload` per refused mutation. |
| B | Keep admission in `SyntheticPartition._batch` only, and recognize the wrapped publish error by its cause. State that `ContainerDouble` tests don't exercise the cap. |
| Short | Your own resolution (10 words or fewer) |

## Q5: Browser host teardown

**Question:** How should the browser host run its final pass and report its teardown result when the harness stops it by force? (C2, HIGH)

Why it matters: T019's promise that the harness fails the run can never be
kept, and a missing result passes silently.

- **How the host stops:** [`running_configuration_editor`](../../code/tools/scripts/smoke.py)
  relies on `owned_process` in [ci.py](../../code/tools/scripts/ci.py), which
  ends the host by terminating its Windows job or sending SIGKILL.
- **What is lost:** the host never runs its final pass or reports
  `teardown_pending`.

**Recommended:** Option A: the browser host gets the same teardown contract as the in-process fixtures.

| Option | Description |
| --- | --- |
| A | Add a graceful shutdown handshake:<br>• the harness asks the host to stop;<br>• it waits up to the 64 s teardown, plus a margin, for a fixed teardown result;<br>• it fails the run if that result is missing, pending or unknown;<br>• only then does it stop the host by force and dispose of the data.<br>Budget the time in `docs/testing.md`, and test the harness in `code/tools/tests`. |
| B | Don't start the task in the browser host. Only the in-process fixtures run recovery and teardown checks. This narrows the decision of 2026-12-21 for that one host, and plan.md and `docs/testing.md` must state the narrowing. |
| Short | Your own resolution (10 words or fewer) |

## Q6: Tests that prove SC-006

**Question:** How should the tests prove SC-006's per-receipt timing, response isolation and single record across two hosts? (E1, HIGH)

Why it matters: these SC-006 and threat-model claims are either unproven or
impossible as written.

- **Timing:** no [planned test](plan.md#test-plan) follows one receipt across
  the whole 3600 s window. "At least nine attempts" and "at least every six
  minutes" stay unproven.
- **Isolation:** regression 12 and the threat model require user responses to
  stay "unchanged, byte for byte". That can't hold, because every [draft response](../../code/management/management_app/services/drafts.py)
  carries a fresh `operation` ID.
- **Two hosts:** `compose_synthetic_drafts` in [composition.py](../../code/management/management_app/composition.py)
  takes its audit sink separately from the partition. Two hosts in regression
  10 could therefore write to different sinks, leaving "one record" untested.

**Recommended:** Option A: it tests each claim exactly as SC-006 and the threat model state it.

| Option | Description |
| --- | --- |
| A | Three changes:<br>• **Timing:** add regression 13 to the test plan and T018. On a fake clock, with the sink down for the whole window, record each receipt's attempt times and assert at least nine attempts, no gap above 360 s and no attempt after the cutoff.<br>• **Isolation:** in regression 12 and the threat model, compare the response shape and owner data, excluding the `operation` value.<br>• **Two hosts:** in regression 10, give both hosts one partition and one audit sink on one event loop. |
| B | Same as A, but derive the nine attempts in research.md and test only the first two gaps and the cutoff. |
| Short | Your own resolution (10 words or fewer) |

## Q7: Retries of committed actions

**Question:** What should "retries of committed actions keep their recorded outcome" mean? (F3, MEDIUM)

Why it matters: the spec promises more than today's behavior or the plan
deliver.

- **The spec:** acceptance scenario 4 of [User Story 3](spec.md#user-story-3---attribute-saved-actions-safely-priority-p1)
  says "a retry of my already committed save still returns its result".
- **Today's behavior:** only in-request reconciliation returns the committed
  result. A client retry fails its version check and gets 409.
- **The plan:** the [plan](plan.md#admission-and-idempotency) keeps that 409.

**Recommended:** Option A: it keeps today's tested behavior and matches "preserve committed-operation idempotency". Because spec.md changes, clarify and every later gate reset, and this answer is recorded as the clarification.

| Option | Description |
| --- | --- |
| A | Reword the spec's Session 2026-12-21, scenario 4 and FR-009 Capacity: a retry of a committed action is never refused for capacity and never applied twice. Reconciliation returns the committed result, and a stale client retry gets today's conflict and reloads the committed state. |
| B | Make the wording literal: a client retry with a committed operation ID returns the committed result instead of 409. This adds behavior to T017 and the contract. |
| C | Accept as a known risk: keep the wording and the plan's reading. |
| Short | Your own resolution (10 words or fewer) |

## Q8: What editors see on refusal

**Question:** What should an editor see when a draft action is refused at capacity? (E2, MEDIUM)

Why it matters: FR-009 says "temporarily unavailable", but T017 changes only
the API. Today, [the editor state](../../code/management/management_app/state/drafts.py)
shows the following on a 503:

- **Update or publish:** "Outcome unknown. Reload before trying again." This
  is safe, because the same 503 can also mean an uncertain commit.
- **Discard:** "Discard refused. Check dependent changes." This sends the
  editor in the wrong direction.
- **Save:** no planned task covers it.

**Recommended:** Option A: one message stays true for both a refusal and an uncertain commit, and reveals nothing about capacity. Only the text changes, not the layout.

| Option | Description |
| --- | --- |
| A | Extend T017: map a draft 503 in `state/drafts.py` and the editor save paths to one message, for example "Temporarily unavailable. Reload to check saved changes, then try again." Add state tests for save, update, publish and discard. |
| B | Change only discard's 503 text, to the existing "Discard unavailable. Reload to check saved changes.", and leave the rest. |
| C | Accept as a known risk: keep today's messages. |
| Short | Your own resolution (10 words or fewer) |

## Q9: Alert and risk wording

**Question:** Should we align the alert definitions and the "accepted risk" wording across the artifacts? (F4, MEDIUM)

Why it matters: implementers and reviewers would otherwise build and judge
against conflicting definitions.

- **`overload` cadence:** [data-model.md](data-model.md#synthetic-attribution-recovery)
  emits `overload` once per pass, but the plan emits one per refused mutation.
- **Missing reasons:** data-model.md's fixed list omits the existing `backlog`
  and `denied` reasons.
- **Regression 3:** it says overhead above 12 s cuts the pass, but a pass is
  cut only when its total time reaches `B`.
- **Risk wording:** [research.md](research.md#attribution-without-readers), the
  plan's documentation list and T021 call the global cap an accepted risk.
  [Session 2026-12-21](spec.md#session-2026-12-21) says these are design
  inputs, not an accepted risk.

**Recommended:** Option A: it makes every artifact say the same thing without adding scope.

| Option | Description |
| --- | --- |
| A | • **`overload`:** one per refused mutation in data-model.md.<br>• **Reason list:** add `backlog` and `denied` to the existing reasons.<br>• **Regression 3:** push the pass total past `B`, with stalled attempts plus overhead.<br>• **Risk wording:** call the global cap a known trade-off pending security review and approval, in research.md, plan.md and T021. |
| B | Same as A, but make `overload` one alert per pass, carrying the number of refusals. |
| C | Accept as a known risk: leave the wording inconsistent. |
| Short | Your own resolution (10 words or fewer) |

## History: answered analysis pass 3

### Pass 3 Q1: Synthetic-only drafts and review timing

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
