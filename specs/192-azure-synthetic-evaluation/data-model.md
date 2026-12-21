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
contains unique account, control app, private state and job names, Language tier, model capacity units,
the release binding, sizing and evidence below. `enabled` opts into
provisioning, not admission: the controller starts frozen. `retire` is an explicit
delete-only request tied to the last deployment, not an alternate enable mode.
Do not accept an arbitrary image repository, endpoint, runner or model selector.

In `Environment.names`, `model` and `language` are distinct account labels,
each 2–63 ASCII characters inclusive. Use lowercase letters, digits and
interior hyphens only; both ends must be alphanumeric. The limit applies
to the label, not the complete hostname. Reject rather than rewrite invalid
names. Controller, job and storage naming constraints are unchanged.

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
| Sizing | Dated calculation for CI plus the application, workload and price assumptions, input fingerprint and cost controls |

References alone cannot supply numeric inputs to a calculation. Missing,
superseded or insufficient items block creation and update. Review and bind
the exact record bytes via the delivery fingerprint. Neither listing a reviewer
nor supplying `approved: true` constitutes proof of approval.

## Capacity and cost

Per workload: `Sizing.r`, `Sizing.k`, `Sizing.d`, `Sizing.p`, `Sizing.maxima`,
`Sizing.concurrency`, `Sizing.time_budget`, `Sizing.sources`. Joint calculation:
`Sizing.reserve`, `Sizing.schedule`, `Sizing.prices`, `Sizing.cost_controls`,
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
  schedule strictly inside 1,800 seconds including approval, queueing, startup,
  independent checks, verification and a positive local cancellation margin, not cleanup
  confirmation. Recheck remaining time before admission. `500 / 30` is an
  average, **not** a peak rate. Enforce rate
  limits before sending. Record the application backlog drain time from its
  residual capacity using [#119's method](https://github.com/PerfectThymeTech/allegro/blob/177b4eed2327715da713d3336a0c94a0cae5cca9/specs/119-evaluation-foundation/research.md#sizing-by-model).
- Keep `Sizing.prices.per_language_transaction` as the existing field, but
  require a dated positive rate **per started 1,000-character text record**
  for each operation, conservative for both features. For each submitted
  document of positive billable length `n`, charge `ceil(n / 1000)` separately.
  Never round the combined length. Use the reviewed per-document upper bound,
  not payload bytes, tokens, or a truncated input. If the unit or maximum
  cannot be established, reject the estimate.
- For each workload separately let `m` be its `Sizing.maxima` and set
  `records = m.documents * ceil(m.document_chars / 1000)`. Its per-case
  floor is `k * per_thousand_tokens / 1000 + records * (m.detection_per_case
  + m.pii_per_case) * per_language_transaction`. Multiply the CI floor by
  `schedule.model_calls` and the application floor by `schedule.backlog_cases`,
  then sum. Include permitted application retries, failed and abandoned
  calls in those maxima. Do not change call counts, rate limits or settlement.
  Bind the billing basis as well as inputs in the sizing fingerprint so
  an old document-priced approval cannot silently survive a unit change.
  Compare exact decimal amounts without rounding down. Add once the
  active replica CPU/memory, control operations and telemetry. Separately
  include residual replica rate × time until actual shutdown, continuing
  controller, storage, endpoint, monitoring and service costs. Never treat
  1,800 seconds as a billing cap. Require finite positive CPU, memory,
  replica and timeout limits, dated rates, cost estimates for the planned
  run and residual hourly exposure, positive alert thresholds with currency
  and period, recipient and escalation route. Bind owner review to this
  configuration before activation. Missing controls block enablement;
  threshold breaches freeze new admissions and alert the owner. Reconcile
  actual charges separately; no guaranteed final bill.

## Reviewed revision

`Release.repository_id`, `Release.source_sha`, `Release.digest`, `Release.pr`,
`Release.review_id`, `Release.workflow`, `Release.control_sha`, `Release.run_id`,
`Release.attempt`, `Release.artifact_id`, `Release.checksum`, `Release.profile`,
`Release.fixture_hash`, `Release.expected_counts`, `Release.expected_calls`,
`Release.image`, `Release.scan`, `Release.model_version`.

Key: repository ID + exact source commit + immutable manifest digest. Bind
source PR number, independent review ID, workflow path and trusted control
SHA, build run ID and attempt, artifact ID and checksum, reviewed `smoke` or
`suite` profile, fixture/suite hash, expected case and check counts and exact
model, detection and PII call totals, image repository, scan result and model
version. Only `smoke` is admissible for the #192 worker at every gate.
`suite` describes the shared receipt protocol for isolated doubles and a
future separately reviewed #252 target, not a configuration option here.
Profile selection comes from the independently reviewed manifest;
the protected publisher binds it and the fixture to the image and release.
The reviewed sizing binds the schedule to those call totals. Use
lowercase full 40-hex Git SHAs and `sha256:` plus 64 lowercase hex digits
for OCI digests. Separate the archive checksum from the registry digest.
`Release.control_sha` identifies the publisher only. The release record
is reviewed on main *after* publication; its commit, the
evidence fingerprint, Terraform plan hash, environment reviews and execution
reference form the audit chain. A changed binding requires new review.

### Protected promotion

`Promotion.run_control_sha` is a nonzero lowercase 40-hex SHA of the exact
approved main dispatch revision. `Promotion.manifest_sha256` is the lowercase
64-hex SHA-256 of the exact deployed manifest bytes. Bind both to repository,
`int`, deployment identity and version, release digest, workflow, evidence
fingerprint and controller identity in the independently authenticated
promotion record. Neither value is a dispatch input. Never default one SHA
to another. Missing, superseded or unverifiable promotion means no run.

## Preservation proof

`Plan.class` (derived `preserve` for application-only or no-op),
`Plan.boundary_sha256` (canonical sorted, duplicate-free, type-preserving
protected snapshot), and the existing manifest fields bind the reviewed
saved bytes. Use a distinct manifest version for preservation only; an
old or missing class cannot authorize this path. Keep other classes separate.
Bind source, whole configuration, environment, state key, run and attempt,
creation time and plan digest. Do not persist credentials or raw state in
the manifest. Keep review materials in protected plan storage.

The trusted baseline includes state lineage/version and exact IDs and
configuration of every owned evaluation resource, the six `evaluation_services`
fields, release, images and sizing. Include shared environment, subnet, VNet,
routes, network rules, private endpoints, DNS records and links, ingress,
state protection, monitoring, alert routes, principals, federation, role
definitions and assignments, scopes, inherited and effective access. Require
complete dependency and consumer inventories including external dependencies.
Compare the same canonical snapshot against authenticated fresh observations
at both checks. Observation freshness and provenance are verified separately
from the stable digest. Missing, extra, stale, ambiguous or unreadable evidence
denies preservation. A plan alone cannot establish external state.

`Plan.root_data` is the protected, independently reviewed map of relevant
root read addresses to exact typed values, included in both reviewed and
freshly observed snapshots and bound by `Plan.boundary_sha256`. Its expected
membership is determined independently of the plan, within `ROOT_DATA`.
An empty map requires proven absence; omission is not an empty map.
Keep raw values in protected evidence only, never logs or manifest.

## Restart continuity

```mermaid
flowchart TD
    Boot[Restart with admission closed] --> Read[Read existing leased slot]
    Read --> Compare{Current version and full state match?}
    Proof[Independent authenticated deployment evidence] --> Compare
    Compare -->|Yes| Idle{Confirmed idle?}
    Idle -->|Yes| Gates[Recheck all ordinary gates and holds]
    Idle -->|No| Revoke[No resumed work or new claim]
    Compare -->|Missing or uncertain| Hold[Quarantine without repairing state]
    Hold --> Named{Already verified name and safe current fence?}
    Revoke --> Named
    Named -->|Yes| Stop[Only eligible named cleanup]
    Named -->|No| Owner[Retain slot and escalate]
    Stop --> Exit[Require corroborated exit and settled calls]
    Exit -->|Continuity or conflict unresolved| Owner
```

`Continuity.scope` identifies the protected deployment version, environment,
controller identity, job, slot and promoted release. `Continuity.version`
binds the authoritative latest generation, exact Blob ETag and lease identity.
`Continuity.state_digest` binds the complete canonical stored record before
any derived transitions: fence, owners, used dispatches and cancellations,
freeze, charges, rate history, operation and attempt, host, pending calls,
receipt, decision and cleanup. `Continuity.freshness` binds this verifier's
one-use challenge and bounded validity. For offline tests require an exact
challenge match and `issued_at <= now < expires_at` on the trusted clock,
including at the fenced transition. No reusable startup boolean or offline
fixture may select a live path. Require all four from an independent,
deployment-owned authenticated observation, never from the slot or caller.
These are logical offline inputs, not new secrets, stored fields or a live API.

`Execution.operation_ack` denotes evidence of a completed write for the
exact job, binding, fence, original owner, operation/attempt and host.
Distinguish this from proof that the observed state is **current** and
from permission to work. A visible write, host ID, process-local cache or
digest stored alongside the same replayable state proves neither independent
freshness nor successful acknowledgement. Keep the original owner immutable.
Use [restart rules](contracts/evaluation.md#restart-admission-and-cleanup)
for direct and asynchronous starts. No new persistence authority is selected.

## Execution and result

`Execution.app`, `Execution.name`, `Execution.dispatch`, `Execution.release`,
`Execution.status`, `Execution.requested_at`, `Execution.deadline`,
`Execution.nonce`, `Execution.fence`, `Execution.model_calls`,
`Execution.host_id`, `Execution.claim`, `Execution.decided_at`,
`Execution.cleanup`, `Execution.terminated_at`, `Execution.pending_calls`; `Result.binding`, `Result.fixture_hash`,
`Result.model_version`, `Result.counts`, `Result.checks`, `Result.complete`,
`Result.verdict`.

`Execution.stop_attempt` identifies a single cleanup attempt for the
original job, run, verified host, owner and fence. `Execution.stop_delivery`
is `unsent` (positively established), `possibly_sent` (including interrupted
handoff), or `acknowledged` (not proof of exit). Only current `unsent` can
be consumed once by conditional transition. Neither a local cache nor an
old, inconsistent or missing checkpoint proves an interrupted Stop unsent.
Never reset delivery on restart, late binding or duplicate cancellation.

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Refused: any gate fails or busy
    Requested --> Reserved: consume grant and acquire slot
    Reserved --> Running: single authenticated claim
    Reserved --> Failed: expiry, cancellation or uncertainty
    Running --> Passed: verified successful exit and joint proof before deadline
    Running --> Failed: expiry, cancellation, mismatch or incomplete proof
    Refused --> [*]
    Passed --> [*]
    Failed --> [*]
```

`status` follows the diagram. One opaque name binds the fixed job resource,
GitHub dispatch (run ID, attempt 1 and promoted run-control SHA), promoted release and
fresh nonce. Consume dispatch and nonce together across revisions; retain
markers through expiry plus clock uncertainty. The monotonically increasing
fence identifies one reservation. The ARM host ID is initially absent, then
write-once from that start. The claim is initially absent, then write-once
for the dedicated principal, challenge-bound process key, host ID and fence.
For asynchronous Start, `Execution.operation` holds only a validated opaque
non-secret reference in private state, its job/binding/fence association,
first acceptance time, immutable observation cutoff, next permitted read,
attempt count and in-flight marker. Never persist credentials or a raw URL.
`unbound → observing → bound` uses the original Start only. Until bound no
claim exists. Reserve each read with the record version and increment the
count before issuing it; only its matching completion may clear the marker.
An ambiguous attempt or lost continuity makes the operation unresolved,
not a fresh reservation. Persist revocation independently of identification.
Recovered or revoked bindings can transition only to named cleanup, never
to running. See [bounds](contracts/evaluation.md#original-operation-resolution).

Pending calls start empty. Add each unique provider reservation before send;
remove only on verified non-send, completion or confirmed remote cancellation.
An atomic model counter starts at zero, reserves before transmission and
never exceeds 500 or refunds a reservation. No automatic retry.

Original request UTC is the protected `run` dispatch creation time before
queueing. Deadline is exactly that time + 1,800 s, never reset. Persist it
with the fence before launch as the effective expiry of all permissions
and standing stop request for unfinished work. `decided_at`
is absent while pending; a pass requires verified joint completion and
matching successful termination strictly before expiry. A prior failure
wins. Otherwise any unfinished attempt is
failed **as of the deadline**, even if persistence is delayed. A late write
or untrusted timestamp cannot establish a timely decision.

Cleanup is independent of status. Reservation sets `cleanup=held`; completion
or abort moves it to `stopping`, uncertainty to `quarantined`. Only matching
terminal status, end time and expected exits for the exact execution (or
definitive non-launch) with no pending calls or delayed work move either
to `confirmed`, permitting release. `terminated_at` is absent unless exit
is corroborated; record the UTC end time even if after the deadline.
No timeout, lease or restart releases the slot or revises the verdict.
See [work cutoff and cleanup](contracts/evaluation.md#work-cutoff-and-cleanup).

The regional result contains the binding (including execution and fence), actual model version, expected and
observed case/check counts, completion and verdict. No samples. Discard raw
responses in memory; retain only content-free diagnostics under reviewed
regional retention. GitHub receives only the [summary](contracts/evaluation.md#result-v1).
