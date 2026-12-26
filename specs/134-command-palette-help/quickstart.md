# Quickstart: Console v2 command palette and keyboard help

Prepare once as in [development setup](../../docs/development-setup.md). Run from
the repository root.

1. State, roles and addresses, in `code/management`:
   `uv run --no-sync python -m pytest -q tests/unit/test_command_palette.py tests/unit/test_studio_address.py tests/unit/test_settings_state.py tests/unit/test_configuration_draft.py tests/unit/test_frame_components.py`
2. Journeys, in `code/management`:
   `uv run --no-sync python -m pytest -q tests/browser/test_command_palette.py tests/browser/test_frame.py tests/browser/test_channels_page.py tests/browser/test_studio.py`
3. Lint, types and docs:
   `uv run --project code/tools --no-sync python code/tools/scripts/ci.py check`
4. CI runs every suite through `ci.py test`.

Expected: all pass. By eye, compare the dialog, the top bar and Help with the
images in #134 in both themes at a wide and a narrow width.
