# Checks for #151

Run from the repository root with [prepared environments](../../docs/development-setup.md)
and Chromium. Never start Reflex or management pytest in the tracked project.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py frontend
uv run --project code/tools --no-sync python code/tools/scripts/ci.py test
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
```

- Quick: `tests/unit/test_studio_toolbar.py` for warnings, fixes, refused adds,
  unavailable entries, roles and the count.
- Full suite: `tests/browser/test_studio.py` for the keyboard journey, and the
  unchanged `tests/browser/test_configuration_editor.py` for today's page.
- By eye, in both themes at 1440 × 900 and 1100 × 700 with the synthetic
  fixture: compare the toolbar, the dialogs and the bar with the images in #151.
