# Quickstart: verify the result of the caller's side

Run steps 1 and 2 from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). They run offline with
synthetic data.

1. The regression. Before the fix, both cases fail, because the event says `failure` with
   the reason `failed`:

   ```bash
   uv run --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py -k gone_before_ended
   ```

2. All tests of the caller's side:

   ```bash
   uv run --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py
   ```

3. The repository check, from the repository root:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

After the next deployment to `int`, make one simulated voice call. Its event
`evaluation.caller_voice` should be `success` with the reason `stopped`.
