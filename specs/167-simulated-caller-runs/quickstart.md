# Quickstart: check a run with callers

Everything runs locally with in-memory containers and stand-ins for the models and the runtime. No Azure
access is needed.

```bash
cd code/management
uv run --locked pytest tests/unit/test_run_summary.py tests/unit/test_callers_state.py \
  tests/integration/test_caller_runs.py tests/integration/test_evaluation_runs.py \
  tests/integration/test_judging.py tests/integration/test_caller_tries.py \
  tests/integration/test_live_composition.py tests/browser/test_callers.py
cd ../..
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| The table of cases gives the right counts, rates and verdict, also with errors, missing scores and mixed items | FR-009 to FR-013, FR-016, SC-002 |
| All text callers run with the chosen number, voice callers don't, and a run with cases and callers works | FR-001, FR-003, FR-005 |
| 200 conversations start, 201 don't, and a changed total is refused | FR-002, SC-005 |
| A second run with callers is refused while one is open | FR-004 |
| After a cancel the finished conversation keeps its results, the running one ends after its turn, and the waiting one never starts | FR-007, SC-004 |
| After a restart or a new live version nothing is repeated, and the run has no wrong verdict | FR-005, FR-015 |
| Judges get the summary and the success criteria, but no message without an answer | FR-008 |
| Stored dataset runs keep their exact form | FR-003 |
| Testers read, others are refused | FR-018, SC-006 |
| Known test text is in no log, trace or audit record | FR-020, SC-007 |
| Without the setting there is no card and no service | FR-021 |
| One journey with the keyboard in both themes: start, follow, cancel, start again, read the result, open a failed conversation, read as a tester | FR-006, FR-014, FR-017, FR-022, SC-001, SC-003 |

In Management, a run and its scoring work in the background, outside any request, and create no trace spans.
The check for known text there covers the logs and the audit records. The caller runtime writes a span for each
request, so its checks cover its spans too.

## Undo

Remove `CALLER_EVALUATION_STORAGE` and restore the reviewed fingerprint. Stored runs stay, unused.
