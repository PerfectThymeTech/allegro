# Tasks: Console v2 · Datasets: audio cases

Full commands are in [quickstart](quickstart.md). Write the tests first within
each task. Record observations with `gates.py log` or in the pull request,
never here. Merge `main` before T001 and before the last push. Browser tests
wait for what the page shows, never for a fixed time.

## Phase 1: US5 — see every invalid turn of an import line (P3, small and first)

Independent test: check a file with a line whose second and fourth turns are invalid.

- [X] T001 [US5] Name every invalid turn (FR-010). First extend `code/management/tests/unit/test_datasets_import.py`: a line whose second and fourth turns are invalid names both with number and reason, also when one is empty and the other holds a secret, and a turn with two mistakes is named once. Then let `code/management/management_app/services/evaluation_import.py` check each turn of a refused line on its own and keep its number.
  Check: this test file and `ci.py check` pass.

## Phase 2: US3 — store clips and leave no unused ones behind (P2, before the page needs it)

Independent test: upload one clip without saving and save another, let 24 hours pass on the test clock, and check which one is left.

- [X] T002 [US3] Upload, check, store, save and clean up on the server (FR-001, FR-002, FR-004, FR-007, FR-008, FR-010, FR-011). First add `code/management/tests/integration/test_evaluation_clips.py`: `test_only_an_editor_with_the_setting_can_upload` for a tester, an ended session, a wrong origin or token, a missing setting and `enabled`, each without reading the body; `test_one_byte_too_much_is_refused` with and without a declared size, and the same with one sample over 10 minutes; `test_a_wrong_or_damaged_file_is_refused` for the files in [quickstart](quickstart.md#expected); `test_a_refused_or_broken_upload_stores_nothing`, which also finds no temporary file; a third upload at a time is refused; an upload that was never saved, or whose answer from the storage was lost, is gone before 24 hours, one that only an old version of an archived dataset uses stays, one that is saved while the clean-up runs stays, and a failed query deletes nothing; no name, transcript or audio is logged. Extend `code/management/tests/integration/test_evaluation.py`: `test_a_case_needs_a_stored_clip` for an unknown clip, one of 20 hours and one with another duration or digest; a clip needs a transcript and the channel `voice`; a dataset that already has a clip is saved while the storage is away; a stored version without `clip` is read and written unchanged. Extend `code/management/tests/unit/test_datasets_import.py`: a line with `clip` is refused. Extend `code/management/tests/unit/test_live_settings.py`: the setting accepts a storage address, still refuses `disabled` and an address of another host, and the notification setting accepts only `enabled`. Then add `services/evaluation_clips.py`, `adapters/clip_store.py` and `api/clips.py` with the upload of [the contract](contracts/clips.md) and the [life of a clip](data-model.md#life-of-a-clip), extend `models/evaluation.py`, `services/evaluation.py`, `services/evaluation_import.py` and `adapters/evaluation_store.py` with [`Case.clip`](data-model.md#caseclip) (`Clip.id`, `Clip.durationMs`, `Clip.digest`), and wire them in `settings.py`, `live.py`, `composition.py`, `reflex_security.py`, `health.py`, `metrics.py` and `observability.py`, all in `code/management/management_app/`. Describe the setting in `docs/configuration-guide.md`, the upload and its checks in `docs/security.md`, and the clean-up, its limits, how to remove a clip, and the steps and the query for deleting unused clips after audio is switched off in `docs/runbooks/evaluation.md`.
  Check: the quickstart unit and integration tests, the [stays-off tests](quickstart.md#stays-off) and `ci.py check` pass.

## Phase 3: US1 and US2 — add a spoken case and play it (P1)

Independent test: as an editor add a case with a valid clip, then as a tester play it and jump to the middle.

- [ ] T003 [US1] Show the file field, the case row and the player (FR-001 to FR-006, FR-007, FR-012). First extend `code/management/tests/integration/test_evaluation_clips.py`: `test_only_editors_and_testers_can_play`; a jump gets exactly the asked bytes; a range outside the clip and an unknown clip are refused; a clip of an older version plays; no answer has a storage address. Extend `code/management/tests/unit/test_datasets_state.py`: a case with a clip keeps clip and text after a conflict, after a missing transcript and after a clip that is too old; a save whose answer is lost counts as saved and adds nothing twice; removing the clip gives a text case again; with `enabled` the page says that audio isn't available and still saves text cases. Extend `code/management/tests/browser/test_datasets.py` with one keyboard journey in both themes and at 320 px with the axe and contrast checks: a wrong file named `.wav` is refused with its reason, a valid clip shows its duration, the case is saved, **Play** opens the player with the focus, playback goes on after a jump, and a second clip stops the first. Then add playback to `services/evaluation_clips.py`, `adapters/clip_store.py` and `api/clips.py`, move what `api/recordings.py` and `services/recording_playback.py` share with it to one place without changing recordings, add `components/datasets_audio.py`, and connect it with a few lines in `state/datasets.py` and `pages/datasets.py`, all in `code/management/management_app/`. Describe the page and the way of a clip in `docs/management-frontend.md` and the journey in `docs/testing.md`.
  Check: the quickstart tests, the browser tests in `code/management/tests/browser/test_recording_playback.py` and `ci.py check` pass; page and dialog are looked at in both themes.

## Phase 4: US4 — know what a test run leaves out (P2)

Independent test: open a dataset with text and audio cases, ask for the estimate of a run with it and start the run.

- [ ] T004 [US4] Leave audio cases out of runs and say how many (FR-009). First extend `code/management/tests/integration/test_evaluation_runs.py`: with mixed datasets the estimate has the number left out (`Estimate.audioCases` in [the data model](data-model.md#run)), the run has only the text cases, and each result belongs to the right case; a dataset with only audio cases is left out and counted; a run without any text case is refused; a typed case for voice only is still refused; the limit of 200 counts only the remaining cases. Extend `code/management/tests/unit/test_datasets_state.py`: the details say how many cases are audio cases and that test runs leave them out. Then change `services/evaluation_runs.py`, `state/datasets.py` and `pages/datasets.py` in `code/management/management_app/`. Add the clips to the Evaluation Module diagram and text in `docs/architecture.md`, and the runs to `docs/configuration-guide.md`.
  Check: all quickstart tests and `ci.py check` pass.

## Dependencies and implementation strategy

T001 → T002 → T003 → T004, with no parallel pushes because the tasks share the module, the
state and the tests. Every push passes CI. US3 comes before US1, because the page needs the
server side. The smallest useful increment is T001 to T003.
