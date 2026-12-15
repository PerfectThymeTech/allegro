# Evaluation records and invariants (v1)

These are logical records, not new application tables. Reject duplicate or
unknown fields, non-finite numbers, implicit conversions, secret-like values
and malformed identifiers. The existing delivery reader's 128 KiB file cap
still applies. Do not put live values or example approvals in the defaults.

## Evaluation environment and evidence

Field groups: `Environment.mode`, `Environment.region`, `Environment.names`,
`Environment.language_tier`, `Environment.capacity`, `Environment.release`,
`Environment.sizing`, `Environment.evidence`; each `Evidence.category`,
`Evidence.owner`, `Evidence.observed`, `Evidence.expiry` and `Evidence.value_or_ref`
is governed by the rules below.

`app_environment.synthetic_evaluation` in `int.tfvars.json` is absent/off by
default. Only `int` in `swedencentral` can opt in. A reviewed `enabled` record
contains unique account and job names, Language tier, model capacity units,
the release binding, sizing and evidence below. `retire` is an explicit
delete-only request tied to the last deployment, not an alternate enable mode.
Do not accept an arbitrary image repository, endpoint, runner or model selector.

Each evidence item has a unique fixed category, platform owner, observation
date, optional earlier expiry and a non-sensitive value or opaque reference.
Dates are ISO calendar dates in UTC. Reject future observations, expiry before
observation, age >30 days or today after expiry at **each** check. Day 30 passes
only if still valid. Changes to capacity, terms or workload assumptions
invalidate the whole sizing decision immediately. Compare the approved input
fingerprint and require the owner to re-confirm external facts at protected
apply; no date calculation detects a provider policy change on its own.

Required coverage (all items, for the actual subscription, region and release):

| Category | Required substance beyond catalogue availability |
| --- | --- |
| Model | Eligibility, `GlobalStandard` / `gpt-6-luna` / `2026-09-22`, exact deployment mapping, input/output/context limits, unit conversion, usable TPM/RPM and burst limits after reserving runtime capacity |
| Language | Independent English detection and text PII availability, tier, limits on documents, sizes, rates and usable headroom per operation |
| Network and identity | Both services' private endpoints, approved DNS mapping and tenant permission for distinct managed identities and least-privilege data actions |
| Handling | Data use, provider access, monitoring, retention and deletion compatible with remaining lifetime, storage and processing geography; global inference only |
| Sizing | Dated calculation from the above for CI plus the application, workload and price assumptions, input fingerprint and cost ceiling |

References alone cannot supply numeric inputs to a calculation. Missing,
superseded or insufficient items block creation and update. Review and bind
the exact record bytes via the delivery fingerprint. Neither listing a reviewer
nor supplying `approved: true` constitutes proof of approval.

## Capacity and cost

Per workload: `Sizing.r`, `Sizing.k`, `Sizing.d`, `Sizing.p`, `Sizing.maxima`,
`Sizing.concurrency`, `Sizing.time_budget`, `Sizing.sources`. Joint calculation:
`Sizing.reserve`, `Sizing.schedule`, `Sizing.prices`, `Sizing.cost_ceiling`,
`Sizing.fingerprint`.

For each workload `w` record conservative peak requests/minute `r`, maximum
estimated provider token charge per request `k` including allowed output and
reasoning, detection and PII requests/minute `d,p`, input/output/context maxima,
document counts/sizes, concurrency and time budgets. Include framing, segments,
source and output fields, bursts, application retries and simultaneous backlog;
CI never retries. Use measured or defensible upper bounds, not bytes as tokens.
Record source references and dates. All limits must be finite and positive;
counts integral, demand nonnegative and nonzero for each required operation.

- Recompute `Σr`, `Σ(r × k)`, `Σd`, `Σp` over **both** workloads. Each must fit
  the corresponding usable model RPM, TPM, detection and PII rate, including
  each shorter enforcement window and owner reserve. Check per-request and
  per-document maxima separately. Round up using the verified SKU conversion
  and prove both rates fit the selected units, not just subscription quota.
- For a reviewed suite of `N` model calls (`1..500`), require a feasible
  bounded schedule within 1,800 seconds including startup, independent checks
  and shutdown. `500 / 30` is an average, **not** a peak rate. Enforce rate
  limits before sending. Record the application backlog drain time from its
  residual capacity using [#119's method](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/specs/119-evaluation-foundation/research.md#sizing-by-model).
- Bound spend by summing worst-case input and output token charges at reviewed
  prices, capped Language transactions, replica CPU/memory × 1,800 seconds,
  trigger actions and bounded telemetry. List fixed endpoint, workspace and
  service costs separately. Reject an unanswered price, limit or affordability
  check. Live synthetic measurements can tighten, never waive, preflight.

## Reviewed revision

`Release.repository_id`, `Release.source_sha`, `Release.digest`, `Release.pr`,
`Release.review_id`, `Release.workflow`, `Release.control_sha`, `Release.run_id`,
`Release.attempt`, `Release.artifact_id`, `Release.checksum`, `Release.fixture_hash`,
`Release.expected_counts`, `Release.image`, `Release.scan`, `Release.model_version`.

Key: repository ID + exact source commit + immutable manifest digest. Bind
source PR number, independent review ID, workflow path and trusted control
SHA, build run ID and attempt, artifact ID and checksum, fixture/suite hash
and expected counts, image repository, scan result and model version. Use
lowercase full 40-hex Git SHAs and `sha256:` plus 64 lowercase hex digits
for OCI digests. Separate the archive checksum from the registry digest.
The release record is reviewed on main *after* publication; its commit, the
evidence fingerprint, Terraform plan hash, environment reviews and execution
reference form the audit chain. A changed binding requires new review.

## Execution and result

`Execution.job`, `Execution.name`, `Execution.dispatch`, `Execution.release`,
`Execution.status`, `Execution.deadline`; `Result.binding`, `Result.fixture_hash`,
`Result.model_version`, `Result.counts`, `Result.checks`, `Result.complete`,
`Result.verdict`.

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Refused: any gate fails or busy
    Requested --> Starting: exact binding and run approval
    Starting --> Observing: one fresh matching execution
    Observing --> Passed: validated result and matching completion
    Starting --> Failed: uncertain start or cancellation
    Observing --> Failed: incomplete, mismatched, cancelled or overdue
    Refused --> [*]
    Passed --> [*]
    Failed --> [*]
```

One execution per accepted dispatch, keyed by the job resource and fresh
execution name, bound to the GitHub run/attempt and release. Use a monotonic
deadline; no automatic retry or promotion of a failed run on late success.
The regional result contains the binding, actual model version, expected and
observed case/check counts, completion and verdict. No samples. Discard raw
responses in memory; retain only content-free diagnostics under reviewed
regional retention. GitHub receives only the [summary](contracts/evaluation.md#result-v1).
