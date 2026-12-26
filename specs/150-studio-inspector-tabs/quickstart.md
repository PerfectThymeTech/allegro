# Validation — #150

From the repository root with [prepared environments](../../docs/development-setup.md)
and synthetic fixtures only. Run Python tests from `code/management` as
[testing](../../docs/testing.md) describes; browser tests need Chromium.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_inspector_state.py
uv run --no-sync python -m pytest -q tests/contract/test_agent_history_api.py
uv run --no-sync python -m pytest -q tests/browser/test_studio_inspector.py tests/browser/test_studio.py
```

- [History](contracts/agent-history.md): twelve changes of one agent among other
  publications give ten rows and then two, and the last is its creation.
- Access: anonymous and tester calls get no history; the legacy composition has
  no route.
- Header: an entry, a disabled and a pre-defined agent, and a custom and a
  default community. A refused switch stays as it was and shows the message.
- Tabs: typed text and a chosen handover target survive a tab change and don't
  carry over to another agent.
- One keyboard journey through the header, tabs and history in both themes and
  the narrow drawer.

Look at the inspector in both themes next to the issue's images. CI runs the full
suites.
