# Implementation Plan: Measure Foundation CI delivery without weakening checks

**Branch**: `copilot/ci-measure-delivery-latency` | **Revised**: 2026-12-18 | **Spec**: [#226](spec.md)

## Summary

Land the disabled tools in #236 first. Replay supplied history, measure
isolated local test commands and exercise policy and shadow cases offline.
Nothing routes or skips tests. The diagram shows
the **eventual** integrations, not the effect of merging #236. See
[research and rejected alternatives](research.md).

```mermaid
flowchart LR
    E[PR including ready / group / main / dispatch] --> F[Foundation CI]
    F -. run requested .-> K[Trusted default-branch controller]
    M[GitHub run and PR metadata] -->|Verify then recheck| K
    K -->|Cancel by ID only| O[Proven older Foundation run on same PR]
    F --> N[Native Ubuntu]
    F -->|Before 253 only| L[Native Windows]
    L --> P
    F --> I[Images / Terraform / journey]
    N --> P[Project checks]
    I --> P
    F -->|Since PR 235| G[Candidate package history]
    G --> P
    F --> H[Harness checks and Dependency review]
    X[Nightly or manual Windows] -. separate diagnostics .-> R
    X -. nightly only for profiling decisions .-> B[Optional profile from PR 238]
    N -. existing PR management run .-> B
    F -. clocks and observations .-> R[Read-only delivery report]
    P -. result .-> R
    H -. results .-> R
    S[Applicable SDD and independent checks] -. results .-> R
    B -. optional drill-down .-> R
    R --> D[Validated short-lived slices]
    D --> W[Weekly summary]
    R --> C[On-demand output]
```

The report has no path back to a gate. Keep the existing dispatch
trigger intact; no dispatch is needed for this feature.

## Evidence

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, data, access, security", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

Rationale: An offline reader over supplied history separates queueing from execution without adding load or risk to the checks it measures. [Research](research.md) records the rejected alternatives. Live collection, receipts, cancellation and draft selection each need their own reviewed PR.

Checks: The [offline quickstart commands](quickstart.md#offline-checks-first): pytest on `test_ci_delivery.py`, `test_ci_observe.py`, `test_ci_policy.py`, `test_ci_impact.py` and `test_static_checks.py`, then `check_action_pins.py`, `ci.py check` and `verify_docs.py`.

Flow: The Summary flowchart shows the eventual path from GitHub events through Foundation CI and `Project checks` to the read-only report. In #236 only supplied files enter the reader, and nothing flows back to a gate.

Layout: The Markdown report has one section per event class and workflow revision with a job table, followed by the phase table, the optional shadow comparison and the run and gap lists. JSON carries the same data.

Reading order: Queue and execution time per event class come first, with the last required result, runner minutes and cancelled share. Phases by job, the shadow comparison, individual runs and gaps follow.

Accessible use: The report is plain Markdown with header rows and uses words, not color, for provisional, unavailable and incomplete figures. The text under "Reading a delivery timeline" in [the testing guide](../../docs/testing.md#reading-a-delivery-timeline) explains the diagram without needing to see it.

Diagram: The Summary flowchart shows the integrations. The Mermaid timeline in [the testing guide](../../docs/testing.md#reading-a-delivery-timeline) shows the measured intervals from run creation to `Project checks`.

Diagram index: The timeline has its own heading, "Reading a delivery timeline", in [the testing guide](../../docs/testing.md#reading-a-delivery-timeline), next to the commands it explains. [The process guide](../../docs/process.md) links the harness diagrams only, so it needs no entry.

Impact: Merging #236 affects only maintainers who run the offline tools. Workflows, triggers, permissions, required checks, test selection, runner demand and API use stay the same.

Rollout: Merge the tools inactive. Separate PRs W1 to W5 in the integration register add live use, each with its own approval. The four deferred reviews and both #232 proofs come before the first activation.

Success and failure checks: Fixture replays must match known totals and give the same weekly and on-demand figures. Missing, oversized, malformed or ambiguous evidence must become a visible gap or exclusion, a full selection or no cancellation, never a pass.

Recovery: Remove the four `ci_*.py` modules, their tests and their section of the testing guide. No migration, remote state, schedule or setting needs undoing. A later integration is rolled back by disabling its own workflow.

## Technical Context

Python 3.14 in the locked tools environment, standard library for the
portable reader and counters, existing pytest, unittest, PyYAML, Ruff,
actionlint and documentation checks. GitHub-hosted Windows and Ubuntu,
Actions history and summaries under repository retention, ephemeral
runner files and short-lived reporting-only artifacts. No database, new package, cloud resource, Azure quota
or Terraform change. Design for hundreds of runs per day, bounded API
usage and **under 10 seconds added wall time per job**, not on average.

## Constitution Check

Pre-design and post-design checks against [the constitution](../../.specify/memory/constitution.md):

| Principles | Design constraint and validation |
| --- | --- |
| I, IV–VI, VIII, XVII–XVIII | Existing delivery platform only; no runtime, model, UI, infra or live workloads. |
| II, VII, XV | No privileged PR code, secrets, log ingestion or caller data. Validate hostile observations, pin actions to verified release SHAs with version comments, preserve audits and scans. |
| III, IX | Test each interface before wiring it; maintain `docs/testing.md` with interval diagram, commands, limitations and rollback. No reduction in required coverage. |
| X–XI, XIII–XIV, XVI | Enhanced: candidate trust, cancellation authority and runner/API cost. Under v8.0.0 the changed commitments and all four review deferrals require renewed explicit approval. No shared defaults, generated assets or rule changes. |

**Ownership and approval.** CI maintainers own the inactive tools, offline
tests and documentation in #236. No workflow edits, new permissions,
dispatch, live cancellation or selection. No Azure, Terraform or call-path
change. T031 removed the GitHub fallback from [the reader](../../code/tools/scripts/ci_delivery.py)
and ambient writes from [the observer](../../code/tools/scripts/ci_observe.py).
Verify continued isolation against the current base before merge.

### Disabled increment proposal (X and XI)

Keep the bounded
reader and report logic with a required, supplied offline source. No
credential lookup, network default or public live command. Keep the
observer and its process tests in a disposable, network-free test harness
with explicit inputs and private sinks. Restore production producer entry
points to the reviewed base behavior; no ambient setting, plugin registration
or import may turn collection on. Retain all existing tests and assertions,
exercising observer success and failure with explicit test injection instead
of a live switch. W1 and W2 own any future wiring. Remove the isolated
tools to undo the change; no state migration or remote cleanup is needed.

Only the four Enhanced design reviews in [the ledger](gates.md#proposed-review-deferrals)
may move past implementation and merge. This requires one explicit human
decision on the revised scope, design, tasks **and each deferral**; until
then the prior review requirement remains. All four owners must independently
record decisions on the resulting revision and resolve findings before the
first activation **or any affected live operation**, whichever comes first,
including a manual provider read, producer use or live qualification.
Each operation needs separate human authorization. Uncertain isolation,
reversibility, missing proof or scope expansion stops work for review and
renewed approval. No deferral of CI, independent code/spec review, offline
qualification or human merge. Quota pressure means incomplete reporting; on
uncertain cancellation accept overlap rather than risk losing validation.

## Integration register

[Q3](https://github.com/PerfectThymeTech/allegro/pull/236#issuecomment-7801354524)
confirms accountable roles, not individual assignments or independent reviews.
Record decisions in [the ledger](gates.md) at the applicable review deadline.
The [tools handoffs](tasks.md) do not require these workflows to land first.

| Integration issue / accountable role | Depends on | Required evidence in that integration PR before merge |
| --- | --- | --- |
| W1 [#263](https://github.com/PerfectThymeTech/allegro/issues/263) · Foundation producers — CI integration maintainer | Landed #236; coordinate [#238](https://github.com/PerfectThymeTech/allegro/pull/238) T024 recognition only | `ci.yml`: real summary and sanitized notice round-trip including a failing producer, job/attempt/checkout binding, counts and cache states, unchanged exits, <10 s total overhead per job. No profile upload. |
| W2 [#266](https://github.com/PerfectThymeTech/allegro/issues/266) · Scheduled reports — CI reporting maintainer | Landed reader and W1 observations | `ci-delivery.yml`: bounded read-only hourly slices, trusted provenance, expiry and gap recovery, weekly/CLI parity at one cutoff under quota, pinned schedule and no validation dispatch. Live schedule verification stays with #232. |
| W3 [#262](https://github.com/PerfectThymeTech/allegro/issues/262) · Candidate validation — CI check-policy maintainer | Landed tools, [#253](https://github.com/PerfectThymeTech/allegro/pull/253) and applicable [#235](https://github.com/PerfectThymeTech/allegro/pull/235) inventory | `ci.yml`: distinct full ready runs even on unchanged heads, preserve group/main, verify actual named receipts and negative reducer cases including drafts. No separate Windows substitution, duplicate history or change to independent checks. |
| W4 [#264](https://github.com/PerfectThymeTech/allegro/issues/264) · PR cancellation — Actions security owner | W3 isolation and landed offline decision logic | `ci-cancel.yml`: trusted default-branch identity, least privilege, no PR code/artifacts, repeat metadata checks, older-ID-only requests against a fake writer, no action on ambiguity. Disabling it preserves validation. |
| W5 [#265](https://github.com/PerfectThymeTech/allegro/issues/265) · Draft shadow — CI integration maintainer with [#230](https://github.com/PerfectThymeTech/allegro/issues/230) catalog owner | W1, W3, landed classifier and usable timing baseline | `ci.yml`: observed draft selection alongside unchanged full execution, conservative fallbacks, actual vs projected costs, first failures, misses and exclusions. No enforcement path. |

Each needs its own branch, PR, ledger and approval citing the approved
parent revision. Serialize W1, W3 and W5 `ci.yml` changes through one CI integration
maintainer. Require safe defaults, regression and full-suite evidence per
increment. CI maintainers own separate human activation decisions; new
capabilities stay off absent authorization. Record pending work, revisions,
evidence and activation state under [#232](https://github.com/PerfectThymeTech/allegro/issues/232)
even if merging #236 closes #226. Neither #232 nor [#241](https://github.com/PerfectThymeTech/allegro/issues/241)
is a substitute for the integration issues. #241 is enforcement only.

## Project Structure

### Documentation (this feature)

[Data and metrics](data-model.md) · [CLI, observations and impact rules](contracts/delivery.md)
· [Validation guide](quickstart.md). The task breakdown follows design.

### Source Code (repository root)

| Location | Responsibility after approval (workflow rows are separate PRs) |
| --- | --- |
| `code/tools/scripts/ci_delivery.py` | Normalize attempts, join signals, calculate and render reports. |
| `code/tools/scripts/ci_observe.py`, `ci.py`, `test_images.py`, `verify_terraform.py`, `run_pester.py` in the same directory | Test observer boundaries offline; no delivery hooks in normal commands. |
| `code/tools/scripts/ci_impact.py` | Pure change classification and retrospective comparison. |
| `.github/workflows/ci.yml` | Existing producers, summaries, triggers, concurrency and candidate gate. |
| `.github/workflows/ci-delivery.yml` | Bounded read-only collection and weekly reporting. No browser or validation workload. |
| `.github/workflows/ci-cancel.yml` | Trusted default-branch controller, separate from validation and reporting. |
| `code/tools/scripts/ci_cancel.py` | Pure decision over supplied metadata snapshots. Only W4 may add a live adapter or request cancellation. |
| `code/tools/tests/` | Fixture-based contracts, workflow structure and negative gate tests alongside `test_static_checks.py`. |

## Delivery sequence

### 1. Observations and reports (US1)

Build the offline reader first. Preserve the historical mappings. For
each landed workflow revision verify its actual file blob and event set
against the [four inventory cases](contracts/delivery.md#candidate-inventory)
before registering it. Replay unknown revisions after verification; never
promote a proposed digest or silently pool unlike runs. For each attempt, map known job and step
names to stable IDs. Use monotonic intervals for work hidden inside a
step (notably backend vs management and image build vs smoke vs scan).
Observe pytest outcomes in the existing invocations, Terraform JSON
summaries, Pester result counts and harness unittest results without
changing discovery, flags, fail-fast behavior or exit codes. Count the
deliberate failure probe separately from real failures. Instrumentation
errors must never turn a failed check green or a successful check red.

In W1 each producer that executes must append a sanitized summary and a
fixed-schema notice. Use `always()` for cleanup when the runner survives.
Do not install tools in cleanup. Start from the run list, not notices:
retain even a cancelled run with zero jobs. Mark missing producer data
unavailable and distinguish not-started from interrupted work. Failed
emission is a telemetry gap, not a change in test status. Measure all
overhead including finalization. Do not count reporting as application work.

In W2 schedule bounded default-branch [collection slices](contracts/delivery.md#incremental-collection)
and a weekly reduction using the same normalization and metrics as the CLI.
Check gaps and newer attempts before closing each window. Only this
reporting workflow stores sanitized slices; never change Foundation CI
permissions, upload diagnostics or trigger tests for collection. Use a
bounded timeout, pinned actions, checkout without persisted credentials
and only `contents: read`, `actions: read`, `checks: read`. Never check
out a PR, restore its cache or execute artifact content in the reader.

### 2. Candidate validation (US2)

In #236 replay synthetic events, receipts and cancellation decisions only.
The following runtime obligations belong to W3 and W4.

Preserve `opened`, `reopened`, `synchronize` and the already landed
`ready_for_review`. Keep group `checks_requested`, push to `main` and
validated manual dispatch. Remove shared replacement groups for **all**
Foundation runs: even a pending ready run can otherwise be displaced
before its first step. Each ready event starts a fresh full suite, even
on the same SHA. No sleep, path filter or dependency on cancellation.

Use a separate `workflow_run` controller on `requested` for `Foundation CI`.
Only its cancellation job gets `actions: write`, with `contents: read`
and `pull-requests: read` for the trusted script and metadata. Default
all other permissions to none. Keep Foundation and reporter permissions
unchanged. Use a pinned checkout of just the controller script at the
event's default-branch `github.sha`, without persisted credentials.
Never check out PR code, restore caches, consume artifacts or run input
from the triggering workflow. Pass only the numeric run ID as data.

Apply the [PR cancellation contract](contracts/delivery.md#pr-cancellation)
under a bounded job timeout. Recheck GitHub evidence immediately before
targeting each older ID. On uncertainty, errors or controller outage,
allow overlap. Disabling this controller must leave every validation
intact. It cannot supply a gate result or dispatch a replacement.

Keep `Project checks` on `always()`. Use the reviewed [candidate inventory](contracts/delivery.md#candidate-inventory)
for that workflow revision and event, never just the jobs returned. The
core is Ubuntu native, images, Terraform and journey. Require the Windows
matrix leg only before #253. Its separate nightly/manual workflow never
feeds this gate. Independently, from #235 require
the existing `candidate-history` job as another direct dependency. Do not
create or rerun its origin scan. Verify each named result and one distinct
full-run receipt per required job or leg even on drafts,
including one output key per applicable native OS, never a last-writer
matrix value. Derive receipts from checkout's actual commit and the
terminal required step, not the observer. Validate in the existing
aggregator without executing upstream strings. Bind to the current
event, run, attempt and expected checkout SHA for that job. Missing, mismatched,
partial, non-success or malformed evidence fails with fixed job/reason;
if an entire run is cancelled it cannot supply a pass. Require a fresh
full run rather than accepting carried partial reruns.

`Project checks`, `Harness checks`, `SDD gates` and `Dependency review`
remain independent. Report the [last applicable result](data-model.md#cohorts-and-calculations)
by event without dependencies between top-level checks. Preserve existing `Dependency review` behavior
on group/main and validated dispatch, all scan steps, names, limits,
applicable platforms, permissions and required test commands.

### 3. Shadow evidence (US3–US4)

In #236 use supplied snapshots and observations only. W5 owns the live
diff, producer and pilot evidence.

After testing the timing path and coordinating bucket IDs with #230,
classify drafts using a complete snapshot of the event's base and head.
Each draft producer must record a selection. If it never executes,
retain the run without a prediction; exclude unknown comparisons. Never
feed the selection to triggers, `if`,
`needs`, commands or success conditions. Compare at observed granularity,
not simulated savings from unknown test order. Follow the [profile handoff](contracts/delivery.md#optional-producer-data);
keep #238 detail nested and optional. Coordinate changes serially with
#238/#242. No changes to host lifecycle or lane count.

### 4. Acceptance and rollout

Before #236 merges, require the [tools checks](quickstart.md#pre-merge-evidence-after-approval):
inactivity including upgrades and rollback, regressions, simulated-quota
fixture parity, interrupted-run and report-field checks, real isolated
observer overhead under 10 seconds per job on success and failure, and the
full existing candidate suite, scans and reviews. Missing proof blocks merge.

**Before first activation of any #226 capability**, CI maintainers must
complete the [two pending #232 checks](https://github.com/PerfectThymeTech/allegro/issues/232#issuecomment-7847005214)
against the resulting revision: independent comparison of real sanitized
history for the same UTC window and cutoff, including separate scheduled
and manual Windows observations, and a timed maintainer diagnosis in ≤120 s.
These are the only two proofs reassigned by Q11. Missing or failed proof
blocks activation, not the disabled tools merge under the revised scope.
The [proof procedure](quickstart.md#before-first-activation) requires no
new workflow. No simulation substitutes for either result. Review and
authorization before any affected live operation still apply independently.

After integration and authorization, CI maintainers under #232 verify actual weekly execution,
at least 30 comparable organic runs per event class and matched periods
around confirmed upstream checkpoint batching before considering #241.
Missing samples stay provisional. On lost signal or missed failure, retain full execution,
invalidate the pilot recommendation and document immediate restoration
of full execution for any future #241 rollout. If telemetry interferes,
remove the optional observation and schedule, retaining mandatory checks,
fresh ready runs and protected non-PR runs.
