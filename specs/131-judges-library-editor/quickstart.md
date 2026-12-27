# Validation: Judges library and editor

From the repository root with [prepared environments](../../docs/development-setup.md).
Made-up data only. Browser tests need Chromium.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_judges_state.py
uv run --no-sync python -m pytest -q tests/unit/test_frame_components.py tests/unit/test_start.py tests/unit/test_session_profile.py tests/integration/test_live_composition.py
uv run --no-sync python -m pytest -q tests/browser/test_judges.py tests/browser/test_frame.py
```

Expected:

- **Roles**: editors read and change, testers read, others get neither page nor data.
- **Gate**: a rule-based check can gate at 80 to 100 %; a judge that asks a model is
  refused, and no version is added.
- **Conflict**: a second save from an old version stores nothing and keeps the text.
- **Unsaved changes**: every way out asks first.
- **Starter set**: a failure after two judges keeps them; the next try adds the other three.
- **Without the setting**: the page says so, and nothing is read.

Look at the page in both themes and at 320 px. CI runs the full suites, including the image
test that lists every page.
