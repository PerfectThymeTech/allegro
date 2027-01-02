# Tasks: A conversation goes on when a model fails

**Input**: [spec](spec.md), [plan](plan.md), [data model](data-model.md) and [contract](contracts/model-failure.md)

Run the commands from the repository root. Record observed results in the ledger, not here. In each
task, write the tests first. "Quick check" means
`uv run --project code/tools --locked python code/tools/scripts/ci.py check`, and "docs check" means
`uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`. An existing test may
only change where it states a rule that the task changes; name it in the commit. After each task,
count the new lines as in *Size* of the plan. The limit is 600.

## Phase 1: User Story 1 - The call begins (P1)

**Goal**: A call begins with the other voice model after two refusals.

**Independent test**: `code/backend/tests/integration/test_model_failure.py` with a voice service that refuses two starts.

- [X] T001 [US1] Name the other voice model of an environment (FR-016) in `code/backend/src/caller_runtime/settings.py`, `code/infra/terraform/modules/model-access/main.tf`, `code/infra/terraform/modules/model-access/outputs.tf`, `code/infra/terraform/app_environment/container_apps.tf`, `code/tools/scripts/check_environment.py` and `docs/configuration-guide.md`
  Both settings or neither, as in *Configuration* of the contract. Tests: `code/backend/tests/unit/test_settings.py`, `code/tools/tests/test_check_environment.py` and `code/tools/tests/test_terraform_delivery.py`, with and without another voice model.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_settings.py`, `uv run --directory code/tools --no-sync python -m pytest -q tests/test_check_environment.py tests/test_terraform_delivery.py`, the quick check and the docs check pass; Project checks validates Terraform.
- [ ] T002 [US1] Start a call with the other voice model after two refusals (FR-001, FR-002, FR-013) in `code/backend/src/caller_runtime/adapters/gpt_live.py`, `code/backend/src/caller_runtime/services/admission.py`, `code/backend/src/caller_runtime/adapters/admission_repository.py`, `code/backend/src/caller_runtime/composition.py`, `code/backend/src/caller_runtime/live.py` and `code/backend/src/caller_runtime/observability.py`
  The store follows the rule in data-model.md for `ResourceProgress.attempted`, `ResourceProgress.settled`, `ResourceProgress.settlement_ref` and `ResourceProgress.attempt`. Write `test.model.replaced` as in the contract.
  Tests in `code/backend/tests/integration/test_model_failure.py` and `code/backend/tests/unit/test_admission.py`: two refusals, then `ready` with one greeting, within ten seconds; no other model; the cases of feature 696 without a second attempt; a third start of the same model, which the store refuses; a caller who hangs up during the third start; the free place afterwards.
  Explain the log entry in `docs/runbooks/monitoring.md`, and correct the number of attempts in `docs/runbooks/scaling.md` and `docs/architecture.md`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_model_failure.py tests/unit/test_admission.py tests/integration/test_live_second_attempt_limits.py tests/integration/test_live_first_attempt.py`, the quick check and the docs check pass.

## Phase 2: User Story 2 - The answer still comes (P1)

**Goal**: A failed or slow request is answered by the other text model.

**Independent test**: `code/backend/tests/integration/test_model_failure.py` with a main text model that fails, and one that doesn't answer.

- [ ] T003 [US2] Send a failed or slow request to the other text model once (FR-007, FR-008, FR-009, FR-013) in `code/backend/src/caller_runtime/adapters/foundry_text.py`, `code/backend/src/caller_runtime/composition.py` and `code/backend/src/caller_runtime/observability.py`
  Follow *Text request* in the plan, with one shared function for the greeting and the goodbye. Tests in `code/backend/tests/integration/test_model_failure.py`, as one table of voice and text, both directions, failed and slow: the answer comes, and the person hears only one of the two models. Also: the greeting, the goodbye and the check before a call; a tool that ran and doesn't run again; a failure after the first words, with today's sentence and no second request; a late answer, which is dropped; an environment without a fast model; less than 6 seconds left; a faulty store, which leads to no second request; and a message after a failed one, which reaches the model.
  In `code/backend/tests/integration/test_text_models.py`, change the rule of feature 605 that the main model doesn't step in, and in `code/backend/tests/unit/test_conversation.py` the rule that a failed request stays open.
  Put the diagram of the plan, without the end `service_unavailable`, into `docs/architecture.md`, section "Speaking Model and Working Agents", with the text for both models.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_model_failure.py tests/integration/test_text_models.py tests/unit/test_conversation.py`, the quick check and the docs check pass.

## Phase 3: User Story 3 - An orderly end (P1)

**Goal**: A conversation without a working model ends with the reason `service_unavailable`.

**Independent test**: `code/backend/tests/integration/test_model_failure.py` with every model failing.

- [ ] T004 [US3] End a call with `service_unavailable` (FR-010, FR-011) in `code/backend/src/caller_runtime/api/voice.py`, `code/backend/src/caller_runtime/api/connection.py`, `code/backend/src/caller_runtime/services/conversation.py`, `code/backend/src/caller_runtime/services/session_end.py`, `code/backend/src/caller_runtime/composition.py`, `code/backend/src/caller_runtime/domain/records.py`, `code/contracts/conversation-records.openapi.json`, `code/contracts/README.md`, `code/management/management_app/adapters/record_client.py`, `code/management/management_app/adapters/relay_frames.py`, `code/management/management_app/adapters/test_session_client.py`, `code/management/management_app/adapters/caller_voice_client.py`, `code/management/management_app/components/live_audio_js.py`, `code/management/management_app/models/test_session.py` and `code/management/management_app/state/test_console.py`
  The record follows data-model.md for `RecordSummary.end_reason` and `RecordSummary.outcome`. Publish contracts/conversation-records.openapi.json of this feature byte for byte as version 1.4.0, and name it as the source in `code/contracts/README.md` and `code/backend/tests/contract/test_record_schema.py`. Tests: in `code/backend/tests/integration/test_model_failure.py` no voice model, no text model at the start, a broken voice connection, and two requests in a row, after which the voice gets the fixed sentence once, no model is asked for a goodbye, and the call also ends if the voice stays silent; one failed request that doesn't end the call; faults of the store, the sign-in and the configuration, which keep their codes; and the next call, which finds a free place. Existing tests of a refused start or a broken voice connection that expect `upstream_unavailable` or `live_unavailable` now expect the new end. In `code/backend/tests/contract/test_record_schema.py`, `code/management/tests/contract/test_record_client.py` and `code/management/tests/unit/test_test_console.py` the new reason and its sentence; in the last one also the relay that gets this end as the first message, passes it on and still refuses any other first message. In `code/management/tests/integration/test_voice_calls.py` a simulated call that gets it at its start and waits. In `code/management/tests/browser/test_test_lab.py` the row in the conversation, also if the end comes before `ready`.
  Add the end to the diagram in `docs/architecture.md`, and describe it for the platform in `docs/conversation-endpoints.md` and the sentence in `docs/management-frontend.md`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_model_failure.py tests/integration/test_live_second_attempt_limits.py tests/integration/test_live_first_attempt.py tests/integration/test_voice_session_end.py tests/contract/test_record_schema.py tests/contract/test_caller_voice_endpoint.py tests/contract/test_caller_voice_silence.py`, `uv run --directory code/management --no-sync python -m pytest -q tests/contract/test_record_client.py tests/unit/test_test_console.py tests/integration/test_voice_calls.py tests/browser/test_test_lab.py`, the quick check and the docs check pass.
- [ ] T005 [US3] End a text conversation after two messages without an answer (FR-010, FR-011) in `code/backend/src/caller_runtime/services/text_conversation.py`, `code/backend/src/caller_runtime/composition.py` and `code/management/management_app/adapters/text_relay.py`
  Use the event of the contract. Tests: in `code/backend/tests/integration/test_model_failure.py` the first message without an answer, the second one, and an answer between two failures, which starts the count again; in `code/management/tests/integration/test_live_composition.py` the relay that ends with the reason and refuses any other data. Describe the event in `docs/conversation-endpoints.md`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_model_failure.py`, `uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_live_composition.py`, the quick check and the docs check pass.

## Phase 4: User Story 4 - New calls avoid a broken model (P2)

**Goal**: New conversations avoid a broken model, and operators are told.

**Independent test**: `code/backend/tests/unit/test_model_health.py`, and three failures in `code/backend/tests/integration/test_model_failure.py`.

- [ ] T006 [US4] Count failures, avoid a broken model and raise the alarm (FR-012, FR-013, FR-014) in `code/backend/src/caller_runtime/services/model_health.py`, `code/backend/src/caller_runtime/adapters/gpt_live.py`, `code/backend/src/caller_runtime/adapters/foundry_text.py`, `code/backend/src/caller_runtime/composition.py`, `code/backend/src/caller_runtime/observability.py` and `code/infra/terraform/modules/monitoring/main.tf`
  Follow *ModelHealth* in data-model.md. Tests: each row of its table in `code/backend/tests/unit/test_model_health.py` with a set clock; in `code/backend/tests/integration/test_model_failure.py` the next call and the next message after three failures, both models of a kind broken, a start without an answer, which counts, and an interruption, which doesn't; in `code/backend/tests/unit/test_observability.py` the entries without words of a call; in `code/tools/tests/test_terraform_delivery.py` the alarm.
  Explain the entries, the alarm, its owner and what to do in `docs/runbooks/monitoring.md`, and the avoidance in `docs/architecture.md`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_model_health.py tests/unit/test_observability.py tests/integration/test_model_failure.py`, `uv run --directory code/tools --no-sync python -m pytest -q tests/test_terraform_delivery.py`, the quick check and the docs check pass.

## Dependencies and execution order

T001 to T006 in this order, because they share files. The numbers T007 and T008 stay unused: they
were the two parts that moved to PerfectThymeTech/allegro#763. Project checks must be green before
the merge. The check of the quickstart in `int` comes before the release.
