# Quickstart: verify that a caller who asks for a moment gets it

Run steps 1 and 2 from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). They run offline with synthetic
data.

1. The regression. Before the fix, the three cases of
   `test_a_caller_who_asks_for_a_moment_gets_60_seconds` fail with `condition_not_reached`, because
   the question comes at the idle limit of 30 seconds:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_caller_asks_moment.py
   ```

2. The turn, the phrases, the goodbyes and the forgotten words:

   ```bash
   uv run --no-sync python -m pytest -q tests/unit/test_idle_question.py tests/integration/test_voice_session_end.py tests/integration/test_content_privacy.py
   ```

3. The repository check and the docs check, from the repository root:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
   ```

After the deployment to `int`, the recorded caller "E2E 16 Needs a moment" shows the same: the
question comes after 60 seconds at the earliest, also when the voice stays quiet. If it comes,
`test.idle.question` has `moment: true`.
