# Quickstart: Console v2 Channels voice samples

Prepare once as in [development setup](../../docs/development-setup.md). Run from
the repository root unless a folder is named.

1. Route and state, in `code/management`:
   `uv run --no-sync python -m pytest -q tests/contract/test_voice_samples_api.py tests/integration/test_management_composition.py tests/unit/test_settings_state.py`
2. Page journeys, in `code/management`:
   `uv run --no-sync python -m pytest -q tests/browser/test_channels_page.py tests/browser/test_settings_page.py`
3. Script with a stand-in for the model, in `code/backend`:
   `uv run --no-sync python -m pytest -q tests/unit/test_create_voice_samples.py`
4. Lint, types and docs:
   `uv run --project code/tools --no-sync python code/tools/scripts/ci.py check`
5. CI runs every suite through `ci.py test`.

Expected: all pass, and no step calls a model. By eye, compare a card in each
[button state](data-model.md#button-states-in-the-browser) with the image in
#152, in both themes.

Creating real clips is part of the follow-up issue. It needs access to the voice
deployment; the steps will be in `docs/configuration-guide.md`.
