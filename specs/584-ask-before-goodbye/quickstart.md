# How to verify

Run the commands from the repository root, after
`uv run --project code/tools --locked python code/tools/scripts/ci.py prepare`.

1. The question, the requested moment and the goodbye:
   `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_idle_question.py tests/integration/test_idle_question.py tests/integration/test_voice_session_end.py`
2. The help text on both pages:
   `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_idle_timeout_help.py`
3. Linters, types and repository checks:
   `uv run --project code/tools --locked python code/tools/scripts/ci.py check`

Expected: all pass. The first one covers a caller who stays silent, one who answers the
question, one who asked for a moment, a question that can't be sent, and the unchanged
goodbyes at the time limit and the sign-in.

## In `int`, after the deployment

The maintainer's Copilot app calls with a simulated caller who says "One moment, I have to
look for it" and is then silent:

- The question comes after 60 seconds at the earliest, and in the caller's language. Check
  it once in English and once in German.
- An answer lets the call go on. Without one, the goodbye follows after another idle limit.
- `test.idle.question` in the logs says how often the question was asked, and with `moment`
  whether a phrase was recognized. See [monitoring](../../docs/runbooks/monitoring.md).
