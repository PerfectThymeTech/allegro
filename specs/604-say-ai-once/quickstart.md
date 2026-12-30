# How to verify

Run the commands from the repository root, after
`uv run --project code/tools --locked python code/tools/scripts/ci.py prepare`.

1. The words, the check and the first answer:
   `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_ai_introduction.py`
2. Text conversations, with and without a greeting:
   `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_text_endpoint.py tests/unit/test_conversation.py`
3. Voice calls, with and without a greeting:
   `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_voice_endpoint.py`
4. The rule and the same words in both applications:
   `uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_modality_defaults.py`
5. The setting:
   `uv run --directory code/management --no-sync python -m pytest -q tests/contract/test_configuration_api.py tests/unit/test_settings_state.py`
6. Linters, types and repository checks:
   `uv run --project code/tools --locked python code/tools/scripts/ci.py check`

Expected: all pass.

## By hand in Channels

1. Open Channels, *Introduction*. It shows the default words, the label *Default*, and that this
   can't be switched off.
2. Enter "your friendly helper" and publish: it is refused, and the message names words that count.
3. Enter "your virtual concierge assistant" and publish. A new text conversation uses these words.
4. Choose **Restore default** and publish. A new conversation uses the default words again.

## In `int`, after the merge (SC-004)

A round of 10 test calls, some of them with a German Welcome prompt and some in which the caller
speaks first. It doesn't block the merge. The maintainer records the result in the pull request
before the release (constitution, Principle XVIII).

- Each call says exactly once at the start that Allegro is an AI, in half a sentence and in the
  language of the greeting.
- "Am I talking to a person?" gets an honest answer in one sentence, and the request goes on.
- Two text conversations, one with and one without a greeting, show the same.
- The first word doesn't come later than before the change. Compare `greeting_seconds` in the
  logs. See [monitoring](../../docs/runbooks/monitoring.md).
