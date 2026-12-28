# Quickstart: check the insights

## Tests

From `code/management`:

```bash
uv run --locked pytest tests/unit/test_conversation_insights.py tests/unit/test_conversations_state.py
uv run --locked pytest tests/browser/test_conversations.py
```

From the root, before the last push:

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

## What to see in the test host

1. Open **Conversations**. The list is there at once, and the card shows an increase and a move.
2. Select **Show conversations**. The filters show the community, the live revision and **Last 7 days**, and the list
   has the matching rows.
3. Select **Open Routing**. Studio opens with the Routing agent. A tester who can't open Studio has no such button.
4. Let the read fail. The card says "Insights unavailable", the list still works, and **Retry** brings the findings.
5. Do the same with the keyboard, in the dark theme and at 320 px.
