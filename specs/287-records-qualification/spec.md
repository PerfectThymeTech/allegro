# Feature Specification: Qualify conversation records before activation

**Feature Branch**: `copilot/enforce-revision-specific-latency-qualification`

**Issue**: #287

**Created**: 2026-12-20

**Status**: Draft

**Input**: [#287](https://github.com/PerfectThymeTech/allegro/issues/287) and the
[inactive scope decision](https://github.com/PerfectThymeTech/allegro/pull/182#issuecomment-7890677662)
for [#118 at 5f12db6](https://github.com/PerfectThymeTech/allegro/blob/5f12db663b11766a830586b8f1d9ea5ecf90cbf2/specs/118-conversation-records/spec.md).

**Track**: Enhanced. Trust in qualification evidence controls exposure of
sensitive metadata. Independent reviews by affected domain owners precede
intent approval. This dedicated CI and deployment change grants no operational permission.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Review an inactive increment (Priority: P1)

A maintainer can distinguish proof that metadata recording stays off from
proof that it is fast enough to turn on.

**Why this priority**: Deferring timing must never defer safety checks.

**Independent Test**: Compare fresh, upgraded and rolled-back configurations
and caller behavior offline, including a previously populated environment.

**Acceptance Scenarios**:

1. **Given** either replacement control is missing, **when** timing fails,
   **then** the existing merge requirement still blocks the change.
2. **Given** both controls are enforced and inactivity proven, **when** a
   maintainer reviews the increment, **then** only enabled caller timing may
   move to activation. A parity or loss mismatch still blocks merge.
3. **Given** an upgrade would remove resources or change grants, **when**
   recording is off, **then** stop before the change and preserve state.

---

### User Story 2 - Qualify the exact candidate (Priority: P1)

Runtime owners can show the caller cost and correctness of recording on
both platforms without exposing real callers.

**Why this priority**: An average across platforms can hide a failing mode.

**Independent Test**: Recompute results from matched synthetic runs;
change one measurement, omit a pair or substitute another revision.

**Acceptance Scenarios**:

1. **Given** complete, trustworthy evidence, **when** both increases equal
   their limits in every mode and behavior matches, **then** qualification
   passes but recording stays off.
2. **Given** one mode exceeds either limit or lacks a valid measurement,
   **when** all others pass, **then** the candidate still fails.

---

### User Story 3 - Refuse unqualified enablement (Priority: P1)

Infrastructure owners prevent delivery from enabling recording before
verification and a separate decision by the activation owner.

**Why this priority**: A report alone cannot protect callers from a different
revision or a wider audience.

**Independent Test**: Exercise normal and alternate delivery routes offline,
observing the decision before any effect.

**Acceptance Scenarios**:

1. **Given** a verified candidate, **when** authorization is absent, predates
   verification or names another audience, **then** block enablement.
2. **Given** a fully authorized request, **when** the candidate changes before
   apply, **then** require fresh verification and authorization.
3. **Given** failed qualification, **when** reverting to a proven safe off
   state, **then** timing evidence is not needed to stop recording. Ordinary
   change controls and state protection still apply.

### Edge Cases

- A disabled request with unknown effects is not proof of inactivity.
- Replacing a runtime while retaining an enabled setting can expose callers
  even without a change to the setting.
- Duplicate pairs, conflicting results or a passing summary without
  supporting measurements cannot qualify.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Keep all required checks until both replacement CI and trusted
  deployment controls are enforced. Only #118's enabled caller timing may then
  move from merge to before activation, and only for a proven inactive increment.
  Keep #287 open until both controls are in place and T065 outstanding until
  the full qualification passes.
- **FR-002**: Merge checks must continue to prove correctness, off-path caller
  parity, exact loss accounting, privacy, security, compatibility and rollback,
  including the non-timing assertions of the paired runs. Missing, skipped or
  failing required checks block merge.
- **FR-003**: Prove metadata defaults off and is off in every checked-in
  environment including `int`. Test absent, false and invalid inputs, fresh
  installs, upgrades and rollback. Reject invalid requests before effects.
  Preserve caller admission, history, retention, existing ordering information,
  local status and independent voice audio. No new ordering fields, metadata
  access, writes, provisioning, permission changes, privacy exposure or cost.
- **FR-004**: Compare intended effects with existing resources and grants.
  Preserve existing state; block uncertain or destructive transitions for
  separately authorized reconciliation. Neither disabling nor recovery may
  silently delete data, resources or grants.
- **FR-005**: On Windows and Linux independently, run five distinct matched
  enabled/disabled pairs in each mode: healthy, delayed, failed, recovering
  and overloaded (full queue). Use identical synthetic inputs per pair and
  the real composed text turn and voice WebSocket delivery boundaries of
  #118, not isolated writer timings. Compare ordered events, outputs, model
  submissions and completion. Reconcile independently observed losses exactly
  to reported drops per run, with zero healthy loss.
- **FR-006**: For each pair and boundary subtract disabled p95 from enabled
  p95. Report all deltas, spread (maximum minus minimum) and median by
  platform, mode and boundary. Require median increases **≤1 ms per turn**
  and **≤0.1 ms per frame** in every group. Reject missing samples,
  insufficient resolution and non-finite values. Never pool groups.
- **FR-007**: Runtime and infrastructure owners must provide verifiable
  evidence identifying the exact source revision, deployed runtime,
  relevant configuration, test conditions, origin, run and results. Reject
  untrusted, altered, incomplete, skipped, failed, stale or mismatched evidence.
  Changes to the candidate, caller path, qualification rules or relevant
  configuration invalidate prior results. Exclude caller content and secrets.
- **FR-008**: Trusted delivery independent of the candidate must verify
  evidence before enablement, including enabled upgrades and rollback.
  Every alternate apply route must enforce the same decision or refuse
  enablement. Recheck the actual candidate, target and reviewed changes at
  apply; stop on drift or unavailable verification before effects.
- **FR-009**: Require @marvinbuss's separate, explicit authorization after
  verification for the exact candidate, environment and audience. Neither
  merge, publication, general deployment approval nor passing evidence
  substitutes for that decision. Record independent reviews and applicable
  live checks separately, with owner, target and revision. Any affected live
  operation or trial requires its own prior authorization and applicable reviews.
- **FR-010**: Document owners, evidence, rejection reasons, safe disablement,
  rollback and requalification. On failure stop promotion, preserve state,
  correct or roll back and reverify. If the replacement cannot be enforced,
  retain or restore the original merge requirement and block activation.

### Key Entities

- **Inactivity evidence**: Revision-specific checks and comparisons owned
  by @marvinbuss before merge, including any unresolved state differences.
- **Qualification**: One candidate's matched results, origin, supporting
  measurements and verdict, distinct from a live trial.
- **Activation decision**: A subsequent human decision scoped to that
  qualification, environment and audience.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Offline comparisons cover every environment and transition
  in FR-003–004 with zero new metadata effects or audio regressions.
  Removing either replacement control cannot yield a timing exemption.
- **SC-002**: A qualifying result has 25 valid pairs per platform, all 50
  matching caller behavior and exact losses, and all 20 medians within
  FR-006 limits. A single failed group prevents qualification.
- **SC-003**: Offline tests on every enable-capable route admit only the
  fully verified, subsequently authorized case. Missing, invalid, stale,
  substituted and wrong-target cases produce zero enabling effects.
- **SC-004**: Operators can identify the failed condition, responsible owner
  and recovery step from each denial and demonstrate a non-destructive
  return to off without a passing timing result.

## Assumptions

- [PR #182](https://github.com/PerfectThymeTech/allegro/pull/182) owns the
  runtime, benchmark and inactive infrastructure. Its
  [failed Linux run](https://github.com/PerfectThymeTech/allegro/actions/runs/50660490177/job/156322127012)
  is not qualification. Missing dependencies do not justify skipping a check.
- This work changes evidence timing, not the latency budget or runtime behavior.
  No grant expansion, automatic activation, deployment, live trial, release or
  production change is authorized. Offline simulations are not live evidence.
