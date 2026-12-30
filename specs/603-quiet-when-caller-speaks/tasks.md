# Tasks: Allegro gets quiet at once when the caller starts to speak

**Input**: [spec](spec.md), [plan](plan.md), [data](data-model.md) and [checks](quickstart.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
Merge `main` before T001. In a new environment run `<ci> prepare` and `<ci> frontend` once, where `<ci>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py`. `<management>` is
`uv run --directory code/management --no-sync python -m pytest -q`.
No task changes the name of the microphone button (PR #607), the runtime or an expectation of an existing test.

## Phase 1: User Stories 1 and 2 - Quieter at once, and back after a short sound (Priority: P1)

**Goal**: The volume goes down when the caller starts, and comes back if Allegro goes on. The two stories
share one task, because a volume that only goes down would spoil every answer.

**Independent test**: Let Allegro speak, feed a made-up microphone signal, and follow the volume.

- [X] T001 [US1] [US2] Lower and raise the volume with `LabVolume` in the new `code/management/management_app/components/lab_volume_js.py`, used in `code/management/management_app/components/lab_audio_js.py`, with `speaker(context)` in `code/management/management_app/components/live_audio_js.py`: *Design* 1 to 3 of the plan and *Volume while the caller speaks* in `data-model.md`, without the rule for the muted microphone (FR-001 to FR-006, FR-009 to FR-011)
  Tests first, in the new `code/management/tests/browser/test_lab_quieter_voice.py`, with the made-up call of `code/management/tests/browser/test_lab_voice_status.py`. Its stand-in for the sound learns `setTargetAtTime` and `currentTime`, and nothing else in that file changes (Q7). Expected failure before the change: the caller speaks, but the volume is still full after 0.2 s.
  `test_the_voice_gets_quieter_and_comes_back`: 0.2 within 200 ms of the first loud piece and without a message from the server; still 0.2 through a pause of 500 ms of the caller and of the voice; 1 when the caller has been quiet for 0.6 s, with every packet played once and in order and each one confirmed to the service; 0.2 again for a second sound.
  `test_the_volume_comes_back`, one table: a sound of 10 s (1 after 5 s, not lowered again until 0.6 s without it, then lowered by a new start); the voice silent for 0.6 s while the caller still speaks (the next answer starts at 1); a handover that drops the waiting sound while the caller speaks (at once 1, and the next agent is heard at 1); a caller who already spoke when Allegro began, one knock and an echo of 0.06 (always 1); Stop, an end by the service and a failure while lowered (nothing is left, and a new voice test starts at 1). In all of them nothing about the volume is sent, stored or written to the console.
  `test_the_volume_changes_without_a_jump`: the real browser functions with an `OfflineAudioContext` and a constant signal: down, up, and down again while it rises. The volume is at most 0.25 after 50 ms and at least 0.9 after 500 ms, and changes by less than 0.01 from one sample to the next.
  In *Voice status* of `docs/management-frontend.md`, say when the volume goes down and up, name the file with the numbers and link the loudspeaker test. Explain it to testers under **Voice** in `docs/configuration-guide.md`. Add the new test file to the table in `docs/testing.md`.
  Check: `<management> tests/browser/test_lab_quieter_voice.py tests/browser/test_lab_voice_status.py tests/browser/test_test_lab.py tests/browser/test_test_lab_replay.py tests/browser/test_test_page.py tests/unit/test_test_console.py` and `<ci> check` pass.

## Phase 2: User Story 3 - Nothing changes when nobody interrupts (Priority: P2)

**Goal**: A muted microphone and **Mute sound** work as today.

**Independent test**: Mute the microphone, then Allegro, and make a sound in each case.

- [X] T002 [US3] End a lowered volume when the microphone is muted, in `code/management/management_app/components/lab_volume_js.py` and `code/management/management_app/components/lab_audio_js.py`, the last column of *Volume while the caller speaks* in `data-model.md` (FR-007, FR-008)
  Tests first, in `code/management/tests/browser/test_lab_quieter_voice.py::test_muting_works_as_before`, one table: the microphone muted while lowered (smoothly to 1; expected failure before the change: still 0.2 right after muting); sound in the room while it is muted (always 1); unmuted (a new start lowers again); **Mute sound** on, then the caller speaks and stops (the existing volume step stays 0 throughout, and is 1 after **Mute sound** is turned off, with the new step at 1). Add both cases to the text of T001 in `docs/management-frontend.md`.
  Check: `<management> tests/browser/test_lab_quieter_voice.py tests/browser/test_lab_voice_status.py tests/browser/test_test_lab.py` and `<ci> check` pass.

## Dependencies and execution order

T001, then T002: both change the same files. Each one is one commit and keeps the branch green. T001 alone
already brings the main result (MVP). CI runs the full suite as `Project checks`.
