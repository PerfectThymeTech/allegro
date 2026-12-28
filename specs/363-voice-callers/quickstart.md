# Quickstart: check a voice call

Everything runs locally with in-memory containers and stand-ins for both models and the runtime. No
Azure access is needed.

```bash
cd code/backend
uv run --locked pytest tests/unit/test_caller_voice.py tests/contract/test_caller_voice_endpoint.py \
  tests/contract/test_voice_endpoint.py tests/contract/test_permit_vector.py \
  tests/contract/test_route_inventory.py
cd ../management
uv run --locked pytest tests/unit/test_voice_conversation.py tests/integration/test_voice_calls.py \
  tests/integration/test_caller_tries.py tests/integration/test_live_composition.py \
  tests/contract/test_permit_vector.py tests/contract/test_caller_audio.py \
  tests/unit/test_callers_state.py tests/browser/test_callers.py
cd ../..
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| Each ending is stored once, closes both sides, and nothing follows | FR-007, SC-003 |
| **End call** cuts a speaking side within two seconds | FR-008, SC-002 |
| "None" gives no interruption, "Once" one, "Often" every second answer | FR-005, SC-004 |
| Every finished part has times, and an interruption is visible in them | FR-006, SC-005 |
| A long answer of Allegro doesn't end the call, and a time limit of either side shows as "Limit of minutes" | FR-007 |
| A full runtime, or one that refuses the second side, starts nothing and keeps no conversation | FR-002 |
| A call takes two of the three evaluation places, also next to a run, and gives both back | FR-002, SC-003 |
| A delegation event on the caller's side causes no request, tool call or change of agent | FR-004 |
| No recording is requested, also with active storage | FR-012, FR-013 |
| Permits work only on their own path | FR-004, FR-011 |
| Testers read and listen, but can't start or end; others are refused | FR-010, FR-011, SC-007 |
| Known test text and sound are in no log, trace or audit record | FR-015, SC-006 |
| One journey with the keyboard in both themes and at 320 px: start, follow, listen, end, read as a tester | FR-009, FR-017, SC-001 |

## Undo

Deploy the management image from before, or remove `CALLER_EVALUATION_STORAGE` and restore the reviewed
fingerprint. Stored calls stay. An older image can't read them, and its sweep logs a failure for a call
that hadn't ended.
