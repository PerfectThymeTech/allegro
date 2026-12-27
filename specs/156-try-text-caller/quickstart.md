# Quickstart: check a try

Everything runs locally with in-memory containers and stand-ins for the model and the runtime. No Azure
access is needed.

```bash
cd code/backend
uv run --locked pytest tests/unit/test_caller_turn.py tests/contract/test_caller_turn_endpoint.py \
  tests/contract/test_judge_endpoint.py tests/contract/test_judge_vector.py \
  tests/contract/test_permit_vector.py tests/contract/test_route_inventory.py \
  tests/integration/test_record_origins.py
cd ../management
uv run --locked pytest tests/integration/test_caller_tries.py tests/integration/test_evaluation_runs.py \
  tests/integration/test_judging.py tests/integration/test_live_composition.py \
  tests/contract/test_judge_vector.py tests/contract/test_permit_vector.py \
  tests/unit/test_callers_state.py tests/browser/test_callers.py
cd ../..
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| Each ending is stored once, also when two happen together | FR-007 to FR-010, SC-004 |
| A slow answer is cut within two seconds after **End conversation**, and its text isn't stored | FR-009, SC-002 |
| The limits hold although the caller always goes on, and a goal reached after the last turn wins | FR-008, SC-003 |
| No free place and a full runtime give the same refusal, nothing waits, and the conversation before stays the last one | FR-004, FR-013 |
| Two starts at once give one conversation, which both see | FR-003 |
| After a restart the try is an Error, and nothing was sent again | FR-010 |
| Orders in an agent's answer stay inside the data, and a broken answer ends the conversation | FR-006, FR-018 |
| The model request has no success criteria | FR-007 |
| Testers read, others are refused | FR-014, SC-006 |
| Known test text is in no log, trace or audit record | FR-017, SC-005 |
| Without the setting there is no panel, task or permit | FR-019 |
| One journey with the keyboard in both themes: start, follow, reload while it runs, end, read as a tester | FR-011, FR-012, FR-013, FR-020, SC-001 |

## Undo

Remove `CALLER_EVALUATION_STORAGE` and restore the reviewed fingerprint. Stored tries stay, unused.
