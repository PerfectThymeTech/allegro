# Validation: Simulated callers library and editor

From the repository root with [prepared environments](../../docs/development-setup.md).
Made-up data only. Browser tests need Chromium.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_callers_state.py tests/integration/test_evaluation.py
uv run --no-sync python -m pytest -q tests/unit/test_judges_state.py tests/browser/test_judges.py
uv run --no-sync python -m pytest -q tests/unit/test_security.py tests/unit/test_frame_components.py tests/unit/test_start.py tests/unit/test_session_profile.py tests/integration/test_live_composition.py
uv run --no-sync python -m pytest -q tests/browser/test_callers.py tests/browser/test_frame.py
```

Expected:

- **Roles**: editors read and change, testers read, others get neither page nor data.
- **Conflict**: a second save from an old version stores nothing and keeps the text.
- **Unclear save**: a lost answer is looked up; a new caller is never stored twice.
- **Unsaved changes**: every way out asks first.
- **Judges**: only fitting ones are offered; one that stops fitting is marked, and the
  server refuses it.
- **Archive**: the caller leaves the list and the count; a link to it says so.
- **Without the setting**: the page says so, and nothing is read.
- **Judges page**: its tests pass unchanged.

Look at the page in both themes and at 320 px. CI runs the full suites, including the image
test that lists every page.
