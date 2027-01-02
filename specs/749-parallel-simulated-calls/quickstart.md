# Quickstart: verify two calls at the same time

Run the commands from the repository root in the prepared
[development environment](../../docs/development-setup.md). They run offline with stand-ins.

1. Two calls of a run, and everything that must stay as it is for one:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_voice_calls.py tests/integration/test_evaluation_runs.py tests/integration/test_quality_runs.py
   ```

2. The choice, the result and the comparison:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_quality_state.py tests/unit/test_quality_comparison.py
   ```

3. The identities and the load line:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/contract/test_caller_voice_endpoint.py tests/unit/test_load.py tests/unit/test_observability.py
   ```

4. The checks:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
   ```

## In `int`, after both apps are updated

1. On **Quality**, start the 20 callers with **Calls at the same time** 1, and note when the run ends.
   Nothing else should test at that time.
2. Start the same run with 2. Meanwhile, open a test conversation in the Lab: it must start.
3. Compare the duration of both runs, and the times to an answer in both results. Each result names
   its number.
4. Search the log for `runtime.load` in the time of each run. With 1 there are two conversations during
   the calls, with 2 there are four, and five with the one in the Lab.
5. Compare `processor_percent`, `memory_mib` and `longest_delay_seconds`. If `processor_limit_known` is
   false, 100 is one whole processor.

The fields are in the [contract](contracts/load-line.md).
