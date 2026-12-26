# Validation — #130

From the repository root with [prepared environments](../../docs/development-setup.md)
and made-up data only. Browser tests need Chromium; see [testing](../../docs/testing.md).

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_datasets_state.py
uv run --no-sync python -m pytest -q tests/browser/test_datasets.py
```

- Access: a tester reads and can't change; a user with neither role gets no data;
  the legacy shell has no page; without the setting nothing is read.
- [Saving](data-model.md#result-of-a-save): each change saves one version. A conflict
  and an unclear save keep the typed text, and trying again never saves twice.
- Reading: an older version opens read-only, and the last selection wins over a
  slow earlier one.
- Page: one keyboard journey opens a linked dataset after sign-in, adds a case,
  removes it and opens an older version, in both themes and at 320 px.

Look at the page in both themes next to the issue's images. CI runs the full suites.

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
- Without them the app starts as before; a wrong value stops the start.
- Going back to the legacy shell or removing the setting restores the earlier behavior
  and leaves stored items untouched.

The test left out here builds the frontend and rewrites the tracked Reflex locks. CI runs
it in a disposable workspace.
