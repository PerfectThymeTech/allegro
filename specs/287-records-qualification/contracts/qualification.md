# Qualification and delivery contract

## Producer → verifier (FR-005–007)

Pin the reviewed #182 test-only exporter and its contract tests by full
commit SHA. A runtime reviewer other than its author reviews it. The tests
must show that the report matches the paired
benchmark's per-side measurements and outcomes below, without suppressing
either timing assertion. The exporter writes each result before the median
assertions run, so a failing run still yields a diagnosable result that the
verifier denies. Missing, skipped, failed or mismatched contract
tests block integration. Never reconstruct samples from log output.

Use versioned, bounded JSON, one result per native job. Require exactly
the measured inputs: repository, publisher receipt, runtime source SHA,
image digest, deployment SHA, environment, reviewed configuration
fingerprint (`configuration_sha256`) and qualification policy revision; and
OS, runner and
Python versions, locked dependency and workload revisions, timer resolution,
and seeds 0–4 exactly once in **each** of healthy, delayed, failed,
recovering and overloaded. Reports never carry the effective settings,
audience or return-to-off proof: native jobs have no delivery access, and
trusted verification adds them. Reject duplicate keys, unknown fields, invalid
types, unbounded values and unexpected files. Treat artifacts only as data.

Each pair identifies identical synthetic inputs, order of sides and the two
real caller boundaries. Require per-side ordered event, output, submission
and completion comparisons against the paired trace in the harness; export
only counts and comparison outcomes. Require completion, mode-specific
fault/queue and drain assertions. On the enabled side report independently
counted logical losses and reported drops; require equality, zero healthy
loss and the expected failure/recovery behavior. Never count retries as fresh
losses. The disabled side reports recording absent: zero record writes and
no new ordering fields.

Supply all 24 text and 240 voice durations per side in integer nanoseconds,
plus p95s, paired deltas and group summaries. Require a monotonic clock
with resolution of at most 1,000 ns, complete samples and finite,
strictly positive durations, matching #118's `min(values) > 0`. Take sorted zero-based index `(95 * n - 1) // 100`
as in #118, subtract disabled from
enabled **within** each pair, then calculate max minus min and the middle
of five signed deltas. Reject inconsistent summaries or any median over
3,000,000 ns/turn (formerly 1,000,000; 2026-12-21 decision) or 100,000 ns/frame.
No rounding, pooling or rerun selection.

## Trusted verification → delivery (FR-007–009)

- Accept only protected-main publisher and qualification workflows in this
  repository. Retrieve by immutable run, attempt and artifact IDs. Check
  current policy, event, ref, actual job identities, successful required
  steps, unique results and artifact digests against trusted Actions metadata.
  Require both native jobs from one run. Reject reruns, expiry, transport
  errors, missing or skipped work and fixtures. Never run candidate scripts
  with delivery credentials. Accept a publisher receipt only from a push or
  dispatch on `refs/heads/main` for a commit on `main`; its digest comes from
  the pushed, scanned image and must equal the registry readback. Bind the
  tested source and locked inputs to the
  publisher receipt; verify the deployed digest and effective configuration
  independently. Include non-secret resource and identity bindings and
  immutable secret version references, not secret values. Unknowns deny.
  Actions artifacts identify the run, not the job: job attribution relies on
  the reviewed protected workflow, unique artifact names and every job succeeding.
- Production-representative qualification (FR-009): the verification run
  also requires a passing result under
  [Production-representative result → gate](#production-representative-result--gate-fr-009).
  Never treat the harness qualification, a fixture or a supplied verdict as
  production-representative.
- A plan-only `app_environment` dispatch of the candidate commit
  (`apply_changes=false`, deriving off) is the verification run. After the
  measurements it checks every report's measured inputs against the
  candidate (rejecting any mismatch with `provenance`), then independently
  resolves the effective settings and full audience, computes the
  return-to-off proof from a speculative enabled plan it never applies,
  binds the complete candidate record to the result, and publishes a
  content-free summary identifying that result,
  candidate, environment and full runtime audience. Only a subsequent protected app-environment dispatch
  by the activation owner explicitly selecting activation, that result and
  matching target counts. Check the numeric actor ID against the activation
  policy, `triggering_actor` equal to `actor`, original event,
  first attempt and event time against completion, not a supplied username.
  Bind the decision to the reviewed inputs and private plan. Reject replay.
  No input may itself switch the feature on; dispatch inputs only select a
  verified result and target.
- The enabling route is a reviewed `main` commit setting the runtime setting
  on with a digest pin for one environment. Delivery derives the effective
  setting: on only with a verified result, a current matching decision for
  this attempt and a matching audience, otherwise off. Bind it and the
  audience fingerprint into the saved-plan manifest. Return-to-off proof:
  plan the candidate's enabled and off configurations against the same
  current state; refuse with `state` unless they differ only by the runtime
  setting changing in place and neither deletes, imports, hits
  `prevent_destroy`, or creates or grants a records resource, and unless a
  speculative [runtime-only stop plan](#provisioning-candidate-fr-003004) of
  the off configuration lists no declared records member, not even as
  unchanged. When apply was
  requested and the derived-off plan passes the existing plan checks, apply
  it before ending with any refusal code, even if audience resolution failed;
  otherwise end with the code and no apply. While enabled, an incomplete
  declared set selects the runtime-only stop plan instead of refusing. Never
  refuse that return to off for audience reasons.
- An environment is enabled while its runtime's live setting is on, or while
  the most recent `app_environment` apply job that reached `terraform apply`
  recorded on and didn't fully succeed. The live setting is on when the
  container app's template or any revision with traffic weight above 0 has
  it on, or when the revision list can't be read or is inconsistent.
  Delivery reads it with its existing access in every run. A runtime absent from a readable
  `app_environment` state and from the live read is not enabled; a failed
  read counts as enabled. At plan each run resolves its baseline from earlier
  runs only and binds it into its saved plan: the manifest of the most recent
  earlier `app_environment` apply job that reached `terraform apply`, found
  through Actions run metadata, counted only if it recorded on and the whole
  job, including the post-apply check, succeeded. Before apply confirm no
  other apply job has reached `terraform apply` since. A run carrying the
  current matching decision compares the audience at plan and before apply
  with its qualification, authorization and, if already enabled, the
  baseline; after apply with its own manifest. Every other run compares with
  the baseline only. While enabled, no baseline means mismatch, and a failed
  enabling apply ends with `drift` and enters the stop path. At plan and
  immediately before apply of every delivery of any root to an environment
  that is enabled or being enabled,
  independently resolve every reach source in the activation policy from the
  saved plan, Terraform state and the existing Graph `Application.Read.All`
  read. The fingerprint hashes each permit public key, not only its key ID,
  and includes the issuer and subject of every federated credential on a
  listed identity: app registrations through that Graph read, and the
  deployment managed identity through a Resource Manager read with
  delivery's existing access. An unreadable credential list is unreadable
  reach.
  Compare the runtime identity and canonical audience fingerprint to
  that reference and bind both to the saved plan. A token
  audience or dispatch label is not routing evidence. Deny incomplete,
  unreadable or unknown reach (`authorization`). Any mismatch or unreadable
  reach while enabled,
  including a subset, an added assignment or previous permit key, or routing
  drift with unchanged group names, ends with `drift` or `authorization` and
  enters the stop path: at `app_environment` plan derive off and apply it;
  before apply refuse the saved enabling plan; refuse `state` and `bootstrap`.
  Reverify and obtain a new decision after a change.
- Out-of-band directory changes between deliveries are caught by a scheduled
  read-only reconciliation (follow-up F3). The activation policy names it;
  while that entry is empty, refuse activation with `authorization`. On a
  mismatch it notifies the owner and dispatches the derived-off stop.
- Check reviewed inputs before planning, then compare actual plan effects
  against them. Revalidate evidence, decision, saved plan, state and target
  immediately before any enabling apply, including changes retaining enabled
  state. Require exclusive writer control and drift protection through apply:
  every root shares one concurrency group per environment with `queue: max`.
  `Initialize-Identity.ps1` refuses role and assignment changes for an
  environment while its checked-in setting is on or its live setting is on or
  unreadable; a runtime confirmed absent by a successful read (no apps
  resource group, or no runtime in it) is not on, as during bring-up. `Set-DeploymentFederation.ps1` refuses federation changes to an
  identity whose client ID is `environment.client_id` of any checked-in
  environment whose checked-in setting is on; its documented rights can't
  read the runtime. Both are guardrails; delivery's recheck is the control. After every `app_environment` apply confirm
  the active revision runs the derived setting (and, when on, the authorized
  digest) with all traffic, and after an enabling apply recompute the
  audience fingerprint; a mismatch ends with `drift` and enters the stop
  path. A stop is complete only on that confirmation. While enabled, a
  plan-only `expect_no_changes` run passes with `records-off-pending` when its
  only change is exactly the proven return-to-off difference; any other change
  fails as today. A plan summary that derives off on an enabled environment
  states `records-off` so apply reviewers know they are approving a stop.
  Deny unsupported direct, reusable, alternate and legacy routes to
  checked-in environments. Normal
  plan/apply protection still applies. No qualification needed for proven
  absent/off or safe return to off. Never infer safety from the flag alone.
- On refusal return nonzero and a fixed reason (`state`, `provenance`,
  `measurements`, `authorization` or `drift`), no enabling effects. Preserve
  private state, stop promotion and reverify after correction. Never log
  untrusted report fields, private plan contents, resolved principals or
  assignments; summaries carry only fixed codes and fingerprints.

## Production-representative result → gate (FR-009)

#287 builds this gate and its verifier interface only. Follow-up F4 adds the
isolated test target's infrastructure, its protected workflow, the
format-specific verifier with tests and the policy entry in one reviewed
change. Until then the policy entry is empty and the gate refuses with
`measurements`.

- **Isolated test target.** Declared only in the activation policy's
  `production_representative.targets` with its name, Terraform state backend
  and key, GitHub environment, deployment identity, subscription ID, resource
  group names and synthetic driver CIDR. Its configuration lives outside `code/infra/environments/`. Normal
  delivery accepts only `code/infra/environments/<name>` and refuses any
  declared target name; no checked-in environment may share a declared
  target's name, state backend or key, GitHub environment, identity,
  subscription and resource group. Only the policy-named workflow may turn
  recording on there.
- **Observed running configuration.** For every pair the verifier reads the
  target's live state at the start and end of **each side**, enabled and
  disabled, and reports for each read: the active revision, its image digest
  and traffic weight, and projection `v1`. Both sides must run the
  candidate's digest with traffic weight 100, and a side's two reads must be
  identical. The two sides' projections must be equal except for the records
  runtime setting, observed on for the enabled side and off for the disabled
  side. A missing read or any other difference refuses with `provenance`.
  Projection `v1` holds the image digest, region, CPU, memory, minimum and
  maximum replicas, every runtime container setting except those named in the
  policy's `environment_specific_settings` (limited to resource names,
  endpoints, client IDs and key material), the data store's capacity mode, throughput
  and consistency level, and each model deployment (text and live): model,
  version, SKU and capacity. Values the run received as inputs never count; a missing
  observed field refuses.
- **Isolation evidence, observed in two parts.** *Target side*, reported by
  the verifier from the target's own subscription: its state backend and
  key, subscription, resource groups, app registrations, managed identities,
  permit key thumbprints and data store accounts; role assignments to its
  runtime and management roles hold only the synthetic driver's service
  principal (no user or group); ingress allows only the driver CIDR; the
  workload uses the synthetic seeds only; and after the run its resource
  groups are observed absent. Those identifiers must differ from every
  checked-in environment's configuration (T003). *Checked-in side*, checked
  by trusted delivery with its existing read of the activating environment
  at the verification run and again at the decision's plan: no role
  assignment at that environment's subscription or resource groups, and no
  data-plane assignment on its data store, names a target identity, and its
  current and previous permit key hashes differ from the reported target
  thumbprints. Unreadable evidence refuses with `provenance`.
- **Endpoint ownership, observed at every read.** Independently of
  projection `v1`, the verifier resolves every endpoint the running target
  uses (management, data store, text model and live model, taken from the
  active revision's settings) to an Azure resource ID and confirms that each
  lies in the target's declared subscription and resource groups. It keeps
  the resolved IDs as private evidence and reports only their fingerprint
  and outcome. At the verification run and again at the decision's plan,
  trusted delivery resolves the activating environment's own management,
  data store, text and live endpoints to resource IDs with its existing
  state and Resource Manager read, and confirms none lies in the target's
  declared subscription or resource groups. The two checks together prove
  the endpoints are disjoint without moving private IDs between them. A missing, unresolved,
  out-of-scope or shared destination refuses with `provenance`. A matching
  performance projection is never isolation evidence.
- **Measurements.** The same paired workload, arithmetic and limits as the
  producer contract above, on Linux only (the deployed image's platform),
  in all five modes and both boundaries: 10 groups, five matched pairs each,
  no pooling or rerun selection. A missing mode or boundary refuses. Every
  pair also meets the producer contract's per-pair rules, and the result
  reports their counts and outcomes: ordered event, output, submission and
  completion parity; mode-specific fault/queue and drain assertions;
  independently counted logical losses equal to reported drops; zero healthy
  loss; the expected failure/recovery behavior; and a disabled side with
  recording absent. A missing or failed outcome refuses with `measurements`,
  even when every timing is within the limits.
- **Gate.** Refuse with `measurements` when the policy entry is empty, names
  a verifier format the repository doesn't contain, or any timing or per-pair
  rule under *Measurements* fails.
  Refuse with `provenance` when no result exists or unless the result comes
  from the protected-main run of the policy-named workflow, that run deployed
  to the target's declared GitHub environment with required reviewers,
  self-review prevented and an approved review (its separate authorization),
  both sides of every pair pass *Observed running configuration*, the enabled
  side's projection `v1` equals the same projection derived from the candidate's
  enabled configuration (the speculative enabled plan in the verification
  run, the saved enabling plan at the decision), and every isolation and
  endpoint-ownership check passes. This binding
  supplements the full candidate binding of activation; it never replaces it.

## Provisioning candidate (FR-003–004)

- **Declared set.** The activation policy's per-environment `provisioning`
  entry names the provisioning setting (from follow-up F2) and the exact
  records set: the records container, its stored procedure, the records role
  definition and one role assignment of that role to the runtime's managed
  identity at that container. Empty means no provisioning is allowed.
- **CI.** A commit that turns an environment's provisioning setting on while
  its runtime setting stays off is a provisioning candidate. CI keeps every
  check and proves from effective inputs and offline Terraform tests that
  the runtime setting is off, no record writes or new ordering fields occur,
  no audience source changes, and the only added resources are the declared
  set. A commit that also turns the runtime setting on is refused.
- **Existence.** Judge each declared member from the refreshed full plan,
  never from stored state alone: no action means it exists, a create means
  it is *missing*, and an update or replacement means it is *changed*. The
  set is *complete* when every member exists, otherwise *incomplete*.
- **Delivery.** Derive the provisioning input on when stored state records
  any declared member, so that no plan destroys the set, or when a current
  provisioning decision covers this attempt; otherwise off, creating
  nothing. The input alone never authorizes a create. A *provisioning plan*
  is one that creates a declared member; an ordinary delivery or stop with a
  complete set isn't one. It needs a current provisioning decision and an
  environment that isn't enabled, and creates only the missing members. A
  provisioning decision is the
  activation owner's separate protected dispatch selecting provisioning for
  that environment, checked like an activation decision (numeric actor ID,
  original event, first attempt, bound to the saved plan, no replay). Refuse
  with `state` a provisioning plan without that decision, or one that creates
  anything outside the declared set, updates, replaces or deletes a declared
  member, deletes anything else, changes the runtime setting or any audience
  source, or comes from a commit that also enables recording. Provisioning
  needs no qualification; removing the set or correcting a changed member is
  separately authorized reconciliation.
- **Stop with an incomplete set.** While the environment is enabled, the
  return to off comes before provisioning, and no provisioning decision
  applies: one supplied is spent and creates nothing. If the full derived-off
  plan acts on any declared member, or Terraform can't produce it (for
  example, a member is unreadable), delivery discards it and saves a
  *runtime-only stop plan*: the same derived-off inputs, limited with
  Terraform's `-target` to the runtime's container app and what it depends
  on. That plan must pass the existing plan checks, turn the runtime setting
  off or find it off, and list no declared member. With apply requested,
  delivery applies it, runs the usual post-apply stop check and then ends
  with `state`, so the incomplete set stays visible. Missing members stay
  absent and changed ones stay as they are; nothing in the set is created,
  granted, imported or repaired. A plan-only run ends with `state` and
  applies nothing.
- **Recovery is separate.** Once that stop is confirmed, restoring missing
  members takes a new provisioning decision on a reviewed commit whose
  runtime setting is off. Without one, a delivery that would create or change
  a declared member refuses with `state`; recording is already off.
- **Runtime independence.** The runtime's configuration must not reference or
  depend on the declared set, directly or through a module (F2). Otherwise
  the runtime-only plan would recreate a missing grant. The return-to-off
  proof checks this before activation.
