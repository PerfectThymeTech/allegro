# How to verify

Run the commands from the repository root, after
`uv run --project code/tools --locked python code/tools/scripts/ci.py prepare`.

1. What the voice model gets, and the status lines:
   `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_voice_endpoint.py tests/integration`
2. The times of the remarks, with answers after 3, 7, 15 and 28 seconds:
   `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_wait_feedback.py`
3. The default texts, and the line for versions that still ask for reports:
   `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_modality_defaults.py`
4. Linters, types and repository checks:
   `uv run --project code/tools --locked python code/tools/scripts/ci.py check`

Expected: all pass.

## In `int`, after the deployment

Repeat the 20 simulated calls of the issue and record the result in the pull request before
the release:

- No caller hears an internal step, the name of a team or the same question twice.
- No answer that takes longer than 6 seconds comes without a remark or words of the voice
  before it.
- `test.wait` in the logs shows remarks for the long waits. See
  [monitoring](../../docs/runbooks/monitoring.md).
- A voice test in the console shows lines such as "Billing Desk is using get_invoice".
