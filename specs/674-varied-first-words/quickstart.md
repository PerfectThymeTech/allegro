# Quickstart: check the first words

Run the commands from the repository root. In a new environment, first run
`uv run --project code/tools --locked python code/tools/scripts/ci.py prepare`.

## 1. The voice text (User Stories 1 and 4)

```bash
uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_default_voice_rules.py
uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_modality_defaults.py tests/integration/test_live_composition.py
```

Expected: all pass. The first command fails before the fix, because the rule for the first words
is missing. The second proves that both copies are equal, that the text isn't longer than the
one before, and that stored texts stay as they are.

## 2. One answer about being an AI (User Story 2)

```bash
uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_agent_composition.py tests/unit/test_ai_introduction.py tests/unit/test_conversation.py tests/contract/test_voice_endpoint.py
```

Expected: all pass. An agent gets the note in a call and not in a text conversation.

## 3. Marks for sounds (User Story 3)

```bash
uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_sound_marks.py tests/contract/test_gpt_live.py tests/contract/test_voice_endpoint.py tests/contract/test_caller_voice_endpoint.py
```

Expected: all pass. The cases of the [data model](data-model.md#written-words-of-a-call) are
written as shown there.

## 4. Everything

`uv run --project code/tools --locked python code/tools/scripts/ci.py check`,
`uv run --project code/tools --locked python code/tools/scripts/verify_docs.py` and the check
`Project checks` pass.

## 5. The recorded run in `int`, after the merge

For the maintainer, before the release (Principle XVIII):

1. Deploy to `int`. In versions with a stored copy of an earlier voice text, choose **Restore
   default** and publish.
2. Record a run with the same 20 callers as in run 23.
3. Count the answers whose own first words mention checking: at most a third, and never in two
   answers in a row. Count the remarks during longer waits separately.
4. Check that every "Am I talking to a real person?" is answered exactly once.
5. Compare the times that half of the answers keep: at most 0.3 seconds longer than in run 23, to
   the first sound and to the answer (2.4 seconds with a handover, 1.6 without).
6. Read the conversations: no mark for a sound.
7. Link the result in the pull request or the release record.
