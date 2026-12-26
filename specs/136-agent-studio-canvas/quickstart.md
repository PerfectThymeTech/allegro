# Checks for #136

Run from the repository root with [prepared environments](../../docs/development-setup.md)
and Chromium. Never start Reflex or management pytest in the tracked project.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py frontend
uv run --project code/tools --no-sync python code/tools/scripts/ci.py test
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
```

- Quick: derived card and edge data, page selection by registry, contrast pairs.
- Full suite: `tests/browser/test_studio.py` for the v2 page, and the unchanged
  `tests/browser/test_configuration_editor.py` for the legacy page.
- By eye, in both themes at 1440 × 900 and 1024 × 768 with the synthetic
  fixture: compare layout and character with the images in #136, check that the
  page doesn't scroll and that every state in the legend can be told apart.
