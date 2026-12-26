# Validation — #165

From the repository root with [prepared environments](../../docs/development-setup.md)
and synthetic fixtures only. Run Python tests from `code/management` as
[testing](../../docs/testing.md) describes; browser tests need Chromium.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_agent_tools.py
uv run --no-sync python -m pytest -q tests/contract/test_agent_tools_api.py
uv run --no-sync python -m pytest -q tests/browser/test_studio_inspector.py tests/browser/test_studio.py
```

- State: for every combination of problems, a row says Reviewed exactly when the
  runtime refuses no permitted action with an input that meets every valid schema, and
  the order of the states holds.
- [Blocked tools](contracts/blocked-tools.md): only this agent's identifiers; anonymous
  and tester calls get nothing; the legacy composition has no route.
- Unknown: with an unreadable record no row says Reviewed, **Retry** works and an
  edit still succeeds.
- Add: a tool with one action, one with several, and one whose connection is missing.
- Change: the last action and constraints that aren't a schema are refused and keep the
  old value. The field says that each call checks its input.
- Today's page: with the switch off, constraints that aren't a schema are accepted, the
  last action can be turned off, and a tool that left the catalog raises the same error.
- Dialog: today's tools and connections controls, from the tab, the empty inspector
  and the narrow window. The section is gone in v2 and stays on today's page.
- One keyboard journey through add, limit, remove and manage, in both themes and the
  narrow drawer.

Look at the tab in both themes next to the issue's image. CI runs the full suites.
