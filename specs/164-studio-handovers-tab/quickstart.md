# Checks for #164

Run from the repository root with [prepared environments](../../docs/development-setup.md)
and Chromium. Never start Reflex or management pytest in the tracked project.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py test
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
```

- Quick: `tests/unit/test_handover_rules.py` in the backend and
  `tests/unit/test_handover_rows.py` in the management app compare both sides with
  the same examples. The second also covers refusals, the limit, roles and
  restoring.
- Full suite: `tests/browser/test_studio_inspector.py` for the extended keyboard journey,
  and the unchanged `tests/browser/test_configuration_editor.py` for today's page.
- By eye, in both themes, wide and in the narrow drawer, with the synthetic
  fixture: compare the tab with the image in #164, and open Routing, Welcome and
  Goodbye.
