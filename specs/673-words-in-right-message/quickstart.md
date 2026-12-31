# Quickstart: verify that words stand in the right message

Run steps 1 to 3 from the repository root in the prepared
[development environment](../../docs/development-setup.md). They run offline with made-up sound.

1. The regression. Before the fix, "Invoice thirty," stands in the message before:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_voice_conversation_words.py
   ```

2. The other cases and the existing voice calls:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_voice_conversation_words.py tests/unit/test_voice_conversation_phrases.py tests/unit/test_voice_conversation.py tests/unit/test_voice_conversation_pauses.py tests/unit/test_agent_sound.py tests/integration/test_voice_calls.py tests/integration/test_speech_judge.py tests/integration/test_caller_tries.py tests/contract/test_caller_audio.py tests/unit/test_caller_background.py tests/integration/test_evaluation_runs.py tests/integration/test_quality_runs.py
   ```

3. The repository check:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

4. After the merge and the next deployment to `int`, @marvinbuss starts a recorded run and notes the
   result in issue 673 (SC-002):

   - No message ends in the middle of a sentence, except after an interruption or where the voice is
     silent for a second or longer.
   - After each handover, the new agent's first words stand under its name.
   - No words that were heard are missing at the end of a message.
