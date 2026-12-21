---
feature: 129-per-user-drafts
gate: analyze
round: 5
status: open
---

# Open questions: analyze round 5

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: A, Q3: B`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in ten words or fewer. Write `accept Qn: <reason>` to accept a
LOW or MEDIUM finding as a known risk.

Pass 5 analyzed the FR-009 design-only revision at
[b969d3fe](https://github.com/PerfectThymeTech/allegro/commit/b969d3fe77b546b041db5ad5eb442d521ae676a0),
after your pass 4 answers were applied. It found two HIGH and six MEDIUM
problems, each checked against today's code. Nothing is implemented.

- **After you answer,** the agent applies your choices and runs pass 6.
- **Once a pass is clean,** the [independent security review](plan.md#security-review-before-approval-not-deferred)
  of the FR-009 delta is recorded at that exact revision, and only then is the
  approval question asked.
- **These answers are not approval.**

## Q1: Owner and actor check in host recovery

**Question:** Should the host's receipt read bind the receipt to its owner and actor, instead of skipping that check? (H1, HIGH)

Why it matters: the plan skips the check for a reason that isn't true, and the
security review would be asked to accept a gap that doesn't need to exist.

- **The plan says:** the host read "skips the session owner and actor
  comparison, which needs a request scope" ([mechanism step 3.1](plan.md#mechanism),
  threat model, review questions).
- **The code says:** [`owner_key`](../../code/management/management_app/adapters/draft_repository.py)
  hashes only the environment, tenant and actor, and `command()` compares
  `stored.owner` and `receipt.actor_ref` with them. The host knows its
  environment and tenant, and the receipt carries the actor, so no request is
  needed.
- **The risk:** a receipt whose actor disagrees with its owner, the existing
  `foreign` fault in [test_audit_privacy.py](../../code/management/tests/integration/test_audit_privacy.py),
  is rejected on the owner path but would be delivered by the host under the
  wrong actor.

**Recommended:** Option A: the host gets the same identity binding as the owner path, and the threat model loses a residual risk.

| Option | Description |
| --- | --- |
| A | In plan step 3.1, data-model.md and T016: the host read checks that `stored.owner` equals `owner_key` of the host's environment, the host's tenant and `receipt.actor_ref`, and that the index entry's owner digest matches. A mismatch emits `conflict` without acknowledging. Add this to regression 4 or 9, drop the omission from the threat model, and replace its review question with "the host-side identity binding". |
| B | Keep the omission, correct its stated reason, and keep it as an explicit security review question. |
| Short | Your own resolution (10 words or fewer) |

## Q2: Capacity error through the draft handlers

**Question:** How should the capacity error pass the draft repository's own error handlers, so a refused mutation is never treated as an uncertain commit? (H2, HIGH)

Why it matters: as planned, a refused save or publish can turn into an
uncertain-commit 503 or a 409 with no `overload`, and regression 6 can't pass.

- **The plan covers one wrapper:** the publish wrapper in
  `configuration_repository.py` re-raises the capacity error unchanged.
- **Two more handlers sit above it** in [draft_repository.py](../../code/management/management_app/adapters/draft_repository.py):
  `publish` catches `RuntimeError`, and the save path catches
  `OSError, RuntimeError`. Both reconcile by operation ID, and with no
  receipt, reconciliation raises `draft_receipt_unavailable` or `DraftConflict`.
- **T017's file list** doesn't include `draft_repository.py`.

**Recommended:** Option A: refusals stay observable whatever the error's base class, and each handler is tested.

| Option | Description |
| --- | --- |
| A | In plan.md (Admission), data-model.md and T017: add `draft_repository.py`; both handlers re-raise the capacity error before reconciling; test save, discard, update and publish refusals end to end with exactly one `overload` and no reconciliation. |
| B | Require the capacity error to derive from none of `RuntimeError`, `OSError` or `CosmosBatchOperationError`, state that in the plan, and test each mutation. |
| Short | Your own resolution (10 words or fewer) |

## Q3: T018 documents recovery before the fixtures run it

**Question:** Which task should rewrite the runbook's recovery introduction and its `pending` and `backlog` row? (D2, MEDIUM)

Why it matters: T018 builds the task but doesn't start it; the fixtures start
it only in T019. At T018's push, the runbook would describe recovery that no
fixture runs.

- **T018 rewrites** "no runtime recovery job" as the in-process fixtures'
  bounded recovery, and makes the `pending` and `backlog` row stop depending
  on the owner reloading ([Docs plan](plan.md#documentation-and-runbook-changes-planned), T018).
- **T019 starts** the task in the fixtures.

**Recommended:** Option A: each push documents only what it activates; T018's alert rows stay, as decided in F5 A.

| Option | Description |
| --- | --- |
| A | Move the introduction rewrite and the `pending` and `backlog` row rewrite from T018 to T019. T018's new rows say the recovery task emits them when a fixture starts it. |
| B | Move the fixture start from T019 into T018, leaving T019 with the teardown, its tests and docs. |
| Short | Your own resolution (10 words or fewer) |

## Q4: Where the fixtures start the task

**Question:** Which fixtures should start and stop the recovery task, and on which event loop? (C3, MEDIUM)

Why it matters: T019 can't be built as written.

- **`draft_environments`** in [conftest.py](../../code/management/tests/conftest.py)
  builds only plain environments with a `ContainerDouble`: no repository,
  writer, sink or app. Non-draft tests also use it.
- **The event loop isn't named.** The partition's lock is an `asyncio.Lock`,
  and the contract tests drive the app through the TestClient's portal loop.
  A task started on another loop would fail on that lock.

**Recommended:** Option A: the task runs where the app and partition already live.

| Option | Description |
| --- | --- |
| A | In plan.md (Where recovery runs, Teardown) and T019: start and stop the task in `draft_api` in `tests/contract/test_drafts.py` through the app lifespan, on the portal loop, and in the integration fixtures in `tests/integration/test_drafts.py` on the test's own loop. `draft_environments` gets no task. |
| B | Same fixtures as A, but start the task explicitly in each fixture with a helper instead of through the lifespan. |
| Short | Your own resolution (10 words or fewer) |

## Q5: Existing tests that leave receipts pending

**Question:** How should existing tests that leave a receipt pending behave once T019's teardown fails on a pending count? (C4, MEDIUM)

Why it matters: T019 would break tests outside its file list.

- **Shared fixture:** `draft_api` is also used by [test_audit_privacy.py](../../code/management/tests/integration/test_audit_privacy.py),
  [test_configuration_publication.py](../../code/management/tests/integration/test_configuration_publication.py)
  and `test_configuration_persistence.py`.
- **Sink left down:** the publication test ends with the sink offline and a
  publish receipt pending.
- **Undeliverable receipts:** the `malformed` and `foreign` faults leave a
  receipt that conflicts until its one-hour deadline. Restoring the sink
  doesn't help, so "restore the sink" can't apply.

**Recommended:** Option A: every test states its teardown outcome, and nothing is suppressed.

| Option | Description |
| --- | --- |
| A | Add these modules to T019. Tests that leave a receipt pending, or undeliverable, assert `teardown_pending` explicitly through a fixture marker; all others must tear down clean. |
| B | Add these modules to T019 and change each test to restore the sink or remove its faulty receipt before teardown. |
| Short | Your own resolution (10 words or fewer) |

## Q6: One clock for timeouts and deadlines

**Question:** Which clock drives the schedule, the timeouts and the cutoff, and how do the tests control it? (A2, MEDIUM)

Why it matters: the 3600 s and 64 s regressions would either run in real time
or can't be written, and the cutoff proof assumes two clocks agree.

- **The plan uses loop time:** `asyncio.timeout(B)`, `asyncio.timeout(t)` and
  the `T0 + kP` schedule.
- **The fixtures use a manual clock:** `Environment.clock` returns a `now`
  that tests advance by hand, and the store's deadline checks use it.
- **No virtual-time loop** is in the project's dependencies.

**Recommended:** Option A: one injected clock keeps deadlines, timeouts and schedule consistent without a new dependency.

| Option | Description |
| --- | --- |
| A | In plan.md (Parameters, Cutoff, Mechanism) and T018: inject one clock with `now`, `sleep` and `timeout`, shared with the repository's clock. State that the cutoff proof assumes this single clock, and drive regressions 2, 3, 11 and 13 with it. |
| B | Add a virtual-time event loop for these tests as a development dependency, and keep `asyncio.timeout`. |
| Short | Your own resolution (10 words or fewer) |

## Q7: Delivery bound at the deadline edge

**Question:** Should the six-minute delivery guarantee state the exact window it covers? (A1, MEDIUM)

Why it matters: the [guarantee](plan.md#guarantees-and-limits) is false in
its last seconds and silent about two exceptions.

- **The plan says:** a receipt is delivered by `a + 360 s` for any window
  `[a, a + 360 s]` "that ends before its deadline".
- **The start rule** forbids an attempt once `floor(deadline) − now < t`, so
  an attempt due in the last 2 to 3 s never starts.
- **Two cases are missing:** the window must start after the commit, and a
  receipt that conflicts is never delivered.

**Recommended:** Option A: the guarantee then matches the mechanism and SC-006 without changing either.

| Option | Description |
| --- | --- |
| A | Reword the guarantee: for a receipt with no `conflict`, any window `[a, a + 360 s]` with `a` after the commit and `a + 360 s ≤ floor(deadline) − t`. Add that edge to regression 9. |
| B | Keep the wording and add a note that the last `t + 1` seconds and conflicting receipts are excluded. |
| C | Accept as a known risk |
| Short | Your own resolution (10 words or fewer) |

## Q8: Security docs wording after the review

**Question:** How should the shipped documentation describe the global capacity trade-off? (D3, MEDIUM)

Why it matters: Phase 8 starts only after the security review and approval
are recorded, yet T017 would ship `docs/security.md` text that calls the
trade-off "pending the security review and approval". T021 already says "as
decided by the security review and approval".

**Recommended:** Option A: the design keeps "pending" until the decision, and the shipped docs state the decision.

| Option | Description |
| --- | --- |
| A | In the plan's Docs plan and T017: the shipped docs cite the recorded security review decision and its reference. Keep "pending" only in plan.md, research.md and the threat model. |
| B | Leave the docs wording to T021, which updates it after the decision. |
| C | Accept as a known risk |
| Short | Your own resolution (10 words or fewer) |

## History: answered analysis pass 4

Pass 4 analyzed the FR-009 design-only revision at
[2c2db53e](https://github.com/PerfectThymeTech/allegro/commit/2c2db53e46d25e026f8e7c1414eff401351b7b14).
[@marvinbuss answered](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7913126359)
Q1–Q4 and Q6–Q9 with A and Q5 with B. An unpublished cloud session then ran
an unrecorded analysis pass and found two more items, F5 and F6, which
[@marvinbuss answered](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7917280370)
with A. That session's work was never pushed, so the answers were reapplied
locally. Q7 changed the specification and was recorded as a clarification,
which reset clarify and every later gate.

### Pass 4 Q1: Documentation in the same push

**Question:** How should the FR-009 documentation and runbook rows ship with the behavior they describe? (D1, CRITICAL)

**Answered A:** fold T021 into the behavior tasks. T017 ships the capacity
refusal in `docs/security.md` and `docs/configuration-guide.md` and an
`overload` runbook row. T018 ships the host recovery boundary, the threat
model summary and diagram, the `overrun`, `at_risk` and `unavailable` rows and
the rewritten `pending` and `backlog` row. T019 ships the teardown contract,
rollback and `docs/testing.md`. T021 becomes a final link and diagram check.

### Pass 4 Q2: What one attempt covers

**Question:** Should condition A and the start rule apply to the whole attempt and to the store's effective cutoff, instead of to each call and the raw deadline? (F1, HIGH)

**Answered A:** condition A covers the whole attempt (receipt read,
publication metadata read, append and acknowledgement) within `t`, and an
attempt starts only when `floor(deadline) − now ≥ t`. Applied in plan.md,
data-model.md, research.md, regression 9 and T018.

### Pass 4 Q3: Metadata-only publish delivery

**Question:** How should host recovery build a publish's audit record without reading the revision's configuration? (F2, HIGH)

**Answered A:** a host-only `SyntheticPartition` read returns only a committed
revision's `id`, `createdAt` and `createdBy` and fails closed for anything
else. Applied in plan step 3.2, data-model.md, T016 and T018, with a test that
host recovery never fetches or validates a configuration graph.

### Pass 4 Q4: Where admission runs

**Question:** Where should the capacity check run so that every test store enforces it and a refused publish stays distinguishable? (C1, HIGH)

**Answered A:** one pre-commit admission check that both `SyntheticPartition`
and `ContainerDouble` call before writing, a typed capacity error that
survives the publish wrapper, and tests of save, discard, update and publish
against both stores with exactly one `overload` per refused mutation.

### Pass 4 Q5: Browser host teardown

**Question:** How should the browser host run its final pass and report its teardown result when the harness stops it by force? (C2, HIGH)

**Answered B:** the browser host never starts the task. Only the in-process
fixtures run recovery and teardown checks. This narrows the decision of
2026-12-21 for that one host; plan.md and `docs/testing.md` state the
narrowing.

### Pass 4 Q6: Tests that prove SC-006

**Question:** How should the tests prove SC-006's per-receipt timing, response isolation and single record across two hosts? (E1, HIGH)

**Answered A:** regression 13 follows every receipt across the whole 3600 s
window with the sink down (at least nine attempts, no gap above 360 s, no
attempt after the cutoff); regression 12 and the threat model compare
response shape and owner data, excluding the `operation` value; regression 10
gives both hosts one partition and one audit sink on one event loop.

### Pass 4 Q7: Retries of committed actions

**Question:** What should "retries of committed actions keep their recorded outcome" mean? (F3, MEDIUM)

**Answered A:** a retry of a committed action is never refused for capacity
and never applied twice. Reconciliation returns the committed result, and a
stale client retry gets today's conflict and reloads the committed state.
Recorded as a clarification in the [specification](spec.md#session-2026-12-21).

### Pass 4 Q8: What editors see on refusal

**Question:** What should an editor see when a draft action is refused at capacity? (E2, MEDIUM)

**Answered A:** T017 maps a draft 503 in `state/drafts.py` and both editor
save paths to one message, for example "Temporarily unavailable. Reload to
check saved changes, then try again.", with state tests for save, update,
publish and discard.

### Pass 4 Q9: Alert and risk wording

**Question:** Should we align the alert definitions and the "accepted risk" wording across the artifacts? (F4, MEDIUM)

**Answered A:** `overload` is one alert per refused mutation; the reason list
keeps `backlog` and `denied`; regression 3 pushes the pass total past `B`
with stalled attempts plus overhead; and research.md, plan.md and T021 call
the global cap a known trade-off pending the security review and approval.

### Unpublished pass F5: Teardown runbook rows (MEDIUM)

**Answered A:** the teardown alert rows (`teardown_clean`, `teardown_pending`
and `teardown_unknown`) ship in T018 with the alert reasons.

### Unpublished pass F6: Regression 8 cutoff (LOW)

**Answered A:** regression 8 uses `floor(deadline)` instead of the raw
deadline.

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
