# Quickstart: Check a voice that is no longer offered

## Automatic checks

From the repository root, once in a new environment:

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --project code/tools --locked python code/tools/scripts/ci.py frontend
```

Then the commands in [tasks.md](tasks.md). They need no Azure and no real voice.

| Expected | Shown by |
| --- | --- |
| Text and calls start with a missing published voice | the first test, `test_a_missing_general_voice_stops_no_conversation` |
| Calls with an offered voice start as today | the existing cases of `test_live_composition.py`, unchanged |
| The settings can be read, and another change published | tests of the check and of the stored settings |
| A draft opens after a restart, whichever page is first | tests of the drafts |
| Channels names the voice, and another one can be chosen | test in the browser |

## By hand in a development environment

1. Publish the voice Quartz on Channels.
2. Remove `quartz` from the voice list in `code/backend/src/caller_runtime/domain/voices.py`, only
   locally, and restart both applications.
3. Open Channels first. Expected: the settings, a notice that names `quartz` and the default voice,
   and no chosen card.
4. Start a text test and a voice test in Test Lab. Expected: both start, the call with the default
   voice.
5. Choose another voice and publish. Expected: the notice is gone.
6. Undo the change of step 2.
