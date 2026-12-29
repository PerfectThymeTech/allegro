# How to verify

Run the commands from the repository root, after
`uv run --project code/tools --locked python code/tools/scripts/ci.py prepare`.

1. The lost answer, the waits and the remarks:
   `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_voice_wait_feedback.py tests/integration/test_answer_delivery.py`
2. Linters, types and repository checks:
   `uv run --project code/tools --locked python code/tools/scripts/ci.py check`

Expected: both pass. The first one covers an answer that is lost because the caller speaks,
one that the voice model never says, one that a newer request replaces, and one that is
spoken and isn't repeated, also when its first word comes late.

## In `int`, after the deployment

The maintainer's Copilot app calls with a vague simulated caller:

- Every answered request is heard, and nothing about waiting follows it.
- The words of the quiet update are never spoken.
- `test.delivery` in the logs says how often an answer was sent again or not delivered. See
  [monitoring](../../docs/runbooks/monitoring.md).
