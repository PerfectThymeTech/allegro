# Quickstart: check the pause after the first sentence

## Automated

From the repository root, after `ci.py prepare`:

```bash
uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_early_answer.py
uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_turn_timing.py tests/unit/test_observability.py tests/unit/test_conversation.py
```

Expected: all pass. The test with a late or missing confirmation fails without the change (SC-001),
and the one with a breath inside the first sentence logs the longer silence (SC-005).

## In `int`, after the merge and the next deployment

1. Start a recorded run with the same cases as run 23 (@marvinbuss).
2. Read the early answers of that run, limited to its time:

   ```kusto
   ContainerAppConsoleLogs_CL
   | where Log_s has "test.turn"
   | extend entry = parse_json(Log_s)
   | where tostring(entry["event"]) == "test.turn" and tostring(entry["early"]) == "true"
   | where isnotnull(todouble(entry["pause_seconds"]))
   | summarize n = count(), p50_pause = percentile(todouble(entry["pause_seconds"]), 50),
       p90_pause = percentile(todouble(entry["pause_seconds"]), 90),
       p90_rest_wait = percentile(todouble(entry["rest_wait_seconds"]), 90)
   ```

3. Expected: `p90_pause` is at most 0.6 (SC-002). Half of the answers are heard within 3.8 seconds
   with a handover and 3.4 without (SC-003, the query in the
   [monitoring runbook](../../docs/runbooks/monitoring.md)).
4. Listen to a few recorded calls: the first sentence ends normally, and every sentence comes once.
   Compare the silence before the rest with `pause_seconds` in at least three of them, because the
   log recognizes the rest only by its words.
5. If a target is missed, the change stays. Open a new bug issue with these figures (Q3) and use
   [the table](contracts/turn-log-fields.md#how-to-read-a-long-pause) to name the cause.
