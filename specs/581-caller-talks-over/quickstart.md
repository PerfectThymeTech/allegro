# Quickstart: verify that simulated callers don't talk over the agent

Run steps 1 to 4 from the repository root in the prepared
[development environment](../../docs/development-setup.md). They run offline with
synthetic data.

1. The regression. Before the fix, the caller speaks over the second part of the answer:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_voice_conversation.py -k goes_on_first
   ```

2. The caller's side of the runtime: `drop`, and words to read exactly:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py tests/unit/test_caller_voice.py
   ```

3. The judge with listening sounds:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_turn_taking.py
   ```

4. The repository check:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

5. After the deployment to `int`, a person starts 20 voice calls with the callers of run
   20, with **Record the calls** switched on. They check all 20 calls, including those that
   passed (SC-004):

   - No patient caller starts over an answer. The times in the transcript show it; where they
     don't decide it, the person listens to the recording. A passed call isn't enough: the
     judge passes a call in which the agent stops quickly when the caller starts over it.
   - No caller says something about checking or waiting that isn't in its words.
   - What each caller says fits its description. No line sounds like the service, for example
     "Sure, I'm happy to help".
