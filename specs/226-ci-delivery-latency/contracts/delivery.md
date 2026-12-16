# Foundation delivery contract v1

Proposed interfaces, not installed commands. See the [metric definitions](../data-model.md).

## Maintainer reader

`python3 code/tools/scripts/ci_delivery.py --from <UTC> --until <UTC> [--run <id>] [--format markdown|json]`

Use inclusive/exclusive ISO timestamps, at most seven days per request,
and a positive run ID for drill-down. Default Markdown goes to stdout.
The weekly schedule uses the previous complete UTC week, writes the same
tables to the job summary, and starts no Foundation runs. Page large
detail tables into bounded sections with explicit omitted counts and
on-demand run IDs. Never silently truncate the population.

1. PR, queue and main tables: queue vs execution, last required signal,
   Project latency, median/p95, denominators, outcomes, retries, minutes
   and cancelled share. Show provisional or incomplete data prominently.
2. Per-job phases, counts and cache state; link to the known run by numeric
   ID. A run summary shows available local durations, outcome and counts;
   provider completion and later independent results come from the reader.
3. Draft comparisons by run and aggregate: coverage, observed vs projected
   minutes and first failure, misses and indeterminate cases. JSON carries
   the same typed rows, schema version and cutoff.

Use only this repository's GitHub REST API via an existing read-only
credential. List `ci.yml` runs by creation, split saturated time windows
at the 1,000-result boundary, paginate at 100, deduplicate IDs, get jobs
for each attempt, and retrieve only necessary check metadata and
annotations. Cache lookups within a report. Fixed host and paths, bounded
pages and response sizes, finite request deadlines, respect rate-limit
remaining and reset. Do not follow arbitrary links or print API bodies.
Exit 0 for valid reports including small samples, 2 for bad arguments,
1 with a sanitized diagnostic and explicit partial coverage on inaccessible
history, truncation or rate exhaustion. No validation job depends on it.

## Optional producer data

`delivery-v1` notice: one compact, single-line, size-bounded JSON object
per job, with positive `run`, `attempt`, allowlisted `job`, `os`, `event`,
`action`, `draft` boolean where known, `head`, `base`, `tested` full hex
SHAs where applicable, `cache`, `phases` and optional `shadow`. Bind to
the provider job via its check-run ID. Each phase supplies a fixed ID,
ordinal, nonnegative integer elapsed milliseconds, enumerated outcome and
optional integer test counts by disjoint bucket. Use the existing step
clock for timing if no subphase is available. Cache: hit or miss (no
successful restore) for setup-uv, partial only on explicit evidence,
unknown on missing output and not-applicable if disabled.

Reject multiple matching notices, unknown versions or fields, duplicate
keys, invalid types, unbounded arrays, control characters, mismatched IDs
and non-finite numbers. Treat every annotation as untrusted, even from a
successful job. Emit only validated identifiers and fixed labels. Never
persist paths, test names, fixture payloads, commands, environment values,
URLs from input, logs or raw test reports. Reject invalid detail without
losing provider facts or changing command status. If a runner never
starts or cleanup is interrupted, reconstruct available history and flag
the absent summary and fields.

**#238/#242 handoff.** Reserve a separate browser-profile summary section
and optional drill-down by repository/run/attempt/native OS/tested SHA,
with durations in milliseconds and explicit cache state. #223 owns its
machine-readable profile and default-retention artifacts. Agree actual
producer version and attachment name with that owner before any wiring.
Missing, incompatible or duplicate profiles leave the ordinary management
phase intact. Do not import individual test details or add nested times,
upload compiler diagnostics, create another test job or change `Project checks`.

## Draft prediction

Use an event-pinned, complete base-to-head PR diff (merge base to head),
including deletions and both rename paths. Validate the PR snapshot before
and after pagination; changed head/base, truncation, missing rename side,
empty, unsafe or inaccessible input → full. Evaluate all paths; any
fallback beats a positive match. Persist reason **codes**, not filenames.

| Single area, after exclusions | Proposed application coverage |
| --- | --- |
| `code/backend/src/`, backend tests | quick including contracts, journey, images |
| `code/management/management_app/`, assets, management tests including browser fixtures | quick including contracts, browser, journey, images |
| `code/e2e/tests/` | journey |
| `code/infra/terraform/`, `code/infra/environments/`, identity tests | Terraform including identity checks |
| Application Dockerfiles alone | images including build, smoke and scans |
| `docs/` Markdown alone | documentation links and Mermaid |

Everything else defaults to full. In particular, unknown, shared (including
`code/contracts/`, common fixtures or tools), mixed areas, manifests,
locks, dependency sources, workflow, configuration and control-plane
inputs always force full. Within eligible roots restrict matches to
recognized source, test and asset types. Quick means the `ci.py quick`
unit/contract set, **not** a second invocation. Browser means the complete
owned-host browser tier. Retain fixed setup, source, harness, dependency,
scan and gating work in every estimate.

Compare actual full observations to the proposed bucket set. Count each
test once (contract within quick); keep unmatched integration failures
visible. Report each failing omitted bucket and its failure count, even
if a selected bucket also failed. Project minutes by subtracting only
measured, disjoint omitted spans from actual execution. For first failure
retain observed queue/start times and subtract only earlier omitted serial
work in that job. No surviving failure → “would miss” if full failed.
Missing outcomes, mixed indivisible spans or cancellation → mark affected
estimates indeterminate; never claim savings or parity from incomplete
evidence. No branch, command or required result consumes the prediction.
