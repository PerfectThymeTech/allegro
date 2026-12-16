# Management profile v1

## Producer and files

`uv run --project code/tools --locked python code/tools/scripts/ci.py profile`
is the proposed single local command after setup. It invokes the existing
frontend and test operations once in sequence. On Foundation CI keep the
existing `frontend` and `test` commands; pass their common run ID, attempt
and platform through the ignored checkpoint. Do not add `profile` as a CI
step. Do not attach a stale export from a previous local run. Partial, quick
and unrelated pytest invocations cannot overwrite a full-run report.

Use `code/management/test-results/management-profile-v1.json` and its `.md`
sibling. Use the [data model](../data-model.md) as a closed schema. Reject
unknown fields, duplicate keys or IDs, invalid enum values, non-finite or
negative durations, unsafe paths and mismatched invocation keys. Validate
inputs before rendering. Do not copy raw pytest output, parameter labels,
environment, URLs, ports, paths to hosts, certificates, tokens, caller content,
fixture data or error messages into any artifact, summary or benchmark.

Header: platform, exact `Run.kind` from the [restore table](../data-model.md#identity-and-lifecycle),
management suite elapsed and outcome counts,
clearly marking incomplete data. Show product export separately. Follow with
modules ranked by elapsed time, total and setup/call/teardown, compile,
readiness, browser startup and cleanup columns, then the slowest ten tests
(all if fewer). Distinguish missing from zero. The JSON retains every test
and phase, not just the displayed top ten. Append the same safe Markdown to
`GITHUB_STEP_SUMMARY` when present. Never upload the containing directory.

Write atomically within the target directory. Checkpoint the collection and
completed work before the next expensive operation; flush on handled exits
and preserve the last valid incomplete snapshot on hard termination. No
guarantee of upload after runner loss. Preserve original exceptions and exit
codes, including cleanup and timeout errors. Signal reporting failures
separately using fixed categories; never turn a test failure into success or
replace the primary error. A successful test process with missing or invalid
required evidence must fail validation independently.

## Coordination with #236

Proposed artifact `management-profile-v1-<platform>-<run_id>-<attempt>`,
default retention. Agree name, version, cache signals and scope with #236
before the dedicated wiring PR. That PR attaches only validated files even
on test failure where available and runs the required parity comparison on
the two complete profiles for the same run. It must preserve all existing
required jobs. The separate optional delivery metrics reader may ignore an
absent, duplicate or unsupported profile while retaining ordinary management
timing; **it is not the parity gate**. Never execute artifact contents.

## Offline tools

Invoke `uv run --project code/tools --locked python code/tools/scripts/management_profile.py`
with either command below. Read local files only; no API credentials, dispatch
or rerun behavior. Invalid input or parity failure exits nonzero with safe
categories and differing safe IDs. A complete valid comparison exits zero;
insufficient evidence prints sample counts and exits nonzero as incomplete.

- `compare WINDOWS_JSON UBUNTU_JSON`: compare one run and attempt, opposite
  platforms, exactly one full manifest each. Reject duplicates before set
  comparison, empty sets, skips, missing phases, incomplete or failed profiles
  and differences in IDs, counts or outcomes. Use the same comparisons within
  and across benchmark variants, allowing distinct run IDs there.
- `benchmark OBSERVATIONS_JSON`: consume a local array of benchmark observations
  from the data model with corresponding profiles supplied by the operator.
  Validate exact run/attempt/platform joins. Report historical baseline and
  instrumented pre/post cohorts separately if evidence differs. Include
  historical totals as context only where exact parity cannot be verified.
  Collect the instrumented unsplit baseline organically before optimization.
  No selection by timing or rerunning a failing revision to qualify it.

Each observation supplies `run_id`, `attempt`, `revision`, `workload`,
`tier`, `image`, `platform`, `variant` (`baseline`, `optimized`, or separately
authorized `pilot`), `kind`, `outcome`, `suite_seconds`, `created_at`,
`checks_completed_at`, `jobs`, `profile` and `new_flake`. Use UTC timestamps.
Each job has a unique `job_id`, runner class, creation, start and completion
timestamps, billed minutes and unit rate. Reject inconsistent duplicates
between platform rows. `profile` is a filename under the observation directory,
not a URL or arbitrary path; verify containment and reject symlinks. A missing
profile or unknown flake assessment cannot support a keep decision. Historical
context without these fields is reported separately from qualifying rows.

Compare manifests for every run before any timing selection. A missing
manifest remains a parity failure. An `unknown` kind alone is neither a parity
failure nor an incomplete test run; include its count but never use it in
timing decisions. Require the observation kind to match its profile.

Group by workload, runner image, validation tier and exact verified `Run.kind`.
Never combine `mixed-dependency-only` with `mixed-frontend-only` or with
`cold` or `warm`. For each pattern used in a decision require at least ten
comparable organic PR runs per variant and platform. Report smaller samples
separately as insufficient, without borrowing counts from other groups.
Use only qualifying groups for speedup, pilot trigger and keep/revert timing.
Report naturally cold observations separately with actual counts.
Show unmatched, failed and cancelled counts separately and review all attempts
for instability. Pair Windows and Ubuntu within runs. Use arithmetic median
(mean of middle two for even samples) and nearest-rank p95 (rank rounded up).
Measure suite elapsed around management pytest, job execution from start to
completion, queue from job creation to start, and elapsed to `Project checks`
from workflow creation to its completion, including queues exactly once.
Count every billed job of a comparable green workflow once, not just native
and not again per platform. Report runner-minutes by class and normalized
cost using the same documented rates including the Windows multiplier.
Missing timestamps, workload identity, cost basis or parity evidence block a
completed comparison. Do not substitute a combined backend/test step for
management time. Publish only a sanitized final summary and, if needed for
balancing, module names and seconds.

## Separate pilot acceptance contract (not authorized here)

At or below 35 minutes optimized Windows native p95, retain unsplit. Above
35 minutes, present a separate decision only. If authorized in its own PR,
assign whole modules in descending measured duration to the lighter of two
Windows lanes with stable tie-breaking. Flag unknown durations, assign each
new module once and report imbalance; use latest measurements and validate
against the current unsplit inventory after renames or removals. Ubuntu stays
whole. Reject missing, duplicate and empty partitions. Require the union to
match the unsplit and Ubuntu manifests. In each lane demonstrate that startup,
timeout, setup, test, teardown and skip failures block `Project checks`.

Keep only if the queue-inclusive median to `Project checks` improves by at
least 180 seconds, p95 does not regress, total comparable green-run cost rises
by at most 10%, and there are no new flaky failures. Compare with optimized
unsplit. All four must hold; otherwise restore unsplit. Do not infer permission
from an eligible result, buy capacity or make up missing samples.
