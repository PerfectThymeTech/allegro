# Tasks: Try a new simulated caller, and correct six wrong texts in Console v2

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not
here. Merge `main` before T001. The paths of the code are below
`code/management/management_app/`, those of the tests below `code/management/tests/`.

## Phase 1: User Story 1 - Try a new caller (Priority: P1)

**Goal**: A new caller can be tried after its first save, the number of callers is right,
and transcripts are formatted.

**Independent test**: Add a caller with another one selected, save it and try it without a
reload.

- [X] T001 [US1] Reproduce `FR-013` with `code/management/tests/browser/test_callers.py::test_a_new_caller_can_be_tried_without_a_reload`; expected failure: "Last conversation" stays on "Loading…" after **New caller**; fix task T002
  This is FR-013 of spec 156, and FR-001 to FR-003 here. The test selects a stored caller, chooses **New caller** and expects "This caller has had no conversation yet". Then it saves a text caller, expects one more text caller in the card **Run**, tries one call, and selects another stored caller, whose panel must not stay on "Loading…". Let `MadeUpRuns.overview` in `editor_app.py` count the stored text callers, because its fixed number hides the second fault.
  Check: `uv run --project code/management --locked python -m pytest -q code/management/tests/browser/test_callers.py -k new_caller_can_be_tried` fails for this reason.
- [X] T002 [US1] Fix `FR-013` in `code/management/management_app/components/caller_try.py` and implement steps 1 to 4 of the plan (FR-001 to FR-004); rerun `code/management/tests/browser/test_callers.py::test_a_new_caller_can_be_tried_without_a_reload`
  Also change `state/caller_try.py`, `components/caller_runs.py`, `state/run_view.py`, `components/run_view.py` and `components/live_audio_js.py`, and add one shared script for the formatted elements in `components/`. Tests first: in `unit/test_callers_state.py` a start that can't happen says why, and only an agent's message of a text conversation has a tree; in `browser/test_callers.py` a formatted answer in the panel and in the dialog, with embedded HTML and an image that stay text and load nothing, and an `http` link that isn't a link. The tests of Test Lab's formatting stay unedited, except where a unit test loads the moved script. Update "Try one call" and "Run all callers" in `docs/management-frontend.md`.
  Check: the T001 command passes, then `uv run --project code/management --locked python -m pytest -q code/management/tests/unit/test_callers_state.py code/management/tests/unit/test_formatted_text.py code/management/tests/unit/test_test_console.py code/management/tests/browser/test_callers.py code/management/tests/browser/test_test_console_formatting.py` and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` pass.

## Phase 2: User Stories 2 and 3 - Quality, Releases and Conversations (Priority: P1, P2)

**Goal**: Numbers, failures, the Quality step and the agents of a draft are true.

**Independent test**: The tests of T003 and the browser checks of the
[quickstart](quickstart.md).

- [X] T003 [US2] [US3] Count once and list advisory failures in `code/management/management_app/services/run_summary.py`, and implement steps 5 to 8 of the plan (FR-005 to FR-012)
  Tests first, and see those for the pass rate and the advisory failure fail. In `unit/test_run_summary.py` extend `test_how_a_conversation_counts` and `test_how_many_cases_and_callers_passed`: a conversation without a verdict isn't counted, also a broken one without a judge that can block, and an advisory failure is named without changing the standing. In `unit/test_quality_state.py` add a run without a verdict (no percentage, no "0 of N passed") and advisory failures below the others, which open. Extend `unit/test_callers_state.py`, `unit/test_datasets_state.py`, `unit/test_conversations_state.py`, `integration/test_quality_gate.py` (verdict and gate stay), `browser/test_quality.py` and `browser/test_draft_review.py`. Keep `test_a_test_on_a_draft_is_exported_with_unknown_names` unedited (FR-011).
  Then change `state/run_view.py`, `components/run_view.py`, `state/caller_runs.py`, `state/datasets.py`, `components/draft_card.py` and `state/conversation_timeline.py`. In `state/quality.py` change only `failed_others` and `comparison_note`, and in `state/conversations.py` only the name lookup and `_row`. Leave `components/quality.py` unedited. Update "Quality", "Run all callers", Conversations and Releases in `docs/management-frontend.md`, and `docs/architecture.md`.
  Check: `uv run --project code/management --locked python -m pytest -q code/management/tests/unit code/management/tests/integration/test_quality_gate.py code/management/tests/browser/test_quality.py code/management/tests/browser/test_draft_review.py` and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` pass, then the browser checks of step 3 of the [quickstart](quickstart.md). The complete suite runs in CI.

## Dependencies and execution order

T001, T002, T003, one after the other: T002 and T003 share `state/run_view.py`,
`components/run_view.py` and the documentation. T001 and T002 are pushed together, so that
the branch stays green. After T002 an editor can work again.
