# Tasks: Conversation records · Latency of turns

**Inputs:** [spec](spec.md), [plan](plan.md), [research](research.md),
[data model](data-model.md), [contract](contracts/turn-latency.md) and
[quickstart](quickstart.md). Resolve analysis and get human approval before
T001. All paths are relative to the repository root.

Each task is one pushed commit. Write its tests first, see them fail for the
intended reason, then implement. Merge `main` before T001 and before the last
push. Record observed results with `gates.py log`, never in this file. Existing
tests keep their expectations unless a task names the change.

## Phase 1: Foundation

**Goal:** A record can hold timing, stays within its limit and reads old records. Nothing fills it yet.

- [X] T001 Add the histogram in `code/backend/src/caller_runtime/domain/latency.py`, with tests in `code/backend/tests/unit/test_latency.py`. Cover percentiles against the exact values of all single turns for several distributions, a sum of many histograms, one very short and one very long wait, no turns, a count at its maximum, and an unknown version of the steps (FR-004, FR-009, SC-001; fields in data-model.md: `Histogram.counts`, `Histogram.estimated`, `Latency.steps`, `Latency.audible`, `Latency.reply`).
  Check: `uv run --directory code/backend --locked pytest tests/unit/test_latency.py -q` passes; no p50, p95 or p99 from 100 to 60,000 ms is more than 10 percent off.
- [X] T002 Add the optional `latency` to `code/backend/src/caller_runtime/domain/records.py`, with 1 KiB less room for event rows, and read it in `code/backend/src/caller_runtime/adapters/record_repository.py`. Add tests in `code/backend/tests/unit/test_record_model.py` and `code/backend/tests/unit/test_record_repository.py`. Cover an old record that keeps its exact form, the largest possible record, a full old record, and stored timing with an unknown version that is refused. The existing test of the byte limit for rows changes to the new limit (FR-004, FR-005, FR-010, SC-002, SC-004; field in data-model.md: `RecordSummary.latency`).
  Check: `uv run --directory code/backend --locked pytest tests/unit/test_record_model.py tests/unit/test_record_repository.py -q` passes; the largest record is at most 32 KiB.

## Phase 2: US1 and US2 — Fill the records (P1, MVP)

**Independent test:** A text and a voice conversation with fixed turn durations leave a record with the right counts, without an additional write.

- [X] T003 [US2] Count completed turns in `code/backend/src/caller_runtime/services/turn_timing.py`, `code/backend/src/caller_runtime/services/conversation.py`, `code/backend/src/caller_runtime/services/record_writer.py` and `code/backend/src/caller_runtime/api/voice.py`. Add tests in `code/backend/tests/unit/test_turn_timing.py`, `code/backend/tests/unit/test_record_writer.py`, `code/backend/tests/integration/test_text_records.py` and `code/backend/tests/integration/test_voice_records.py`. Cover interrupted, failed and estimated turns, a client that didn't ask for timing, a repeated write, a conversation with voice and text, a truncated record, a text conversation from before the change that continues, a lost voice client and a failed call after an answered turn, and recording that is absent, off or misconfigured (FR-001, FR-002, FR-005, FR-006, FR-010, SC-003).
  Check: `uv run --directory code/backend --locked pytest tests/unit/test_turn_timing.py tests/unit/test_record_writer.py tests/integration/test_text_records.py tests/integration/test_voice_records.py tests/integration/test_voice_session_end.py tests/integration/test_turn_timing.py -q` passes; the number of writes is the same as before, and none happens without recording.

## Phase 3: US1 and US2 — Read the values (P1)

**Independent test:** With `Prefer: turn-latency`, the list, a record and the totals give the values of the contract; without it, the answers are the same as today.

- [X] T004 [US2] Publish contract 1.1.0 and return `latency` for a record and the list when asked. Copy `specs/350-record-turn-latency/contracts/conversation-records.openapi.json` to `code/contracts/conversation-records.openapi.json`, update `code/contracts/README.md`, and change `code/backend/src/caller_runtime/api/records.py` and `code/backend/src/caller_runtime/services/record_queries.py`. Add tests in `code/backend/tests/contract/test_record_schema.py` (its source moves to this feature's contract) and `code/backend/tests/contract/test_record_reads.py`. Cover a request without the header, with other preferences, a kind without turns, an old record, and `live` (FR-003, FR-009–FR-012, SC-004).
  Check: `uv run --directory code/backend --locked pytest tests/contract/test_record_schema.py tests/contract/test_record_reads.py tests/contract/test_record_live.py -q` passes; answers without the header have the fields of 1.0.0.
- [ ] T005 [US1] Return `latency` in each bucket and in the totals when asked, in `code/backend/src/caller_runtime/services/record_aggregates.py` and `code/backend/src/caller_runtime/api/records.py`. Add tests in `code/backend/tests/unit/test_record_aggregates.py`, `code/backend/tests/contract/test_record_aggregates.py` and `code/backend/tests/integration/test_record_queries.py`, and give the records in `code/backend/tests/load/test_record_capacity.py` timing. Cover many conversations of different length against the exact values, an empty bucket, a period with old records, and filters (FR-007, FR-008, FR-010, SC-001, SC-005).
  Check: `uv run --directory code/backend --locked pytest tests/unit/test_record_aggregates.py tests/contract/test_record_aggregates.py tests/integration/test_record_queries.py -q` passes, and `uv run --directory code/backend --locked pytest tests/load/test_record_capacity.py -k seven_day -s` keeps its existing limits.
- [ ] T006 [US1] Ask for and read the values in `code/management/management_app/adapters/record_client.py`, with tests in `code/management/tests/contract/test_record_client.py`. Cover the header on every read, all values in a record, the list and the totals, an answer of an older runtime without `latency`, and values that break the contract (FR-011, SC-004).
  Check: `uv run --directory code/management --locked pytest tests/contract/test_record_client.py tests/unit/test_live_now.py tests/unit/test_overview_kpis.py -q` passes.

## Phase 4: Documentation and proof

**Goal:** The document matches the code, and the change is proven to be inactive.

- [ ] T007 Describe the values in `docs/conversation-endpoints.md`: the header, which turns count, the accuracy, empty values, the earlier truncation, the recommended release order, and what happens to records with timing after going back to an older runtime or while old and new replicas run side by side (FR-012).
  Check: `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes.
- [ ] T008 Run the inactivity checks and the full checks of `specs/350-record-turn-latency/quickstart.md` and log the results with `gates.py log` in `specs/350-record-turn-latency/gates.md` (SC-001–SC-005).
  Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `uv run --project code/tools --locked python code/tools/scripts/ci.py test` pass, and `code/infra/environments/int/int.tfvars.json` has `records_enabled: false`.
