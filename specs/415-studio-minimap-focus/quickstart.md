# Quickstart: verify the focus, the fit and the removal

Run from the repository root in the prepared
[development environment](../../docs/development-setup.md).

1. The two new tests. They fail without the fix and pass with it:

   ```bash
   uv run --project code/management --locked python -m pytest -q code/management/tests/browser/test_studio.py code/management/tests/unit/test_handover_rows.py -k "stay_clear or share_an_id"
   ```

2. Both changed test files, and the repository check:

   ```bash
   uv run --project code/management --locked python -m pytest -q code/management/tests/browser/test_studio.py code/management/tests/unit/test_handover_rows.py
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

3. By hand, in Agent Studio in a window of 1280 × 720 pixels: choose **Fit to
   screen** and expect no card behind the toolbar or the minimap. Then drag a
   community until its **Collapse** button is behind the minimap, reach the
   button with the Tab key and expect it in the middle.
