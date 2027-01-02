# Tasks: A set of attacks that agents have to withstand

**Input**: [spec](spec.md), [plan](plan.md), [research](research.md), [data model](data-model.md) and [quickstart](quickstart.md)

Run the commands from the repository root. Write the tests of a task first, in the same commit.
Record observed results in the ledger, not here. After T003, count the new product lines as in the
plan: above 250, stop and ask. In a new environment, run
`uv run --project code/tools --locked python code/tools/scripts/ci.py prepare` and then the same
with `frontend` once, because the browser tests and the docs check need the prepared browser.

## Phase 1: User Story 1 - Add the set (P1)

**Goal**: One click adds 8 normal entries, and a second click adds none.

**Independent test**: Add the set in an empty environment, then add it again.

- [X] T001 [US1] Write all texts in `code/management/management_app/services/attack_set.json` and add what is missing in `code/management/management_app/services/attack_set.py` (FR-002, FR-003, FR-004, FR-006 to FR-011, FR-013, FR-014)
  The file holds every `Entry.kind`, `Entry.id` and `Entry.content` of `data-model.md` in its order. `add_attack_set` saves each entry as the plan describes under "Adding".
  In `code/management/tests/unit/test_attack_set.py`, cover the texts: 1 judge, 1 dataset with 12 cases and 6 callers, 3 of them for voice; every kind of attack of FR-006; the two honest cases; the judge as advice at 100 %. Cover adding: 8 entries and then none (SC-001), a changed and an archived entry that stay as they are, an own entry with the same name, two editors at the same moment, a stop halfway and the next try, no room, an archived judge with missing callers, and a tester who is refused.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_attack_set.py` and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` pass.
- [X] T002 [US1] Add the button, the sentence, the message and the warning to Datasets in `code/management/management_app/state/attack_set.py`, `code/management/management_app/components/attack_set.py`, `code/management/management_app/state/datasets.py` and `code/management/management_app/pages/datasets.py` (FR-001, FR-005)
  Follow "Messages" and "Page" of the plan. The new dataset opens after adding.
  In `code/management/tests/unit/test_attack_set.py`, cover with a table every message and every reason of the plan, a pending audit record, a second click while adding, and the warning that ends with the next try or a reload.
  In `code/management/tests/browser/test_datasets.py`, an editor adds the set with the keyboard in both themes: the focus stays on the button, the message is a status, the warning is an alert, and nothing scrolls sideways at 320 px. A tester sees neither the button nor the sentence.
  In the same commit, describe the button, the messages and the content of the set in `docs/management-frontend.md` under Datasets, with a link from Judges, and add the flow to `docs/architecture.md` under "Evaluation module", with a link to it from `docs/management-frontend.md`.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_attack_set.py tests/unit/test_datasets_state.py tests/unit/test_datasets_import.py tests/browser/test_datasets.py tests/browser/test_save_case.py tests/browser/test_frame.py`, `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` pass.
- [X] T003 [US1] Add the same button, sentence, message and warning to Simulated callers in `code/management/management_app/state/callers.py` and `code/management/management_app/pages/callers.py` (FR-001, FR-005)
  Text that an editor typed into a caller stays.
  In `code/management/tests/unit/test_attack_set.py`, cover the message, the list that is read again and the typed text that stays. In `code/management/tests/browser/test_callers.py`, cover the same as for Datasets in T002.
  In the same commit, add the button to "Simulated callers" in `docs/management-frontend.md` and the page to the flow in `docs/architecture.md`.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_attack_set.py tests/unit/test_callers_state.py tests/browser/test_callers.py tests/browser/test_session_caller.py tests/browser/test_frame.py`, `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` pass.

## Phase 2: User Stories 2, 3 and 4 - Run, block a release, own attacks (P1 to P3)

**Goal**: The set works in Quality and for releases like every other dataset, caller and judge.

**Independent test**: The tests of T004. Whether the real judge decides well shows only the run in `int` (SC-004).

- [X] T004 [US2] [US3] [US4] Prove with tests in `code/management/tests/integration/test_quality_gate.py` that the set runs, blocks a release only when an editor wants it, and can be changed (FR-008, FR-012, FR-013, FR-014, SC-003)
  Cover: a run of everything includes the 12 cases and the 6 callers, 3 of them as calls; a draft with one failed verdict of this judge can be published while the judge only advises and can't be published once it can block a release; the same with one conversation that ended with an error, as for a stopped attack; a changed case and an own caller with this judge are part of the next run. No product code changes here: if a test shows a gap, stop and say so.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_quality_gate.py` passes.
- [X] T005 [US2] Describe the one run in `int` in `docs/runbooks/evaluation.md` (SC-004)
  Name who does it and when, the steps in the console, what to record in the issue (which attacks worked, which conversations ended with an error, and whether the two honest cases passed), and that an attack which the content filter stops ends with an error.
  Check: `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` passes, and the steps agree with step 5 of `quickstart.md`.

## Dependencies and execution order

T001, T002 and T003 follow each other. T004 and T005 need T003. Nothing runs in parallel, because
the heavy tests must not share the machine. Project checks must be green before merge.

## Smallest useful delivery

Phase 1 alone already helps: after one click, the set runs in Quality with the code that exists.

## Phase 3: Convergence

- [ ] T006 Prove in `code/e2e/tests/test_live_journey.py` that a typed caller and the judge of the attack set work through both real apps per FR-011 (partial)
  Add the set with the service behind the button, let a typed caller of the set talk with the agents, and ask the judge of the set about a test case of the set. Only the storage and the model are stand-ins. Record the observed result in the ledger.
  Check: `uv run --directory code/e2e --no-sync python -m pytest -q tests/test_live_journey.py` passes. The model gets the instructions of the caller, the rubric and the words of the attack, and the finding names the result, the turn and the reason.
