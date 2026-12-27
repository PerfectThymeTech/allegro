# Checks for #162

Run from the repository root with [prepared environments](../../docs/development-setup.md)
and Chromium. Never start Reflex or management pytest in the tracked project.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py frontend
uv run --project code/tools --no-sync python code/tools/scripts/ci.py test
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
```

- Quick: `code/management/tests/unit/test_studio_view.py` for zoom steps, limits,
  keys and stored values.
- Full suite: `code/management/tests/browser/test_studio.py` for fading, text
  fields, restoring, size changes, a small canvas and the keyboard journey, and
  the unchanged `code/management/tests/browser/test_configuration_editor.py` for
  today's page.
- By eye, in both themes at 1440 × 900 and 1100 × 700 with the synthetic fixture:
  compare Structure, Voice and Text with the images in
  [#162](https://github.com/PerfectThymeTech/allegro/issues/162).
- Speed: with 50 communities and 200 agents, a zoom step, a view change and a
  minimap jump each show within 200 ms (SC-002).
