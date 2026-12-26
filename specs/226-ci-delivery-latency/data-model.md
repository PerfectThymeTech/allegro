# Delivery observations and metrics

All times are UTC instants; elapsed values use seconds before presentation.
Rebuild from bounded history windows or validated [temporary slices](contracts/delivery.md#incremental-collection)
with an explicit observation cutoff. No permanent store. Retention gaps
are reported, never interpolated.

Integrity: Each record has the key listed below. Repeated reads are deduplicated by provider ID, stored timings must match a fresh reduction, and invalid, conflicting or duplicate evidence becomes a visible gap or exclusion.

Transition: Each run keeps the job inventory of the workflow file it ran with, so earlier results stay valid when `ci.yml` changes. An unregistered file stays visible but outside baselines. There is no permanent store to migrate, and sanitized slices expire after 14 days.

## Identity and lifecycle

The constrained field groups in row order are `Run.candidate`,
`Attempt.number`, `Job.execution`, `Phase.observation`, `Signal.result`
and `Shadow.selection`. Each group includes its row's keys and invariants.

| Record | Key and fields | Invariants |
| --- | --- | --- |
| Run | Repository, workflow ID, run ID; creation, event/action, draft at event, PR number when applicable, source head, base, tested SHA, workflow content digest, latest conclusion | Draft and ready remain distinct even on the same SHA. PR head is not proof of the tested merge commit. Never infer historical draft state from the current PR. |
| Attempt | Run + positive attempt; conclusion and retry count | Retain earlier attempts for cost and first failure. The latest attempt decides the run outcome. A retry is not another baseline run. |
| Job | Attempt + numeric job ID; logical job, OS, created/start/end, result, cache state | Deduplicate actual executions by job ID including retained jobs on rerun. Preserve expected jobs that never materialized as not started, without invented timestamps. |
| Phase | Job + fixed phase ID + invocation ordinal; start/end or elapsed, result, passed/failed/skipped counts and coverage bucket | Step times are inclusive. Nested spans and optional profile details do not add to billed work. Count each test outcome once per invocation, not once per marker, setup or teardown. |
| Signal | Candidate + event occurrence + expected check and producer; conclusion, completion | Match an applicable result only to its own candidate. A signal is not a job-minute observation. |
| Shadow | Draft attempt + map version; selected buckets, fixed reason codes, actual and projected observations | Not a validation result. Missing input selects full; missing outcome is indeterminate, not agreement. |

Start with one row per run, even without attempts visible or jobs started.
Resolve the [candidate inventory](contracts/delivery.md#candidate-inventory)
by workflow path, landed blob and event, not observed job count. Apply
#253 (remove native Windows) and #235 (add candidate history) independently,
including on replay and slice recovery. A missing required leg is not a
smaller inventory. Keep applicable history fixed in `Shadow.selection`;
unknown membership or missing outcomes make comparison incomplete.

Use the [landed identity table](contracts/delivery.md#candidate-inventory)
on supplied offline history in #236 and on fresh reads only after W2
authorization. When #232 totals runner demand across
workflows, include separate Windows costs once, never in the Foundation denominator.

`Receipt` is future gate evidence, not a timing record. Its identity is the
Foundation event occurrence and candidate, attempt and required job/OS
as defined in the contract. #236 tests synthetic cases only; no signal,
profile, slice or notice can mint it. Offline `Shadow.selection` fixtures
do not count toward pilot coverage.

Queued → running → terminal (success, failure, cancellation, skipped,
timeout or other provider outcome). Cancellation can bypass either earlier
state. Preserve the raw **enumerated** outcome: timeout is a failure;
skips and unknowns are not passes. Unfinished work is shown separately.
Unavailable fields are null with a reason (not applicable, not started,
historical, interrupted, invalid or unavailable). Negative intervals,
conflicting identities and impossible counts are invalid, not zero.

## Cohorts and calculations

- Filter by run creation in `[from, until)`. Partition PR, group and main
  separately; break out draft/ready, OS, workflow content version, suite
  variant and known cache state for matched comparisons. Dispatches are
  diagnostic only. Use the workflow file blob at the tested revision, not
  run number or the workflow's stable numeric ID, for comparability.
  Unknown versions stay outside baselines and matched comparisons. Do not
  pool versions even when the required sets or counts happen to match.
- Keep `windows-validation.yml` in its own report by blob, platform and
  event. Show nightly and manual job costs and failures separately. Neither
  contributes to routine demand, cancellation share, sample sizes, coverage
  or signal latencies. Earlier Foundation Windows jobs remain in their
  original runs, including their costs and failures.
- For each job, queue = start − job creation; execution = end − start.
  Run creation to job creation is scheduling delay, not runner queue.
  Show distributions per logical job/phase, with observation count,
  contributing distinct runs and exclusions per metric. Median averages
  the central pair; p95 is sorted rank `ceil(0.95 × n)`, one-based.
  No observations → unavailable. Below 30 distinct comparable completed
  runs → provisional, even if there are many attempts or parallel jobs.
- Runner-minutes = sum of actual Foundation job execution intervals / 60,
  including parallel legs and all attempts once. Split by terminal run
  outcome. Show retried jobs, run counts and repeat minutes as overlapping
  breakdowns, not extra minutes. Never-started jobs consume zero; missing
  end times leave incomplete totals. Cancelled share = minutes of cancelled
  runs / observed minutes of all terminal runs, or unavailable for zero
  denominator. Do not mistake this for recoverable cost or invoiced minutes.
- Report time to `Project checks` separately. For last required result,
  take the latest applicable terminal result minus Foundation run creation.
  PR and group require Project, Harness, Dependency review and SDD; main
  requires the three Foundation results, not SDD. Keep any independently
  required scans applicable to that event. These are reporting joins,
  not new Project dependencies. Join external
  checks by expected app/workflow, source SHA, PR or group identity and
  corresponding event window, not name alone. Distinguish a PR source SHA
  from Foundation's tested SHA. Reject ambiguous same-head joins, older
  events, missing, skipped, cancelled or unfinished required results;
  list exclusions. Completed failures are signals, not successes. Exclude
  cancelled runs from latency. Never substitute the Project timestamp.
- First failure = earliest observed failing phase completion (job end if
  no phase detail, labelled coarse) minus run creation across attempts.
  No failure → not applicable. Compare observed full vs shadow using the
  [contract](contracts/delivery.md). A missing producer means no known
  prediction, not a full selection. Exclude indeterminate comparisons
  from estimates and match rates; show excluded counts and reasons.
- Before/after: record the adoption boundary, window lengths, sample sizes,
  run starts per day and per PR, runner-minutes/day, cancelled share,
  coverage, failures and all latency distributions by matched workload.
  Show progress toward **<15%** and **<30 min** median last signal without
  converting targets into new gates or confusing them with #223 benchmarks.
