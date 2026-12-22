# Tasks: Console v2 · Conversation records (runtime)

**Inputs:** [spec](spec.md), [plan](plan.md), [research](research.md),
[data model](data-model.md), [OpenAPI](contracts/conversation-records.openapi.json)
and [quickstart](quickstart.md). Resolve analysis and obtain human approval
before T001. All paths are relative to the repository root. In each phase
write the tests first, observe failure for the intended reason, then run
them against the implementation. `[P]` indicates disjoint work at that step.

## Phase 1: Setup

**Goal:** Reusable synthetic data and validation for both services, no live dependencies.

- [X] T001 [P] Add deterministic UTC/monotonic clocks, conditional shared store double with independently delayed commit, replica visibility and expiry, conflicts, throttling and timestamped write attempts in `code/backend/tests/record_doubles.py`.
- [X] T002 [P] Add contract source parity, local reference resolution and closed metadata fixture checks in `code/backend/tests/contract/test_record_schema.py` against `specs/118-conversation-records/contracts/conversation-records.openapi.json` (FR-015, FR-034).
- [X] T003 Publish the accepted 1.0.0 contract in `code/contracts/conversation-records.openapi.json` and describe compatibility, consumer responsibilities and non-audit scope in `code/contracts/README.md`; run T002.

## Phase 2: Foundation

**Goal:** Isolated, bounded infrastructure and record types. Block story work until mock plans and repository tests pass.

- [X] T004 [P] Specify partition, TTL, index, runtime-only least privilege, regional private access and absence of human/management grants in `code/infra/terraform/modules/data-store/tests/data_store.tftest.hcl`, `code/infra/terraform/app_environment/tests/composition.tftest.hcl` and `code/tools/tests/test_cosmos_contract.py` (FR-013, FR-029, FR-032).
- [X] T005 [P] Test TTL defaults, overrides, invalid values, identity-only client allowlist and readiness independent of records in `code/tools/tests/test_application_settings_contract.py`, `code/backend/tests/unit/test_live_settings.py` and `code/backend/tests/unit/test_azure_clients.py` (FR-014, FR-032).
- [X] T006 [P] Test metadata validation, combined row and escaped-byte boundaries, counter accuracy, revision overflow, forbidden keys and sentinel values in `code/backend/tests/unit/test_record_model.py` (FR-002, FR-005–008, FR-011–012).
- [X] T007 [P] Test conditional creation, stale snapshots, ambiguous commit, retry deduplication, expiry, resume races and reserved model ids in `code/backend/tests/unit/test_record_repository.py` (FR-001, FR-004, FR-014, FR-026).
- [X] T008 Provision container, composite index and scoped runtime role in `code/infra/terraform/modules/data-store/main.tf`, `code/infra/terraform/modules/data-store/variables.tf` and `code/infra/terraform/app_environment/data_store.tf`; update `code/infra/terraform/modules/data-store/README.md` (R2).
- [X] T009 Wire retention and enablement in `code/infra/terraform/app_environment/variables.tf`, `code/infra/terraform/app_environment/container_apps.tf`, `code/infra/environments/int/int.tfvars.json`, `code/backend/src/caller_runtime/settings.py`, `code/backend/src/caller_runtime/live.py` and `code/backend/src/caller_runtime/composition.py`; validate the environment through `code/tools/scripts/check_environment.py` (data-model.md: `Internal.ttl`).
- [X] T010 Implement closed identity and position types in `code/backend/src/caller_runtime/domain/records.py` (data-model.md: `Position.id`, `Position.startedAt`, `Position.channels`, `Position.currentAgentId`, `Position.currentCommunityId`, `Revision.id`, `Revision.number`, `Record.schemaVersion`, `Record.revision`, `Record.revisionsUsed`, `Record.entryAgentId`, `Record.firstCommunityId`, `Record.origin`, `Record.runId`, `Record.itemId`).
- [X] T011 Add bounded rows and counters to `code/backend/src/caller_runtime/domain/records.py` (data-model.md: `Handover.fromAgentId`, `Handover.toAgentId`, `Handover.communityId`, `Handover.path`, `Handover.result`, `Handover.offsetMs`, `ToolCall.toolId`, `ToolCall.actionName`, `ToolCall.offsetMs`, `ToolCall.durationMs`, `ToolCall.outcome`, `FailedTurn.offsetMs`, `FailedTurn.code`, `Record.handovers`, `Record.toolCalls`, `Record.interruptOffsetsMs`, `Record.failedTurns`, `Record.reopenOffsetsMs`, `Record.switches`, `Record.handoverCount`, `Record.toolCallCount`, `Record.interruptCount`, `Record.failedTurnCount`, `Record.reopenCount`, `Record.switchCount`, `Record.truncated`).
- [X] T012 Define the query-capable port in `code/backend/src/caller_runtime/domain/ports.py`, isolate managed Cosmos access in `code/backend/src/caller_runtime/adapters/azure_clients.py` and implement conditional persistence, strict loading, bounded retry and TTL exclusion in `code/backend/src/caller_runtime/adapters/record_repository.py` (data-model.md: `Internal.kind`, `Internal.ttl`).

## Phase 3: US1 — Record each conversation (P1, MVP)

**Independent test:** Run both endpoints against the shared double and inspect one retained record per id, lifecycle, exact counts and outcomes without a read API.

- [X] T013 [P] [US1] Cover first-match overlaps, `unresolved` fallback preserving `time_limit`, failed-turn recovery, reopens, length and clock boundaries in `code/backend/tests/unit/test_record_lifecycle.py` (FR-009, FR-010, SC-001).
- [X] T014 [P] [US1] Exercise open, first message, rejected/legacy id, immediate short-turn transitions before/after commit across replicas, failures, idle, repeated reopen, revision changes, goodbye immutability and expiry in `code/backend/tests/integration/test_text_records.py`. Verify ordering behind known creates, apply once on successful recheck, missing metric only on proven absence and one unresolved drop on persistent uncertainty at deadline. Assert unchanged chat, no backfill or receipts (FR-001–004, FR-009, FR-014, SC-007).
- [X] T015 [P] [US1] Exercise ready vs failed admission, applied/refused handovers, tools including denial and deadline, interruptions, all end paths, cancellation and restart in `code/backend/tests/integration/test_voice_records.py` (FR-001, FR-005–011).
- [X] T016 [P] [US1] Test pacing, periodic-only coalescing, ordered running/waiting writes within ten seconds, per-interval budgets, stale generations, earliest-expiry scheduling under pressure, read/sweep races, drain, shared retry deadline and recovery in `code/backend/tests/unit/test_record_writer.py` (FR-004, FR-026, SC-009–010).
- [X] T017 [US1] Implement first-match reducer with `unresolved` last and independent reason, interval accounting and effective read/resume transitions in `code/backend/src/caller_runtime/domain/records.py` (data-model.md: `Record.status`, `Record.lastCheckpointAt`, `Record.lastReplyAt`, `Record.endedAt`, `Record.lengthSeconds`, `Record.endReason`, `Record.outcome`, `Internal.running`, `Internal.idleSeconds`, `Internal.dueAt`, `Internal.activeSince`, `Internal.sumPreviousActiveMs`).
- [X] T018 [US1] Implement non-throwing observer, immediate async transitions distinct from periodic checkpoints, paced earliest-expiry scheduling allowing for commit and propagation, conditional writes, due sweep, shutdown and loss reporting in `code/backend/src/caller_runtime/services/record_writer.py` and `code/backend/src/caller_runtime/adapters/record_repository.py`. Order behind known creates and recheck off-path within the same bounded retry budget; distinguish proven absence from unresolved drops. Bind lifespan in `code/backend/src/caller_runtime/composition.py` (R3).
- [X] T019 [US1] Capture trusted admission metadata, origin and effective text id across both start paths; distinguish new vs continuing, never backfill, handle failed turns, disconnects, waiting, resume and late turns in `code/backend/src/caller_runtime/services/text_conversation.py` and `code/backend/src/caller_runtime/api/text.py` (FR-001, FR-003, FR-009, FR-027).
- [X] T020 [US1] Bind voice ready and exactly-once termination across disconnect, server goodbye and cleanup in `code/backend/src/caller_runtime/api/voice.py` and `code/backend/src/caller_runtime/services/session_end.py` (FR-001, FR-009).
- [X] T021 [US1] Observe handover decisions, real interruptions, answers, work deadlines and one timed capability result per configured invocation in `code/backend/src/caller_runtime/services/conversation_policy.py`, `code/backend/src/caller_runtime/services/conversation.py` and `code/backend/src/caller_runtime/adapters/capability_client.py` without reading history payloads (R1).

## Phase 4: US2 — Management list and detail (P1)

**Independent test:** Seed tied starts, expired and mixed-origin records. Verify two pages, detail and each failure response on both sides without a conversation.

- [X] T022 [P] [US2] Add list/detail provider tests including HTTPS, role, auth before parsing, query limits, all filters, no-store, malformed cursor, expiry and unavailable store in `code/backend/tests/contract/test_record_reads.py`; update `code/backend/tests/contract/test_route_inventory.py` without enabling retired paths (FR-015–019, FR-023, FR-033).
- [X] T023 [P] [US2] Add management bearer-only client schema (including `unresolved` and required boolean `potentiallyIncomplete`), error, deadline, oversized body and trusted destination tests in `code/management/tests/contract/test_record_client.py` (FR-013, FR-015–019).
- [X] T024 [P] [US2] Exercise multi-page ordering, changed filters, inclusive/exclusive edges, soft expiry and lifecycle-before-filtering in `code/backend/tests/integration/test_record_queries.py`. Verify retained visits vs refusals, lost tool/agent/community/revision matches, full-range warning even on empty pages and no warning for unaffected filters (FR-017–019, SC-007).
- [X] T025 [US2] Implement parameterized projections, retained-only matches and possible omissions before paging, deterministic keyset token and point lookup in `code/backend/src/caller_runtime/adapters/record_repository.py` and `code/backend/src/caller_runtime/services/record_queries.py` (data-model.md: `Page.items`, `Page.continuationToken`, `Page.potentiallyIncomplete`).
- [X] T026 [US2] Register authenticated list/detail with shared request budget, bounded concurrency and fixed errors in `code/backend/src/caller_runtime/api/records.py` and `code/backend/src/caller_runtime/composition.py`; normalize dynamic routes in `code/backend/src/caller_runtime/main.py`, `code/backend/src/caller_runtime/metrics.py` and `code/backend/src/caller_runtime/observability.py` (data-model.md: `Error.error`).
- [X] T027 [US2] Implement strict server-side list/detail client in `code/management/management_app/adapters/record_client.py` following `code/management/management_app/adapters/runtime_status_client.py`; no browser surface or database access (FR-013, FR-016, FR-034).

## Phase 5: US3 — Aggregates (P1)

**Independent test:** Compare seeded UTC distributions to direct counts and unequal turn sets to exact nearest ranks.

- [X] T028 [P] [US3] Cover bucket maxima and overflows, clipped and empty buckets, active vs ended, `unresolved` counts, all filters, truncation warnings even with no matches, exact unfiltered totals, late pages, unavailability and role checks in `code/backend/tests/contract/test_record_aggregates.py` (FR-016–018, FR-020, FR-023, FR-033).
- [X] T029 [P] [US3] Test percentile ranks for empty, singleton and uneven turn distributions in `code/backend/tests/unit/test_record_aggregates.py` (FR-021).
- [X] T030 [P] [US3] Add aggregate consumption, schema (including required boolean `potentiallyIncomplete` and fallback counts) and error tests in `code/management/tests/contract/test_record_client.py` (FR-015, FR-020).
- [X] T031 [US3] Reuse T025's retained-match and warning logic for streaming bucket and range reduction plus pure percentile helper in `code/backend/src/caller_runtime/services/record_aggregates.py` (data-model.md: `Counts.total`, `Counts.byChannel`, `Counts.switches`, `Counts.byOutcome`, `Counts.byFirstCommunity`, `Counts.interrupts`, `Bucket.start`, `Bucket.counts`, `Aggregates.bucket`, `Aggregates.buckets`, `Aggregates.totals`, `Aggregates.potentiallyIncomplete`).
- [X] T032 [US3] Register static aggregate route before detail in `code/backend/src/caller_runtime/api/records.py`, update `code/backend/tests/contract/test_route_inventory.py` and add client method in `code/management/management_app/adapters/record_client.py` (FR-015, FR-020).

## Phase 6: US6 — Isolation, telemetry and operations (P1)

**Independent test:** Repeat identical caller traffic with recording disabled, healthy, delayed, failed and recovered. Compare caller output, worker bounds and counted loss.

- [X] T033 [P] [US6] Test metadata-only events, trace continuity across async flushes, fixed dimensions, queue saturation and separate exact counts of failures, drops, post-goodbye turns and confirmed missing records in `code/backend/tests/unit/test_record_telemetry.py`. Pending creation is not absence; unresolved at deadline counts once per turn as a drop only (FR-027, FR-031).
- [X] T034 [P] [US6] Add sustained vs isolated drop query, owner, action and runbook assertions in `code/infra/terraform/modules/monitoring/tests/monitoring.tftest.hcl` and `code/infra/terraform/app_environment/tests/composition.tftest.hcl` (FR-028).
- [X] T035 [P] [US6] Run existing endpoint assertions unchanged across observer modes via `code/backend/tests/conftest.py`; add sentinel scans of integration/load documents, reads, errors, spans and logs in `code/backend/tests/integration/test_record_privacy.py` (FR-012, FR-031, FR-034, FR-035, SC-002).
- [X] T036 [P] [US6] Implement the quickstart load matrix in `code/backend/tests/load/test_record_capacity.py`: five matched runs per mode, paired p95 limits, dispersion and resolution failures. Balance 50 voice + 50 text sessions lasting 50 s across two replicas, replacing one of each/s; four waiting/running cycles then goodbye, ≤20 combined writes per rolling second including transitions and retries. Fail healthy qualification on backlog growth, any drop or visibility at/after the prior 30 s deadline; race reads and sweeps under pressure. Separately test seven-cycle overload (bounded counted loss, caller isolation), 100-start/end bursts (zero healthy drops, ≤20 s drain), queue/retry failures, recovery, caller parity, list/aggregate p95 and per-interval costs with retries separate (FR-026, SC-003–005, SC-008–010).
- [X] T037 [US6] Implement closed event/metric vocabularies, sanitized context propagation and counters including metric-only handling of confirmed missing continuations in `code/backend/src/caller_runtime/observability.py`, `code/backend/src/caller_runtime/metrics.py`, `code/backend/src/caller_runtime/services/record_writer.py` and `code/backend/src/caller_runtime/api/records.py` (FR-027).
- [X] T038 [US6] Add owned sustained-drop query alert in `code/infra/terraform/modules/monitoring/main.tf` and response procedure in `docs/runbooks/monitoring.md`; confirm loss accounting and recovery against T033–T036 (FR-028, FR-030).

## Phase 7: US4 — Live conversations (P2)

**Independent test:** Advance the clock across restart and idle thresholds without a sweep. Assert live membership and agreement with detail and aggregates.

- [X] T039 [P] [US4] Test live provider schema, all pages, role, availability, expiry, short-turn running/waiting visibility after each commit, restart vs idle, reopens and current position in `code/backend/tests/contract/test_record_live.py`. Race both replicas' reads and sweeps under pressure; check visibility before prior expiry vs delayed propagation at the boundary (FR-016, FR-022, FR-033, SC-009).
- [X] T040 [P] [US4] Test complete and malformed live responses in `code/management/tests/contract/test_record_client.py` (FR-015, FR-022).
- [X] T041 [US4] Implement effective live projection and static route in `code/backend/src/caller_runtime/services/record_queries.py` and `code/backend/src/caller_runtime/api/records.py`; update `code/backend/tests/contract/test_route_inventory.py` and `code/management/management_app/adapters/record_client.py` (data-model.md: `Live.elapsedSeconds`, inherited `Position` per T010).

## Phase 8: US5 — Durable last call (P2)

**Independent test:** Share a double across two instances and restart at both sides of the write window. Verify timestamp/outcome pairing, unchanged status schema and local fallback.

- [X] T042 [P] [US5] Test real call versus probe, failed voice start, successful session termination, cooldown, trailing flush and concurrent conditional updates in `code/backend/tests/unit/test_record_last_call.py` (FR-024).
- [X] T043 [P] [US5] Extend `code/backend/tests/contract/test_status_endpoint.py` and `code/management/tests/contract/test_status_api.py` for newest known pair across replicas, restart before and after trailing flush without further calls, stale writes, null, unflushed loss and timeout fallback with existing keys (FR-025, FR-033, SC-006).
- [X] T044 [US5] Implement durable pair comparison and coalescing in `code/backend/src/caller_runtime/adapters/record_repository.py`, `code/backend/src/caller_runtime/adapters/status_probe.py` and `code/backend/src/caller_runtime/services/record_writer.py` (data-model.md: `Model.id`, `Model.lastCallAt`, `Model.lastCallOutcome`, `Model.ttl`).
- [X] T045 [US5] Bind terminal observers in `code/backend/src/caller_runtime/adapters/gpt_live.py`, `code/backend/src/caller_runtime/adapters/foundry_text.py` and `code/backend/src/caller_runtime/composition.py`; merge local and durable values without blocking probes in `code/backend/src/caller_runtime/api/status.py` (R5).

## Phase 9: US7 — Origin separation (P2)

**Independent test:** Admit four synthetic trusted sources; current Test Lab always records console tests. Compare list and aggregate filters with no default exclusions.

- [X] T046 [P] [US7] Verify immutable origin, permitted opaque linkage, per-origin retention and refusal of caller overrides in `code/backend/tests/unit/test_record_origin.py` (FR-003, FR-012, FR-014).
- [X] T047 [P] [US7] Verify Test Lab admissions and all-origin vs explicit filters on both reads in `code/backend/tests/integration/test_record_origins.py` (FR-003, FR-018).
- [X] T048 [US7] Complete trusted source mapping in `code/backend/src/caller_runtime/services/admission.py` and `code/backend/src/caller_runtime/services/record_writer.py`; no new production or evaluation endpoints (data-model.md: `Record.origin`, `Record.runId`, `Record.itemId`).

## Phase 10: Documentation and qualification

- [X] T049 [P] Publish write/read sequences and lifecycle with `accTitle` and `accDescr`, schema, examples, errors, status and compatibility in `docs/architecture.md` and `docs/conversation-endpoints.md` (FR-030).
- [X] T050 [P] Document metadata boundaries, exclusion, region, deletion, backup, non-audit scope, settings, deployment, recovery and rollback in `docs/security.md` and `docs/runbooks/conversation-records.md`; link from `docs/runbooks/monitoring.md` (FR-030, FR-032, FR-034).
- [X] T051 Run `specs/118-conversation-records/quickstart.md` with all seven stories enabled. Record measured load, latency, write costs, quotas, limits and outstanding production evidence in `docs/capacity.md`; verify CI test discovery, documentation and Terraform checks (FR-031, SC-001–010).

## Dependencies and execution strategy

Setup → foundation → US1 (smallest end-to-end writer) → US2 → US3 →
US6 → US4 → US5 → US7 → qualification. US6 safety bounds are already
required in US1; do not deploy the MVP without all stories and gates.
US4 depends on US2's shared queries, US5 on the writer, US7 on admissions
and both range reads. Serialize edits to shared composition, routers,
repository and client. Run the separate tests in parallel within each phase:
US1 T013–T016, US2 T022–T024, US3 T028–T030, US6 T033–T036, US4 T039–T040,
US5 T042–T043, US7 T046–T047. Each phase ends with its independent check;
keep every production release obligation distinct from CI double evidence.

## Phase 11: Convergence

- [X] T052 [US2] Test a transfer through Routing to a not-yet-visited community, both before and after Routing actually enters it. In `code/backend/src/caller_runtime/services/record_writer.py` distinguish the pending target on an ordinary-to-Routing handover from an applied community visit. Verify retained rows, first community, list filters and aggregates in `code/backend/tests/integration/test_record_queries.py` and the composed handover path per FR-017, FR-020 (contradicts).
- [X] T053 [US4] Test a short text continuation paused after its running write commits but before the reply. In `code/backend/src/caller_runtime/services/text_conversation.py` and `services/record_writer.py` capture the revision-valid restored agent and community in that snapshot instead of the new slot's Welcome position. Cover invalidated positions and failed restores without delaying chat, adding transition writes or changing the original entry agent per FR-002, FR-004, FR-022 (partial).
- [X] T054 [US1] Reproduce idle and restart reopens before the next sweep in `code/backend/tests/integration/test_text_records.py`. In `code/backend/src/caller_runtime/services/record_writer.py` persist the due interval's conditional final once before its resume, including competing sweep and pre-deadline admission races. Verify committed version order, length, rate and retry budgets, and one final per ended interval per FR-004, FR-009, SC-008, SC-010 (contradicts).
- [X] T055 [US6] Test a continuation on replica B that sees an older ETag while A's waiting transition propagates, including a 412 followed by another stale read. In `code/backend/src/caller_runtime/services/record_writer.py` and `adapters/record_repository.py` recheck after bounded propagation time rather than spending the retry on the same stale version. Assert one contribution, no healthy loss, no backfill and counted failure beyond the shared two-second, one-retry budget per FR-026, SC-008, plan R2–R3 (partial).
- [X] T056 [US6] Exercise caller events, answers and model submission parity against disabled recording during the sustained seven-cycle two-replica overload in `code/backend/tests/load/test_record_capacity.py`, not only the separate prefilled-queue case. Verify bounded drain, pacing and counted loss, and update `docs/capacity.md` with the measured result per SC-003, SC-005, T036 (partial).

## Phase 12: Review corrections

Keep the completed work above. US1 tests cover both replica orders and
the original expiry; US6 compares actual callers and independently counts
loss. Serialize changes to the writer and to the load harness. The primary
projection and WebSocket test can be exercised independently.

- [X] T057 [P] [US1] Test and provision the read-only history projection from `contracts/text-order.md` in `code/infra/terraform/modules/data-store/main.tf` and `tests/data_store.tftest.hcl` there. Verify single-partition metadata only, no grants or writes, and document deployment in `docs/runbooks/text-history.md` (FR-001, FR-012, FR-029).
- [X] T058 [US1] After T057, reproduce pending goodbye, stale reads, delayed saved and failed predecessors, deadline loss and expiry in `code/backend/tests/integration/test_text_records.py`. Test bounds and compatibility in backend unit tests. Implement `contracts/text-order.md` in `code/backend/src/caller_runtime/` domain, admission, history, composition and `services/record_writer.py`; enforce the single final before any later turn with no post-final version, unchanged chat and one late metric. Update `docs/architecture.md`, `docs/security.md`, `docs/conversation-endpoints.md` and relevant runbooks (FR-001, FR-004, FR-009, FR-014, FR-026–027, SC-007–010).
- [X] T059 [US1] In `code/backend/tests/integration/test_text_records.py` reproduce a delayed community answer before and after idle close. Merge `community_answer` from `data-model.md` in `code/backend/src/caller_runtime/services/record_writer.py`; recalculate eligible outcomes without reverting newer facts or position (FR-010).
- [X] T060 [US1] Test +2 s close and +40–41/+42–43 s admissions in either order, truncated rows and distinct intervals in `code/backend/tests/integration/test_text_records.py`. In `code/backend/src/caller_runtime/domain/records.py` and `services/record_writer.py` correct `activeSince`, `reopenOffsetsMs` and `lengthSeconds` per `data-model.md`; assert 40,000 ms and 5 s with the latest facts intact (FR-009).
- [X] T061 [P] [US6] In `code/backend/tests/load/test_record_capacity.py`, replace standalone seven-cycle voice parsing with paired actual `api/voice.py` handlers using the synthetic provider and test-only admission. Require equal events, streamed output, submissions and completion without adding a second source of recording demand (FR-031, FR-035, SC-003).
- [X] T062 [US6] After T061, independently reconcile logical losses with metrics under sustained overload and slow/failing storage in `code/backend/tests/load/test_record_capacity.py`. Distinguish supersession, retries, failed work and no-op races. Correct any discrepancies in `code/backend/src/caller_runtime/services/record_writer.py`, run the qualification matrix and update `docs/capacity.md` only from observed results (FR-026–027, SC-003, SC-005, SC-008–010).

## Phase 13: Convergence

- [X] T063 [US6] Profile the enabled caller path in `code/backend/tests/load/test_record_capacity.py` and `code/backend/src/caller_runtime/services/record_writer.py`. Resolve the measured turn-latency failures on Windows (healthy, delayed and overloaded) and Linux (delayed and recovering). Preserve the real caller paths, exact loss checks, five matched runs per mode and paired median p95 limits of 1 ms/turn and 0.1 ms/frame. Requalify and report dispersion in `docs/capacity.md` per SC-003, T036, T062 (partial).
- [X] T064 [US3] Diagnose the seven-day aggregate 503 observed on both platforms in `code/backend/tests/load/test_record_capacity.py`. Profile `code/backend/src/caller_runtime/adapters/record_repository.py` and `services/record_aggregates.py`; preserve full validation, bounded reads, fixed errors and all 16,800 rows. Require 100 successful requests per path, correct buckets and p95 below 1 s for a 100-record page and 2 s for hourly aggregates. Publish results in `docs/capacity.md` per SC-004, FR-020, FR-033, T036 (partial).

## Phase 14: Convergence

- [X] T069 [US6] Apply the 2026-12-21 turn budget (R9, SC-003) before requalifying T065. In `code/backend/tests/load/test_record_capacity.py` change only the turn-median assertion of `test_paired_latency_and_caller_parity` to ≤3 ms. Keep the 0.1 ms frame assertion, five matched pairs per mode, parity, exact loss and resolution checks. Align `docs/capacity.md` and `docs/runbooks/conversation-records.md`, require production-representative qualification before first activation and keep historical results unchanged. Check: `uv run --directory code/backend --locked python -m pytest -q -s tests/load/test_record_capacity.py -k paired_latency` prints all 25 turn and frame deltas.
- [ ] T070 [US5] Cover the 2026-12-22 FR-025 freshness decision (R5, SC-006) in `code/backend/tests/unit/test_record_last_call.py`. Use a cold replica, after a restart, that has not yet seen the latest committed pair. It must show the older committed pair, keep a newer local pair, and fail a conditional write based on the stale read without replacing the newer pair. Once replication arrives, it must converge without a restart. Change no permission, consistency, TTL or schema. Check: `uv run --directory code/backend --locked python -m pytest -q tests/unit/test_record_last_call.py tests/contract/test_status_endpoint.py` passes.
- [ ] T065 [US6] Resolve the five Windows turn-latency failures exposed by the corrected caller boundaries in `code/backend/tests/load/test_record_capacity.py`. Isolate admission, conditional history, writer and scheduler costs in `code/backend/src/caller_runtime/`. Requalify on Windows and Linux with all 25 matched pairs, real WebSocket delivery and composed text turns, exact loss and parity checks, and median paired p95 limits of 3 ms/turn (R9) and 0.1 ms/frame. Report all deltas and spreads in `docs/capacity.md` per SC-003, FR-031, T036, T063 (partial).
- [X] T066 [US3] Resolve the recurring Windows aggregate 503 in `code/backend/tests/load/test_record_capacity.py` against `code/backend/src/caller_runtime/adapters/record_repository.py` and `services/record_aggregates.py`. Retain full validation, timeout and error behavior; verify 100 successful requests per shape over 16,800 rows with all 168 hourly buckets correct and page/aggregate p95 below 1 s/2 s. Record the new measurements in `docs/capacity.md` per SC-004, FR-020, FR-033, T064 (partial).
- [X] T067 [US6] Prove disabled caller and upgrade parity for FR-036/SC-011. First extend `code/backend/tests/integration/test_text_records.py`, `test_live_composition.py` there and `code/backend/tests/contract/test_record_reads.py`. Verify no records client, writer, projection, new order metadata or record telemetry, preserve existing markers, ordinary saves and local status, reject invalid candidates before acquisition and keep audio independent. Correct `code/backend/src/caller_runtime/api/records.py` and affected bindings as needed. Check: `uv run --directory code/backend --locked python -m pytest -q tests/integration/test_text_records.py tests/integration/test_live_composition.py tests/contract/test_record_reads.py tests/unit/test_live_settings.py` (quickstart, Native) passes with enabled and disabled coverage.
- [X] T068 [US6] Prove inactive infrastructure for FR-028/029/036 and SC-011. First extend `code/infra/terraform/app_environment/tests/composition.tftest.hcl`, the `data-store` and `monitoring` module tests and `code/tools/tests/test_application_settings_contract.py`. Keep `code/infra/environments/int/int.tfvars.json` and all defaults off. Gate records-only resources in `code/infra/terraform/app_environment/{data_store,monitoring}.tf` and both modules, preserving existing state or blocking destructive transitions. Keep `code/tools/scripts/check_environment.py`, `code/tools/tests/test_check_environment.py` and `code/tools/tests/test_cosmos_contract.py` aligned. Document the hold and recovery in `docs/runbooks/conversation-records.md` and related operational docs. Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py check` (quickstart, Project checks) must show no fresh-off resources, grants or alerts, intact enabled mock contracts and no independent audio or shell drift. Record offline evidence in ledger history. Require separate authorized state reconciliation before merge.

T067 and T068 do not depend on T065 passing. They do not replace T065,
which remains mandatory until #287 enforces replacement qualification.
T069 changes the turn limit before T065 is requalified; it does not qualify T065.
