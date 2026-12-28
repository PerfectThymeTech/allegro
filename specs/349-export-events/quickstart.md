# Validation — #349

From the repository root with [prepared environments](../../docs/development-setup.md) and
synthetic data only. Browser tests need Chromium.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
cd code/management
uv run --no-sync python -m pytest -q tests/unit/test_conversation_export.py
uv run --no-sync python -m pytest -q tests/browser/test_conversations.py
```

- File: 1,000 matches give 1,001 lines of valid JSON, each conversation once. 1,001 matches
  give no file and the text of the limits, as do lines above 10 MB.
- Safety: a failed page in the middle and a failed audit write give no file, "Export failed"
  and **Retry**. Each file has exactly one audit record with the same time and count.
- Access: a tester sees no button, and a direct request reads nothing.
- Page: an editor exports, retries after a failure and sees the limit, with the keyboard, in
  both themes and at 320 px. The saved file has the announced count.
- Records off: the button is disabled, and a direct request gives no file and no audit record.

Compare the header with the images of #133. CI runs the full suites.
