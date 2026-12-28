# Quickstart: check what got worse in your draft

## Tests

From `code/management`:

```bash
uv run --locked pytest tests/unit/test_quality_comparison.py tests/unit/test_run_summary.py \
  tests/unit/test_quality_state.py tests/unit/test_single_run_state.py
uv run --locked pytest tests/integration/test_quality_runs.py tests/integration/test_single_runs.py \
  tests/integration/test_quality_gate.py
uv run --locked pytest tests/browser/test_quality.py tests/browser/test_datasets.py
```

From the root, before the last push:

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

## What to see in the test host

1. Open **Quality** with a draft and its finished run. There are no labels, and one sentence says to choose the
   live version and run all once.
2. Choose **Live R13**, run all and wait for the result. Nothing is compared there.
3. Choose **Draft R14**. New failures come first, each row has a label, and the live pass rate is at the top.
4. Open a failed case. The expected outcome and a link to its dataset are above the conversation. A simulated
   caller has a link to the caller.
5. Do the same with the keyboard, in the dark theme and at 320 px.

Without the evaluation setting the page stays as it is today. No environment has the setting.
