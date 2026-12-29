# Tasks: Console v2 · Simulated callers: background noise

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md), [quickstart.md](quickstart.md)

Merge `main` before the first task and before the last push, because #513 works near these files. Each
task is one pushed commit. Write its tests first and see them fail. Results go to the ledger's history,
not here. Don't touch a file of runs, and don't write that somebody has listened to the sounds.

## Phase 1: Noise in the call (US1, US2)

- [X] T001 [US1] [US2] Make the three sounds with `code/tools/scripts/create_background_sounds.py`, save them in `code/management/management_app/background_sounds/`, load them with their names and levels in `code/management/management_app/services/caller_background.py`, and mix them into the caller's side in `code/management/management_app/services/voice_conversation.py`. Update `docs/management-frontend.md` and `docs/architecture.md`: which backgrounds have a sound, their levels and where to change them, the script, other text, the times from the clean voice, and the ending when both sides are silent. (FR-001 to FR-011)
  - Tests first in `code/management/tests/unit/test_caller_background.py`: each suggested background except "Quiet" has a sound; its level is right within 1 dB over one repetition; three repetitions have no larger step at the seam than inside; the length is a whole number of steps; capital letters and outer spaces don't matter; a fresh run of the script gives the saved files, with at most a difference of 1 for each sample between computers.
  - In `tests/unit/test_voice_conversation.py`: Allegro gets voice and noise while the caller speaks and only the noise while it is silent and during its last words; a sum that is too loud is limited; "Quiet" and "Street, loud" are passed on byte for byte; the same call with and without noise has the same parts, times, turns, interruptions and ending, also when the runtime ends it for silence and at the limit of minutes. Let the stand-in in `tests/voice_double.py` hear the voice through the noise.
  - In `tests/contract/test_caller_audio.py`: a listener hears the noise with the caller, also while both sides are silent. In `tests/integration/test_voice_calls.py`: the existing test of logs runs with a noisy caller and also looks for the mixed sound.
  - Check: `uv run --locked pytest tests/unit/test_caller_background.py tests/unit/test_voice_conversation.py tests/integration/test_voice_calls.py tests/contract/test_caller_audio.py` passes in `code/management`. `uv run --locked pytest tests/unit/test_conversation.py -k refreshes_idle` passes in `code/backend` without a change there: only written words of the caller restart the runtime's clock for silence. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes in the repository root.

## Phase 2: Say which backgrounds have a sound (US1)

- [X] T002 [US1] Add the line of help to the Background field in `code/management/management_app/components/caller_editor.py`, with the names from the table of T001. Describe it in `docs/management-frontend.md`. (FR-007, FR-010)
  - Tests first in the journey in `code/management/tests/browser/test_callers.py`: the line names the three backgrounds, the field is described by it and by the message for an empty field, and the existing checks with axe and at 320 px pass.
  - Check: `uv run --locked pytest tests/unit/test_callers_state.py tests/browser/test_callers.py` passes in `code/management`, and `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes in the repository root.

## Order and coverage

T002 needs the table of T001. The noise works after T001.

| Requirements | Tasks |
| --- | --- |
| FR-001 to FR-006, FR-008, FR-009, FR-011 | T001 |
| FR-007, FR-010 | T001, T002 |
