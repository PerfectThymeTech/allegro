# Feature Specification: Separate inactive merge from conversation-records activation

**Feature Branch**: `copilot/enforce-revision-specific-latency-qualification`

**Issue**: #287

**Created**: 2026-12-20

**Status**: Draft

**First merge**: [#287](https://github.com/PerfectThymeTech/allegro/issues/287)
enforces two decisions: CI proves that merging leaves metadata recording off;
trusted delivery prevents activation without qualification and human authorization.
[PR #182](https://github.com/PerfectThymeTech/allegro/pull/182) owns the runtime,
benchmark and inactive infrastructure. The [approved change for #118](https://github.com/PerfectThymeTech/allegro/pull/182#issuecomment-7890677662)
moves only **when** enabled caller latency must pass. A [later dependency
decision](#session-2026-12-21) raises the turn limit to 3 ms and requires
production-representative qualification before activation.

**Track**: Enhanced under Constitution v7. Trusting the wrong evidence could
expose sensitive metadata. Affected owners independently review the design
before intent approval. The [infrastructure/delivery](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7922572049)
and [security/privacy](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7922582428)
reviews of `766dcd4` requested changes: a proven return to off, the full
caller audience kept fixed while recording is on, and a named enabling route.
FR-003, FR-004, FR-008, FR-009 and SC-004 now carry them. The re-reviews of
`cb02ed0` ([delivery](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7930722231),
[runtime](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7930675992),
[security](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7930743759))
added a named provisioning route (B4) and checkable isolated test targets
with observed bindings (B5), now in FR-003, FR-004, FR-008 and FR-009. The
reviews of `27aecfc` approved [security](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7943622769)
and asked for per-pair parity, loss and both-side evidence in the
production-representative result ([runtime](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7943593389)
B1, B2; FR-009) and a stop that works with part of the records set missing
([delivery](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7943605225)
B6; FR-004).

## Clarifications

### Session 2026-12-20

- Q: How should the runbook show the two decisions? → A: [Option A](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7896975450). Branch by merge or activation, with a shared stop and recovery path (FR-010).

### Session 2026-12-21

- Q: Which #118 latency criterion does qualification enforce? → A: @marvinbuss
  accepted the #182 recommendation: a **3 ms** (formerly 1 ms) median paired
  p95 added turn-latency budget, an unchanged 0.1 ms frame limit, unchanged
  coverage, reliability, loss and parity rules, and mandatory
  production-representative qualification before activation. #182's owner
  records the #118 amendment; T007 and T009 integrate only a #182 pin that
  carries it (FR-006, FR-009).
- Q: How may the mandatory production-representative qualification turn
  recording on without itself being an activation? → A: Option A (analysis
  P2, answered by @marvinbuss in the live session). Only in an isolated test
  deployment under Constitution VIII (isolated state, synthetic data, no
  caller audience, cleanup demonstrated), created by the workflow the
  activation policy names, never in a checked-in environment; it binds to
  the candidate's digest and configuration fingerprint as inputs (FR-008,
  FR-009). After the `cb02ed0` re-reviews, FR-009 replaces those input
  bindings with observed values and checked isolation evidence.

### Session 2026-12-22

- Q: How should the native reports bind the candidate when trusted delivery
  computes the return-to-off proof only after measurement? → A: [Option A](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7942821804)
  (analysis I1). Reports bind the measured inputs only; trusted verification
  checks them, then binds the independently observed effective settings,
  audience and return-to-off proof before authorization and rechecks before
  apply (FR-007, FR-009).
- Q: How should the gate prove that the synthetic target doesn't use a
  checked-in environment's endpoints? → A: [Option A](https://github.com/PerfectThymeTech/allegro/pull/291#issuecomment-7942821804)
  (analysis U1). At both reads, verify from private observed evidence that
  the management, data store, text and live endpoints the target uses
  resolve to resources in its declared isolated scope; reject missing,
  unresolved or shared destinations. A matching performance projection is
  not isolation evidence (FR-009).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Merge without activating (Priority: P1)

A maintainer can merge proven inactive code without exposing callers.

**Independent test**: Compare fresh and populated environments offline.
Before both controls work, a timing failure still blocks merge. Afterwards,
an inactive candidate may defer timing, but a changed caller response,
unaccounted loss or unexpected grant must still block merge.

### User Story 2 - Decide whether recording may be enabled (Priority: P1)

An operator needs current proof for what will actually run. A successful
merge or qualification alone must never turn recording on.

**Independent test**: Rehearse each apply route offline. A result exactly
at both limits (3 ms per turn, 0.1 ms per frame) qualifies, but the simulated
activation must still wait for a matching production-representative result
and authorization. Refuse a missing pair, an over-limit mode, a
substituted image or approval for another audience.

### Edge Cases

- Unknown effects are not proof of inactivity. Stop rather than remove existing resources.
- An upgrade or rollback that leaves recording enabled needs qualification.
  A verified, non-destructive return to off needs no timing result.
- A checked-in enabled setting without a current matching authorization
  delivers recording off. Other deliveries to that environment still proceed.
- A candidate whose return to off would delete or ungrant anything cannot be
  activated, even if it qualifies.
- If part of the declared records set is missing while recording is on, the
  return to off still proceeds and recreates nothing.
- Provisioning the records set and activating are separate reviewed commits
  and separate owner decisions; a commit that does both is refused.
- A production-representative result that only repeats the candidate's
  values, or comes from a target sharing anything with a checked-in
  environment, never counts.

## Requirements *(mandatory)*

### Functional Requirements

**Before changing the merge requirement**

- **FR-001**: Keep #287 open and every existing check required until both
  controls are enforced and demonstrated on the integrated candidate. No
  blanket CI exclusions. Only then may #118 defer enabled latency for a
  proven inactive merge. T065 stays outstanding until full qualification
  passes. Any remaining obligation requires an approved, linked handoff
  by the #118 owner after enforcement, never a pass by transfer.

**Inactive merge proof**

- **FR-002**: Merge checks must continue to prove correctness, off-path caller
  parity, exact loss accounting, privacy, security, compatibility and rollback,
  including the non-timing assertions of the paired runs. Missing, skipped or
  failing required checks block merge.
- **FR-003**: Prove metadata recording defaults off and is off in every checked-in
  environment including `int`. An environment whose checked-in setting is on
  is an activation candidate (FR-008): merge proves only that delivery without
  a matching authorization keeps it off, never that it is authorized, and
  waives no check. Test absent, false and invalid inputs, fresh
  installs, upgrades and rollback. Reject invalid requests before effects.
  Preserve caller admission, history, retention, existing ordering information,
  local status and independent voice audio. While off, allow no new ordering
  fields, access, writes, provisioning, permission changes, privacy exposure or cost,
  except a provisioning candidate's expressly reviewed records set (FR-004).
- **FR-004**: Compare intended effects with existing resources and grants.
  Preserve existing state; block uncertain or destructive transitions for
  separately authorized reconciliation. Neither disabling nor recovery may
  silently delete data, resources or grants. Activation must not provision,
  import or grant anything: those effects must already exist from a separate,
  inactive step. That step is a *provisioning candidate*: a reviewed `main`
  commit that sets a provisioning setting, separate from the runtime setting,
  for one environment. Its planned effects must be exactly the records set
  that the activation policy declares for that environment, with the runtime
  setting off, no deletion, no audience change, no record writes and no new
  ordering fields, and never combined with activation. Under Constitution VIII
  it expands privileges, so delivery applies it only after the activation
  owner's separate provisioning authorization; it needs no qualification.
  Until a set is declared, refuse any records provisioning. Before
  authorization of activation, prove for the exact candidate that
  returning to off changes only the runtime setting, with no deletion or
  refused destroy, and doesn't depend on the declared set. Otherwise refuse
  activation. Never refuse that return to off, even when members of the set
  are missing or changed: it then turns off only the runtime, leaves the set
  as found and reports the gap. Restoring missing members is a separate
  provisioning authorization after the stop is confirmed.

**Enabled-mode qualification and activation**

- **FR-005**: On Windows and Linux independently, run five distinct matched
  enabled/disabled pairs in each mode: healthy, delayed, failed, recovering
  and overloaded (full queue). Use identical synthetic inputs per pair and
  the real composed text turn and voice WebSocket delivery boundaries of
  #118, not isolated writer timings. Compare ordered events, outputs, model
  submissions and completion. Reconcile independently observed losses exactly
  to reported drops per run, with zero healthy loss.
- **FR-006**: For each pair and boundary subtract disabled p95 from enabled
  p95. Report all deltas, spread (maximum minus minimum) and median by
  platform, mode and boundary. Require median increases **≤3 ms per turn**
  (formerly 1 ms; [2026-12-21 decision](#session-2026-12-21))
  and **≤0.1 ms per frame** in every group. Reject missing samples,
  insufficient resolution and non-finite values. Never pool groups.
- **FR-007**: Runtime and infrastructure owners must produce verifiable CI
  results bound to the **exact runtime image, source revision and deployment
  configuration together**. Measurement reports bind the measured inputs;
  trusted verification adds the independently observed delivery proof
  (FR-009) before authorization. Identify origin, run, conditions and measurements
  without caller content or secrets. Reject missing, failed, skipped, stale,
  mismatched, altered, duplicate, incomplete or untrusted results. Changes to any part
  of the candidate or to qualification rules invalidate the evidence.
- **FR-008**: The only enabling route is a reviewed `main` commit that turns
  the setting on and pins the runtime image digest for one environment.
  Trusted delivery independent of the candidate must verify
  evidence before enablement, including enabled upgrades and rollback, and
  otherwise deliver recording off. Every alternate apply route to a
  checked-in environment must enforce the same decision or refuse
  enablement. FR-009's isolated test target is not a checked-in environment
  and not an enabling route under this rule; normal delivery refuses it. Recheck the actual candidate, target
  and reviewed changes at apply; stop on drift or unavailable verification
  before effects. Serialize all infrastructure writers of an environment
  through each enabling or enabled-state apply.
- **FR-009**: Require @marvinbuss's separate, explicit authorization after
  verification for the exact candidate, environment and audience. The
  audience is everything that can reach the runtime: network exposure, the
  calling workload, start-permit keys and directory role assignments. Keep it
  fixed while recording is on: refuse widening through the repository's
  identity script, and recheck it on every infrastructure delivery to that
  environment. A mismatch returns recording to off or refuses the change.
  Neither merge, publication, general deployment approval nor passing
  evidence substitutes for that decision. Before authorization, also require
  a passing production-representative qualification of the same image
  digest against the same per-group limits on the deployed (Linux) platform
  in all five modes and both boundaries, with FR-005's comparison, loss and
  recovery rules met by every pair. It is a live operation needing its own prior
  authorization and reviews, and it is not an activation: it may turn
  recording on only in an *isolated test target*, never a checked-in
  environment. An isolated test target is declared in the activation policy,
  has its own state, GitHub environment and identity, and must prove
  isolation from observed state: nothing shared with any checked-in
  environment, no human or group role assignment, ingress limited to the
  synthetic driver, synthetic data only and cleanup confirmed. The result
  must report what was observed running there at the start and end of both
  sides of every pair (the digest serving all
  traffic and the performance-relevant runtime settings), never echoed
  inputs. The sides may differ only in the recording setting, and the enabled
  side must match the same projection of the candidate. Separately,
  at every read, private observed evidence must show that the management,
  data store, text and live endpoints it used belong to the isolated
  scope; a matching projection never proves isolation. Missing,
  unverifiable or mismatched evidence refuses activation. Activation itself
  stays bound to the full candidate. Record independent reviews and applicable
  live checks separately, with owner, target and revision. Any affected live
  operation or trial requires its own prior authorization and applicable reviews.

**Recovery**

- **FR-010**: In one short runbook diagram, branch on “Merge or activate?”
  and identify each decision's owner and evidence. End the inactive merge
  path at “Recording still off”. On the activation path, verify the exact
  candidate before human authorization for the environment and audience.
  Both paths share one stop and recovery step: explain the refusal, stop promotion,
  preserve state, correct or safely roll back and reverify. Its emergency stop
  is the candidate's proven return to off, which needs no qualification. If enforcement
  is lost, restore the original merge requirement and block activation.

### Key Entities

- **Inactivity evidence**: Revision-specific checks and comparisons owned
  by @marvinbuss before merge, including any unresolved state differences.
- **Qualification**: One candidate's matched results, origin, supporting
  measurements and verdict, distinct from a live trial.
- **Production-representative qualification**: The same image digest measured
  against the same limits in an isolated test target, a separately authorized
  live operation required before activation.
- **Isolated test target**: A deployment declared in the activation policy,
  outside every checked-in environment, whose isolation and running
  configuration are proven from observed state.
- **Provisioning candidate**: A reviewed commit that creates only an
  environment's declared records set while recording stays off.
- **Activation decision**: A subsequent human decision scoped to that
  qualification, environment and audience.
- **Runtime audience**: Everything that can reach the runtime, fixed by the
  activation decision for as long as recording is on.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Rehearse both controls offline against pinned revisions of
  #182 and #291. Record the revisions and show enforcement on the integrated
  candidate before changing the old gate. Absence of either control or of
  this proof prevents deferral.
- **SC-002**: Every environment passes the default, disabled, invalid,
  upgrade and rollback cases with zero new metadata effects or audio
  regressions. A parity, loss or state-preservation failure blocks merge.
- **SC-003**: The verifier accepts a valid offline fixture with 25 pairs per
  platform, exact parity and losses, and all 20 medians within limits. It
  rejects even one invalid group. A fixture never qualifies a real candidate.
- **SC-004**: Every enablement route to a checked-in environment enforces
  verification followed by target-specific authorization or refuses enablement. Offline trials show
  zero enabling effects on refusal, including drift after verification and
  any widened audience, refuse a candidate without a proven return to off
  or without a matching production-representative result, refuse
  provisioning outside the declared set or combined with activation, and demonstrate
  safe recovery to off using the runbook, including with part of the declared
  set missing and none of it recreated.

## Assumptions

Building the controls does not require #182 to meet its latency target.
No new measurements or live pilot are needed to specify them. This work
does not change the runtime, another feature's ledger or access grants.
It authorizes no deployment, activation or release. Live qualification,
including the production-representative run, requires separate prior review
and authorization; #118's owner defines how that run is performed.
