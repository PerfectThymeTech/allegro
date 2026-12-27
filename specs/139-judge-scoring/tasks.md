# Tasks: Console v2 · Judges score test conversations

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [the contract](contracts/judge-endpoint.md)

Each task is one pushed commit with its tests first. `main` is merged before T001 and before the last
push. Commands run in the directory that the task names. Model and runtime are stand-ins in all tests,
and browser tests wait for what the page shows. Results go into the ledger history (`gates.py log`),
never into this file.

## Phase 1: User Story 1 — Conversations of a run are scored (P1)

- [X] T001 [US1] Add the request format, the permit's claims, both rules, the fixed instructions and the check of the model's answer in `code/backend/src/caller_runtime/domain/judging.py`, and check the permit in `code/backend/src/caller_runtime/adapters/identity.py`, which uses these claims (FR-001, FR-003, FR-004, FR-005, FR-008, FR-016)
  - Tests first in `code/backend/tests/unit/test_judging.py`: Correct handover with the expected agent in the middle, one handover too many, a refused handover, an unknown agent and a shortened history; Tool use with a tool of another agent, a failed call with the switch on and off, no call and a shortened history; a rule with the 1 to 5 scale answers Pass or Fail; orders in the caller's text, a reply and a tool result stay inside the data, also with quotes and line breaks; a judge gets only what it reads; an answer with a wrong result, an unknown turn or a long reason is unusable.
  - Tests first in `code/backend/tests/contract/test_judge_vector.py` with a shared signed example in `code/contracts/judge_vector.py`: each kind of permit is refused by the other check; an expired or reused one, another body and the ID of a person are refused. `tests/contract/test_permit_vector.py` stays as it is.
  - Check: `uv run --locked pytest tests/unit/test_judging.py tests/contract/test_judge_vector.py tests/contract/test_permit_vector.py` passes in `code/backend`.
- [X] T002 [US1] Add the model call in `code/backend/src/caller_runtime/adapters/foundry_judge.py`, limits and reading in `code/backend/src/caller_runtime/services/judging.py` and the endpoint in `code/backend/src/caller_runtime/api/judge.py`, wire them in `code/backend/src/caller_runtime/composition.py`, add the path to `ROUTE_PATHS` in `code/backend/src/caller_runtime/metrics.py` and to `LIVE_ROUTES` in `code/backend/tests/contract/test_route_inventory.py`, and describe the endpoint in `docs/conversation-endpoints.md` (FR-001, FR-004, FR-005, FR-007, FR-008, FR-009, FR-016, FR-018, FR-019)
  - Tests first in `code/backend/tests/contract/test_judge_endpoint.py`: no sign-in, no permit and a start permit are refused before anything is read; the model request has no tools and isn't stored; a refusal, a broken answer and one over 30 seconds are unusable; a third request at once, taken slots and a 429 give the busy answer; a rule works without a model while all slots are taken; a conversation that is gone; no content in logs.
  - Check: `uv run --locked pytest tests/contract/test_judge_endpoint.py tests/contract/test_text_endpoint.py tests/contract/test_route_inventory.py` passes in `code/backend`.
- [X] T003 [US1] Add `failedCallsFail`, written only when it is off, in `code/management/management_app/models/evaluation.py`, its switch in `code/management/management_app/pages/judges.py` and `code/management/management_app/state/judges.py`, and a sentence in `docs/management-frontend.md` (FR-005)
  - Tests first in `code/management/tests/unit/test_evaluation_models.py` and `code/management/tests/unit/test_judges_state.py`: a judge stored before this change can still be listed and read and counts failed calls; switching the field off is saved, and switching it on again gives the older form.
  - Check: `uv run --locked pytest tests/unit/test_evaluation_models.py tests/unit/test_judges_state.py` passes in `code/management`.
- [X] T004 [US1] Let a run remember its judges in `code/management/management_app/models/evaluation_runs.py` and `code/management/management_app/services/evaluation_runs.py`, and add the result with its checks in `code/management/management_app/models/judging.py` and its storage, which uses that model, in `code/management/management_app/adapters/evaluation_run_store.py` (FR-002, FR-003, FR-010)
  - Tests first in `code/management/tests/integration/test_evaluation_runs.py` and `code/management/tests/integration/test_judging.py`: a run remembers the right judges and keeps their versions after a later save; a run without judges stays readable; a second result for the same conversation and judge leaves the first unchanged.
  - Check: `uv run --locked pytest tests/integration/test_evaluation_runs.py tests/integration/test_judging.py` passes in `code/management`.
- [X] T005 [US1] Sign the permit and send the request in `code/management/management_app/adapters/judge_client.py`, score one conversation and read results by role in `code/management/management_app/services/judging.py`, and build the service in `code/management/management_app/composition.py` only with the evaluation setting, without a task yet (FR-001 to FR-007, FR-010, FR-012, FR-016, FR-017)
  - Tests first in `code/management/tests/contract/test_judge_vector.py`: the signed permit equals the shared example; `tests/contract/test_permit_vector.py` stays as it is.
  - Tests first in `code/management/tests/integration/test_judging.py`: Not applicable without a request, for the channel and for a case without expected agent; one unusable answer is followed by a valid one, two give Error; busy doesn't count as an answer; a missing trace gives Error at once; the read-only tools come from the tested revision, not the live one; editors and testers read results without a user ID, everyone else is refused.
  - Check: `uv run --locked pytest tests/contract/test_judge_vector.py tests/contract/test_permit_vector.py tests/integration/test_judging.py tests/integration/test_live_composition.py` passes in `code/management`.
- [X] T006 [US1] Add the background task in `code/management/management_app/services/judging.py` and start it in `code/management/management_app/composition.py`, and update `docs/architecture.md` with the diagram and the number of model calls, and `docs/configuration-guide.md` with the order for switching on and off and how long the trace exists (FR-001, FR-009, FR-010, FR-011, FR-017, FR-018, FR-019)
  - Tests first in `code/management/tests/integration/test_judging.py` with a fake clock: never more than two calls; a finished conversation is scored while its run goes on, and `judgedAt` is set only after the end; a stop in the middle, then only the missing results; a cancelled run; failed and cancelled conversations are left out; 60 minutes without success, then recovery; storage that fails; no content in logs or audit records. In `code/management/tests/integration/test_live_composition.py`: without the setting no container is opened, no task starts and no permit is signed; with it the task starts and stops with the app.
  - Check: `uv run --locked pytest tests/integration/test_judging.py tests/integration/test_live_composition.py tests/contract/test_entrypoint.py` passes in `code/management`.

## Phase 2: User Story 2 — Try a judge before saving (P2)

- [X] T007 [US2] Add the list of conversations and the try with its limit in `code/management/management_app/services/judging.py` (FR-009, FR-013, FR-014, FR-015, FR-017)
  - Tests first in `code/management/tests/integration/test_judging.py`: the 50 newest finished conversations across runs, none of them failed; an unsaved judge is tried and the store stays unchanged; an invalid judge names the field and asks nobody; the 11th try in a minute is refused, another editor isn't; a try goes before waiting background work; a try whose answers are slow ends after 65 seconds with a refusal; a tester and a person without a role are refused.
  - Check: `uv run --locked pytest tests/integration/test_judging.py` passes in `code/management`.
- [ ] T008 [US2] Add the card in `code/management/management_app/state/judge_try.py` and `code/management/management_app/components/judge_try.py`, place it in `code/management/management_app/pages/judges.py`, and describe it in `docs/management-frontend.md` (FR-013, FR-014, FR-015, FR-017, FR-019)
  - Tests first in `code/management/tests/unit/test_judges_state.py`: an answer that arrives after the judge or conversation changed isn't shown; without the setting there is no card. In `code/management/tests/browser/test_judges.py`: an editor changes a judge, tries it with the keyboard and sees "Unsaved", the result and the reason; without a conversation the card says so; a tester has no card; axe finds nothing, and nothing overlaps at 1440, 1180 and 320 px.
  - Check: `uv run --locked pytest tests/unit/test_judges_state.py tests/browser/test_judges.py` passes in `code/management`.

## Phase 3: Open points of the Judges page and proof

- [ ] T009 Compare the author of the stored version after a refused or unclear save in `code/management/management_app/state/judges.py`, and extend the two journeys in `code/management/tests/browser/test_judges.py` (FR-020, FR-021)
  - Tests first in `code/management/tests/unit/test_judges_state.py`: the same change by two editors tells the second one that someone else saved first; the editor's own change after a lost answer still counts as stored; the page state has no user ID. The journeys change what a judge reads, where it applies and the allowed handovers once, and read them again after a reload.
  - Check: `uv run --locked pytest tests/unit/test_judges_state.py tests/browser/test_judges.py` passes in `code/management`.
- [ ] T010 Merge `main`, run all checks and collect the proof that the feature is off everywhere (FR-017, FR-018)
  - Search `code/infra` and `.github` for `CALLER_EVALUATION_STORAGE` and compare the fingerprint without the setting with the one on `main`. Expected: no environment sets it, and the fingerprint is the same.
  - Check: `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes from the repository root, and so do the tests listed in [quickstart.md](quickstart.md).

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001 | T001, T002, T005, T006 |
| FR-002 | T004, T005 |
| FR-003 | T001, T004, T005 |
| FR-004 | T001, T002, T005 |
| FR-005 | T001, T002, T003, T005 |
| FR-006 | T005 |
| FR-007, SC-002 | T002, T005 |
| FR-008, SC-003 | T001, T002 |
| FR-009 | T002, T006, T007 |
| FR-010 | T004, T005, T006 |
| FR-011, SC-001 | T006 |
| FR-012 | T005 |
| FR-013, FR-014, FR-015, SC-004 | T007, T008 |
| FR-016 | T001, T002, T005 |
| FR-017, SC-006 | T005, T006, T007, T008, T010 |
| FR-018, SC-005 | T002, T006, T010 |
| FR-019 | T002, T006, T008 |
| FR-020, FR-021 | T009 |

Tasks run in order.
