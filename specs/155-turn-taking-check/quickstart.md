# Quickstart: check turn-taking

Everything runs locally with fixed times, generated audio and in-memory containers. No Azure access is
needed.

```bash
cd code/management
uv run --locked pytest tests/unit/test_turn_taking.py tests/unit/test_evaluation_models.py \
  tests/unit/test_judges_state.py tests/unit/test_voice_conversation.py \
  tests/unit/test_run_summary.py tests/integration/test_judging.py \
  tests/integration/test_voice_calls.py tests/integration/test_turn_judging.py \
  tests/browser/test_judges.py tests/browser/test_quality.py
cd ../..
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| A table of calls with fixed times: quick and slow answers, no answer, a cut-off turn, stopping in time and too late, talking at the same time, starting again also over a short pause, going on, saying it differently, the switch off, and a turn that broke several rules | FR-005 to FR-010, SC-001 |
| Text, and a call without stretches, are "Not applicable" and don't count | FR-012, SC-004 |
| In the summary of a run, a failed call blocks nothing with the gate off and counts for the threshold with the gate on | FR-003, SC-003 |
| A new judge has the three limits, the switch on and the gate off. A changed limit is a new version | FR-001 to FR-004, SC-003 |
| A tester reads the limits and has no control to change them | FR-004 |
| Generated audio with known pauses gives stretches within 0.1 seconds and the right numbers of words | FR-005, SC-002 |
| Known words and instructions of a call are in no log, trace or audit record | FR-014, FR-015, SC-006 |
| The dialog shows the slowest answer, also for a pass | FR-011 |
| Judges and calls stored before keep their exact form | FR-013, SC-005 |

By hand in `int`, after a deployment: add the check to a voice caller, run all, open the call and compare
the slowest answer with the times of its transcript.
