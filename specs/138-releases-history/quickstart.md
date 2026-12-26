# Validation — #138

From the repository root with [prepared environments](../../docs/development-setup.md)
and synthetic fixtures only. Run Python tests from `code/management` as
[testing](../../docs/testing.md) describes; browser tests need Chromium.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_revision_changes.py tests/contract/test_releases_api.py
uv run --no-sync python -m pytest -q tests/browser/test_releases.py
```

- [Listing](contracts/releases.md): 25 revisions give 20 rows and then five,
  live first, without prompt text in the answer.
- Access: anonymous and tester calls are refused with no revision data; the
  legacy composition has no route.
- [Comparison](data-model.md): each kind of edit appears, the first revision has
  nothing to compare with, and equal content gives no change.
- Page: one keyboard journey through the list, a change and a comparison in
  both themes, a failure with **Retry**, and the cards stacked below 1180 px.

Look at the page in both themes. CI runs the full suites.
