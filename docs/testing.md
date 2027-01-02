# Testing

All tests run against controlled doubles; none reaches a live provider, a cloud account or a real
environment. No test is skipped or weakened for speed.

| Tier | Command | Content |
|------|---------|---------|
| Quick | `uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick` | Unit and contract tests that build no frontend and start no host |
| Full | `ci.py test` and `pytest code/tools/tests` | Every test, including integration, owned-host and browser cases (the required gate) |
| Checks | `ci.py check` | Lock, pre-commit (including `check_modules.py --strict`), Terraform verification and tooling tests |
| Checks for `specs/` | `ci.py check-specs` | The part of `ci.py check` that reads `specs/`; CI uses it for a PR where only `specs/` changed |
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

- **[Listening to a voice call](../code/management/tests/contract/test_caller_audio.py)** — Who may
  listen, what each listener hears, and that a slow one doesn't change the call. The call itself has
  its own [tests](../code/management/tests/integration/test_voice_calls.py), with a stand-in for the
  runtime.

  `uv run --directory code/management --no-sync python -m pytest -q tests/contract/test_caller_audio.py`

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
  every end. Only the owner reads and cancels such a run. Its calls are recorded
  only if its starter chose it. Also what runs, the calls and their minutes, the
  limits of 200 conversations and 20 calls, a cancel that ends a call while the storage is slow, one
  long run at a time over both pages, an outdated result, one that ends with its draft, all failed
  conversations, each sentence of the banner, and no text in logs. The start on the live version with an
  own draft, and a live run that is missing, damaged, not scored or cancelled. One
  [table](../code/management/tests/unit/test_quality_comparison.py) has every label of the comparison
  with the live version, and the [state of the page](../code/management/tests/unit/test_quality_state.py)
  has the choice, the order, the live numbers, the question before the
  start, and a new visit that closes the questions before a start and before a cancel.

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

- **[Status of a tool](../code/backend/tests/integration/test_tool_status.py)** — a text client that asks
  learns when a tool starts and ends: a slow tool, one that fails, two in a row, one after a handover,
  and a client that leaves meanwhile. Without the setting nothing changes, and a voice call sends no
  such event.

- **[Review of a prompt](../code/management/tests/unit/test_prompt_suggestions.py)** — when a review
  shows, and a table for each rule of **Apply** and **Undo**. CI has no model, so a maintainer
  [checks the quality by hand](runbooks/evaluation.md#check-the-review-of-a-prompt) with a
  [fixed set of 15 prompts](../code/management/tests/prompt_review_examples.json). A
  [test](../code/management/tests/unit/test_prompt_review_examples.py) checks the set itself.

  `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_prompt_suggestions.py tests/unit/test_prompt_review_examples.py`

  `uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_tool_status.py`

- **[Calls that one copy can carry](../code/backend/tests/load/test_call_capacity.py)** — a short
  version of the measurement with five calls for 15 seconds, against stand-ins for the models and the
  database. It fails if a call is refused or ends too early, never because a number got worse. Run it
  after a change to the start, sound or end of a call:
  `uv run --directory code/backend --no-sync python -m pytest -q tests/load/test_call_capacity.py`.
  The full measurement with up to 100 calls never runs in CI. Start it with
  `uv run --directory code/backend --no-sync python -m tests.load.capacity`, on a computer that does
  nothing else. It saves each run in `code/.local/capacity`; `--compare <file>` shows an earlier run
  next to the new one.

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
slower; the assertions themselves are the same.

A browser test never waits for a fixed time to let something happen:

- **Something happens:** wait for that condition with an upper limit, for example with `expect`,
  `page.wait_for_function` or `wait_until`.
- **Nothing happens:** wait for a later event that must have come by then, such as the answer to a
  request sent afterwards, or move the clock of the page with `page.clock`. Then check that the
  unwanted thing is absent.
- **Neither is possible:** a fixed time may stay, with a comment directly above it, of which one
  line starts with `# Fixed time:` and says why. The static checks reject `wait_for_timeout` and
  `sleep` without it.

Each console case (text and speech) runs as its own
manager identity, so a test session left in `cleanup pending` holds only that case's slot and does
not fail the cases after it. The speech cases use "Mute input" and "Mute output", which act only in the browser; there is no Interrupt button.

Markers: `quick` (fast tier) and `browser` (needs prepared Chromium). `--strict-markers` is on.

## Candidate identity

[Foundation CI](../.github/workflows/ci.yml) runs for each new commit of a PR, also while it is a
draft. Marking the PR ready starts no new run: the result of its last commit counts. A PR
tests the merge commit, not just the source head. A merge group tests its
group commit; a push to `main` tests the pushed commit. For a validated
manual dispatch, application jobs use the selected head while candidate
history checks its resolved PR test merge. A newer run on the same ref cancels
the older one through the workflow's `concurrency` setting.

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
[Windows validation](#windows-validation) leaves out the browser tests, so its newer runs
can't supply the full Windows observation.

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
The console tests without the browser tests and the documentation (`native`), the browser tests
of the console (`browser`) and the runtime tests and audit (`runtime`) run side by side.
`Project checks` requires success from all three, images, Terraform, E2E and candidate history;
cancellations, failures and missing results do not pass, and a skip passes only in the cases below.

In a PR where only files under `specs/` changed, compared with its base or with its last commit
that passed the whole workflow, `browser`, `runtime`, images, Terraform and E2E are skipped. The
job `Changed files` decides this; in doubt, everything runs. `native` then runs only what reads
`specs/`: the documentation check, the comparison of the published records contract with its approved
source, and `ci.py check-specs` (whitespace, secret scan, publication guard and the tooling tests
that read `specs/`). It leaves out the rest of `ci.py check`, the console tests and the proof that a
failing test is noticed.

The merge queue skips the same five jobs if a green CI run of the same PR has tested exactly the same
files outside `specs/`; if `main` moved since that run, everything runs. `native` always runs
completely there. A push to `main` skips the five jobs and `native` if the merge queue has just passed
for exactly this commit; a direct push runs everything. `Harness checks` is skipped in the same cases,
and in a PR that changes none of the files in `HARNESS_FILES` in `ci.yml`.
Candidate history always runs, and dispatches always run everything.

A new check that reads `specs/` belongs in `native`, as a step without a condition or in
`ci.py check-specs`. If a tooling test names a path below `specs/`, add its file to `SPECS_TESTS` in
`ci.py`; a test fails until you do. If it finds its files without naming a path, that test can't
notice it, and only the merge queue runs it for a change of `specs/`.

`Harness checks`, `Dependency review` and `SDD gates` remain independently required. No tests,
platform-specific feature acceptance or release evidence requirements change. Ubuntu success is not
Windows evidence.

[Windows validation](../.github/workflows/windows-validation.yml) runs at 02:17 UTC nightly
on the default branch (`main`). For a particular change, use **Actions → Windows validation
→ Run workflow** and select the branch, or run `gh workflow run windows-validation.yml --ref main`
with the desired ref. Confirm the run's actual SHA before using its result. The separate
`windows-2022` job has its own status and concurrency group. A failure turns that run red without
cancelling, satisfying or blocking required checks.

The job runs only what can differ on Windows, with the same locked steps as `native`: the
preparation, the checks (`ci.py check`) and the console tests without the browser tests. Nothing
runs the runtime tests, the browser tests, the documentation check or the dependency audit on
Windows, so there is no Windows evidence for them. The test of the failure handling has no step of
its own there, but the tests of the tools in `ci.py check` start `verify_failure_gate.py` once.

CI maintainers own missing runs and failures. Look at a failure first, then report it in a new
issue with the run, attempt, SHA, first failing step and matching Ubuntu result.
Reproduce on the same revision, distinguish infrastructure or flaky failures from confirmed
Windows-only regressions, and assign confirmed defects to the affected component owner.
Track severity, escape to `main`, detection delay and time to fix; escalate security or
release blockers immediately. Missing or cancelled evidence is unknown, not a pass.

### Reassessment and rollback

Before the suspension, when Windows still ran the full suite, 38 successful Foundation runs had
median **39:35** and p95 **46:08** to `Project checks`; Windows finished last in all 38.
Two successful first attempts on `5240b771` show why queueing and execution must be separated (times in minutes:seconds):

| Event and run | Windows queue / run | Ubuntu native queue / run | Project queue | Time to Project checks | Foundation runner minutes |
|---|---|---|---|---|---|
| [Merge group](https://github.com/PerfectThymeTech/allegro/actions/runs/49912067457) | 0:03 / 39:49 | 0:03 / 16:55 | 7:56 | 47:54 | 66.55 |
| [Main push](https://github.com/PerfectThymeTech/allegro/actions/runs/49921484514) | 7:50 / 47:03 | 11:40 / 22:12 | 18:38 | 73:36 | 80.17 |

Use Actions job creation to start for queue, start to completion for execution, and workflow
creation to `Project checks` completion for delivery. Runner minutes sum actual job execution,
not queue time or billed charges. These examples establish neither a regression rate nor savings.

CI maintainers should review confirmed escapes immediately and compare results in the issue of
the escape.
Match event, workload and cache conditions; pair Windows and Ubuntu by tested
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

With `live_drafts=True` the host uses the draft builder, guard and partition of the live console over the
Cosmos stand-in, instead of the synthetic partition.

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
| `test_frame.py` | Legacy and [synthetic INT v2](management-frontend.md#console-v2-candidate): seven bookmarks, exact sign-in returns, public HTML and URL privacy, role denials, Profile, sign-out, expiry, renewal, rollback and keyboard navigation in both themes across the sidebar, rail and 360 px Menu. While a page waits for the session, "Loading" is there once for a screen reader and takes no visible space, in both consoles and themes and in wide and narrow windows |
| `test_drafts.py` | [Drafts](management-frontend.md#draft-review) of the v2 console, with two editors: reviewing, updating and publishing by keyboard in both themes, unsaved edits, a new confirmation, a stale draft and discarding it. The state of the draft shows only in the header, is there once for a screen reader and doesn't move the title, in both themes and three window widths |
| `test_configuration_editor.py` | Community and Agent graph, rules and refusals, settings panels, Tools section, loading and errors |
| `test_command_palette.py` | The v2 [**Jump to** dialog](management-frontend.md#search-or-jump-to): permitted pages only, pages, agents and settings by keyboard in both themes, a failed read and a lost connection with **Retry**, an earlier opening's late answer, a second jump during the first, the shortcut beside fields and other dialogs, ⌘ K on a simulated Mac, private search text and the narrow icon. Also [**Help**](management-frontend.md#help): every shortcut it lists, in both themes |
| `test_studio.py` | Agent Studio of the v2 console: item states and lines, editing and publishing beside the canvas, links, page fit, the drawer, the leave warning of Test agent, the actions of the warnings, the navigation count after publishing, the Voice and Text views, zoom limits and keys, the minimap and what covers what, response times with 50 communities and 200 agents, the remembered view for each user, moving a card and showing an item without dragging, and keyboard-only editing, adding, fixing a warning, reading its count and finding the way in both themes |
| `test_studio_inspector.py` | Inspector of the Agent Studio: header, tabs and history of agents and communities, adding and removing handovers with their list, dialog and focus, input kept across tabs, how often typing sends an edit, **Try in Test Lab** with and without the tester role, **Copy** with exact line endings, and one keyboard journey in both themes and in the narrow drawer, through the prompt stack, its preview and the standard system bar to Channels and back |
| `test_prompt_review.py` | AI review of a prompt with the keyboard in both themes at 320 px: typing meanwhile, cancelling, a failure, the cards, applying, undoing and dismissing suggestions, the focus, a good prompt with only the summary, and nothing left after leaving the page |
| `test_lab_recordings.py` | The **Session** tab's recordings: waiting, playing, incomplete, not found, deleting, after a reload and for another tester |
| `test_test_page.py` | Text and voice console on `/test`, leaving during a test, role checks |
| `test_test_lab.py`, `test_test_lab_replay.py`, `test_test_console_formatting.py` | [Test Lab page of Console v2](#test-lab-verification), its replay and comparison, published console controls, safe formatting, announcements and cleanup |
| `test_lab_voice_status.py` | [Voice status](management-frontend.md#voice-status) of Test Lab, with the page's own code, a stopped clock and stand-ins for the sound: one voice test through every state with its announcements, and pauses, noise, silence, muted replies, a second request, an unknown event and every way a test ends |
| `test_lab_text_cue.py` | [Cue in a text test](management-frontend.md#cue-in-a-text-test) of Test Lab, with the page's own code, a stopped clock and a stand-in for the connection: one conversation from Send to a failed tool, two messages in a row, handovers, tools, late names, voice, a replay and every way a test ends. On the real page: one line with long names at 320 px, Axe in light and dark, dots that come to rest, nothing that moves with reduced motion, and the place of someone who has scrolled up |
| `test_lab_quieter_voice.py` | [Lower volume](management-frontend.md#quieter-while-the-caller-speaks) while the caller speaks, with the same stand-ins: down within 0.2 s and back up, with every packet played once, a long sound, an answer that stops, words right after a pause, a handover, an echo, a knock, muting the microphone or the voice, and every way a test ends. Two tests check with the browser's real sound functions that the volume never jumps while the voice is heard, and that it is full at once in silence |
| `test_lab_voice_bars.py` | The status line of a voice test on the real page at 320 px: bars that follow the microphone and come to rest, nothing that moves with reduced motion, Axe in light and dark, and the controls next to it stay in their place |
| `test_datasets.py` | Datasets page of the v2 console: a linked dataset after sign-in, a read-only tester, and an editor's keyboard journey through adding a case, a conflict, removing a case, the Coverage card and an older version. Another one downloads the template and imports a file: too large, nearly 1 MB with a bad line, a conflict and one saved version. A third one adds two audio clips after a refused file, plays both and jumps. A fourth one runs a single case, closes the dialog while the run goes on, reads the failed result and retries after an error. All four run in both themes and at 320 px |
| `test_save_case.py` | Saving test cases: one keyboard journey in both themes and at 320 px, from a test session that goes on while its dialog is open to the case on the Datasets page, and from a recorded conversation to a second case in the same dataset; neither button for a tester or without the evaluation setting; turns that were spoken; and none of the text in the logs. `tests/unit/test_save_case.py` covers the save itself: first saves and changes at the same time, unclear answers and refusals |
| `test_turn_judging.py` | Judging a turn: one keyboard journey in both themes and at 320 px, with no fitting judge, a pass, a fail and an error with **Retry**, another turn and back, a turn without an answer, and nothing left after a new session or a reload; no section for a tester or without the evaluation setting. `tests/integration/test_turn_judging.py` covers which judges are asked, the limits and refused requests |
| `test_session_caller.py` | Making a simulated caller from a test: one keyboard journey in both themes at 320 px, with the button before an answer, an error with **Try again** while the test goes on, the filled form, leaving it after the question, a second one from an ended test with the **New session** dialog open, and **Save**; no button for a tester or without the evaluation setting; a reply after leaving Test Lab neither redirects nor fills a later **New caller** form. `tests/integration/test_session_caller.py` covers whose session it is, the 30 seconds, unusable answers, late answers and what stays out of the logs |
| `test_status_page.py` | Browser-local Status timestamps, changed and missing history, runtime down, loading and Retry |
| `test_overview.py` | Console v2 Overview: both roles and no role, live revision states, Service health states, independent loading, and no button for a tester in **Release** and **Needs attention**. One keyboard journey in both themes covers an editor's draft in both cards, the refresh while visible or hidden, a slow status, failure and Retry, the page each button opens, and 320 px |
| `test_live_now.py` | Live now on the Console v2 Overview: counts and rows with a running clock, nothing running, failed refreshes before and after 30 seconds, a hidden tab, what the browser receives, the sidebar badge on other pages, the legacy shell, **Open conversations** by keyboard, and Retry by keyboard in both themes |
| `test_overview_kpis.py` | Overview time range and its cards by keyboard in both themes: figures, chart, shares, waiting times and announcements, a range change, return to the page, refresh while visible or hidden, missing community names or waiting times, failure and Retry, 320 px |
| `test_conversations.py` | Console v2 Conversations: a tester and no role, rows, **Audible p95** above the target and without a value, all agents in a tooltip and for a screen reader, **Show 50 more** and its failure, **Retry** for the rows and the number, search and filters with the keyboard in both themes, and the timeline: select, the heading without a time and the line with zone, start and duration, the four values, one announcement after the focus has moved on, **Retry**, a record that is gone and **Copy id**, with the keyboard in both themes; and **Export events**: a saved file and its count, the limit, a failure and **Retry** with the keyboard in both themes at 320 px, the disabled button, leaving the page during an export; and **Insights**: both findings with their actions, nothing found, and a failure with **Retry** with the keyboard in both themes at 320 px, no **Open Routing** for a tester, and no ids in the browser |
| `test_display.py` | Fixture-only `/gallery`: layout, KPIs, collections, icons, tables and selection, meters, charts and audio visuals, events, area states, time and sample compositions in both themes, and repeating checks that stay on time while the page keeps rendering |
| `test_judges.py` | The v2 Judges page: a link opened by a tester, the states without storage, with a failure and Retry, and an editor who saves, meets a conflict and leaves with unsaved changes. Where the focus goes when a dialog closes. On Judges and on today's configuration page: a change that the server hasn't answered yet isn't lost without a question. On Judges, an answer that arrives while that question is open neither asks again nor breaks the page. With the keyboard only, in the light theme and in the dark theme at 320 px: the starter set, a new judge, a change, archiving, the release gate of a rule-based judge with its pass rate, and the release gate of a judge that asks a model: the question before it goes on, the note on the page and in the list, also for a tester, and switching it off without a question |
| `test_callers.py` | The v2 Simulated callers page: a link opened by a tester who only reads, and the states without storage, without callers, with a failure and Retry. An editor saves, meets a conflict and never loses typed text without a question. One journey with the keyboard only adds, changes and archives a caller, in the light theme and in both themes at 320 px. Another one tries a caller, in the light theme and in the dark theme at 320 px: no free place, new messages in the polite log, a reload while it runs, the end, a tester who only reads, and a voice call from start to end with **Listen in**. The person who started a recorded call deletes its recording, with each answer of the server. With the same themes and widths, an editor runs all callers: progress, a reload that closes the question before a cancel, a cancel after the question, a second run, its result, a failed conversation, and a tester who only reads |
| `test_quality.py` | The v2 Quality page with the keyboard only, in the light theme and in the dark theme at 320 px: an editor reads how many calls a run makes and who gets no verdict, runs everything on a draft, sees the progress, cancels after the question, runs again with **Record the calls**, reads that the draft fails the gate, opens a failed call with the times of its transcript and plays it and a call that no judge failed, and deletes the recordings. Then the editor chooses the live version, runs everything on it, goes back to the draft, reads that the failure is new and follows the link in the conversation to its dataset. A changed draft makes the result out of date, a failed read offers Try again, and a tester only reads |
| `test_answer_times.py` | The time to the answer on the v2 Quality page, in both themes at 1440 px and 320 px: the values of both groups, the notes, the slowest conversation with the keyboard and back, **not measured** for a run without the times, and the form for the limits with the keyboard, also after a wrong value and a conflict |
| `test_live_drafts.py` | [Drafts in the live console](configuration-guide.md#draft-storage): one keyboard journey in both themes, from saving a prompt as a draft through a new sign-in, Test Lab, Quality and the release note to the published version. The live version stays the same until then, and Axe finds nothing on any page. The host makes the Quality results up; `tests/integration/test_live_drafts.py` runs Quality on the stored draft |
| `test_settings_page.py` | Voice drop-down, ranges, separate drafts, read-only when the runtime is down |
| `test_channels_page.py` | The v2 Channels page: sections, voice cards and filter, voice samples (one at a time, stopping, failed and missing clips), change marks, confirmation, keyboard publishing, and Service health with one service down, a failed check and Retry, and a jump to Service during an outage |
| `test_controls.py` | Fixture-only gallery, shared controls and sample compositions in both themes |
| `test_theme.py` | Light and dark theme: OS default, the theme button, persistence in this browser, first paint (including the painted background of every view while the session answer is held), graph redraw (each edge and its arrowhead), graph node text and badges at 4.5:1 on their painted fill, dialogs, focus ring, forced colours, reduced motion, the `--btn` and `--control-line` styles, and each view's content and look in both themes |
| `test_wcag.py` | What WCAG 2.2 AA adds, on every v2 page, the sign-in page and the shared menus and dialogs, in both themes at 1440 and 320 px: the focus is never completely covered, also not by the session warning, and every control is at least 24 px or far enough from the next one. Regressions check that undersized native disclosures and selectable table rows fail when too close to a neighbor. The file names its exceptions |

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
Both wait until the end of the replay is confirmed before they go back to the session. A third
test goes back earlier and expects the focus on the conversation.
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
exercises voice and recording, including a recorded call of a simulated caller that its starter plays.
With Console v2 on, `test_the_console_asks_the_runtime_when_a_voice_request_starts_and_ends` checks that
the console's settings reach the runtime and that both `request.status` events come back.
`test_the_console_hears_when_a_tool_of_a_text_test_starts_and_ends` does the same for text and
`tool.status`, with an agent whose tool is a stand-in.
`test_a_prompt_is_reviewed_through_both_apps` runs the review of a prompt from the console's service
to the one model request and back.
To reproduce the CI job from a clean checkout, run from the repository root:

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
