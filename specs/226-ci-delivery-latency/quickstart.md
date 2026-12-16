# Validate CI delivery measurement

For the **future implementation**, from the repository root. The current
PR phase adds design documents only. Use the [prepared locked environments](../../docs/development-setup.md)
and the existing [test prerequisites](../../docs/testing.md). No benchmark
dispatch, deployment, live service or write credential is needed.

## Offline checks first

```sh
uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_ci_delivery.py code/tools/tests/test_ci_observe.py
uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_ci_policy.py code/tools/tests/test_static_checks.py
uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_ci_impact.py
python3 tooling/ci/check_action_pins.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
```

- Replay the [Ubuntu example](research.md#measure-the-wait-separately)
  offline. Expect queue 1,347 s and execution 1,036 s. Two concurrent
  60 s jobs use two runner-minutes, not two minutes of elapsed latency.
  For ordered durations 1–30 s, median = 15.5 s and p95 = 29 s. At 29
  distinct runs show provisional, even with retries. Check interrupted
  attempts, never-started jobs, duplicate pages and bad annotations.
- Exercise the actual aggregate step with fixture inputs. Require five
  successful application receipts. Remove Windows, change the SHA, replay
  a draft or prior attempt, skip an audit or cancel a job: each must block
  with a job and reason. Break the observer: the original outcome stays.
- Replay draft → ready → draft → ready on one head, then a new revision,
  unrelated PRs, three overlapping main pushes and rebuilt groups. Expect
  distinct ready validations, no eviction of non-PR work and no trigger
  loss. Test the existing manual path with fixtures only.
- Check each [impact rule](contracts/delivery.md#draft-prediction), rename,
  dependency and unknown fallback. Inject an omitted failure alongside a
  selected one. See both actual failures and the missed one, never green
  from selection. Repeat without browser profile data: same gate and costs.

## Read-only acceptance after approval

From a trusted checkout with read access to Actions, contents and checks,
choose retained UTC windows. For example, the following illustrates the
CLI, not a claim that December history already contains instrumentation:

```sh
python3 code/tools/scripts/ci_delivery.py --from 2026-12-15T00:00:00Z --until 2026-12-16T00:00:00Z
python3 code/tools/scripts/ci_delivery.py --from 2026-12-15T00:00:00Z --until 2026-12-16T00:00:00Z --run 49665112582 --format json
```

Compare the weekly summary against the same window and cutoff on demand.
Check section order, denominators and exclusions against [the model](data-model.md).
For one recent completed run, time a maintainer locating the queue,
phases and outcome (≤2 minutes). Compare both OS summaries to actual
step clocks and counts, including a failing run. Measure cumulative
observer wall time including output and cleanup on success and failure;
reject any job at or above 10 s. Verify that independent statuses remain
visible and the browser profile is never added twice.

Use only organic runs. Record sample sizes and comparable workflow,
platform and cache cohorts for each event class. Repeat around confirmed
checkpoint adoption, comparing starts, runner demand, cancelled share,
median/p95, coverage and first failure. Do not declare a baseline below
30 comparable runs or missing evidence a pass. Keep full validation on
any discrepancy and follow the [rollback policy](plan.md#delivery-sequence).
