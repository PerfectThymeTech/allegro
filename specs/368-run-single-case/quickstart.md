# Quickstart: run a single case

Needs the prepared environments of [development-setup.md](../../docs/development-setup.md). Models and
runtime are stand-ins, so no Azure access and no setting is needed.

## Tests

```bash
cd code/management
uv run --locked pytest -q tests/integration/test_single_runs.py tests/integration/test_quality_runs.py
uv run --locked pytest -q tests/integration/test_evaluation_runs.py tests/integration/test_caller_runs.py
uv run --locked pytest -q tests/integration/test_live_composition.py tests/integration/test_audit_privacy.py
uv run --locked pytest -q tests/unit/test_single_run_state.py tests/unit/test_datasets_state.py
uv run --locked pytest -q tests/browser/test_datasets.py tests/browser/test_quality.py
cd ../..
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| The answer of the Quality page is the same before and after a single run with the opposite result, on a draft and on the live version | FR-012, SC-002 |
| One item with this case; the draft's run uses the frozen copy, the other one the live version | FR-002 to FR-004 |
| Two starts at the same time: one runs, the other is refused. Another person and the Quality page can start | FR-005 |
| Another editor and a tester can't start, read or cancel, and learn nothing of a run on a draft | FR-013, FR-014, SC-004 |
| A newer dataset version, a changed draft and a new live version are refused, each with its own sentence | Edge cases, FR-002 |
| Passed, failed, no verdict, an error with **Retry**, and a missing score without an answer | FR-008, FR-009, FR-011, SC-003 |
| The last single result comes back with target and time, and says if the draft has changed since | FR-006 |
| A late answer for another case is never shown | FR-010 |
| Known text is in no log, trace or audit record | FR-015, SC-005 |
| The tests of the Quality page pass unchanged | FR-012 |

## The keyboard journey

`tests/browser/test_datasets.py` does this with the keyboard alone, in both themes, against the app of the test
host:

1. An editor opens a dataset and uses **Run this case** on a text case. The draft is chosen.
2. They start the run, close the dialog while it goes on, and the focus is back on the button.
3. They open it again and read "Failed" with the conversation and the results.
4. They run it again, get an error and use **Retry**.

## Undo

Revert the commits. Nothing is stored in any environment.
