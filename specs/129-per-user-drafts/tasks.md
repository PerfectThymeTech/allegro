# Tasks: one personal Console draft (#129)

Use the [plan](plan.md), [model](data-model.md) and [contract](contracts/drafts.md).
Paths beginning `management_app/` or `tests/` are under `code/management/`.
One green commit per task: write assertions first, then implement, then run
the named check. Give new modules purpose docstrings and connect them to
their actual caller in that push. Enabled cases use synthetic fixtures only;
never bind live resources, change permissions or set a real retention period.
Preserve the disabled baseline in each task, not only at final verification.

Checks from [Project checks](../../.github/workflows/ci.yml) and the
[prepared test guide](../../docs/testing.md), run from the root:

- **Check**: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py check`
  on every push (including strict module reachability, formatting and types).
- **Test**: `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`
  includes owned browser hosts. During development use the focused pytest
  command in [quickstart](quickstart.md) for the listed files as they land.
- **Docs**: `uv run --project code/tools --no-sync python code/tools/scripts/verify_docs.py`
  checks local links and renders Mermaid.

## Phase 1: Setup

- [X] T001 Extend `tests/conftest.py` and `tests/integration/test_management_composition.py` with synthetic owners, two isolated environments, a revocable authority and a controllable clock. Capture the existing shell and publication baseline without draft dependencies (SC-005).
  **Test**: ordinary composition exposes only existing routes and creates no draft clients.

## Phase 2: Foundations

- [X] T002 [P] Add denial tests in `tests/contract/test_drafts.py` and scoped authorization in `management_app/security.py` and `management_app/reflex_security.py` (FR-002–003). Bind session, tenant, actor and environment, recheck entitlement and clear revoked sessions.
  **Test**: stale role, missing authority, forged origin, socket, CSRF or owner, tester and runtime requests yield no data or mutations.
- [X] T003 [P] Exercise receipt replay in `tests/integration/test_audit_privacy.py`, then extend `management_app/services/audit.py` and `management_app/adapters/audit_repository.py` for the [data-model.md](data-model.md) command receipt: operation ID, actor, expected version, action, UTC time, outcome, correlation and revision (FR-009).
  **Test**: fixed codes only, identical replay is harmless, divergent replay fails, original audit deadline never moves.

## Phase 3: US1 — Resume and undo work (P1)

Checkpoint: save on both pages at R13, sign out, resume elsewhere and discard
one or all changes without touching live (SC-001–002).

- [X] T004 [US1] Test `tests/unit/test_draft_changes.py`, then implement stable comparison in `management_app/services/draft_changes.py` used by `management_app/state/editor_draft.py`. Cover [data-model.md](data-model.md) Change key, kind, operation, title, summary, before/after, accessible label, actor and UTC stamp (FR-005).
  **Test**: all five kinds support add/edit/remove, repeated edits count once, unchanged stamps survive, reversion clears the marker and layout alone is ignored.
- [X] T005 [US1] Test first in `tests/integration/test_drafts.py`, `tests/integration/test_configuration_persistence.py`, `tests/integration/test_apply_default_prompts.py` and `tests/contract/test_capability_gateway.py`. Extend the container double for conditional delete, rollback and operation counts. In `management_app/adapters/configuration_repository.py` and `management_app/adapters/draft_repository.py` enforce the [data-model.md](data-model.md) Draft key, base ID/ETag, graph, stamps, creation, expiry, item ETag, owner version, byte limits and atomic receipts. Implement [shared marker revision ID and ETag](data-model.md#shared-publication-marker) initialization and conditional replacement for first save and **every** publisher, including separate maintenance repositories (FR-001–004, FR-009). Reject non-revision keys before enabled lookups.
  **Test**: local and Cosmos double agree on create-only bootstrap, competing initialization, invalid/missing marker denial, first-save races with maintenance in both orders and no partial writes. Mismatch requires reload. No extra disabled operations. Stale tabs cannot resurrect work, expiry never slides, missing policy fails closed and pinned reads cannot reach drafts.
- [X] T006 [US1] Extend `tests/contract/test_drafts.py` and `tests/integration/test_drafts.py` before adding guarded load/save/discard in `management_app/api/drafts.py` and `management_app/services/drafts.py`. Use a separate synthetic composition factory in `management_app/composition.py` called only by the owned fixture, never a live startup option. Validate closed inputs, secrets, section ownership and confirmation scope; append audit from committed receipts (FR-001–005, FR-009).
  **Test**: reject hostile or stale commands, permit only confirmed discard, preserve the other section, restore after role regain only within retention and isolate each environment and owner.
- [X] T007 [US1] Extend `tests/editor_app.py`, `tests/browser/test_configuration_editor.py` and `tests/browser/test_settings_page.py` to exercise `management_app/state/configuration_editor.py`, `management_app/state/settings.py`, `management_app/pages/community_agent.py`, `management_app/pages/settings.py` and `management_app/components/frame.py`. Integrate explicit save, restore, markers, confirmed discard, accurate session notices and stale reload guidance (FR-001–005).
  **Test**: two browser contexts restore both edits, cancellation preserves them, stale responses cannot overwrite fresh input and failed saves never appear durable.

## Phase 4: US2 — Reconcile and publish together (P1)

Checkpoint: two editors start at R13, one publishes R14; the other updates,
reviews and publishes R15 exactly once (SC-002–003).

- [X] T008 [US2] Extend `tests/unit/test_draft_changes.py`, `tests/contract/test_drafts.py` and `tests/integration/test_drafts.py`; add review, scoped key intersection and conditional update in `management_app/services/draft_changes.py`, `management_app/services/drafts.py`, `management_app/adapters/draft_repository.py` and `management_app/api/drafts.py` (FR-005–007).
  **Test**: only own overlapping targets appear, warning lookup failure is advisory, independent fields merge, identical changes disappear, deletion versus edit requires choice, stale or incomplete choices and invalid references commit nothing.
- [X] T009 [US2] Test `tests/integration/test_configuration_publication.py`, `tests/integration/test_configuration_persistence.py`, `tests/integration/test_apply_default_prompts.py` and `tests/contract/test_drafts.py` before joining `management_app/api/drafts.py` and `management_app/services/drafts.py` to `management_app/api/configuration.py`, `management_app/services/configuration_publication.py` and `management_app/adapters/configuration_repository.py` (FR-007–009). Enforce T005's shared check on update and reviewed publish without direct editor bypass. Exercise `management_app/services/apply_default_prompts.py` through a distinct repository over the same synthetic store; leave its live entry point unchanged.
  **Test**: interleave maintenance with first save and update in both orders per [quickstart](quickstart.md); verify atomic winner, conflict and reload for the loser and disabled operation parity. Check exact live and owner versions, entitlement, validation, warnings, voice/rule confirmation, batch limits, authority races and numbering. Only committed draft publication clears work; pending audit is success.
- [X] T010 [US2] Exercise `tests/browser/test_frame.py` and `tests/browser/test_drafts.py` with `tests/editor_app.py`. Connect `management_app/components/frame.py`, `management_app/page_registry.py`, `management_app/state/drafts.py` and `management_app/components/draft_review.py` to one keyboard-accessible dialog and both editors (FR-006–008).
  **Test**: in both themes and narrow/wide views verify empty, singular and plural states, provisional label, conditional badge, no polling, both triggers, advisory warnings, announced blockers, required update before publish, cancellation, focus return and committed result.

## Phase 5: US3 — Attribute saved actions safely (P1)

Checkpoint: save then revert leaves two attributable actions and zero changes;
recovery after a lost response never repeats publication (SC-001–002).

- [X] T011 [US3] Inject outages and content sentinels in `tests/integration/test_audit_privacy.py` and `tests/integration/test_drafts.py`; complete bounded pending-receipt recovery, acknowledgement and safe diagnostics in `management_app/services/drafts.py`, `management_app/adapters/draft_repository.py`, `management_app/services/audit.py` and `management_app/observability.py` (FR-003, FR-009).
  **Test**: save, revert, discard, update, denial and publish expose metadata only. Restart and retry recover once after discard or publication without extending retention, republishing or deleting newer work.

## Phase 6: Cross-cutting verification

- [X] T012 [P] Document the enabled flow, access, retention, limits, alerts, recovery and rollback in `docs/configuration-guide.md`, `docs/management-frontend.md`, `docs/security.md` and `docs/runbooks/configuration-updates.md` with a Mermaid flow. Distinguish synthetic evidence from the feature owner's pre-activation p95, cost, privacy and accessibility checks (SC-003–005).
  **Docs**: links resolve and diagrams render; manually trace unknown commit and pending audit to safe recovery without republishing.
- [X] T013 [P] Extend `tests/integration/test_live_composition.py`, `tests/contract/test_entrypoint.py` and `tests/browser/test_shell.py` for the [disabled parity matrix](quickstart.md#disabled-parity-matrix). Compare every profile under `code/infra/environments/` and grants, storage and defaults under `code/infra/terraform/` with the PR base. Record revision, comparisons, traces and teardown in ledger history or the PR (SC-005).
  **Check** and **Test**: baseline → upgrade → rollback preserves shell, API, editor and maintenance results and operation counts including missing/invalid settings. No draft routes, reads, writes, new access, provisioning, polling or cost. Block on drift or missing proof.

## Dependencies and implementation strategy

T001 → (T002 ∥ T003) → US1 T004–T007 → US2 T008–T010 → US3 T011 →
(T012 ∥ T013). US1 is the first demonstrable slice, not a release. Preserve
task order within stories because they share contracts and fixtures. Parallel
checks within each story: US1 comparison and isolation; US2 merge vectors and
keyboard journey; US3 audit redaction and restart recovery. All three stories,
inactivity proof and independent code and spec reviews are required before merge.

## Phase 7: Convergence

- [X] T014 [US2] Reconcile a lost publish response even after another writer advances live, per FR-008, SC-002 and T011 (partial). First reproduce in `tests/integration/test_drafts.py`: commit R2, advance to R3 before reporting the lost response. In `management_app/adapters/draft_repository.py` and `management_app/services/drafts.py` verify the matching owner receipt and immutable revision rather than requiring R2 still be active. **Test**: report R2 with correct audit status, never mislabel R3 or its ETag, retry the mutation, duplicate audit or alter newer work. Keep mismatched or unverifiable outcomes fail-closed.
- [X] T015 [US1] Preserve last-edit timestamps for unchanged owner differences during update, per FR-005, FR-007 and T004 (partial). First reproduce in `tests/unit/test_draft_changes.py` and `tests/integration/test_drafts.py` with an owner prompt edit and an independent live rename on the same agent. Adjust `management_app/services/draft_changes.py` and `management_app/adapters/draft_repository.py`. **Test**: after update and reload, keep the live name, original prompt edit time and one marker; a later owner edit advances the timestamp and a revert clears the marker.

## Phase 8: FR-009 synthetic attribution recovery

Start only after the [security review](plan.md#security-review-before-approval-not-deferred)
and approval are recorded in the [ledger](gates.md). Follow the
[FR-009 design](plan.md#fr-009-synthetic-attribution-recovery) and the
[model](data-model.md#synthetic-attribution-recovery).

Checkpoint: a revoked owner's receipt, committed during an audit outage, is
delivered without readers once the sink recovers. A 25th new mutation is
refused, and teardown fails on pending or unknown counts but still disposes of
the data (SC-006).

- [ ] T016 [US3] Test first in the new `tests/integration/test_draft_recovery.py` and in `tests/integration/test_drafts.py`. Then, in `SyntheticPartition` in `management_app/adapters/configuration_repository.py` and in `management_app/adapters/draft_repository.py`, add the following (FR-009):
  - the audit deadline in each pending-index entry;
  - pruning of expired entries under the batch lock;
  - a global count of unexpired entries;
  - a host-only snapshot of at most 24 IDs, ordered by `(deadline, operation ID)`;
  - a host-scoped receipt read that validates the ID, operation, outcome, retention and deadline without a session scope.

  **Test**: owner reads and responses are unchanged. Expired receipts are neither counted nor returned. The snapshot contains metadata only, and the host read never touches a draft, marker or view.
- [ ] T017 [US3] Test regression 6 first in `tests/contract/test_drafts.py` and `tests/integration/test_draft_recovery.py`. Then add admission inside the `SyntheticPartition` batch, after the existing preconditions and only for batches that create a new receipt (FR-009). Map the dedicated capacity error in `management_app/api/drafts.py` to the existing 503 problem (`configuration_unavailable`), and emit `overload` from `management_app/observability.py`.

  **Test**:
  - With 24 receipts pending, any owner's save, discard, update or publish gets 503, writes nothing and reveals no count or owner.
  - Reconciliation, stale-retry 409 and audit-pending success are unchanged.
  - The count never exceeds 24 under concurrent batches.
  - One delivery frees capacity.
- [ ] T018 [US3] Test regressions 1–5 and 7–10 first in `tests/integration/test_draft_recovery.py`, using a fake clock. Then add the host task in the new `management_app/services/draft_recovery.py` (FR-009), built but not started by `compose_synthetic_drafts` in `management_app/composition.py`. The builder must refuse parameters that break the invariants.
  - Extend `draft_alert` with the fixed pass and teardown reasons and a bounded count.
  - The task never calls `access` and never renews a TTL. It acknowledges only exact records, conditionally on the ETag.

  **Test**:
  - Delivery works without readers, and the revoked session still gets 401 or 403.
  - Every pass ends within 60 s, attempts continue after failures, and no attempt starts within `t` of the deadline.
  - `overrun`, `at_risk` and `unavailable` fire as planned.
  - A partial attempt is completed without a duplicate record.
  - Concurrent passes produce one record and one acknowledgement.
- [ ] T019 [US3] Test regression 11 first. Then start and stop the task in the owned fixtures: `tests/conftest.py` `draft_environments`, the draft fixtures in `tests/integration/test_drafts.py` and `tests/contract/test_drafts.py`, and `tests/editor_app.py`. `running_configuration_editor` in `code/tools/scripts/smoke.py` must fail the run when the browser host reports `teardown_pending` or `teardown_unknown`. Existing sink-outage tests restore the sink or assert the teardown outcome; none suppress it.

  **Test**:
  - Clean teardown passes; a pending or unknown count fails.
  - Synthetic data is disposed of in every case, within 64 s.
  - No task outlives its host.
- [ ] T020 [P] Extend `tests/integration/test_live_composition.py` and `tests/contract/test_entrypoint.py` for regression 12. Repeat the [disabled parity matrix](quickstart.md#disabled-parity-matrix) for the candidate (SC-005–006).

  **Check** and **Test**:
  - Shipped composition builds no recovery task or capacity limit.
  - There are no new routes, grants, resources or retention changes.
  - Alerts contain no content, actor, owner or operation.
  - Operation counts are unchanged while drafts are disabled.
- [ ] T021 [P] Document the following, with diagrams updated where flows change (SC-006):
  - in `docs/security.md`: the host recovery boundary, the FR-009 threat model and the accepted global availability risk;
  - in `docs/runbooks/configuration-updates.md`: the synthetic host recovery, the new alert rows, the teardown contract and rollback;
  - in `docs/configuration-guide.md`: the temporarily unavailable refusal;
  - in `docs/testing.md`: browser-host teardown failures.

  **Docs**: links resolve and diagrams render. Trace a revoked owner's pending receipt to its delivery or to an `at_risk` alert, with no proof claimed after deletion.

Dependencies: T016 → T017 → T018 → T019 → (T020 ∥ T021). Keep the
disabled baseline at every step.
