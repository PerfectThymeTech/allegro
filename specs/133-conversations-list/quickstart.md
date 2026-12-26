# Validation — #133

From the repository root with [prepared environments](../../docs/development-setup.md)
and synthetic data only. Browser tests need Chromium.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_conversations_state.py
uv run --no-sync python -m pytest -q tests/browser/test_conversations.py
```

- [Reads](plan.md#reads): 1,050 conversations give 1,000 different rows in order and
  then the limit text. Rows and number use the same period and filters.
- [Rows](data-model.md): an older revision keeps its names, an unknown agent reads
  "Unknown agent", and a running conversation shows "Running" and "—".
- Access: a session without a role gets nothing, the legacy composition has no
  conversations service, no content or id is in the page, and no search text or id is
  in the logs.
- Page: one keyboard journey through search, filters, **Show 50 more**, an empty result
  with **Clear filters**, and a failure with **Retry**, in both themes.

Compare the page with the issue's images in both themes and at 320 px. CI runs the full
suites.
