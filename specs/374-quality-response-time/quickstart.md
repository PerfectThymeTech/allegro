# Quickstart: see how fast your draft answers

## Tests

From `code/management`:

```bash
uv run --locked pytest tests/unit/test_run_figures.py tests/unit/test_evaluation_models.py \
  tests/integration/test_judging.py
uv run --locked pytest tests/integration/test_quality_runs.py
uv run --locked pytest tests/unit/test_quality_state.py tests/browser/test_quality.py
```

From the root, `check` after each task and `quick` once before the last push:

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py quick
```

## What to see on the page

1. Open **Quality** with a draft whose run has calls. **Response time** follows the pass rate, with the
   difference to the live version in words.
2. Move the pointer or the focus to the button beside **Response time**. It explains the number.
3. With at least two finished runs, both numbers have a small line. A screen reader reads its first, last,
   lowest and highest value.
4. Choose the live version. There is no difference, and the lines have no runs on drafts.
5. Do the same with the keyboard, in the dark theme and at 320 px.

Runs that finished before this feature say "Not measured" and are in no line. Without the evaluation
setting the page stays as it is.
