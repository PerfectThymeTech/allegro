# Checks for #163

Run from the repository root with [prepared environments](../../docs/development-setup.md)
and Chromium. Never start Reflex or management pytest in the tracked project.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py frontend
uv run --project code/tools --no-sync python code/tools/scripts/ci.py test
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
```

- Quick: `tests/contract/test_modality_defaults.py` of the backend compares the
  composed text with the runtime. `tests/unit/test_default_prompts.py` and
  `tests/unit/test_studio_prompt_stack.py` of the management app cover layers,
  sizes, limit, preview, edits, roles and the bar.
- Full suite: `tests/browser/test_studio_inspector.py` and
  `tests/browser/test_studio.py` for the page and the keyboard journey, and the
  unchanged `tests/browser/test_configuration_editor.py` for today's page.
- By eye, in both themes at 1440 × 900 and in the drawer at 360 px, with the
  synthetic fixture: compare the tab, the preview and the bar with the images in
  #163.
