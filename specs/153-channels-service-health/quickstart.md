# Quickstart: Console v2 Channels service health and text explainer

Prepare once as in [development setup](../../docs/development-setup.md).

1. Page registry, in `code/management`:
   `uv run --no-sync python -m pytest -q tests/unit/test_frame_components.py tests/unit/test_security.py`
2. Channels, `/status` and the pages that must not change, in `code/management`:
   `uv run --no-sync python -m pytest -q tests/browser/test_channels_page.py tests/browser/test_frame.py tests/browser/test_overview.py tests/browser/test_status_page.py tests/browser/test_settings_page.py`
3. Lint, types and docs, from the repository root:
   `uv run --project code/tools --no-sync python code/tools/scripts/ci.py check`
4. CI runs every suite through `ci.py test`.

Expected: all pass. By eye, compare Service and Text with the images in #153 in
both themes at a wide and a narrow width.
