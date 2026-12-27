# Validation — #145

From the repository root with [prepared environments](../../docs/development-setup.md)
and made-up data only. Browser tests need Chromium; see [testing](../../docs/testing.md).

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_datasets_import.py tests/unit/test_datasets_state.py tests/unit/test_security.py tests/integration/test_evaluation.py
uv run --no-sync python -m pytest -q tests/browser/test_datasets.py
uv run --no-sync python -m pytest -q tests/browser/test_frame.py tests/browser/test_test_lab.py
```

- File: damaged, very deep and very long lines, a repeated field and a duplicate name each give
  a problem at the right line, and the other lines are still checked. Wrong encoding, more
  than 1 MB and more than 200 cases refuse the file with the limit.
- Room: a dataset without room for all good cases gets none, and the number that fits is right
  for both limits.
- Save: 50 cases add one version. A conflict saves nothing and shows the result for the latest
  version. Repeating an unclear save never adds a second version.
- Roles: pieces and saves by a tester, by someone who lost the role and by an ended session are
  refused, pieces before they are decoded.
- Private: no log record contains text from the file.
- Guard: every registered event passes, and a page whose connection drops connects again. An
  unknown name or a value of a wrong type is refused and logs only `reflex_event_refused`. A
  page from before an update is told to reload.
- Page: one keyboard journey imports a file of nearly 1 MB with one bad line, in both themes and
  at 320 px. It waits for what the page shows, never for a fixed time.

Look at the page and the dialog in both themes next to the issue's image. CI runs the full suites.

## Stays off

These existing tests must pass before merge (constitution X):

```sh
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_live_settings.py tests/contract/test_entrypoint.py tests/integration/test_live_composition.py \
  --deselect tests/contract/test_entrypoint.py::test_local_mode_keeps_the_existing_shell
cd ../tools
uv run --no-sync python -m pytest -q tests/test_application_settings_contract.py tests/test_validate_environment.py -k "evaluation_storage or binds_the_shell"
```

- No environment sets the evaluation setting or the v2 shell.
- Without them the app starts as before, and removing them restores the earlier behavior.
