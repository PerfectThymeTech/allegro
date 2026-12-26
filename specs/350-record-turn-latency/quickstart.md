# Quickstart: check the latency of turns

Run from the repository root. Everything is local with simulated services. The
new tests give turns fixed durations and don't measure time.

## Focused tests

```text
uv run --directory code/backend --locked pytest tests/unit/test_latency.py tests/unit/test_record_model.py tests/unit/test_turn_timing.py tests/unit/test_record_writer.py tests/unit/test_record_aggregates.py -q
uv run --directory code/backend --locked pytest tests/contract/test_record_schema.py tests/contract/test_record_reads.py tests/contract/test_record_aggregates.py -q
uv run --directory code/management --locked pytest tests/contract/test_record_client.py -q
```

| Case | Expected |
| --- | --- |
| Exact percentiles against the histogram, 100 to 60,000 ms | At most 10 percent off |
| 90 s wait | Counts as 60,000 |
| A short and a long conversation together | Percentiles over all turns, not the average of two values |
| Conversation with text only | `audible` is null, `reply` has values |
| Interrupted, failed and estimated turns | Only the estimated one counts, and `estimated` is 1 |
| Record from before the change | Same stored form after reading and writing; both values null |
| Largest possible record with timing | At most 32 KiB |
| Full record from before the change | Still readable; no timing added |
| Repeated write of the same change | Turns count once |
| Other version of the steps | Refused, not added up |
| Lost client after an answered voice turn | The turn is in the record |
| Request without the header | Same fields as in 1.0.0 |
| Console with an older runtime | Reads the record without `latency` |

## Inactivity before merge

- With recording absent, off or misconfigured, a completed text or voice turn
  causes no store call, and reads answer `503` as today.
- No checked-in file in `code/infra/environments/` switches recording on.
- The number of record writes in the existing writer tests doesn't change.

## Reading a full week

```text
uv run --directory code/backend --locked pytest tests/load/test_record_capacity.py -k seven_day -s
```

Expected: the existing limits still hold with timing in all 16,800 records.

## Full checks

```text
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
```
