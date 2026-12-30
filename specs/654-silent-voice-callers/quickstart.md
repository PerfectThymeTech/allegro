# Quickstart: verify that simulated voice callers speak

Run steps 1 to 4 from the repository root in the prepared
[development environment](../../docs/development-setup.md). They run offline with
synthetic data.

1. The regression. Before the fix, no sound comes, because the voice only got guidance:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py -k only_speaks_when_asked
   ```

2. The caller's side of the runtime, with voices that start late, stay silent once, and stay
   silent always:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py tests/unit/test_caller_voice.py tests/unit/test_connection_contract.py tests/unit/test_observability.py
   ```

3. The console: the reason, the silent goodbye and the sentence on the page:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_voice_conversation.py tests/unit/test_callers_state.py
   ```

4. The repository check:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

5. After the deployment to `int`, a person starts the 20 callers of run 22 (SC-005):

   - Every caller is heard, and no call ends because its caller was silent.
   - No caller adds an introduction, answers its own words or says them twice.
   - In the log, `evaluation.caller_voice` shows `second_attempts`, `silent_turns` and
     `longest_start_seconds` for each call. If the longest start is often close to 4
     seconds or above, the time has to be corrected.
