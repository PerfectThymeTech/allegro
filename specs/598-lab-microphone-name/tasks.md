# Tasks: The microphone button in Test Lab says what it does

**Input**: [spec](spec.md), [plan](plan.md), [data](data-model.md) and [checks](quickstart.md)

Run the commands from the repository root. Record observed results in the ledger, not here.
Merge `main` before T001. In a new environment run `<ci> prepare` and `<ci> frontend` once, where `<ci>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py`. `<management>` is
`uv run --directory code/management --no-sync python -m pytest -q`.
No task changes the small control, the status, or code that captures or plays sound.

## Phase 1: User Story 1 - Know what the button does (Priority: P3)

**Goal**: The button says what a press does, and nothing else about it changes.

**Independent test**: Start a voice test, read the name of the button, mute, and read it again.

- [ ] T001 [US1] Reproduce `FR-004` with `code/management/tests/browser/test_test_lab.py::test_lab_voice_controls_are_local_and_playback_stays_paced`; expected failure: the button is named "Listening" instead of "Mute the microphone"; fix task T002
  FR-004 is the one of `specs/132-test-lab-conversation`. Change only this test: find the button by its ID, and wherever it checks "pressed" of the button today, check the whole name and that `aria-pressed` is absent (FR-001 and FR-002 of this spec). Also press the button itself twice, so that all three ways to mute are covered (SC-001). At each of these places check the look (FR-004 of this spec): the outline in forced colors only while the microphone is on, and the light color of the button only while it is off. Keep the checks of the small control as they are (FR-003).
  Check: `<management> tests/browser/test_test_lab.py -k voice_controls_are_local` fails for this reason.
- [ ] T002 [US1] Fix `FR-004` in `code/management/management_app/components/lab_audio_js.py` and `code/management/management_app/pages/test_lab.py`, *Design* in the plan with the values of the table in `data-model.md` (FR-001, FR-002, FR-004); rerun `code/management/tests/browser/test_test_lab.py::test_lab_voice_controls_are_local_and_playback_stays_paced`
  Don't change the test of T001. In the same file, mute in `test_lab_voice_choice_restarts_a_voice_session_only_after_confirmation` before the restart, and check the names: "Unmute the microphone", after the stop "Start voice", and in the next voice test "Mute the microphone". In `code/management/tests/browser/test_lab_voice_bars.py`, check the name in every state in `test_the_status_line_is_calm_readable_and_keeps_its_place`. Name the two actions under **Voice** in `docs/configuration-guide.md`, and say in the voice status part of `docs/management-frontend.md` that the button names the action and has no "pressed", while the small control keeps both (FR-005).
  Check: `<management> tests/browser/test_test_lab.py tests/browser/test_lab_voice_bars.py tests/browser/test_lab_voice_status.py tests/unit/test_frame_components.py tests/unit/test_theme_css.py` and `<ci> check` pass.

## Dependencies and execution order

T002 needs T001. Both are pushed together, so that the branch stays green. Nothing runs in parallel.
