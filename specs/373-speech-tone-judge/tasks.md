# Tasks: Console v2 · Judges: speech and tone

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/listen.md](contracts/listen.md), [quickstart.md](quickstart.md)

Merge `main` before the first task and before the last push, because #529, #530, #531 and #534 change
neighboring files. Each task is one pushed commit. Write its tests first and see them fail. Results go to
the ledger's history, not here.

Until T003 nobody can add the judge on the page, so each push works by itself.

## Phase 1: The runtime listens (US1, US2)

**Goal**: The runtime scores the sound of one call.
**Independent test**: requests to the composed runtime with a stand-in for the speech model.

- [X] T001 [US1] Add the operation of `contracts/listen.md` in `code/backend/src/caller_runtime/api/listen.py`, `domain/listening.py` and `adapters/foundry_listen.py`, and connect it in `composition.py` only where the speech model is set. Take the shared parts of the guard out of `api/judge.py` and `services/judging.py`, and let the verifier in `adapters/identity.py` open a permit before the body is read. Use the client of #531 for the speech model if it is on `main`. Compute the hash and the encoding of the sound outside the event loop. Add the event and the path to `metrics.py` and `observability.py`. Describe the operation in `docs/conversation-endpoints.md`. (FR-005, FR-006, FR-008, FR-010, FR-011, FR-012, FR-013)
  - Tests first in `code/backend/tests/contract/test_listen_endpoint.py`: without identity, with a missing, used or foreign permit, and with a missing or too large size nothing of the body is read and the model isn't asked; another body than the signed one is refused; the model gets the sound only in the user message, the instructions only in the system message, and no tools; a table of unusable answers, a late one and a cut-off one is refused; a second request at the same time and a full house are refused as busy; no log, event or trace has the text, the sound or the reason. In `tests/contract/test_route_inventory.py`: the path exists only with a speech model.
  - Check: `uv run --locked pytest tests/contract/test_listen_endpoint.py tests/contract/test_judge_endpoint.py tests/contract/test_route_inventory.py tests/unit/test_judging.py` passes in `code/backend`, and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes in the repository root.

## Phase 2: A run gets scores (US1, US2, US3)

**Goal**: A call of a run with this judge ends with exactly one result.
**Independent test**: a run in the service with a stand-in for the runtime.

- [X] T002 [US2] Add the kind of judge and the new causes in `code/management/management_app/models/evaluation.py` and `models/judging.py`. Keep the agent's sound of a call in the new `services/agent_sound.py`, use it in `services/evaluation_runs.py` for calls whose caller has this judge, and leave the judge out of a run when the runtime's status names no speech model. Score it in `services/judging.py` through `adapters/judge_client.py` as described under *Waiting and scoring* in the plan, and drop the sound afterwards. Keep this judge out of the live judging of a person's test in `services/turn_judging.py`. Name the new causes in words in `state/run_view.py`. (FR-002, FR-003, FR-005, FR-006, FR-007, FR-008, FR-009, FR-011, FR-012, FR-013, FR-014, FR-015)
  - Tests first in `code/management/tests/unit/test_agent_sound.py`: only the agent's side is kept, a tone keeps its pitch and length, over 10 minutes nothing is kept, and the fourth waiting call and one after 10 minutes have no sound. In `tests/integration/test_speech_judge.py`: a call gets a score, and the runtime got only the agent's sound; a table with a text conversation, a long call, a silent agent, sound that is gone and two unusable answers gives the results of the plan; a busy model is asked again until the sound is gone, and a request that is under way at that time may finish; a voice caller with only this judge counts as one without a verdict before the start; without a speech model there is no result and the run ends; the verdict is the same with a 1, an Error and without the judge; afterwards no sound is left and no log has a word of it. In `tests/unit/test_evaluation_models.py`: a judge of this kind with a gate or another fixed value is refused.
  - Check: `uv run --locked pytest tests/unit/test_agent_sound.py tests/integration/test_speech_judge.py tests/unit/test_evaluation_models.py tests/integration/test_judging.py tests/integration/test_voice_calls.py tests/unit/test_run_summary.py tests/integration/test_live_composition.py` passes in `code/management`, and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes in the repository root.

## Phase 3: The Judges page (US1, US2, US3)

**Goal**: An editor adds and changes the judge and sees what it can and can't do.
**Independent test**: the browser journey of the Judges page.

- [X] T003 [US1] Offer "Speech and tone" in `code/management/management_app/state/judges.py` and `pages/judges.py` as described under *Page* in the plan: the row, the starting text, the advisory sentence instead of the switch, the fixed settings, no **Try it** with the reason, and the notice when there is no speech model. Describe the judge, its limits, the path of the sound with a diagram, and how to go back in `docs/management-frontend.md`, `docs/architecture.md`, `docs/security.md` and `docs/runbooks/image-publishing.md`. (FR-001, FR-002, FR-003, FR-004, FR-011, FR-016, FR-017)
  - Tests first in `code/management/tests/unit/test_judges_state.py`: the new judge has the starting text and its fixed values, it is added also without a readable text model, and the notice depends on the runtime's status. In `tests/browser/test_judges.py`: the judge is added with the keyboard, shows its sentence and no switch and no **Try it**, and nothing scrolls sideways at 320 px in both themes.
  - Check: `uv run --locked pytest tests/unit/test_judges_state.py tests/browser/test_judges.py` passes in `code/management`, and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes in the repository root.

## Order and coverage

Tasks run in order, because each uses the one before. None can run in parallel. The first usable result is
there after T003.

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-004, FR-016, FR-017 | T003 |
| FR-002, FR-003 | T002, T003 |
| FR-005, FR-006, FR-008, FR-010, FR-012, FR-013 | T001, T002 |
| FR-007, FR-009, FR-014, FR-015 | T002 |
| FR-011 | T001, T002, T003 |
