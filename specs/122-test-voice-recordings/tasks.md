# Tasks: Keep test voice audio for playback

**Input:** [Spec](spec.md), [plan](plan.md), [research](research.md),
[data model](data-model.md), [admission](contracts/admission.md),
[media](contracts/media.md), [management](contracts/management.md) and
[verification guide](quickstart.md). No implementation before recorded approval.

Paths are repository-relative. Within each phase write tests first, confirm
they fail for the intended reason, then implement and rerun. `[P]` denotes
independent files after prerequisites. Keep recording unavailable in every
environment throughout #194. [#267](https://github.com/PerfectThymeTech/allegro/issues/267)
owns activation. No task authorizes publication, deployment or live calls.

## Phase 1: Setup

- [X] T001 [P] Add synthetic permit and media conformance fixtures in `code/contracts/recording_vectors.py` covering legacy omission, all sources, known timed tones, gaps, signed sample extremes, partial windows, corrupt indices and byte slices. Document usage in `code/contracts/README.md`.
- [X] T002 [P] Verify mirror availability, advisories, Python compatibility and Linux packaging for the async Blob SDK; pin with uv in `code/backend/pyproject.toml` and `code/management/pyproject.toml` and regenerate their `uv.lock` files. Check both independent builds.

## Phase 2: Foundation — required for every story

- [X] T003 [P] Test default-off, invalid environment/account, missing binding, local startup and management fingerprint drift in `code/tools/tests/test_application_settings_contract.py` and both apps' `tests/contract/test_entrypoint.py` (FR-002, FR-023).
- [X] T004 [P] Test fixed recording event schemas, correlation, redaction of sentinel PCM/text, raw IDs, URLs and exception data, and metric cardinality in `code/backend/tests/unit/test_recording_events.py` and `code/management/tests/integration/test_audit_privacy.py` (FR-020, SC-006).
- [X] T005 Implement [data-model.md](data-model.md) `Availability.enabled` and recording store bindings in `code/backend/src/caller_runtime/settings.py` and `code/management/management_app/settings.py`; include management settings in `code/management/management_app/live.py` reviewed fingerprint without changing unbound startup.
- [X] T006 Add bounded FR-020 events and recording metrics to `code/backend/src/caller_runtime/observability.py`, `code/management/management_app/observability.py` and adjacent `metrics.py` files; use fixed route names, never path values.

**Checkpoint:** legacy startup and telemetry still pass with no storage.

## Phase 3: US2 — test-only admission (P1)

**Independent test:** run the flag × source × request × origin matrix with
an injected recorder spy. Unauthorized combinations allocate nothing.

- [X] T007 [P] [US2] In `code/backend/tests/contract/test_permit_vector.py` and `code/backend/tests/contract/test_voice_endpoint.py` test legacy, expired/replayed, malformed, non-test, production, customer, telephony, unknown, all three authorized sources and opt-out. Distinguish invalid admission from recording refusal (FR-001–003, SC-001).
- [X] T008 [P] [US2] Test ticket choice, reissue conflicts, user/application binding, forged source/run, text exclusion and strict relay compatibility in `code/management/tests/contract/test_browser_tests.py` and `code/management/tests/contract/test_permit_vector.py`.
- [X] T009 [US2] Implement [data-model.md](data-model.md) `Request.v`, `Request.requested`, `Request.source`, `Request.runId` in `code/management/management_app/models/test_session.py` and `code/backend/src/caller_runtime/domain/conversation.py`; adapt `code/management/management_app/security.py` and `code/backend/src/caller_runtime/adapters/identity.py` without changing old signed payloads or weakening verification.
- [X] T010 [US2] Bind the strict ticket choice to issuance and request reuse in `code/management/management_app/api/test_sessions.py`; restrict public requests to Test Lab, preserve CSRF and workload checks. Validate conditional ready in `code/management/management_app/adapters/test_session_client.py`.
- [X] T011 [US2] Implement separate post-admission policy and optional recorder port in `code/backend/src/caller_runtime/services/recording.py`; wire decision, refusal and optional ready extension in `code/backend/src/caller_runtime/api/voice.py`. Prove no extra calls, slots or storage for refused sessions.
- [X] T012 [US2] Test and expose availability via `code/backend/src/caller_runtime/api/status.py`, `code/management/management_app/adapters/runtime_status_client.py` and `code/management/management_app/api/test_sessions.py`. Cover absent/stale status and role denial in `code/backend/tests/contract/test_status_endpoint.py` and `code/management/tests/contract/test_status_api.py`.

## Phase 4: US1 — choose and capture one session (P1)

**Independent test:** opt in once on the owned host, compare two decoded
tracks with actual frames, then start again and verify no recording.

- [X] T013 [P] [US1] Exercise wire acceptance, credited goodbye input, failed sends, interruption, muted gaps, bursts, one clock across handoffs, no frames and short calls in `code/backend/tests/integration/test_voice_continuous_session.py` and media vectors in `code/backend/tests/contract/test_recording_media.py` (FR-004–006, FR-012–013).
- [X] T014 [P] [US1] Test US1 copy, default and reset on every exit, permission ordering, flag changes, keyboard, switch semantics, narrow wrapping and both themes in `code/management/tests/browser/test_test_page.py` and `code/management/tests/browser/test_theme.py` (FR-009–011).
- [X] T015 [US1] Implement immutable [data-model.md](data-model.md) `Recording.id`, `Recording.environment`, `Recording.ownerKey`, `Recording.source`, `Recording.runId`, `Recording.conversationId`, `Recording.leg`, `Recording.revisionId`, `Recording.revisionNumber`, `Recording.startedAt` and locator rules in `code/backend/src/caller_runtime/domain/recording.py`.
- [X] T016 [US1] Encode aligned windows, limits and index per media v1 in `code/backend/src/caller_runtime/services/recording_media.py` for [data-model.md](data-model.md) `Track.direction`, `Track.frames`, `Track.bytes`, `Track.peaks`, `Commit.samples`, `Commit.callerBytes`, `Commit.assistantBytes`, `Commit.windows` and `Commit.state`.
- [X] T017 [US1] Implement conditional create and paired appends in `code/backend/src/caller_runtime/adapters/recording_store.py` with managed identity, position checks and no blind retries. Test collision, ambiguous write and deleted object in `code/backend/tests/unit/test_recording_store.py`.
- [X] T018 [US1] Connect bounded worker and UTC/monotonic clock to successful ready, accepted input, sent output and teardown in `code/backend/src/caller_runtime/api/voice.py`, `services/recording.py`, `composition.py` and `live.py` under that runtime package (FR-001, FR-004–008).
- [X] T019 [US1] Add the Speech disclosure and token-styled switch in `code/management/management_app/pages/test_console.py` and `code/management/management_app/components/live_audio.py`. Implement [data-model.md](data-model.md) `Availability.record`, capability lookup, pre-microphone latch, ticket, ready indication and reset in `code/management/management_app/components/live_audio_js.py`.

## Phase 5: US7 — isolate failures (P1)

**Independent test:** compare five recorded and five unrecorded synthetic
sessions with injected faults. Calls and slots must behave identically.

- [X] T020 [P] [US7] Add delay, outage, encoding fault, saturated queue/pool, cap equality, time limit, cancellation, disconnect and shutdown cases to `code/backend/tests/integration/test_recording_failures.py` (FR-006–008, SC-007).
- [X] T021 [P] [US7] Build five-actor deterministic latency, frame loss, memory/queue, slot and recovery comparison in `code/backend/tests/load/test_recording_capacity.py`, including repeated starts while finalizing (SC-004).
- [X] T022 [US7] Complete bounded executors, abort-on-overflow, deadline, prefix sealing, idempotent shutdown and detached finalizer cleanup in `code/backend/src/caller_runtime/services/recording.py` and `code/backend/src/caller_runtime/composition.py`; verify failure evidence and no effect on call health.

## Phase 6: US4 — enforce access and audit (P1)

**Independent test:** use synthetic objects to check every action by owner,
other tester, editor and outsider, including missing and foreign scopes.

- [X] T023 [P] [US4] Test read/delete policies, missing-equivalent status/body/headers, forged IDs, cross-environment access, CSRF, mixed credentials and post-expiry ranges in `code/management/tests/contract/test_recordings.py` (FR-018, SC-002).
- [X] T024 [P] [US4] Test one audit per attempt (one logical audit across authorized run retries), separate denials, outage before effects, partial outcomes, lost acknowledgements and reconciliation in `code/management/tests/integration/test_recording_audit.py` (FR-019–020, SC-006).
- [X] T025 [US4] Implement [data-model.md](data-model.md) `Audit.id`, `Audit.timestamp`, `Audit.dayBucket`, `Audit.actor`, `Audit.action`, `Audit.recordingId`, `Audit.runId`, `Audit.deletedCount`, `Audit.lastProgressMs`, `Audit.outcome`, `Audit.reason`, `Audit.correlationId` and TTL in `code/management/management_app/models/recording.py` and `code/management/management_app/adapters/recording_audit.py`. Reserve and conditionally complete one call-audit item; reconcile ambiguous outcomes.
- [X] T026 [US4] Validate locators, metadata and bounded reads against media vectors in `code/management/management_app/adapters/recording_store.py` and `code/management/tests/unit/test_recording_store.py`; enforce ETags and reject inconsistent scope, sizes and corrupt indices.
- [X] T027 [US4] Gate all actions before disclosure with `code/management/management_app/services/recordings.py` and `code/management/management_app/api/recordings.py`; compose identity, store, audit and sanitized failures in `code/management/management_app/composition.py` and `code/management/management_app/live.py`. Exercise the policy with injected operations before adding routes.

## Phase 7: US3 — stream from an offset (P1)

**Independent test:** compare complete playback and ranges against known
sample slices for each track, including the interrupted prefix.

- [X] T028 [P] [US3] Test time mapping, header/body boundaries, saturated mix, partial and nonplayable states, malformed media and bounded expansion in `code/management/tests/unit/test_recording_playback.py` (FR-004, FR-014).
- [X] T029 [P] [US3] Test management audio responses, suffix/odd ranges, invalid offsets, stale reads, audit, no redirects, downloads or storage data in `code/management/tests/contract/test_recordings.py` (FR-014–015, FR-017–019).
- [X] T030 [US3] Implement indexed reads, bounded decoding and virtual WAV slicing in `code/management/management_app/services/recording_playback.py`; preserve session offsets for #118 and #125.
- [X] T031 [US3] Serve the inline audio route in `code/management/management_app/api/recordings.py`, including 200/204/206/416, cache restrictions, stream limits, cancellation and audited outcomes. Test SC-003 in `code/management/tests/browser/test_recording_playback.py`: first rendered sample within 2 s for silent and audible starts, audible output within the same 2 s for audible starts, preserved silence and clock offsets. First byte alone must not pass.

## Phase 8: US6 — erase on time (P1)

**Independent test:** delete as owner and run owner, retry partial failure,
then advance a fake clock through expiry with lifecycle deliberately late.

- [X] T032 [P] [US6] In `code/management/tests/integration/test_recording_erasure.py` test audited missing-equivalent 404 during capture/finalization and owner deletion after finalization including failed and incomplete objects. For drained multi-page synthetic runs inject verification and deletion timeouts, lost acknowledgements, restart and concurrent retries: empty 202, durable resume, one owner audit and accurate count, no early deletes, empty 204 only after verified erasure. Cover foreign owners, prefix collisions, active writers, races, expiry and delayed lifecycle (FR-016, FR-019, FR-021–022, SC-005).
- [X] T033 [P] [US6] Test mock plans in `code/infra/terraform/app_environment/tests/composition.tftest.hcl` for regional isolation, identity scopes, default-off, non-int rejection, creation-age expiry, zero retained copies and safe disable; cover replacement protection in `code/tools/tests/test_terraform_delivery.py` (FR-002, FR-021, FR-023).
- [X] T034 [US6] Implement individual owner deletion only after capture stops and finalizes (including failed and incomplete; audited missing-equivalent 404 until then) and drained run-owner deletion in `code/management/management_app/api/recordings.py`, `code/management/management_app/services/recordings.py` and `code/management/management_app/adapters/recording_store.py`. Persist [data-model.md](data-model.md) `Checkpoint.phase`, `Checkpoint.cursor`, `Checkpoint.pending` on one logical audit via `code/management/management_app/adapters/recording_audit.py`. Bound verification and conditional deletion batches, resume either phase on retry after timeout (empty 202), reconcile counts and return empty 204 only after verified erasure. No conversation delete.
- [X] T035 [US6] Add expiry checks, resumable sweep, system audit and lag monitoring in `code/management/management_app/services/recording_expiry.py` and `code/management/management_app/composition.py`; verify cleanup continues while capture is off.
- [X] T036 [US6] Provision optional private storage, container, endpoint/DNS, custom roles, creation-age policy and deletion diagnostics in `code/infra/terraform/app_environment/recordings.tf` and `code/infra/terraform/app_environment/variables.tf`; keep store lifetime independent of enablement.
- [X] T037 [US6] Wire app settings, prerequisites, manifest and alert thresholds in `code/infra/terraform/app_environment/container_apps.tf`, `code/infra/terraform/app_environment/outputs.tf` and `code/infra/terraform/app_environment/monitoring.tf`; update environment validation and drift tests in `code/tools/scripts/validate_environment.py`, `code/tools/scripts/check_environment.py` and corresponding `code/tools/tests/test_validate_environment.py` and `code/tools/tests/test_check_environment.py`.

## Phase 9: US5 — request per-track peaks (P2)

**Independent test:** compare peak bins with generated audio and verify
access and audit without requesting a playback stream.

- [X] T038 [P] [US5] Test 50 Hz peak values, silence, final short and clipped bins and no full decode in `code/management/tests/unit/test_recording_peaks.py` (FR-013).
- [X] T039 [P] [US5] Test both tracks, invalid and out-of-bounds intervals, role matrix, expiry and audit in `code/management/tests/contract/test_recordings.py` (FR-013, FR-018–019).
- [X] T040 [US5] Implement bounded bin selection and guarded peaks route in `code/management/management_app/services/recordings.py` and `code/management/management_app/api/recordings.py` using the stored index.

## Phase 10: Cross-cutting verification and delivery

- [X] T041 [P] Exercise the opted-in and legacy two-app journey through playback, peaks, owner deletion, refusal and content exclusion in `code/e2e/tests/test_live_journey.py`; include an authorized non-browser client and confirm text behavior unchanged.
- [X] T042 [P] Document collection, residency, deletion, access, review boundary, threats and controls in `docs/security.md`; add the Mermaid recording sequence and ownership to `docs/architecture.md` (FR-023, FR-025).
- [X] T043 [P] Update `docs/conversation-endpoints.md` and `docs/configuration-guide.md` for versioned contracts, disclosure, opt-in, scope, flag and future run and #158 copy obligations including destination permission, disclosure and unchanged expiry (FR-024–026).
- [X] T044 [P] Document alerts, audit reconciliation, deletion requests, recovery, controlled rollout and rollback in `docs/runbooks/monitoring.md`, `docs/runbooks/recordings.md` and `docs/environments.md`. Include cost/quota checks and drift response (FR-026).
- [X] T045 Record deterministic results, live protocol, owners and pending post-deployment `int` SC-003/004 measurements in `docs/capacity.md` per `specs/122-test-voice-recordings/quickstart.md`. For SC-003 report first rendered sample within 2 s at silent and audible offsets and audible output within the same 2 s at audible starts; verify gaps preserve session time. Neither first byte nor local results qualify.
- [ ] T046 After explicit approval of the deferral, revised design and tasks, preserve the unbound upgrade and rollback from `main` (FR-002, FR-010, FR-026, SC-001). First demonstrate the current `int` drift with the quiet comparison in [quickstart](quickstart.md).
  - Extend `code/infra/terraform/app_environment/tests/composition.tftest.hcl` for no recording settings, storage, endpoint, grants, diagnostics or alerts when unbound. Exercise invalid inputs in `code/tools/tests/test_validate_environment.py` and both apps' `tests/contract/test_entrypoint.py`: refuse the invalid candidate before effects and retain the working baseline.
  - Cover the strict legacy status reader and extra unbound probe in `code/backend/tests/contract/test_status_endpoint.py` and `code/management/tests/contract/test_status_api.py`. Preserve the unbound legacy response in `code/backend/src/caller_runtime/api/status.py` and avoid new remote availability probes via `code/management/management_app/composition.py`. Keep bound availability and per-session opt-in.
  - Extend `code/e2e/tests/test_live_journey.py` for synthetic baseline, upgrade and reverse-order rollback with and without a recording request. Check ordinary calls and cleanup, unchanged fingerprint, no recording clients, workers, playback routes, polling, new writes, privacy or billable effects. Check hidden controls in `code/management/tests/browser/test_test_page.py`. Retain bound-disabled cleanup, opt-in and non-test rejection coverage.
  - Restore `code/infra/environments/int/int.tfvars.json` exactly from the reviewed `main` base (omit the binding; preserve both image pins and the unbound fingerprint).
  - Update `docs/conversation-endpoints.md`, `docs/configuration-guide.md`, `docs/environments.md` and `docs/runbooks/recordings.md` in the same change to distinguish legacy-compatible unbound delivery and reversal from future #267 activation and bound rollback. Verify zero environment diff and all disabled-increment checks in [quickstart](quickstart.md).
- [ ] T047 After T046, rerun the checks in `specs/122-test-voice-recordings/quickstart.md`, including `code/tools/scripts/ci.py` checks, browser, e2e, mocked Terraform, documentation and existing supply-chain checks. Verify no unbound monitoring of [data-model.md](data-model.md) `Audit.lastProgressMs` and retain the bound five-minute stall regression. Record safe results and #267's outstanding live obligations in `specs/122-test-voice-recordings/gates.md` via the ledger tool. Require fresh convergence, Project checks and independent reviews of the revised increment.
  - Before merge require revision-specific proof for every [matrix case](quickstart.md#disabled-increment-fr-002-and-sc-001), including zero new live effects and a reversible upgrade. Inspect `.github/workflows/images.yml` without dispatching it. Block a publication-triggering merge unless release owners verify prevention or complete all prior review and authorization requirements including #196. Stop on active effects, uncertainty or missing evidence; never waive a check.

## Dependencies and implementation strategy

Setup → foundation → US2 → US1 → US7 is the **local capture MVP** with
injected storage. It is not releasable alone. US4 can use vectors after
foundation. US4 → US3, US6 and US5; US6 also needs US2 settings. Finish all
stories before Phase 10 and run convergence. Serialize edits to shared
routes, composition and fixtures. T046 and T047 are sequential and require
renewed approval. Activation is outside this task list.

Parallel test pairs after predecessors: US2 T007/T008, US1 T013/T014,
US7 T020/T021, US4 T023/T024, US3 T028/T029, US6 T032/T033 and US5
T038/T039. T041–T044 touch separate files. Run one implementation phase
per session, checking off work only with its implementation and evidence.
