# Validation: Console v2 · Datasets: audio cases

```bash
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_datasets_import.py tests/unit/test_datasets_state.py \
  tests/integration/test_evaluation_clips.py tests/integration/test_evaluation.py \
  tests/integration/test_evaluation_runs.py tests/unit/test_recording_playback.py \
  tests/contract/test_recordings.py
uv run --no-sync python -m pytest -q tests/browser/test_datasets.py
```

## Expected

- **Import**: a line whose second and fourth turns are invalid names both, also if one is empty
  and the other holds a secret.
- **Upload**: a valid clip at each of the three rates is stored. Refused, with nothing stored: an
  MP3 called `.wav`, stereo, 8-bit, floating point, a cut-off file, a made-up length, one sample
  over 10 minutes, one byte over 30 MB, a broken connection, a tester, no setting.
- **Save**: a case with the clip gives one new version. A clip that is unknown or 20 hours old
  saves nothing, and the typed text stays.
- **Clean-up**: with the test clock, an upload that was never saved is gone before 24 hours. One
  that was saved during the pass, and one that only an old version uses, are still there. A
  failed query deletes nothing.
- **Playback**: a jump to the middle gets exactly those bytes. An unknown clip and a missing role
  are refused.
- **Runs**: a run with mixed datasets has only the text cases and the right number left out. One
  with only audio cases is refused.
- **Journey**: by keyboard, in both themes, an editor adds a spoken case, sees its duration and
  plays it. axe finds nothing.

## Stays off

The existing tests of the settings (`tests/unit/test_live_settings.py`), of the composition
(`tests/integration/test_live_composition.py`) and of the fingerprint
(`tests/contract/test_entrypoint.py`) stay green. Without the setting nothing contacts the storage
and no clean-up starts.
