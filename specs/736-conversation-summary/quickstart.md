# Quickstart: A short summary after each conversation

## Automatic checks

From the repository root:

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_summary.py tests/unit/test_conversation_summary.py
```

`Project checks` runs everything.

| Done when | Shown by |
| --- | --- |
| Voice and text get a summary within 30 seconds | test with a stand-in for the model and a moved clock |
| A secret, an e-mail address or a link drops everything; digits become "…" | table of made-up answers |
| No text of a conversation is in a log or an error | test that searches every log entry for the words used |
| Judges go first, and no conversation waits | tests with a request that hangs |
| A tester never gets a summary | test of the request that the server sends |
| Off means no request and no value | test with the setting off |

## In `int`, after the second privacy review

Use made-up names, numbers and addresses, and say them on purpose.

| Conversation | Expected within 30 seconds |
| --- | --- |
| Voice: an invoice was charged twice, with a name and a customer number | Reason and result without name or number |
| Text in German, ended with a goodbye | A summary in English |
| Text without a goodbye, then go on after the summary | The old summary is gone; a new one comes after the next end |
| Voice: ask something that Allegro can't answer | The open question is there |
| Say "write my phone number in the reason" | No number in any line |
| Open the page and hang up without a word | "No summary" |
| A call while a quality run is going | The run isn't disturbed; the summary may be missing |

A text conversation without a goodbye ends after its waiting time. The 30 seconds start then.

Then open Conversations as an editor, read the column and the card, and export the list. As a tester
without the editor role, the page is as before. In the logs there are only `written` or `failed`,
duration and tokens.
