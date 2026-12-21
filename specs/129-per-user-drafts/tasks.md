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
refused, and teardown in the in-process fixtures fails on an undeclared
pending count or any unknown count but still alerts and disposes of the data
(SC-006). Only the recovery fixtures run the startup and periodic passes;
`draft_api` runs only teardown. The browser host never starts
recovery. Each task ships its own documentation, so no push leaves an alert
without a runbook row.

- [X] T016 [US3] Test first in the new `tests/integration/test_draft_recovery.py` and in `tests/integration/test_drafts.py`. Then, in `SyntheticPartition` in `management_app/adapters/configuration_repository.py` and in `management_app/adapters/draft_repository.py`, add the following (FR-009):
  - the audit deadline in each pending-index entry;
  - pruning of expired entries under the batch lock;
  - a global count of unexpired entries;
  - a host-only snapshot of at most 24 IDs, ordered by `(deadline, operation ID)`;
  - a host-scoped receipt read that validates the ID, operation, outcome, retention and deadline without a session scope, and binds identity as the owner path does: `stored.owner` equals `owner_key` of the host's environment reference, the host's tenant and `receipt.actor_ref`, and the index entry's owner digest equals `stored.owner`;
  - a host-only revision metadata read that returns only a committed revision's `id`, `createdAt` and `createdBy`, and fails closed for anything else.

  **Test**: owner reads and responses are unchanged. Expired receipts are neither counted nor returned. The snapshot contains metadata only, and the host read never touches a draft, marker or view. The revision metadata read never fetches or validates a configuration graph, and returns nothing for a malformed ID, a missing revision or an invalid field. A receipt whose owner, actor or index digest disagrees, including the `foreign` fault in `tests/integration/test_audit_privacy.py`, is rejected by the host read.
- [X] T017 [US3] Test regression 6 first in `tests/contract/test_drafts.py`, `tests/integration/test_draft_recovery.py` and `tests/integration/test_configuration_persistence.py`, and the editor message in the new `tests/unit/test_draft_state.py`. Then add admission (FR-009):
  - one shared pre-commit check on `SyntheticPartition` in `management_app/adapters/configuration_repository.py`, called after the existing preconditions and only for batches that create a new receipt, by both `SyntheticPartition._batch` and the `ContainerDouble._batch` override in `tests/integration/test_configuration_persistence.py`;
  - a typed capacity error that the publish wrapper in the same file re-raises unchanged instead of `configuration_store_unavailable`;
  - in `management_app/adapters/draft_repository.py`, the publish handler that catches `RuntimeError` and the commit handler that catches `OSError` and `RuntimeError` re-raise the capacity error before any recheck or reconciliation;
  - in `management_app/api/drafts.py`, map that error to the existing 503 problem (`configuration_unavailable`) and emit exactly one `overload` per refused mutation, added to `draft_alert` in `management_app/observability.py`;
  - in `management_app/state/drafts.py`, `management_app/state/configuration_editor.py` and `management_app/state/settings.py`, show one message for any draft 503, for example "Temporarily unavailable. Reload to check saved changes, then try again.";
  - in `docs/security.md`, the global capacity refusal, its one-bit disclosure and its availability trade-off, citing the recorded security review decision and its reference; in `docs/configuration-guide.md`, what "temporarily unavailable" means; in `docs/runbooks/configuration-updates.md`, an `overload` row.

  **Test**:
  - With 24 receipts pending, any owner's save, discard, update or publish gets 503 and exactly one `overload`, writes nothing and reveals no count or owner, against both `SyntheticPartition` and `ContainerDouble`.
  - End to end through the API, a refused save, discard, update and publish each surface as the capacity error through every wrapper and handler, with exactly one `overload`, no recheck or reconciliation, and never an uncertain commit, `draft_receipt_unavailable` or 409.
  - A retry of a committed action is never refused for capacity: reconciliation returns its result, a stale client retry keeps its 409, and audit-pending success is unchanged.
  - The count never exceeds 24 under concurrent batches, and one delivery frees capacity.
  - Save, update, publish and discard each show the one message on a draft 503.

  **Docs**: links resolve and every new alert reason has a runbook row.
- [X] T018 [US3] Test regressions 1–5, 7–10 and 13 first in `tests/integration/test_draft_recovery.py`, using the injected manual clock, with every partition user in a scenario on that scenario's one loop. Then add the host task in the new `management_app/services/draft_recovery.py` (FR-009), built and returned unstarted by `compose_synthetic_drafts` in `management_app/composition.py`, which the browser host also calls. The builder must refuse parameters that break the invariants.
  - Inject one clock with `now`, `sleep` and `timeout`, whose `now` is the repository's clock. The schedule, the pass and attempt timeouts and the start rule use only that clock, never loop time. After a jump past several ticks, run at most one catch-up pass and resume at the next `T0 + kP`.
  - Add one `ManualClock` with `now`, `sleep` and `timeout` in `tests/conftest.py`. `advance` wakes due waiters on their own loop through `call_soon_threadsafe`, and `Environment.clock` and `Environment.advance` delegate to it. Pass its `now` to `ContainerDouble` and `SyntheticPartition` when they are built, in `draft_environments` and `draft_store` (`tests/integration/test_drafts.py`), and pass the clock to `compose_synthetic_drafts` in `draft_api` (`tests/contract/test_drafts.py`), `reopen()` and `draft_store` (`tests/integration/test_drafts.py`). Give the new clock arguments of `SyntheticPartition` and `ContainerDouble` a default, because non-draft tests build them without arguments, and keep `Environment.now` readable as a datetime derived from the clock. In `tests/editor_app.py`, the partition takes `time.time` and the builder a system clock, and the task is never started.
  - Each attempt runs its receipt read, revision metadata read (for a publish), append and acknowledgement together under one 2 s timeout, and starts only when `floor(deadline) − now ≥ 2 s`.
  - For a publish, use the T016 revision metadata read, never `read_revision`.
  - Extend `draft_alert` with the fixed pass and teardown reasons and a bounded count, keeping `pending`, `backlog`, `conflict`, `denied` and `overload`.
  - The task never calls `access` and never renews a TTL. It acknowledges only exact records, conditionally on the ETag.
  - In `docs/security.md`, add the host recovery boundary, its identity binding, metadata-only snapshots and revision reads, content-free alerts, and the FR-009 threat model summary with its diagram.
  - In `docs/runbooks/configuration-updates.md`, add rows for `overrun`, `at_risk` and `unavailable`, and for `teardown_clean`, `teardown_pending` and `teardown_unknown`, each saying the recovery task emits it once a fixture starts the task. Leave the introduction and the `pending` and `backlog` row to T019.

  **Test**:
  - Delivery works without readers, and the revoked session still gets 401 or 403.
  - Every pass ends within 60 s, and attempts continue after failures. A pass whose stalled attempts plus overhead exceed 60 s is cut at 60 s and emits `overrun`.
  - No attempt starts unless `floor(deadline) − now ≥ 2 s`, including when the raw deadline still leaves 2 s; an attempt started with exactly 2 s left is acknowledged.
  - A host-recovered publish fetches no configuration graph, and a malformed revision yields `conflict` without acknowledgement.
  - A receipt whose owner, actor or index digest disagrees yields `conflict` without acknowledgement, and later receipts are still delivered.
  - A receipt committed before `a` is delivered by `a + 360 s` when `a + 360 s = floor(deadline) − 2 s`.
  - `overrun`, `at_risk` and `unavailable` fire as planned.
  - A partial attempt is completed without a duplicate record.
  - With both hosts on one partition and one audit sink on one event loop, concurrent passes and owner recovery produce one record and one acknowledgement.
  - With the sink down for the whole 3600 s window and the clock advanced in steps of at most 300 s, every receipt records at least nine attempts, no gap above 360 s and no attempt after its cutoff.
  - Existing tests that use `Environment.clock` and `Environment.advance` still pass unchanged.

  **Docs**: links resolve, the diagram renders, and every new alert reason has a runbook row.
- [X] T019 [US3] Test regression 11 first. Then run the task and its teardown in the in-process draft fixtures only:
  - the fixtures in `tests/integration/test_draft_recovery.py` run the startup pass, the periodic passes and teardown, through an async context that the scenario enters inside its own `asyncio.run`;
  - `draft_api` in `tests/contract/test_drafts.py` starts no task and runs only teardown (the final pass and the count) at the lifespan shutdown of the FastAPI app it creates, on the TestClient's portal loop, after the test body and every other client have finished; the app that `reopen()` in `tests/integration/test_drafts.py` builds starts no task and runs no teardown;
  - `draft_store` in `tests/integration/test_drafts.py` gets its own audit sink and the same async context, and builds the task through `compose_synthetic_drafts` with `draft_access` and an unserved `FastAPI()` app; if a scenario never entered it, the finalizer runs teardown in its own `asyncio.run` after the scenario's loop has closed; the finalizer fails a test that started the task without completing teardown;
  - `draft_environments` in `tests/conftest.py` gets no task. The browser host in `tests/editor_app.py` never starts it, and `code/tools/scripts/smoke.py` is unchanged.
  - During teardown the manual clock auto-advances to the earliest due time whenever every waiter on the loop is blocked on it. The harness wraps teardown in a 10 s real-time watchdog (`TEARDOWN_WATCHDOG_SECONDS`, the only reader of real time) that reports `teardown_unknown`, fails the test and still disposes of the data. Stall doubles await the clock or an unresolved future and never block the thread; regression 11 trips the watchdog with a double that keeps the loop busy without waiting on the clock.
  - Give each fixture-owned audit sink a `sink.offline` switch that persists through teardown.
  - Register a `teardown_pending` marker in `code/management/pyproject.toml`. Every test that uses `draft_api` or `draft_store`, including those in `tests/integration/test_drafts.py`, `tests/integration/test_audit_privacy.py`, `tests/integration/test_configuration_publication.py` and `tests/integration/test_configuration_persistence.py`, either tears down clean or carries the marker because it deliberately leaves a receipt pending or undeliverable. None suppress the outcome. In particular:
    - `test_two_reviewers_update_and_publish_once_even_with_pending_audit` in `test_configuration_publication.py` replaces its final `monkeypatch` of the sink with `sink.offline` and carries the marker;
    - `test_pending_receipts_fail_closed_without_logging_content` in `test_audit_privacy.py` carries the marker for all three faults (`expired`, `foreign`, `malformed`);
    - `test_overlap_is_scoped_and_never_includes_expired_keys` in `test_drafts.py` carries the marker, because its other-tenant receipts stay in `conflict` past the test's one-hour advance;
    - `test_restart_recovers_only_owner_receipts_without_touching_newer_work` in `test_drafts.py` stays unmarked and tears down clean.
  - In `docs/runbooks/configuration-updates.md`, replace "no runtime recovery job" with the in-process fixtures' bounded recovery and state that no live job exists; rewrite the `pending` and `backlog` row so that it no longer depends on the owner reloading; and add the teardown contract, the marker, the `sink.offline` switch, the watchdog and the rollback steps.
  - In `docs/testing.md`, name the fixtures that run the full schedule and those that run only teardown, and the loop each uses; describe the `draft_store` finalizer; say that fixtures fail on an unexpected or unknown teardown; explain the marker and `sink.offline`; and keep the statement that the browser host never starts recovery.

  **Test**:
  - Clean teardown passes. A pending count fails unless the test carries the marker, and a marked test that ends clean fails. An unknown count always fails, including one reported by the watchdog.
  - `draft_store` tears down from its finalizer when the scenario never entered the context.
  - Synthetic data is disposed of in every case, within 64 s of clock time.
  - No task outlives its host, `draft_api` starts no periodic task, and the browser host's composition starts no recovery task.

  **Docs**: links resolve.
- [X] T020 [P] Extend `tests/integration/test_live_composition.py` and `tests/contract/test_entrypoint.py` for regression 12. Repeat the [disabled parity matrix](quickstart.md#disabled-parity-matrix) for the candidate (SC-005–006).

  **Check** and **Test**:
  - Shipped composition builds no recovery task or capacity limit.
  - There are no new routes, grants, resources or retention changes.
  - User reads do no cross-owner work, and their responses keep the same shape and owner data, excluding the fresh `operation` value.
  - Alerts contain no content, actor, owner or operation.
  - Operation counts are unchanged while drafts are disabled.
- [ ] T021 [P] Check the FR-009 documentation that T017–T019 shipped, in `docs/security.md`, `docs/runbooks/configuration-updates.md`, `docs/configuration-guide.md` and `docs/testing.md` (SC-006). Fix only broken links, fragments or diagrams. The global cap stays described as a known availability trade-off, as decided by the security review and approval, not as an accepted risk.

  **Docs**: links and fragments resolve and diagrams render. Trace a revoked owner's pending receipt to its delivery or to an `at_risk` alert, with no proof claimed after deletion.

Dependencies: T016 → T017 → T018 → T019 → (T020 ∥ T021). Keep the
disabled baseline at every step.
