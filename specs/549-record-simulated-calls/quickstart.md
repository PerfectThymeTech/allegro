# Quickstart: check recorded calls

Everything runs locally with in-memory containers and a stand-in for the runtime and its voice model.
No Azure access is needed.

```bash
cd code/backend
uv run --locked pytest tests/unit/test_workload_identity.py tests/unit/test_recording_events.py \
  tests/unit/test_caller_voice.py tests/contract/test_permit_vector.py \
  tests/contract/test_caller_voice_endpoint.py tests/contract/test_status_endpoint.py \
  tests/integration/test_recording_failures.py
cd ../management
uv run --locked pytest tests/unit/test_evaluation_models.py tests/unit/test_callers_state.py \
  tests/unit/test_quality_state.py tests/contract/test_permit_vector.py \
  tests/contract/test_status_api.py tests/contract/test_recordings.py \
  tests/integration/test_caller_tries.py tests/integration/test_voice_calls.py \
  tests/integration/test_caller_runs.py tests/integration/test_live_composition.py \
  tests/integration/test_quality_runs.py tests/integration/test_evaluation_runs.py \
  tests/integration/test_recording_erasure.py tests/browser/test_callers.py \
  tests/browser/test_quality.py tests/browser/test_judges.py tests/browser/test_lab_recordings.py
cd ../..
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| A permit of the answering side with a claim is recorded once with both voices, for the starter as owner | FR-003 |
| The caller's side with a claim is refused | FR-003 |
| Without the choice, and for text, no permit has the claim and nothing is stored | FR-003, SC-002 |
| The choice isn't offered if recording is off, the status is late or old, or the runtime doesn't name the new field | FR-002 |
| The choice is off again for the next start | FR-001 |
| Recording ends between two calls of a run: the next call is made without the claim | FR-002, FR-006 |
| All places taken, or a recorder that breaks: same transcript, scores and verdict as without a recording | FR-006, SC-003 |
| One table with each row of *Playing and missing recordings* in the plan: exactly one sentence, or the player | FR-004, FR-005, SC-005 |
| A call that no judge failed opens from **Recorded calls** | FR-004 |
| A second editor plays the call, isn't offered deleting, and gets `404` from the route | FR-007, FR-008, SC-004 |
| Deleting while the run goes on: `409`, nothing is deleted, and later the deletion takes everything | FR-008 |
| Deleting that needs several requests says "deleted" only after `204` | FR-008 |
| Known test words and the starter's ID are in no log | FR-010 |
| One journey with the keyboard in both themes and at 320 px: choose, start, play, delete | FR-001, FR-004, FR-008, SC-001 |

## In `int`, after the review and with recording switched on

Record one call with made-up data. Play it, jump, delete it and open it again. Then do the same with a run of
two voice callers.

## Undo

Switch recording off. For older images see *Recovery* in the [plan](plan.md).
