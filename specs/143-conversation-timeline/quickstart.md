# Validation — #143

From the repository root with [prepared environments](../../docs/development-setup.md)
and synthetic data only. Browser tests need Chromium.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_conversation_timeline.py
uv run --no-sync python -m pytest -q tests/unit/test_conversations_state.py
uv run --no-sync python -m pytest -q tests/browser/test_conversations.py
```

- [Entries](data-model.md#entry): each kind of event has its words and tone, in the order
  of the times. A running, a cut-off and a continued conversation end as described.
- [Reads](plan.md#reads): of several quick selections only the first and the last are
  read, and the panel shows the last. A failed read recovers with **Retry**.
- Access: a session without a role gets nothing, the browser gets only the fields of
  [display data](data-model.md), and no id is in the logs.
- Page: one keyboard journey through the table, the panel and **Copy id**, allowed and
  refused, in both themes. At 320 px the last column can be reached with the keyboard.

Compare the page with the issue's images in both themes and on a narrow screen. Releases,
Judges and Datasets use the same table, so their browser tests must pass too. CI runs the
full suites.
