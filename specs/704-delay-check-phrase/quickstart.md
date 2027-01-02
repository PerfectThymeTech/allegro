# Quickstart: verify the voice text

Run steps 1 to 4 from the repository root in the prepared
[development environment](../../docs/development-setup.md).

1. The regression. It fails before the change, because the new wording is missing:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_default_voice_rules.py
   ```

2. Equal copies, shipped texts, the limit and voice starts:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_modality_defaults.py tests/contract/test_gpt_live.py tests/unit/test_agent_composition.py tests/integration/test_live_composition.py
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

5. After the deployment to `int`, a maintainer checks SC-003: choose *Restore default* in
   Channels, publish, and run the usual 20 callers. At most a third of the answers announce a
   check. If an answer takes at least 3 seconds longer than the first remark, the caller hears the
   remark. Write the result into the issue.

   The part about the remark was already measured on 2 January; the results are in
   [issue 704](https://github.com/PerfectThymeTech/allegro/issues/704). It needs no repetition
   before the merge.
