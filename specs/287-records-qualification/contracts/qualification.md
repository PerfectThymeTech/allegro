# Qualification and delivery contract

## Producer → verifier (FR-005–007)

Use versioned, bounded JSON, one result per native job. Require exactly
the [candidate fields](../data-model.md), OS, runner and
Python versions, locked dependency and workload revisions, timer resolution,
and seeds 0–4 exactly once in **each** of healthy, delayed, failed,
recovering and overloaded. Reject duplicate keys, unknown fields, invalid
types, unbounded values and unexpected files. Treat artifacts only as data.

Each pair identifies identical synthetic inputs, order of sides and the two
real caller boundaries. Require per-side ordered event, output, submission
and completion comparisons against the paired trace in the harness; export
only counts and comparison outcomes. Require completion, mode-specific
fault/queue and drain assertions. Per side report independently counted
logical losses and reported drops; require equality, zero healthy loss and
the expected failure/recovery behavior. Never count retries as fresh losses.

Supply all 24 text and 240 voice durations per side in integer nanoseconds,
plus p95s, paired deltas and group summaries. Require a monotonic clock
with resolution better than 100,000 ns, complete samples and finite,
nonnegative durations. Take sorted zero-based index `(95 * n - 1) // 100`
as in #118, subtract disabled from
enabled **within** each pair, then calculate max minus min and the middle
of five signed deltas. Reject inconsistent summaries or any median over
1,000,000 ns/turn or 100,000 ns/frame. No rounding, pooling or rerun selection.

## Trusted verification → delivery (FR-007–009)

- Accept only protected-main publisher and qualification workflows in this
  repository. Retrieve by immutable run, attempt and artifact IDs. Check
  current policy, event, ref, actual job identities, successful required
  steps, unique results and artifact digests against trusted Actions metadata.
  Require both native jobs from one run. Reject reruns, expiry, transport
  errors, missing or skipped work and fixtures. Never run candidate scripts
  with delivery credentials. Bind the tested source and locked inputs to the
  publisher receipt; verify the deployed digest and effective configuration
  independently. Include non-secret resource and identity bindings and
  immutable secret version references, not secret values. Unknowns deny.
- Verification publishes a content-free summary identifying that result,
  candidate and target. Only a subsequent protected app-environment dispatch
  by the activation owner explicitly selecting activation, that result and
  matching target counts. Check authenticated actor identity, original event,
  first attempt and event time against completion, not a supplied username.
  Bind the decision to the reviewed inputs and private plan. Reject replay.
  No new activation input may itself switch the feature on.
- Check reviewed inputs before planning, then compare actual plan effects
  against them. Revalidate evidence, decision, saved plan, state and target
  immediately before any enabling apply, including changes retaining enabled
  state. Require exclusive writer control and drift protection through apply.
  Deny unsupported direct, reusable, alternate and legacy routes. Normal
  plan/apply protection still applies. No qualification needed for proven
  absent/off or safe return to off. Never infer safety from the flag alone.
- On refusal return nonzero and a fixed reason (`state`, `provenance`,
  `measurements`, `authorization` or `drift`), no enabling effects. Preserve
  private state, stop promotion and reverify after correction. Never log
  untrusted report fields or private plan contents.
