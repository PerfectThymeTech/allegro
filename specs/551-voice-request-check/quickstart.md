# Quickstart: verify that every voice request with words reaches an agent

Run steps 1 to 3 from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). They run offline with
synthetic data.

1. The regression. Before the fix, the vague request fails with
   `assert [None] == [True]`, because the only model call is the check. The request
   without words passes before and after:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_conversation.py -k unless_it_has_no_words
   ```

2. The history that the agent gets:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_voice_delegation_context.py
   ```

3. All tests of the changed parts:

   ```bash
   uv run --no-sync python -m pytest -q tests/unit/test_conversation.py tests/integration tests/contract/test_voice_endpoint.py tests/load
   ```

4. The repository check, from the repository root:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

5. In the Test Lab, after the deployment to `int` and before a release: start a voice
   call and say "I have a problem with an invoice". Routing asks back, answers or hands
   over. Answer its question; it understands the reply. In the
   [logs](../../docs/runbooks/monitoring.md), `test.delegation` says `ready` for both
   requests (SC-003).
