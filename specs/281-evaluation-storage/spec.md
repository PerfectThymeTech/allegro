# Feature Specification: Empty private evaluation storage for int

**Parent:** [#119](https://github.com/PerfectThymeTech/allegro/issues/119) · **Increment:** [#183](https://github.com/PerfectThymeTech/allegro/pull/183)

**Branch:** `copilot/feature-console-v2-evaluation-foundation` · **Revised:** 2026-12-18

**Status:** Proposed scope, not implementation approval. The branch still
contains work outside this proposal. No resources have been provisioned by it.

## Context and ownership

Give the evaluation team a way to prepare **empty** private storage in
the designated integration environment without enabling an application,
handling data or deciding who may read, delete or administer it. Keep
other environments and existing customers unaffected. No UI or call path.

The evaluation team owns the increment; @marvinbuss coordinates any later
deployment after main. The previously approved parent design was `4136d3a7`.
The [last combined draft](https://github.com/PerfectThymeTech/allegro/tree/5d3a3e59bc3b3c46b9487f6f2db550c265f70fed/specs/119-evaluation-foundation)
preserves prior requirements, decisions and evidence, not blanket approval.
This increment narrows FR-023/034 and SC-009/018. Other parent criteria
remain outstanding, not met or waived by storage.

## Clarifications

### Session 2026-12-18

- Q: Which part moves forward on this draft? → A: The maintainer selected
  routine storage only. Keep the `int` selection. Track purge, permissions
  and irreversible deletion separately in [#273](https://github.com/PerfectThymeTech/allegro/issues/273).
  Option A remains the control design direction there. No review deferral
  or permission to implement or deploy follows.
- The owner previously confirmed no foundation infrastructure, inventory
  or outstanding cleanup in any environment. This is not live evidence.
  If contrary evidence emerges, stop rather than assume empty state.
- Retain the [prior visual decision](https://github.com/PerfectThymeTech/allegro/blob/5d3a3e59bc3b3c46b9487f6f2db550c265f70fed/specs/119-evaluation-foundation/spec.md#clarifications)
  for a boundary and data-flow diagram. Show only storage and private
  connectivity here; application entities and audio journeys stay with
  their future feature.

## User scenarios and acceptance

### US1 — Prepare empty storage (P1)

As the integration owner, I want a bounded, reviewable storage footprint
before any workload is commissioned. Independently test it with synthetic
configuration, no credentials and no data-plane calls.

1. Given the checked-in `int` selection, a simulated first introduction
   adds only the seven private storage/network resources in FR-034.
   Existing applications, secrets, permissions and records do not change.
2. Given an absent selection, the same check returns the original footprint.
   Invalid or obsolete activation settings cannot enable extra behavior.
3. Given incomplete isolation evidence, unexpected cost, a destructive
   change or prior data, the routine path stops before action.

### US2 — Preserve isolation on change (P1)

As an operator, I want repeat runs and rollback to preserve unrelated
services and any newly discovered obligations. Test the selected, omitted,
invalid and previously provisioned cases independently.

1. A repeat simulation has no additional changes. Existing access and
   expiry rules remain identical across upgrade and rollback.
2. A request to remove or replace storage with unknown state, existing
   objects or pending duties is blocked, not treated as routine cleanup.
3. No application, client or job can be activated through this increment,
   even with a stale image reference, credential or binding setting.

## Functional requirements

- **FR-023**: Storage must stay regional, encrypted and private. No shared
  keys, anonymous access, public endpoint, new audience or expanded
  privilege. Reuse only existing trusted private networking.
- **FR-034**: Only `int` explicitly selects one private account, its
  object service, one empty private object container, one private endpoint
  with private name resolution and three empty document containers.
  Shared defaults remain off. No stage-name shortcut or automatic deploy.
- **FR-036**: Exclude applications, APIs, images, bindings, identities,
  grants, role definitions, signing material, automatic expiry, lifecycle
  deletion, tag authority, jobs, data creation or processing and activation
  from the delivered increment. No implicit enablement using old settings.
- **FR-037**: Preserve existing resources, users, access, records, retention
  and recovery. Require evidence of isolated state, bounded exposure and
  cost, and reversible scope. Reject unsafe or ambiguous changes; do not
  disable an existing safeguard or interrupt pending cleanup.
- **FR-038**: Document selection, owners, limits, verification, failure
  handling and rollback, including when independent review is required.
  Do not log credentials, plan contents, user information or record content.

## Success criteria

- **SC-009**: Every selected storage object is private; zero public,
  anonymous or shared-key paths and zero new rights, deletion policies
  or expiry settings.
- **SC-018**: Exactly seven approved additions for first-time `int`, zero
  for an omitted selection or repeat, and zero unintended changes to
  existing resources, outputs or clients. Invalid inputs cannot activate
  any service.
- **SC-020**: Every mixed, destructive, unbounded or uncertain fixture
  stops the routine path. No data, permission change or lost recovery
  obligation. All retained documentation links and diagrams validate.

## Boundaries and assumptions

This is an Enhanced infrastructure change proposed under Constitution
6.0.0 VIII/X, not a finding that a particular plan qualifies. Ordinary
maintainer design and task approval covers only the bounded offline
implementation. Existing environment protections, CI, review and human
merge apply. No deployment instruction, live plan or activation is included.

Parent #119 retains the service, entities, versioned API, management
client, ratings and later data journeys. #273 owns the independent reviews
and controls required before any intake or use. #252 owns model enrichment,
live qualification and any future real-data activation; T033 is not passed.
Neither #192 nor #193 is a dependency. Keep #119 open.
