# Quickstart: check turn timing

Run from the repository root. Everything is local with simulated services.

## Focused tests

```text
uv run --directory code/backend --locked pytest tests/unit/test_turn_timing.py tests/integration/test_turn_timing.py -q
uv run --directory code/management --locked pytest tests/unit/test_backend_connection.py tests/unit/test_test_console.py tests/unit/test_turn_timing.py -q
```

| Case | Expected |
| --- | --- |
| Text turn with a handover and a tool call | One event between the last `text.delta` and `text.completed`; phases within 50 ms of the set delays |
| Refused handover | Result listed; the same agent stays |
| Delegated voice turn | Three main phases add up to `totalMs` |
| Wait remark, then answer | The remark isn't the first audio |
| Remark before a delegation | One delegated turn, no undelegated one |
| Undelegated turn | Event before the caller's next words, or at the end of the test |
| Late words of the same sentence during an undelegated answer | Still one turn |
| Caller speaks before the answer | `interrupted`, `totalMs` null, one event |
| Unknown end of sentence | `estimated`, counted from the delegation |
| Caller seems to stop after the delegation or the answer audio | "End of turn" is 0 and `estimated`; nothing is negative |
| Failed turn | No event; `test.turn` with `failed` |
| Long ids and many tool calls | At most 32 phases and 4096 bytes, `truncated` |
| Client that doesn't ask | Same messages as before |
| Planted words | In no timing event and no log entry |
| Invalid event in the console | Dropped, logged without values; the conversation continues |

## Inactivity before merge

- With the shell absent or `legacy`, text and voice tests send no `settings`.
  An invalid shell value is refused.
- Only the v2 registry sends `{"turnTiming": true}`.
- After switching from v2 back to `legacy`, new tests send no `settings`.
- No file in `code/infra/environments/` selects `management_shell = "v2"`.
- The existing endpoint and relay tests pass without changed expectations.

## Added time

```text
uv run --directory code/backend --locked pytest tests/load/test_record_capacity.py -k turn_timing -s
```

Expected: the added p95 is at most 3 ms per turn and 0.1 ms per frame.

## Full checks

```text
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
```
