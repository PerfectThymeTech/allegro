# Quickstart: Quality page

Needs the prepared environments of [development-setup.md](../../docs/development-setup.md). Models and
runtime are stand-ins, so no Azure access and no setting is needed.

## Tests

```bash
cd code/backend
uv run --locked pytest -q tests/unit/test_admission.py tests/unit/test_record_origin.py tests/contract/test_permit_vector.py tests/contract/test_text_endpoint.py
cd ../management
uv run --locked pytest -q tests/integration/test_quality_runs.py tests/unit/test_run_summary.py
uv run --locked pytest -q tests/integration/test_caller_runs.py tests/integration/test_evaluation_runs.py tests/integration/test_judging.py tests/integration/test_test_copies.py tests/integration/test_live_composition.py tests/unit/test_callers_state.py
uv run --locked pytest -q tests/browser/test_quality.py tests/browser/test_callers.py
cd ../..
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| A run on a draft with cases and callers, and the draft changes in between: every permit names the same copy | FR-002, FR-005, SC-002 |
| The copy is gone after a finish, a cancel, a stop, a restart and a failed first deletion | FR-005 |
| A ticket, a publish and Test Lab refuse a run's copy; after the end and after 24 hours nobody can read it | FR-005, SC-004 |
| Another editor and a tester get "not found" for the run on a draft, its results and conversations, the cancel, the list and trying a judge | FR-017, FR-019, SC-004 |
| A second run is refused in all combinations of the two pages, also when two start at once | FR-008 |
| 200 conversations start, 201 don't, and a changed total is refused | FR-003, FR-004 |
| A new live version stops a run on the live version and not one on a draft | FR-009 |
| Without an audit record nothing is stored and nothing starts | FR-007 |
| Known text is in no log, trace or audit record | FR-020, SC-006 |
| The tests of #457 pass unchanged after the move | Shared parts |

In Management, the run and scoring work in the background, outside a request, and create no trace spans.
The check for known text there covers logs and audit records. The caller runtime writes a span for each
request, so its checks cover runtime spans too.

## The keyboard journey

`tests/browser/test_quality.py` does this with the keyboard alone, in both themes, against the app of the
test host:

1. An editor with a draft opens **Quality** and chooses **Run all on Draft R14**. The dialog has the number
   and the time. They confirm.
2. The banner shows the progress, then "Draft R14 fails the gate".
3. They open the failed conversation, read the reason and close it. The focus is back on its entry.
4. The draft changes, and the banner says "Out of date".
5. A tester sees the live version without **Run all** and **Cancel run**.

## Undo

Revert the commits, or leave the evaluation setting unset: then the page says that it isn't set up here, and nothing starts. Copies
of runs expire within 24 hours.
