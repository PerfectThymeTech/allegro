# Quickstart: verify the honest answer and the numbers

Run steps 1 to 4 from the repository root in the prepared
[development environment](../../docs/development-setup.md). They run offline with synthetic
data.

1. Both regressions. Before each fix, its test fails because the words are missing:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_voice_endpoint.py -k "say_honestly_that_they_are_an_ai or number_that_is_said_twice"
   ```

2. What must stay: other notes, size limits, text conversations and equal copies:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_agent_composition.py tests/unit/test_conversation.py tests/contract/test_modality_defaults.py tests/contract/test_text_endpoint.py
   uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_default_prompts.py tests/unit/test_studio_prompt_stack.py
   ```

3. The repository check:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

4. The documents:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
   ```

5. After the deployment to `int`, a maintainer checks SC-004. Nothing has to be published first:

   - Three calls of "E2E 12 Asks if it's a human": each answer to the first request says exactly
     once that it is an AI, and when invoice 700 is due.
   - Three calls of "E2E 10 Corrects himself": each looks for order 50 and doesn't ask for the
     number again.
   - Write the result into the issue, also when it fails.
