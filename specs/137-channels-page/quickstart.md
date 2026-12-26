# Quickstart: Console v2 Channels page

Prepare once as in [development setup](../../docs/development-setup.md). Run from
the repository root.

1. State and registry, in `code/management`:
   `uv run --no-sync python -m pytest -q tests/unit/test_settings_state.py tests/unit/test_frame_components.py`
2. Page journeys and the unchanged legacy page, in `code/management`:
   `uv run --no-sync python -m pytest -q tests/browser/test_channels_page.py tests/browser/test_settings_page.py`
3. Lint, types and docs:
   `uv run --project code/tools --no-sync python code/tools/scripts/ci.py check`
4. CI runs every suite through `ci.py test`.

Expected: all pass. By eye, compare the page with the images in #137 in both
themes at a wide and a narrow width.
