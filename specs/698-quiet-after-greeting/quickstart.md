# Quickstart: verify that the voice waits after the greeting

Run steps 1 to 4 from the repository root in the prepared
[development environment](../../docs/development-setup.md). They run offline with synthetic
data.

1. The greeting. Before the fix, it goes to the voice without the request to read it exactly
   and to listen:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_voice_endpoint.py -k "greets_after_ready or greeting_says_once or own_words_are_said"
   uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_live_composition.py
   ```

2. The rule for silence. Before the fix, it covers only the time after a question:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_default_voice_rules.py tests/unit/test_default_prompts.py
   uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_modality_defaults.py
   ```

3. What must stay: the question after a long silence, patience, waits and goodbyes:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_idle_question.py tests/integration/test_voice_wait_feedback.py tests/integration/test_voice_session_end.py
   ```

4. The repository check:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

5. After the deployment to `int`, a maintainer checks SC-004 with GPT-Live 1.1:

   - Choose *Restore default* for the voice instructions and publish.
   - Make 20 calls and stay silent after the greeting. Then run the usual 20 callers.
   - The greeting is heard in all 40 calls, in the words that the Welcome agent wrote.
   - The voice says nothing that nobody gave it.
   - "Are you still there?" comes after about 30 seconds of silence.
   - Write the result into the issue, also when it fails.
