# Quickstart: check calls in a run

Everything runs locally with in-memory containers and a stand-in for the runtime and its voice model.
No Azure access is needed.

```bash
cd code/management
uv run --locked pytest tests/integration/test_quality_runs.py tests/integration/test_evaluation_runs.py \
  tests/integration/test_voice_calls.py tests/integration/test_caller_tries.py \
  tests/integration/test_caller_runs.py tests/integration/test_judging.py \
  tests/integration/test_quality_gate.py tests/unit/test_run_summary.py \
  tests/unit/test_quality_state.py tests/unit/test_voice_conversation.py \
  tests/browser/test_quality.py tests/browser/test_callers.py
cd ../..
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| Two voice callers and two text conversations: both texts start first, then two calls that don't overlap | FR-001, FR-005, SC-001 |
| A text conversation that was put back starts before the first call | FR-005 |
| With three text conversations ending at different times, the call gets its two places, and all three are free afterwards | FR-006, SC-004, SC-005 |
| A try holds places: the call waits, then starts | FR-006, FR-007 |
| **Cancel run** ends a speaking call within two seconds, also while it connects, with a slow storage, and from another instance with a storage that answers | FR-008, SC-003 |
| A cancel that fails or is given up after 10 seconds ends the call as an error, and the run goes on | FR-008, FR-009 |
| A cancel between two calls: the next one doesn't begin | FR-008 |
| A person who may not read the run can't end its call | FR-008 |
| A lost connection, an unexpected error and a restart fail only this call. The next one is made | FR-009 |
| 20 calls start, 21 don't, and the page says how many to switch off. No copy of the draft is made then | FR-004 |
| Only voice callers: a run starts | FR-003 |
| A call that misses a threshold fails the gate | FR-010, SC-002 |
| A judge that reads the trace is "Not applicable" for a call and doesn't count | FR-010 |
| The question before the start names exactly the voice callers whose calls get no verdict because of the trace | FR-002 |
| A call on a draft uses the copy, its actions and another voice for the caller | FR-001 |
| A run stored before has the same verdict and no mark | FR-012, SC-006 |
| Known test text of a call is in no log, trace or audit record | FR-014, SC-007 |
| One journey with the keyboard in both themes and at 320 px: the question with calls and minutes, a failed call with "Voice", its transcript with times | FR-002, FR-011, FR-016 |
| **Run all callers** makes no call and says that voice callers are left out | FR-001 |

## Undo

Cancel a run that has calls or let it end. Then deploy the management image from before. Runs with calls
stay stored, but that image can't read them, as described under *Recovery* in the [plan](plan.md).
