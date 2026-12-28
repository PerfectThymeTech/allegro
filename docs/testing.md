# Testing

All tests run against controlled doubles; none reaches a live provider, a cloud account or a real
environment. No test is skipped or weakened for speed.

| Tier | Command | Content |
|------|---------|---------|
| Quick | `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick` | Unit and contract tests that build no frontend and start no host |
| Full | `ci.py test` and `pytest code/tools/tests` | Every test, including integration, owned-host and browser cases (the required gate) |
| Checks | `ci.py check` | Lock, pre-commit (including `check_modules.py --strict`), Terraform verification and tooling tests |
| Opt-in | not run by CI | Live provider, real-environment and device acceptance; they need separately approved access |

## Choose a check by change

Run from the repository root after [locked Python preparation](development-setup.md#locked-python-preparation).
If the impact is unclear, run the full applicable validation. These starting points never
replace required CI, security checks, independent review or human acceptance.

- **[Shared controls gallery](#shared-controls-gallery)** — Prepare the
  [frontend and Chromium](development-setup.md#frontend-and-browser-preparation).
  Use the full runner for the disposable browser fixture; `quick` omits browsers.
  The fixture cannot confirm what a screen reader speaks.

  `uv run --project code/tools --no-sync python code/tools/scripts/ci.py test`

- **[Tries of simulated callers](../code/management/tests/integration/test_caller_tries.py)** —
  Every ending, the limits, a full runtime, a restart and the roles, with a fake clock and stand-ins
  for the runtime and the model. The endpoint that writes the caller's messages has its own
  [tests](../code/backend/tests/contract/test_caller_turn_endpoint.py).

  `uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_caller_tries.py`

- **[Runs of simulated callers](../code/management/tests/integration/test_caller_runs.py)** —
  What the page shows, the limits and the roles. What counts as passed has its own
  [table of cases](../code/management/tests/unit/test_run_summary.py). Cancel, a restart, a new live version
  and lost storage are tested with the [engine](../code/management/tests/integration/test_evaluation_runs.py),
  and no text in logs with the [scoring](../code/management/tests/integration/test_judging.py).

  `uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_caller_runs.py tests/integration/test_evaluation_runs.py tests/integration/test_judging.py tests/unit/test_run_summary.py`

- **[Runs of the Quality page](../code/management/tests/integration/test_quality_runs.py)** — a run on a
  frozen draft keeps its copy while the draft and the live version change, and the copy is gone after
  every end. Only the owner reads and cancels such a run. Also what runs, the limit of 200, one long run
  at a time over both pages, an outdated result, one that ends with its draft, all failed
  conversations, each sentence of the banner, and no text in logs. The start on the live version with an
  own draft, and a live run that is missing, damaged, not scored or cancelled. One
  [table](../code/management/tests/unit/test_quality_comparison.py) has every label of the comparison
  with the live version, and the [state of the page](../code/management/tests/unit/test_quality_state.py)
  has the choice, the order and the live numbers.

  `uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_quality_runs.py tests/unit/test_quality_comparison.py tests/unit/test_quality_state.py`

- **[Runs with a single case](../code/management/tests/integration/test_single_runs.py)** — the answer of
  the Quality page stays the same after a single run with the opposite result. Also a draft and the live
  version, two starts at the same time, another person's draft, a changed dataset, draft or live version,
  and no text in logs. What the dialog says has its own
  [table](../code/management/tests/unit/test_single_run_state.py).

  `uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_single_runs.py tests/unit/test_single_run_state.py`

- **[Quality result before publishing](../code/management/tests/integration/test_quality_gate.py)** — one
  table with every answer of the page against a publish that needs a passed result: only "passed" goes
  live. Also a draft that changed after its run, a publish without a draft, a result that can't be
  read, both conditions together, another person's draft, who hears how a run ended, the same answer
  in all places, and no text in logs or events.

  `uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_quality_gate.py tests/unit/test_notifications.py`

- **[Recording fault handling](../code/backend/tests/integration/test_recording_failures.py)** —
  The backend tests inject faults into synthetic calls and check audio and cleanup.
  No live provider or Azure account is needed.

  `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_recording_failures.py`

- **[Image scan policy and cleanup](../code/tools/tests/test_image_scans.py)** —
  The tools tests stub Docker; no daemon is needed. They do not build or
  [scan actual images](#actual-image-smoke-scans).

  `uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_image_scans.py`

## Hand off validation evidence

Copy this format into the PR or gate ledger and replace the sample values.
Group only checks with the same tested context. Link redacted evidence when available;
omit credentials, caller data and raw logs.

```text
Synthetic example — not a PR result
Revision: 0123456789abcdef0123456789abcdef01234567 | Ubuntu 24.04 x86_64
Inputs: clean checkout, locked tools environment and image definitions at this commit
PASS — uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_image_scans.py (stubbed Docker)
Evidence: https://example.invalid/runs/42/image-policy
DENIED — uv run --project code/tools --no-sync python code/tools/scripts/test_images.py (actual images); runner policy forbids Docker.
Next: PR author to link the Linux image health and browser smoke job for this commit before merge.
```

**Failed** means the check ran and found a problem, such as an assertion mismatch.
**Skipped** means the suite omitted a case. **Unavailable** means a prerequisite was
missing (for example, Chromium). **Denied** means policy refused execution. None is a pass.
A claimed result without its evidence link is not a pass either: keep a required check
open until its result is linked or rerun on this revision.

For a blocked check, use an approved local environment on the exact revision or ask
an authorized operator to run it in the protected environment. Never expand PR access.
Keep required checks open until they pass. Fixtures cannot replace required human
[keyboard, accessibility, speech or usability checks](#shared-controls-gallery).

To avoid repeating work, cite the original revision and result only when the relevant
code, fixtures, configuration, dependencies, platform and scope are equivalent. Recheck
anything changed or uncertain. A stub cannot prove an [actual scan](#actual-image-smoke-scans),
and another revision's result never satisfies a required check on this one.

## Running management tests

Use the [prepared environments](development-setup.md#frontend-and-browser-preparation) and
run from the repository root. Do not start management pytest or Reflex in the tracked
project. Quick tests initialize only the web skeleton; the full suite initializes a fresh
project before pytest. Each invocation uses current working inputs and its own ignored
directory. A `frontend_lock_conflict` preserves the original edits: inspect them and retry.

On failure, `management_pytest_failed` reports at most eight JSON records. Each
identifies a repository-relative management test path and function verified against
the Git index, the failed outcome and, when known, a fixed exception class and the
number of the last line that ran inside the test function.
Parameter IDs and values, assertion and exception text, captured output, local
settings and tracebacks are never forwarded. The disposable pytest invocation
disables the node-ID cache. An unverifiable location is omitted; if none can be
verified the command still fails with `unclassified`.

The full management suite takes several minutes because it builds a frontend and starts an owned
runtime process for each editor host (the compiled frontend bakes in the host's origin port, so it
is not shared between hosts). The editor-host cases are timing-sensitive: do not run other heavy
commands (the documentation render, another suite) at the same time, because a build or startup
that exceeds its deadline fails the test.

To opt in **locally**, run `uv run --project code/tools --no-sync python code/tools/scripts/ci.py profile`
from the repository root on a quiet, prepared machine. It runs the same `frontend` and
`test` sequence once, in separate disposable projects, without splitting either suite.
Only the full management pytest child receives a fresh recording key and isolated
Playwright output. Only validated profile data returns from its workspace.
Open `code/management/test-results/management-profile-v1.md` for
ranked modules and the ten slowest tests; the adjacent `.json` includes all collected tests.
Export is separate from management elapsed time. Host timings overlap pytest phases.
Missing cache signals mean `unknown`, not cold. Interrupted runs can leave partial results.
The command does not append a CI summary or upload files. On `profile_output_conflict`,
preserve the concurrent edit and inspect it before retrying; use ordinary validation
without `profile` to disable recording. Share only validated reports, not diagnostics.

Browser assertions wait 5 s on a workstation and 15 s when `CI` is set, because CI runners are
slower; the assertions themselves are the same. Each console case (text and speech) runs as its own
manager identity, so a test session left in `cleanup pending` holds only that case's slot and does
not fail the cases after it. The speech cases use "Mute input" and "Mute output", which act only in the browser; there is no Interrupt button.

Markers: `quick` (fast tier) and `browser` (needs prepared Chromium). `--strict-markers` is on.

## Foundation CI history replay

Run `uv run --project code/tools --locked python -m pytest code/tools/tests/test_ci_delivery.py`
to replay synthetic provider responses offline. `ci_delivery.normalize_run` takes a run,
job pages keyed by attempt and optional earlier attempt details. It counts each execution ID
once, even when a retry carries earlier results. Queue time starts at **job** creation, not
workflow creation. Missing clocks stay unavailable; a cancelled run can have no jobs.

Supply the reviewed workflow blob and event inventory for the tested commit. An unknown
revision is not evidence of a smaller suite. For a pull request, the source head alone
does not identify the tested merge commit. These fixtures do not establish a live baseline.

**Offline verification only.** The reader requires a supplied source of responses.
Direct command-line use exits with `offline source required` before accessing
credentials or the network. The [disabled increment](../specs/226-ci-delivery-latency/plan.md#disabled-increment-proposal-x-and-xi)
has no live adapter. The following options apply to injected replay in tests only.

Use a completed UTC interval of at most seven days, excluding the end. Add `--run ID`
for a single run, `--format json` for the complete records or `--boundary UTC` for
before/after demand. Exit 1 means missing history (including a quota stop); 2 means
invalid arguments. The reader never starts tests. Scheduled collection is not wired.
An injected response over 8 MiB in compact ASCII-escaped JSON is rejected before use
or caching and leaves a gap.
In offline artifact replay, missing or malformed provenance fails with
`Rejected reporting archive` before archive contents are read. See the
[slice recovery rules](../specs/226-ci-delivery-latency/contracts/delivery.md#incremental-collection).

Compare like workflow versions, suites, platforms, event classes and cache states.
Historical Windows results stay with their original suite. For the independent
Windows workflow from [#253](https://github.com/PerfectThymeTech/allegro/pull/253)
use `--windows` to read only its history, separating nightly and manual runs.
These observations are diagnostic, never evidence for routine validation. Unknown inventories
and samples below 30 comparable completed runs remain provisional. Parallel jobs add
runner-minutes, not elapsed latency. Cancelled minutes are observed cost, not necessarily
recoverable waste. A missing independent result is not replaced by Project latency.

Use `code/tools/tests/test_ci_observe.py` with the same pytest command to exercise
`ci_observe.Recorder` and the `delivery-v1` notice format. The recorder uses monotonic
milliseconds and accepts aggregate passed, failed and skipped counts. It never needs
test names or output. A notice is limited to 4,096 ASCII bytes and 32 phases. The
reader joins it by check ID and validates the run, attempt, job, OS and candidate.
Missing or invalid notices leave provider timings intact, not a zero count or a cache
miss. A recording or write error must not change the measured command's exit status.

Normal producers do not load the observer. Neither `CI_DELIVERY_DIR` nor
`CI_DELIVERY_COUNTS` enables it. Tests supply private temporary sinks and
explicitly register a counter for setup skips, calls and teardown errors. Only the
three totals cross the process boundary. `ci_observe.read_phases` reads the numbered
delivery records, not #223 browser profiles. Delete the directory after use.

### Reading a delivery timeline

```mermaid
sequenceDiagram
    participant F as Foundation run
    participant J as Required job
    participant R as Runner
    participant P as Project checks
    F->>J: Job created after scheduling delay
    Note over J,R: Queue from job creation to runner start
    J->>R: Start execution
    R->>R: Prepare and check
    R->>R: Test or build, scan and clean up
    R-->>J: Job completed
    J-->>P: Result for this dependency
    Note over F,P: Project latency from run creation to aggregate completion
    P-->>F: Project result, not the last independent signal
```

For an offline diagnosis, select one run with `--run` in the supplied replay.
Read **Queue** and **Execution** for the same event, workflow blob, platform
and cache state. Then check **Phases** and the run outcome. For example,
fixture 101's first Ubuntu attempt waited 1,347 s and ran for 1,036 s.
The dependency audit failed after tests. In JSON, inspect `attempts` for
missing jobs, `observation_reason` for interrupted cleanup and `exclusion`
for a missing required signal. A cancelled run with no jobs still counts as
a start. A retry may add cost without adding a comparable run.

The [reviewed inventories](../specs/226-ci-delivery-latency/contracts/delivery.md#candidate-inventory)
separate the original two-platform suite, Ubuntu-only validation and the
earlier five dependencies including **Candidate package history**. Compare
journey timings separately before and after [#284](https://github.com/PerfectThymeTech/allegro/pull/284):
the required jobs stayed the same, but the setup steps changed. Keep the
all-ref report and separate `--windows` replays out of candidate evidence.
`Project checks` requires seven successes today; named checkout receipts are
future work. Never infer a smaller suite from missing records.

Replay uses half-open UTC windows. A quota stop or missing page leaves a
gap, not a zero, and the discovered run keeps its identity and creation
time (and its outcome when settled by the cutoff). Runs from completed
discovery pages stay, once per ID, but their SDD joins wait until the whole
window is rediscovered: a missing page may hold the next occurrence.
Supply prior slices to resume at the first unresolved
run. `pending_signals` distinguishes interrupted independent-check reads
from missing job data. A retry known to start after the cutoff cannot
replace frozen results. If a Foundation retry spans the cutoff or its start
is unknown, the run is unfinished rather than falling back to an earlier
result, and required-result latency is unavailable. Earlier attempts already
verified in a prior slice still count toward demand and first failure.
For SDD gates, the attempt current at the cutoff supplies the result
and job membership. Reject malformed slices (including duplicate step
identities), expired slices (14 days), unexpected origins and mismatched
workflows. The tests neither upload slices nor schedule reports. Keep only
sanitized evidence, not raw responses, logs, credentials or caller content.

**Rollback:** remove the offline modules and their test-only injection
together, discard temporary test outputs and repeat the base command
comparison in the [verification guide](../specs/226-ci-delivery-latency/quickstart.md#offline-checks-first).
There is no runtime setting to reset, migration, scheduled work or remote
data to remove. Any change to ordinary validation blocks rollout.

### Candidate identity and offline checks

**Current behavior.** [Foundation CI](../.github/workflows/ci.yml) already
triggers on `ready_for_review`, even when the PR head is unchanged. A PR
tests the merge commit, not just the source head. A merge group tests its
group commit; a push to `main` tests the pushed commit. For a validated
manual dispatch, application jobs use the selected head while candidate
history checks its resolved PR test merge. The current seven-result guard
does not verify individual checkout receipts. Concurrency is still grouped
by ref with cancellation enabled.

`Project checks` reports the application aggregate only. For PRs and merge
groups, **Last required** uses the last applicable result across Project,
Harness, Dependency review and SDD gates. A `main` push has the first three,
not SDD. Manual runs are diagnostic. Only `success`, `failure` and `timed_out`
run conclusions are eligible for Project and required-result latency. Other
outcomes still retain observed runner demand and first-failure evidence.
A completed failure is a timing signal, not a pass. A missing, ambiguous,
stale, skipped or cancelled signal leaves required latency unavailable;
never substitute the Project timestamp.
Keep earlier attempts in runner cost, counting each execution ID once.
Do not borrow required results from an earlier attempt or a later event
on the same head. For dispatch, `checkout` records the observed SHA per
job: the selected head for ordinary jobs and the resolved test merge for
candidate history. These observations are not validation receipts.

**Proposed W3 (candidate validation).** The [receipt replay](../code/tools/tests/test_ci_delivery.py)
requires a fresh full run for every ready transition, including a second
transition on the same head. Each required job and OS must have one success
and one full terminal receipt matching the workflow revision, event, action,
draft state, run, attempt and expected checkout. Missing, duplicate, partial,
failed or mismatched evidence identifies a slot and reason. A carried rerun
result, draft-only pass, profile, notice, separate Windows run or repository
history report cannot fill a missing slot. These tests publish no check.

**Proposed W4 (supersession).** W3 must isolate validation runs first.
A separate trusted default-branch controller would use provider metadata,
never PR code, caches, artifacts or notices. The [offline decision](../code/tools/scripts/ci_cancel.py)
only compares two supplied snapshots. Both must prove distinct first-attempt
Foundation runs for the same open PR and source, a current trigger and an
active older target. A changed head needs PR membership and strict ancestry.
On the same head the complete timeline must put the latest ready transition
strictly between the runs. Ties, incomplete evidence, stale notifications or
any change on recheck mean **no target**: allow overlap rather than lose a
required result. No `main`, group or manual run is eligible. No writer,
credential or workflow is connected to this decision.

Use the [offline pytest commands](../specs/226-ci-delivery-latency/quickstart.md#offline-checks-first)
for delivery/observation and policy/static checks. The [integration register](../specs/226-ci-delivery-latency/plan.md#integration-register)
assigns live evidence to separate changes; passing replay does not activate them.

### Offline draft impact map

`impact-v1` describes proposed coverage, **not** a test runner or a gate.
The [change-set fixtures](../code/tools/tests/test_ci_impact.py) exercise
the [impact contract](../specs/226-ci-delivery-latency/contracts/delivery.md#draft-prediction)
without a checkout or network request. Replay them from the repository root:

```sh
uv run --project code/tools --locked python -m pytest -q code/tools/tests/test_ci_impact.py
```

| Single area after exclusions | Predicted buckets | Existing command and fixture coverage |
| --- | --- | --- |
| Backend Python source or tests | `quick`, `journey`, `images` | `ci.py quick` includes unit and application contract cases; `ci.py e2e` exercises the cross-app journey; `test_images.py` builds, scans and smoke-tests the images. |
| Management Python source, tests or recognized assets | `quick`, `browser`, `journey`, `images` | As above, plus the complete [owned-host browser fixtures](#management-browser-suites) in `ci.py test`, including the controls and display galleries. |
| `code/e2e/tests/` Python only | `journey` | `ci.py e2e` uses [controlled ports and doubles](#in-process-end-to-end-journey). |
| Terraform source and mock tests, environment `.tfvars.json` data or identity tests | `terraform` | `validate_environment.py`, `check_terraform_structure.py`, `verify_terraform.py check` and `run_pester.py` cover environment files, mock providers, scans and identity fixtures. |
| Backend or management Dockerfiles alone | `images` | `test_images.py` and `audit_dependencies.py --images` cover [actual-image smoke and scans](#actual-image-smoke-scans). |
| Markdown under `docs/` alone | `docs` | `verify_docs.py` checks links and renders Mermaid. |

These names refer to the locked scripts under `code/tools/scripts/` in
[Foundation CI](../.github/workflows/ci.yml). Count contracts inside `quick`
once, not as a second invocation. Keep preparation, source checks, harness,
dependency checks, mandatory scans and gates fixed in every comparison.
Applicable candidate history stays mandatory even for docs-only changes.

Use `full` for an incomplete or empty set, unsafe path, dependency or lock,
configuration or control file, shared input, unknown file type or mixed
areas. Exclusions apply **inside** mapped roots too: for example,
`conftest.py`, provider settings and Terraform backend configuration are not ordinary
test or Terraform source. Consider deletions and both sides of renames.
Any fallback wins over a narrower match. Keep only the version, buckets
and a fixed reason code, never input paths.

For [the #230 validation catalog](https://github.com/PerfectThymeTech/allegro/issues/230),
these buckets identify fixture families, not reusable proof. Bind actual
results to source, tested revision, platform, environment and selection.
Keep regressions, publication simulations and required manual checks;
denied, skipped or stale evidence cannot become a pass. Confirm catalog
alignment with its owner before W5. No live producer, skip or enforcement
switch is part of this map.

### Reading the offline shadow comparison

Use the [delivery replay tests](../code/tools/tests/test_ci_delivery.py)
with `-k shadow` to inspect the synthetic cases. `ci_impact.predict`
checks that the event, both PR snapshots and every supplied diff page
describe the same merge-base-to-head change. A changed base or head,
restricted fork, truncation, missing page or duplicate path on either side
of a rename (even across pages) selects `full`.
No diff is fetched. A full fallback is a prediction; an absent producer
is not. A producer that ran without a selection is a reporting defect.

Pass the offline observations to `ci_delivery.report` as `shadow`, keyed
by run ID and attempt. Each record binds the head, base, tested commit and
workflow blob to the producer state, selection and per-execution spans.
Supply disjoint leaf intervals in milliseconds from job start and their
failure counts. Keep setup, audits and candidate history fixed. Do not
add inclusive parent steps, contract subsets or nested profiles again.

The **Shadow comparison** follows the phase tables. Compare actual and
projected runner minutes within the same inventory and cache cohort. Only
measured omitted intervals reduce projected cost. First failure keeps the
observed queue and job start; only earlier omitted work in the same job
can bring it forward. A miss is **any** failure in an omitted bucket,
even if a selected test also failed. `would miss` means no failure survived.
For example, the combined docs-only fixture misses two quick failures even
though candidate history still fails at 19 seconds in both views.

Check the compared/start counts and exclusions before interpreting a match.
Missing outcomes, cancellations and overlapping spans leave history visible
but cannot establish savings or agreement. Missing required signals also
exclude a comparison; a skipped dispatch-only repository-history job on a PR
does not. Keep integration work fixed and report unmatched failures without
guessing a saving or exposing unrecognized labels. Historical required Windows
legs count; separate nightly and manual Windows runs never do. Fixture
results do not establish pilot coverage or justify changing validation.

**Rollback and handoff:** A missed failure or lost required signal invalidates
the recommendation. Keep full execution now; if a future
[#241 rollout](https://github.com/PerfectThymeTech/allegro/issues/241)
reduces work, immediately restore the full suite and require fresh complete
results. CI maintainers must reconcile the discrepancy and review the
[separate integration evidence](../specs/226-ci-delivery-latency/plan.md#integration-register)
and #232 baseline before reconsidering enforcement. This report never
authorizes selection, cancellation or activation.

### Checkpoint batching handoff to #232

**Before first activation**, CI maintainers must record [two separate
proofs on #232](https://github.com/PerfectThymeTech/allegro/issues/232#issuecomment-7847005214):
independent comparison of real sanitized history for the same UTC window
and cutoff (separate scheduled and manual Windows observations from
Foundation), and a maintainer locating queue, phases and outcome for a
recent completed run in at most 120 seconds. Both remain pending. Offline
fixtures cannot qualify either. The [procedure](../specs/226-ci-delivery-latency/quickstart.md#before-first-activation)
does not authorize live collection. Merging disabled tools does not enable them.

After the separate integrations and operational approvals, CI maintainers
must record all three checks in [#232](https://github.com/PerfectThymeTech/allegro/issues/232)
before considering [#241](https://github.com/PerfectThymeTech/allegro/issues/241):

1. Verify that the weekly schedule actually ran. Compare its results with
   the on-demand report for the same retained history, UTC window and
   cutoff, including retries, late arrivals, exclusions and gaps.
2. Require at least **30 comparable completed organic runs per event class**
   (PR, merge group and `main`). Separate draft and ready events, workflow
   revisions, platforms, suite variants and cache states. A retry is not
   a new sample. Do not fill gaps with manual dispatches, Windows diagnostics
   or fixtures. Report sample sizes and keep smaller cohorts provisional.
3. Pin the confirmed upstream batching adoption time. Match workloads on
   either side and record dates, starts per day and per PR, runner-minutes
   per day, cancelled share, coverage, missed failures and exclusions.
   Compare median and p95 queue, execution, first failure and last required
   result times, keeping Project latency separate. The initial targets
   (cancelled share below 15% and median last signal below 30 minutes)
   are not pass conditions or proof of recoverable savings.

For this offline increment, run the delivery replay tests with
`-k "demand_denominators or shadow_aggregates or quota_recovery"`.
These check the calculations only. Do not dispatch benchmarks. Any
discrepancy, lost signal or missed failure keeps full validation in place.

## Offline management comparison

Use already collected evidence only. Put two validated v1 profile files and a
`pair.json` array of two [observations](../specs/269-browser-test-profiling/contracts/profile.md#offline-tools)
in an ignored `test-results/` directory. Use plain JSON filenames there, not links,
URLs or paths. From the repository root:

```text
uv run --project code/tools --locked python code/tools/scripts/management_profile.py compare test-results/pair.json
```

Provide trusted run metadata: the tool checks consistency locally, not GitHub provenance.
Bind each profile to its own run, attempt, OS, cache kind, outcome and suite time.
Match one full Ubuntu and one full Windows observation by repository, actual checkout
SHA, workload and variant. A PR head alone is not the tested merge commit. Different
run numbers are normal. A full Ubuntu main run at the tested SHA can witness parity.
Success prints the matched count. A nonzero exit indicates invalid or missing evidence,
failed work or parity drift. Inspect the category and safe IDs, correct the input or
report the gap. Never dispatch a replacement, drop a failing case or share raw logs.

The tooling recognizes Foundation CI (`ci.yml`, `native`, Linux) and Windows
validation (`windows-validation.yml`, `windows`, Windows, scheduled or manual).
Recognition does not enable recording. Ordinary `frontend`, `test`, `quick`
and direct pytest runs never opt in, even with an old key or prior report.
Legacy native Windows profiles remain readable but do not count as nightlies.

Time Ubuntu PRs from workflow creation to
`Project checks`, and Windows nightlies from workflow creation to Windows validation
completion. Include queueing once. Compare only like workloads, events, runner images,
tiers and verified restore patterns, with at least ten distinct green first attempts
per variant in each group. Manual runs cannot fill a nightly gap; unknowns still count
for parity, never for timing. Missing artifacts or an unmatched checkout cannot prove a gain.

Only an optimized **nightly Windows job p95 above 35 minutes** warrants a separate
pilot decision. Keep Ubuntu whole. If separately authorized, balance whole modules by
measured duration, flag unknown durations and skew, and verify two nonempty Windows
partitions cover the unsplit inventory exactly once. Any failure or unexpected skip
must fail Windows validation, not create a Windows PR requirement. The
[rollback criteria](../specs/269-browser-test-profiling/contracts/profile.md#separate-pilot-acceptance-contract-not-authorized-here)
require a three-minute median PR improvement, no worse p95, at most 10% extra total
cost and no new flakes. Nightly completion cannot prove PR latency; retain the unsplit
path without qualifying evidence and a separate decision.

### Compare benchmark observations offline

The `benchmark` command reads an observation array and its adjacent profiles.
It does not start tests, retrieve artifacts, or write results to the repository.

```text
uv run --project code/tools --locked python code/tools/scripts/management_profile.py benchmark test-results/observations.json
```

Use the [observation contract](../specs/269-browser-test-profiling/contracts/profile.md#offline-tools).
Supply `revision` as the full lowercase tested SHA and `run_id` as a decimal string.
Use `tier: full`, the workflow filename and the job identifier. In `jobs`, provide
each billed job once with unique `job_id` (the measured one matches `job`), `runner`
(`windows` or `ubuntu`), UTC `created_at`, `started_at`, `completed_at`,
`billed_minutes` and a consistent `unit_rate` per runner class. Use `new_flake`
true, false or null for unassessed. Do not include raw logs or historical aggregates;
keep those aggregates separate as context. An interrupted profile is `incomplete`;
its observation can record `cancelled`.

Read JSON from stdout. `counts` reports overlapping categories, including missing
profiles, unmatched or ambiguous nightlies, unknown cache evidence and reruns.
`cohorts` uses an opaque group ID shared across variants. It reports sample counts,
median and nearest-rank p95 in seconds, total billed minutes per runner class and
average normalized cost per run. `sufficient` applies to one group, not both
platforms. Check `complete` before interpreting target indicators. An incomplete
comparison exits nonzero; invalid inputs can instead return a diagnostic on stderr.
Check the source metadata or report the missing evidence. A complete comparison is
not authorization to change setup or adopt a pilot.

## Package history in CI

**Candidate package history** must succeed for `Project checks` on drafts and ready PRs.
Both history jobs use pinned Python 3.14.10 with `-I -S` and only the standard
library. Neither installs project packages or resolves the locks it inspects.
A prior test pass, reused build or clean final lock cannot replace the
[commit, push and candidate checks](development-setup.md#package-origin-checks).
An introduction followed by a revert still fails. The guard links to
[package origin recovery](security.md#package-origin-recovery) for any history match.
Range checks also report the introducing commit SHA; full-history scans omit the SHA.
Missing ancestry or a test merge with the wrong parents also blocks the candidate:
the second parent must be the PR head, and the first the recorded base or a descendant
of it. The range check starts at that first parent, so a PR doesn't have to merge
`main` each time it moves.
After the range check, the guard scans reachable blobs in the isolated candidate's full
ancestry, including binary or merge-only content in the base history.

The same job checks the merge group's changes from its base, or the full tested history
on a push to `main`. Manual dispatch must resolve the selected head to one open PR and
its current test merge. It also runs **Repository package history** separately across
all branches and tags. In addition to the local guard, `check --require-complete`
inspects reachable blobs, including binary files and merge resolutions that a text
diff can miss. An unrelated contaminated branch fails that report even when the
candidate passes. The report is not a `Project checks` dependency; `Harness checks`,
`SDD gates` and `Dependency review` remain independent required checks.

## Windows validation

Mandatory Windows execution is suspended indefinitely, with no automatic expiry.
[Foundation CI](../.github/workflows/ci.yml) keeps all Ubuntu checks on draft and ready PRs,
merge groups, `main` pushes and its normal dispatch (target exactly one open PR head).
The console tests without the browser tests (`native`), the browser tests of the console (`browser`) and
the runtime tests, documentation and audit (`runtime`) run side by side.
`Project checks` requires success from all three, images, Terraform, E2E and candidate history;
skips, cancellations and failures do not pass. `Harness checks`, `Dependency review` and
`SDD gates` remain independently required. No tests, platform-specific feature acceptance
or release evidence requirements change. Ubuntu success is not Windows evidence.

[Windows validation](../.github/workflows/windows-validation.yml) runs at 02:17 UTC nightly
on the default branch (`main`). For a particular change, use **Actions → Windows validation
→ Run workflow** and select the branch, or run `gh workflow run windows-validation.yml --ref main`
with the desired ref. Confirm the run's actual SHA before using its result. The separate
`windows-2022` job runs the same locked steps of all three jobs in one, from preparation through the dependency
audit, with its own status and concurrency group. A failure turns that run red without
cancelling, satisfying or blocking required checks.

CI maintainers own missing runs and failures. Record the run, attempt, SHA, first failing
step and matching Ubuntu result in [the rollout tracker](https://github.com/PerfectThymeTech/allegro/issues/232).
Reproduce on the same revision, distinguish infrastructure or flaky failures from confirmed
Windows-only regressions, and assign confirmed defects to the affected component owner.
Track severity, escape to `main`, detection delay and time to fix; escalate security or
release blockers immediately. Missing or cancelled evidence is unknown, not a pass.

### Reassessment and rollback

The tracker reports 38 successful Foundation runs with median **39:35** and p95 **46:08**
to `Project checks`; Windows finished last in all 38. Two successful first attempts on
`5240b771` show why queueing and execution must be separated (times in minutes:seconds):

| Event and run | Windows queue / run | Ubuntu native queue / run | Project queue | Time to Project checks | Foundation runner minutes |
|---|---|---|---|---|---|
| [Merge group](https://github.com/PerfectThymeTech/allegro/actions/runs/49912067457) | 0:03 / 39:49 | 0:03 / 16:55 | 7:56 | 47:54 | 66.55 |
| [Main push](https://github.com/PerfectThymeTech/allegro/actions/runs/49921484514) | 7:50 / 47:03 | 11:40 / 22:12 | 18:38 | 73:36 | 80.17 |

Use Actions job creation to start for queue, start to completion for execution, and workflow
creation to `Project checks` completion for delivery. Runner minutes sum actual job execution,
not queue time or billed charges. These examples establish neither a regression rate nor savings.

CI maintainers should review confirmed escapes immediately and compare results in the tracker
using [the delivery measurement work](https://github.com/PerfectThymeTech/allegro/pull/236)
when available. Match event, workload and cache conditions; pair Windows and Ubuntu by tested
SHA. Start with 10 matched pairs and target 30 per cohort before treating median/p95 as a
baseline. Report sample sizes, failures, cancellations, retries and missing data separately.
Include nightly and manual cost in total runner minutes; do not count absent Windows jobs as
passed or subtract their duration as predicted savings. Compare queue and execution by OS,
time to `Project checks`, and confirmed Windows-only regressions per paired revision against
the prior policy. Historical defect counts and post-change impact are not yet established.

If material regressions escape or delivery gains do not justify delayed detection, maintainers
can restore gating in a reviewed CI PR: reinstate the two-OS native matrix (fail-fast off,
55 minutes Windows, 45 Ubuntu), keep `native` required by `Project checks`, update the
scheduling tests and remove duplicate Windows runs. Verify both legs and failure propagation
before relying on the restored gate. No ruleset change is needed.

## Management browser suites

Only a failed synthetic local editor compile with the production-build failure marker
on a Windows Actions runner produces a handoff. In that same run and attempt, the
prepared tools command `uv run --project code/tools --no-sync python code/tools/scripts/ci.py diagnostics`
can consume it once. It rejects missing, stale, oversized (over 256 KiB), linked or
unexpected records and runs both origin and secret checks. It retains only the run and
attempt, fixed marker, phase, bounded byte count, encoding and traceback flags and
allowlisted Node error in `code/tools/test-results/diagnostics/editor-build.log`.
There is no upload step. Never substitute an old host log or upload raw output.

CI runs these tests in two jobs side by side. Each takes one half of the files, divided by their size, so a new file
needs no entry anywhere. `ci.py test --only management-browser-1` or `-2` runs one half locally.

Each file in `code/management/tests/browser/` starts its own owned host from `tests/editor_app.py`.
The host signs in fixture users with any role mix (`/_test/login/<name>?roles=editor+tester`, with
optional short session and token lifetimes), answers the sign-in redirect itself, serves a runtime
status double (`/_test/status/up`, `voice-down` or `down`) and can delay or fail
`/v2/configuration` and `/v1/status` (`/_test/fault`). These routes exist only in the fixture host.

This host never starts the personal draft attribution recovery
([FR-009](../specs/129-per-user-drafts/plan.md#fr-009-synthetic-attribution-recovery)).
`running_configuration_editor` in `code/tools/scripts/smoke.py` stops the host by force, so a final
recovery pass or teardown result could never be reported, and its synthetic data is in memory and
ends with the process. Recovery and its teardown checks run only in the in-process draft fixtures
under `code/management/tests/`:

- The recovery fixtures in `tests/integration/test_draft_recovery.py` run the full schedule: a
  scenario enters `harness.hosted()` on its own `asyncio.run` loop, and teardown runs when the block
  exits, so its assertions sit inside the block.
- `draft_api` in `tests/contract/test_drafts.py` never starts the schedule. Its lifespan shutdown
  runs only teardown, on the `TestClient` portal loop.
- `draft_store` in `tests/integration/test_drafts.py` runs teardown inside the scenario when it
  enters `hosted()`, and otherwise from the fixture's finalizer on a fresh loop. A scenario that
  starts the schedule without completing teardown fails.
- Teardown must end `teardown_clean`, or `teardown_pending` for a test marked
  `@pytest.mark.teardown_pending`; `teardown_unknown` always fails. The synthetic data is disposed
  of in every case. Fixture-owned audit sinks fail through teardown with their `offline` switch,
  never with `monkeypatch`. The [runbook](runbooks/configuration-updates.md#fixture-teardown)
  describes the outcomes and the watchdog.
- Each fixture environment owns one `SyntheticBinding` (`Environment.binding` in
  `tests/conftest.py`). Pass the same object to its draft authority, `SyntheticPartition` and
  disposable audit sink; `compose_synthetic_drafts` refuses any other combination.

The browser host selects its own registry. To check the deployed selection path separately,
`tests/integration/test_live_composition.py` starts the management factory with a synthetic
`INT` release, a matching review and fake Azure clients. It checks the seven session pages for
each role combination and the tester-only policy, denied configuration reads, anonymous
responses and page-view telemetry. Neither suite is evidence of a live rollout.

| File | Covers |
|------|--------|
| `test_shell.py` | Login page without a session |
| `test_frame.py` | Legacy and [synthetic INT v2](management-frontend.md#console-v2-candidate): seven bookmarks, exact sign-in returns, public HTML and URL privacy, role denials, Profile, sign-out, expiry, renewal, rollback and keyboard navigation in both themes across the sidebar, rail and 360 px Menu |
| `test_configuration_editor.py` | Community and Agent graph, rules and refusals, settings panels, Tools section, loading and errors |
| `test_command_palette.py` | The v2 [**Jump to** dialog](management-frontend.md#search-or-jump-to): permitted pages only, pages, agents and settings by keyboard in both themes, a failed read and a lost connection with **Retry**, an earlier opening's late answer, a second jump during the first, the shortcut beside fields and other dialogs, ⌘ K on a simulated Mac, private search text and the narrow icon. Also [**Help**](management-frontend.md#help): every shortcut it lists, in both themes |
| `test_studio.py` | Agent Studio of the v2 console: item states and lines, editing and publishing beside the canvas, links, page fit, the drawer, the leave warning of Test agent, the actions of the warnings, the navigation count after publishing, the Voice and Text views, zoom limits and keys, the minimap and what covers what, response times with 50 communities and 200 agents, the remembered view for each user, and keyboard-only editing, adding, fixing a warning, reading its count and finding the way in both themes |
| `test_studio_inspector.py` | Inspector of the Agent Studio: header, tabs and history of agents and communities, adding and removing handovers with their list, dialog and focus, input kept across tabs, how often typing sends an edit, **Try in Test Lab** with and without the tester role, **Copy** with exact line endings, and one keyboard journey in both themes and in the narrow drawer, through the prompt stack, its preview and the standard system bar to Channels and back |
| `test_test_page.py` | Text and voice console on `/test`, leaving during a test, role checks |
| `test_test_lab.py`, `test_test_lab_replay.py`, `test_test_console_formatting.py` | [Test Lab page of Console v2](#test-lab-verification), its replay and comparison, published console controls, safe formatting, announcements and cleanup |
| `test_datasets.py` | Datasets page of the v2 console: a linked dataset after sign-in, a read-only tester, and an editor's keyboard journey through adding a case, a conflict, removing a case, the Coverage card and an older version. Another one downloads the template and imports a file: too large, nearly 1 MB with a bad line, a conflict and one saved version. A third one adds two audio clips after a refused file, plays both and jumps. A fourth one runs a single case, closes the dialog while the run goes on, reads the failed result and retries after an error. All four run in both themes and at 320 px |
| `test_save_case.py` | Saving test cases: one keyboard journey in both themes and at 320 px, from a test session that goes on while its dialog is open to the case on the Datasets page, and from a recorded conversation to a second case in the same dataset; neither button for a tester or without the evaluation setting; turns that were spoken; and none of the text in the logs. `tests/unit/test_save_case.py` covers the save itself: first saves and changes at the same time, unclear answers and refusals |
| `test_turn_judging.py` | Judging a turn: one keyboard journey in both themes and at 320 px, with no fitting judge, a pass, a fail and an error with **Retry**, another turn and back, a turn without an answer, and nothing left after a new session or a reload; no section for a tester or without the evaluation setting. `tests/integration/test_turn_judging.py` covers which judges are asked, the limits and refused requests |
| `test_session_caller.py` | Making a simulated caller from a test: one keyboard journey in both themes at 320 px, with the button before an answer, an error with **Try again** while the test goes on, the filled form, leaving it after the question, a second one from an ended test with the **New session** dialog open, and **Save**; no button for a tester or without the evaluation setting; a reply after leaving Test Lab neither redirects nor fills a later **New caller** form. `tests/integration/test_session_caller.py` covers whose session it is, the 30 seconds, unusable answers, late answers and what stays out of the logs |
| `test_status_page.py` | Browser-local Status timestamps, changed and missing history, runtime down, loading and Retry |
| `test_overview.py` | Console v2 Overview: both roles and no role, live revision states, Service health states, independent loading, and no button for a tester in **Release** and **Needs attention**. One keyboard journey in both themes covers an editor's draft in both cards, the refresh while visible or hidden, a slow status, failure and Retry, the page each button opens, and 320 px |
| `test_live_now.py` | Live now on the Console v2 Overview: counts and rows with a running clock, nothing running, failed refreshes before and after 30 seconds, a hidden tab, what the browser receives, the sidebar badge on other pages, the legacy shell, **Open conversations** by keyboard, and Retry by keyboard in both themes |
| `test_overview_kpis.py` | Overview time range and its cards by keyboard in both themes: figures, chart, shares, waiting times and announcements, a range change, return to the page, refresh while visible or hidden, missing community names or waiting times, failure and Retry, 320 px |
| `test_conversations.py` | Console v2 Conversations: a tester and no role, rows, **Audible p95** above the target and without a value, all agents in a tooltip and for a screen reader, **Show 50 more** and its failure, **Retry** for the rows and the number, search and filters with the keyboard in both themes, and the timeline: select, the heading without a time and the line with zone, start and duration, the four values, one announcement after the focus has moved on, **Retry**, a record that is gone and **Copy id**, with the keyboard in both themes |
| `test_display.py` | Fixture-only `/gallery`: layout, KPIs, collections, icons, tables and selection, meters, charts and audio visuals, events, area states, time and sample compositions in both themes, and repeating checks that stay on time while the page keeps rendering |
| `test_judges.py` | The v2 Judges page: a link opened by a tester, the states without storage, with a failure and Retry, and an editor who saves, meets a conflict and leaves with unsaved changes. Where the focus goes when a dialog closes. With the keyboard only, in the light theme and in the dark theme at 320 px: the starter set, a new judge, a change, archiving, the release gate of a rule-based judge with its pass rate, and the release gate of a judge that asks a model: the question before it goes on, the note on the page and in the list, also for a tester, and switching it off without a question |
| `test_callers.py` | The v2 Simulated callers page: a link opened by a tester who only reads, and the states without storage, without callers, with a failure and Retry. An editor saves, meets a conflict and never loses typed text without a question. One journey with the keyboard only adds, changes and archives a caller, in the light theme and in both themes at 320 px. Another one tries a caller, in the light theme and in the dark theme at 320 px: no free place, new messages in the polite log, a reload while it runs, the end, and a tester who only reads. With the same themes and widths, an editor runs all callers: progress, a cancel after the question, a second run, its result, a failed conversation, and a tester who only reads |
| `test_quality.py` | The v2 Quality page with the keyboard only, in the light theme and in the dark theme at 320 px: an editor runs everything on a draft, sees the progress, cancels after the question, runs again, reads that the draft fails the gate and opens a failed conversation. Then the editor chooses the live version, runs everything on it, goes back to the draft, reads that the failure is new and follows the link in the conversation to its dataset. A changed draft makes the result out of date, a failed read offers Try again, and a tester only reads |
| `test_settings_page.py` | Voice drop-down, ranges, separate drafts, read-only when the runtime is down |
| `test_channels_page.py` | The v2 Channels page: sections, voice cards and filter, voice samples (one at a time, stopping, failed and missing clips), change marks, confirmation, keyboard publishing, and Service health with one service down, a failed check and Retry, and a jump to Service during an outage |
| `test_controls.py` | Fixture-only gallery, shared controls and sample compositions in both themes |
| `test_theme.py` | Light and dark theme: OS default, the theme button, persistence in this browser, first paint (including the painted background of every view while the session answer is held), graph redraw (each edge and its arrowhead), graph node text and badges at 4.5:1 on their painted fill, dialogs, focus ring, forced colours, reduced motion, the `--btn` and `--control-line` styles, and each view's content and look in both themes |

The theme also has unit tests that run in the quick tier. `tests/unit/test_theme.py` measures every
pair in `theme.TEXT_PAIRS` (at least 4.5:1) and `theme.GRAPHIC_PAIRS` (at least 3:1) in both
themes, blending translucent tokens over the surface they sit on first. It also checks that each
pair the design failed now passes, and that white text reads on every `--btn` stop.
`tests/unit/test_theme_css.py` checks the stylesheet that `theme_css()` writes, and holds the
literal-colour guard. The guard rejects hex colours, colour functions and CSS colour names in style
values under `management_app/pages/` and `management_app/components/`. It checks complete Python
style expressions, including conditional branches and nested calls, as well as embedded CSS and
JavaScript. That includes assignments such as `element.style.backgroundColor = "#123456"` and calls
such as `element.style.setProperty("background-color", "#123456")`. It ignores ordinary text and
URL fragments. Use `theme.var()` instead of literal colours.
`tests/unit/test_typography_tokens.py` also guards application-owned font sizes, weights, and
families in Python and embedded CSS/JS.
It accepts registered typography tokens written as `theme.var("fs-14")`, an imported `var("fs-14")`,
or CSS `var(--fs-14)`, and verifies that legacy type tokens keep their values in both themes.

### Test Lab verification

Use the [prepared management runner](#running-management-tests) and the
[product validation](../specs/346-test-lab-page/quickstart.md). Run
`frontend`, `quick`, `check` and `test` sequentially. The local editor double
serves the [product page](management-frontend.md#test-lab-page) when it runs Console v2.
Use synthetic identities, fake media and the local runtime double. Do not
target a deployed console or collect caller content as evidence.

For the [revision choice](configuration-guide.md),
`tests/integration/test_test_copies.py` covers the frozen copies of a draft.
`tests/integration/test_test_revision_boundary.py` runs management's permits and
endpoint against the runtime's own permit check, configuration client and
reservation: a draft test beside a live test, two editors with drafts, a copy that
is gone or changed, and an older runtime that refuses the permit.

For the [replay and comparison](management-frontend.md#test-lab-page),
`tests/browser/test_test_lab_replay.py` runs the pairing and the replay without a page: other
agents or tools, incomplete steps, a failed or too long turn, a full runtime, more than 20
turns, stopping in the middle of an answer and leaving. On the real page it covers one keyboard
journey in both themes and at 320 px, and a voice session on a draft that changes afterwards.
`tests/unit/test_test_replay_state.py` covers what each role is offered, a changed draft, a
version that is gone or can't be read, and a question closed during its check. The [feature's
validation](../specs/159-test-lab-replay-compare/quickstart.md) lists the steps by hand.

Exercise the keyboard journey at 320, 767, 768, 1180 and 1181 px in both
themes with and without reduced motion. Check focus return, the Trace tab before
and after a turn, announcement mutations and both replacement directions. Verify that a
missing receipt blocks restart, that the private marker stays out of shell
traffic, storage and diagnostics, and that teardown stops the owned host.

For rollback, restore the previous matched frontend, server, settings and
reviewed fingerprint. Recheck sign-in, roles, the bookmark, Start, Stop and
departure. Compare base, proposed and restored wheels, image inputs, routes,
built assets and every environment, including `int`. With no selection expect
today's test page, with an invalid one a refused start, never the new page.
Only a matched Console v2 shows it. Repeat when the base or packaging changes.
Missing evidence blocks merge; no migration or live rollback is needed.

Browser tests do not verify actual speech output or physical devices. Before
release the page owner checks real devices, screen-reader output, WCAG 2.2 AA
and visual fit. Before first activation or any affected live work, whichever
comes first, the page owner records both independent domain decisions,
redacted evidence and blocker resolution against the resulting revision in
[#299](https://github.com/PerfectThymeTech/allegro/issues/299). For `int`, the
maintainer decided on 2026-12-28 to use Console v2 for tests with made-up data
while both decisions are still open. Neither this page nor a shell rollout
authorizes any other live work.

### Shared controls gallery

With the locked environments and Chromium prepared, run from the repository root:

```bash
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py test
```

The browser fixture signs in as `controls-editor` on the management origin and opens `/gallery`
on the fixture UI origin. Never target a deployed console. To inspect the examples, start
the [interactive editor](development-setup.md#published-browser-test-setup), sign in with
the emitted fixture URL and open `/gallery` on that same origin. Use the theme
button to check all six groups and **Run setup**, **Conversation timing** and **Agent editor**
in light and dark without losing edits.

The unit suite checks fixture isolation, [control contracts](management-frontend.md#actions-and-form-controls)
and UTF-8 counts. The theme checks above include disabled text and control boundaries. In
Chromium, check Tab order, keyboard and pointer input, visible focus, 24×24 px minimum targets
at 320 px width, forced colours and reduced motion (including popups). The disabled and busy
matrix checks skipped Tab stops and unchanged values, selections, navigation and action counts.
In **Delayed owner replies**, hold a first edit, edit again and deliver the held reply.
Text, byte feedback, slider and stepper must keep the newer edit. **Reset to held values**
must restore the first values even if the owner just echoed them. Delivering a pre-reset
reply must not undo the reset.
The counter must update within 100 ms of input. For a 4,096-byte field, expect a warning at
3,687, valid text at 4,096 and an error without truncation at 4,097. Toast tests use a
controlled clock for replacement, hover and expiry. At 320 px, Tab to a button positioned
behind a hovered toast. The button and its focus ring must clear the toast in both the page
and a nested scrolling panel, without moving the toast or repeating the status update.
If the panel is too short to expose the ring above the toast, its outer scroll container
must move the panel rather than scroll the button out of it.

Browser assertions verify live-region changes, not speech. Repeat with a screen reader in both
themes and record browser, assistive technology and results, not field contents:

1. Check names, roles and states, “Working” on **Run checks**, stepper value changes and field
   descriptions. Listen for one overflow announcement, none on further over-limit edits, then
   another after returning to the limit and crossing it again.
2. Activate **Complete two actions**. Only “Sample preferences saved.” should appear and be
   spoken once. The earlier result should never play later.
3. Activate **Run checks again**. After its announcement but before dismissal, activate
   **Save preferences**, then repeat **Save preferences**. Hear each displayed replacement
   once, even with identical text. Focus stays on the trigger.
4. Hover through a replacement and past the old deadline. Leaving starts a fresh 3.4 seconds
   without repeating speech. The outcome remains visible after dismissal. **Simulate failure**
   shows an inline error, not a toast.

### Display gallery

After [development setup](development-setup.md), prepare the frontend and Chromium once.
Run these suites serially from the repository root; each builds its own frontend.

```bash
uv run --project code/tools --no-sync python code/tools/scripts/ci.py frontend
uv run --project code/tools --no-sync python code/tools/scripts/ci.py test
```

`gallery_host` uses `editor_host_factory` with a local fixture identity and synthetic data.
Only `tests/editor_app.py` registers `/gallery`; the product export must not include it.
The suite checks the catalogue and the dataset, Service health and conversation examples
against independent expectations. The same page and theme switch serve both sections. Verify
shared chips in facts and all three examples, clipboard Copy, card actions, small Retry and
the controls section's design icons, cards and tiles. Switching themes, selecting a dataset and
refreshing the sample must not fetch data. Compare all 52 symbols at four sizes with the
[design reference](https://github.com/PerfectThymeTech/allegro/pull/188#issuecomment-7712461953).

- Control the browser clock: a pending area is silent at 999 ms and shows **Loading** at
  1,000 ms. Complete early, then exercise failure, repeated **Retry**, recovery and empty
  results. Check for leaked error detail and changes to the other area.
- Fix the year and browser zone, not the server zone. Check Berlin winter and summer,
  UTC, Kathmandu and New York, including local midnight, New Year, invalid input and a
  12-hour locale. Confirm Status shows e.g. `11 Nov, 11:00:00 CET` and updates on refresh.
- At 1181, 1180 and 320 CSS px, check reflow, local table scrolling, visible unobscured
  keyboard focus and 24 CSS px targets or equivalent spacing. Repeat with reduced motion
  and forced colours. Exercise the [grid keys](management-frontend.md#tables-and-selection)
  and verify focus, selection and removal independently in two grids.
- For a manual pass, use the [interactive editor](development-setup.md#published-browser-test-setup)
  and open `/gallery` on the fixture origin after sign-in. With a screen
  reader, verify heading levels, KPI judgement, column names and selection, individual
  pressed buttons, facts, check states, meter values, timeline order and the Audit log name.
  Record the browser, screen reader and results; accessibility snapshots alone are not speech.

#### Charts and audio visuals

Use the same fixture session for the [chart examples](management-frontend.md#charts).
`tests/unit/test_charts.py` and `tests/unit/test_audio_visuals.py` cover calculations,
invalid inputs and peak privacy. `test_traffic_gallery` exercises the rendered section:

1. Match the solid and dashed header keys to the lower and combined lines. Read the
   peak **101 at 16:00**. Tab to **Show data**, press Enter and check all 24 rows,
   including **63 + 38 = 101**. Switch themes with the table open.
2. Resize down to 320 CSS px and back. Check focus, unclipped chart labels, local table
   scrolling and no reload or data request. Close the table with Space. Check contrast
   against the actual tracks, bands and tinted cells in both themes.
3. Without relying on hue, identify the routing warning, over-target percentile, nested
   trace step, divided sequence, missing cases and judge agreement. With reduced motion,
   confirm the 66-bar and compact clips retain their durations, the wave is static and
   the typing dots stay fully visible. Never record peaks.

For a manual screen-reader pass, confirm the trend and peak, table names and row/column
headers, gap and agreement meanings, and each duration and activity once, not individual
bars or dots. Record revision, browser, assistive technology and results separately from
automated checks. This fixture does not qualify real audio or consuming pages for release.

## Actual-image smoke scans

`code/tools/scripts/test_images.py` (the **Linux image health and browser smoke** CI job) creates a
Trivy cache first, then builds the runtime and management images (the latter with its
`PUBLIC_API_URL` build argument), scanning each immediately after its build and before any container
starts. The image audit (`audit_dependencies.py --images`) shares the `scan_image` helper: both use
the same digest-pinned Trivy image, vulnerability scanner only, `HIGH,CRITICAL`, exit code 1 and
JSON output. The report must contain an Alpine `os-pkgs` result; clean results may omit
`Vulnerabilities` or set it to `null`. Scanner errors, malformed or incomplete reports, and any
finding fail the run. Smoke cleanup removes only created containers, images and cache, attempts
every removal, and preserves the original error with cleanup failures as notes (or raises the first
cleanup failure if there was no original error). `code/tools/tests/test_image_scans.py` checks the
scans, shared arguments, failure cases and cleanup with a stubbed Docker.

## In-process end-to-end journey

`code/e2e` composes the runtime and the management app from their live settings in one process, with
fake stores, a local identity authority and a streamed model. One test publishes a configuration, reads
it as a tester application, requests a signed ticket, runs a text turn through the console socket and the
runtime, and checks the stored history and the one correlation id in both apps' events. The suite also
exercises voice and recording. To reproduce the CI job from a clean checkout, run from the repository root:

```sh
uv run --project code/tools --locked python code/tools/scripts/ci.py e2e
```

The outer command prepares the locked tools environment. `ci.py e2e` runs the full suite in
`code/e2e` with `--locked`, installing both apps from local paths. The fixture disables frontend
compilation and rejects frontend package installation. The journey doesn't use Node, separate app
environments or Terraform, so it skips Node setup and `ci.py prepare`. A missing or invalid lock
or a failed test fails the job and blocks `Project checks`.

If a prerequisite is missing, restore the pinned Node setup and `ci.py prepare` steps from the
native job before `ci.py e2e` in `.github/workflows/ci.yml`. Revert the matching workflow test
expectations and these instructions together, then rerun CI without relaxing either lock.

To run the journey beside the other tests without its own environment, use the management environment:
`uv run --directory code/management python -m pytest ../e2e/tests`
borrows the runtime's source and packages from `code/backend/.venv`.

Where the public package index is unreachable, install the same locked environment through a mirror that
you set in your own shell (see `code/.local`, which is not committed). The lock is never rewritten: export
its hash-pinned requirements to a temporary file and install them with hash checking, so the mirror can
only serve the exact files the lock names. From `code/e2e`:

```powershell
uv export --frozen --no-header --no-emit-package caller-runtime --no-emit-package caller-management --no-emit-package caller-e2e --output-file $env:TEMP\e2e-requirements.txt
uv venv --python 3.15.2 .venv
uv pip install --python .venv\Scripts\python.exe --require-hashes --no-deps -r $env:TEMP\e2e-requirements.txt
uv pip install --python .venv\Scripts\python.exe --no-deps ..\backend ..\management
.\.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider
```

Do not run `uv lock` or `uv sync --locked` with a mirror set: the lock names the public index, so they
either fail or rewrite it. `ci.py check` rejects a mirror host in any committed file.
