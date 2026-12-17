# Validate CI delivery measurement

For #236 after renewed approval, from the repository root. Use the
[prepared locked environments](../../docs/development-setup.md)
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

- Compare a clean environment and an upgrade with observation unset,
  invalid and explicitly enabled in a fresh temporary directory. Compare
  command arguments, discovery, counts and status on success, failure,
  interruption and write error. Absent/invalid settings cause no new files,
  network requests, notices or actions. Imports are inert; only explicit
  local observation may write sanitized records.
- Replay the [Ubuntu example](research.md#measure-the-wait-separately)
  offline. Expect queue 1,347 s and execution 1,036 s. Two concurrent
  60 s jobs use two runner-minutes, not two minutes of elapsed latency.
  For ordered durations 1–30 s, median = 15.5 s and p95 = 29 s. At 29
  distinct runs show provisional, even with retries. Check interrupted
  attempts and runs cancelled with zero jobs. Expect history and known
  clocks, null unavailable values with reasons and no invented matches.
- Replay a synthetic week including a 416-run burst requiring over 1,000
  reads. Simulate a 1,000-request hourly quota and a competing consumer.
  Include duplicate pages, late retries, a missed schedule, expired,
  malformed and wrong-origin slices. Verify bounded requests, explicit
  gaps, recovery and exact [weekly parity](contracts/delivery.md#incremental-collection)
  with a complete reference read at the same cutoff.
- Replay all four [inventories](contracts/delivery.md#candidate-inventory)
  with distinct fixture blobs in both landing orders. Verify a retry spanning
  a change keeps its original mapping. An unknown or unverified blob must
  retain clocks but cannot establish coverage, parity or a 30-run baseline.
  Never promote a fixture or branch digest. Compare CLI and weekly replay.
- Exercise the offline receipt contract for each revision against its expected jobs
  on drafts, ready PRs, groups, main and validated dispatch. Remove each
  mandatory result or receipt in turn, change the SHA, replay
  a draft or prior attempt, skip an audit or cancel a job: each must block
  with a job and reason. Break the observer: the original outcome stays.
- After #253 the four core legs need no Windows receipt. Before #253
  remove native Windows and expect failure. In both cases try to fill
  each missing leg with a same-SHA nightly or manual Windows success:
  no substitution. A separate Windows failure cannot fail a candidate.
  Swap native Windows and history between equal-size sets; reject both.
- With #235, leave all other applicable legs green and fail or omit
  candidate history. Even a green manual all-ref report cannot rescue it.
  Verify exactly one history execution and receipt on a successful draft.
  For a docs-only prediction, retain its time and any failure in both
  views. Missing history means incomplete coverage, not savings. Before
  integration, history is not applicable.
- Check #238 joins against Ubuntu PR and scheduled Windows endpoints
  separately. Mismatch job, event, platform, attempt or checkout; omit
  or duplicate the profile. Ordinary phase totals, costs and candidate
  results must not change. Never infer profile cache kind from a uv hit.
- Replay draft → ready → draft → ready on one head, then a new revision.
  Each ready event starts distinct full validation even with the controller
  disabled in the model. Supply two metadata snapshots to the offline
  [controller decision](contracts/delivery.md#pr-cancellation); expect
  only the proven older ID, never a network request.
- Expect no writes for stale or duplicate notifications after completion,
  tied timestamps, incomplete timelines, mismatched workflow IDs, other
  PRs, reruns, three overlapping main pushes, rebuilt groups or dispatch.
  Change the head, latest transition, attempt or target completion on the
  final read; simulate API errors. Protect queued and running ready work
  even when older events arrive last. Never cancel live runs in tests.
- Assert #236 introduces no workflow changes, write permissions or live
  controller. Test the proposed trust constraints on fixtures only.
  Delay each independent required result: `Project checks`
  evaluates only its candidate jobs and the report waits for the last applicable signal
  (including SDD for PR/group, not main).
- Check each [impact rule](contracts/delivery.md#draft-prediction), rename,
  dependency and unknown fallback. Inject an omitted failure alongside a
  selected one. See both actual failures and the missed one, never green
  from selection. Repeat without browser profile data: same gate and costs.

## Pre-merge evidence after approval

From a trusted checkout with read access to Actions, contents and checks,
choose retained UTC windows. For example, the following illustrates the
CLI, not a claim that December history already contains instrumentation:

```sh
python3 code/tools/scripts/ci_delivery.py --from 2026-12-15T00:00:00Z --until 2026-12-16T00:00:00Z
python3 code/tools/scripts/ci_delivery.py --from 2026-12-15T00:00:00Z --until 2026-12-16T00:00:00Z --run 49665112582 --format json
python3 code/tools/scripts/ci_delivery.py --from "$FROM" --until "$UNTIL" --windows
```

For the last command choose `FROM` and `UNTIL` after `4d5b5a9`. Check
separate nightly/manual reports without triggering a run. Reconcile available
organic history against provider records and record landed commit, workflow
path, blob and events for each mapping. Verify the named dependencies and
required commands against the landed workflow, not the proposed diff.
Check section order, denominators and exclusions against [the model](data-model.md).
For one recent completed run, time a maintainer locating the queue,
phases and outcome (≤2 minutes). Record unavailable detail honestly.
Measure real local observer work on existing invocations, including setup,
collection, serialization, output and cleanup on success and failure.
Record elapsed overhead by job and sample, not an average or a guessed
CI delta; reject any job at or above 10 s. Require regression results and
the existing full hosted suite on the exact tools candidate, unchanged
Ubuntu checks, scans and all applicable independent results. Record run IDs,
revision, exclusions and gaps in [the ledger](gates.md). Do not substitute
fixture counts or separate Windows runs for hosted candidate evidence.

## Dedicated integration evidence

After #236 lands, repeat the relevant cases against the actual integrations
in the [register](plan.md#integration-register). W1 verifies live notice
round-trip and the complete wired overhead; W2 verifies bounded reporting;
W3 verifies real ready transitions and receipts; W4 tests the isolated
controller without cancelling live runs; W5 compares emitted selections
to full draft results. Each PR records its own evidence before merge.
Absent wiring is expected in #236, not a pass for any of these checks.

## Post-integration verification under #232

CI maintainers verify actual weekly execution against on-demand output
for the same history and cutoff before considering #241. Use only
organic runs. Record sample sizes and comparable workflow,
platform and cache cohorts for each event class. Repeat around confirmed
checkpoint adoption, comparing starts, runner demand, cancelled share,
median/p95, coverage and first failure. Do not declare a baseline below
30 comparable runs per event class or missing evidence a pass. All three
checks (schedule, real cohorts, rollout comparison) precede any #241
decision. Keep full validation on any discrepancy and follow the
[rollback policy](plan.md#4-acceptance-and-rollout).
