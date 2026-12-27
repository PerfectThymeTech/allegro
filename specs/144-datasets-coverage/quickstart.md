# Validation — #144

From the repository root with [prepared environments](../../docs/development-setup.md)
and made-up data only. Browser tests need Chromium; see [testing](../../docs/testing.md).

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_datasets_state.py tests/unit/test_charts.py
uv run --no-sync python -m pytest -q tests/browser/test_datasets.py
```

- Counts: only the latest versions count, and adding or removing a case changes the card.
  Archived datasets and those for judges are left out. The source filter changes nothing.
- Reads: 100 datasets cost one query more than the list; no case text is selected.
- Gaps: the number and the [sentence](data-model.md#sentence) are right with none, a few and
  more than three per source, and with more than 50 scenarios.
- Spelling: "billing dispute" is saved as the existing "Billing dispute" and stays one row.
- [Card states](data-model.md#card-states): no cases, a slow read and an error show in the
  card while the table and details keep working; **Retry** loads the card.
- Page: an editor picks a scenario by keyboard, saves and sees the new count, in both
  themes and at 320 px. The test waits for what the page shows, never for a fixed time.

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
- Without them the app starts as before, and removing them restores the earlier behavior.
