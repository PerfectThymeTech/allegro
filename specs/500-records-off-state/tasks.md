# Tasks: Say calmly that conversation records are switched off

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not
here. Merge `main` before T001.

## Phase 1: User Story 3 and the new code

**Goal**: Runtime, client and insights tell the cases apart.

**Independent test**: Step 1 of the [quickstart](quickstart.md).

- [X] T001 [US3] Reproduce `FR-010` with `code/management/tests/unit/test_conversation_insights.py::test_a_possibly_incomplete_page_gives_no_finding_and_is_not_kept`; expected failure: a finding is returned instead of `InsightsUnavailable`; fix task T002
  This is FR-010 of spec 174 and FR-006 here. Add the test after `test_a_failure_is_not_kept`: one page says `potentiallyIncomplete`, the read fails, and the next read with complete pages calculates at once. In `code/backend/tests/contract/test_record_reads.py` let `test_disabled_reads_preserve_auth_without_store_or_record_telemetry` expect `records_off` for all four reads (FR-001); expected failure: `records_unavailable`. In `code/management/tests/contract/test_record_client.py` add `records_off` with 503 to the three lists of errors, and expect `records_unavailable` for `records_off` with another status; expected failure: the client turns `records_off` with 503 into `records_unavailable`.
  Check: `uv run --project code/management --locked python -m pytest -q code/management/tests/unit/test_conversation_insights.py code/management/tests/contract/test_record_client.py` and `uv run --project code/backend --locked python -m pytest -q code/backend/tests/contract/test_record_reads.py` fail for these reasons only.
- [X] T002 [US2] [US3] Fix `FR-010` in `code/management/management_app/services/conversation_insights.py` and implement steps 1 to 4 of the plan (FR-001, FR-005, FR-006); rerun `code/management/tests/unit/test_conversation_insights.py::test_a_possibly_incomplete_page_gives_no_finding_and_is_not_kept`
  Also change `code/backend/src/caller_runtime/api/records.py`, `code/management/management_app/adapters/record_client.py`, `code/contracts/conversation-records.openapi.json` and `code/contracts/README.md`. In `code/backend/tests/contract/test_record_schema.py` point to the contract of this feature, expect 1.2.0 and check that 503 allows exactly the two codes. Keep the tests for a store that can't be read unedited, also those in `test_record_aggregates.py` and `test_record_live.py`. Update `docs/conversation-endpoints.md` with its sequence diagram.
  Check: step 1 of the [quickstart](quickstart.md) passes.

## Phase 2: User Stories 1 and 2 - Calm pages

**Goal**: Both pages say once that records are off, and real outages stay errors.

**Independent test**: Steps 2 and 4 of the [quickstart](quickstart.md).

- [X] T003 [US1] [US2] Write the page tests first and see them fail, then implement steps 5 to 8 of the plan (FR-002 to FR-005, FR-007) in `code/management/management_app/state/live_now.py`, `state/overview_kpis.py`, `state/conversations.py`, `services/overview_kpis.py`, `pages/overview.py`, `pages/conversations.py` and `components/overview_kpis.py`
  Give the test console in `code/management/tests/editor_app.py` and `code/management/tests/conversation_records.py` a way to switch records off. Add one browser test per page. In `code/management/tests/browser/test_overview.py`: `test_records_off_are_said_once_and_the_cards_return`, with one empty state, no **Retry**, the three other cards, the focus kept, one announcement and the cards back after records are on. In `code/management/tests/browser/test_conversations.py`: `test_records_off_leave_one_calm_state`, with one empty state, no **Retry**, filters, export or insights, and the focus kept when **Retry** gets the answer "off". In `code/management/tests/unit/test_live_now.py`, `test_overview_kpis.py`, `test_overview_kpis_state.py` and `test_conversations_state.py` cover that old values are dropped, that either request is enough, that the number and more rows count too, and that another failure clears "off". Keep the existing tests for failed reads unedited. Update `docs/management-frontend.md`, `docs/runbooks/conversation-records.md` and `docs/runbooks/monitoring.md`.
  Check: steps 2 to 4 of the [quickstart](quickstart.md). The complete suite runs in CI.

## Dependencies and execution order

T001, then T002, then T003. T001 is pushed together with T002.
