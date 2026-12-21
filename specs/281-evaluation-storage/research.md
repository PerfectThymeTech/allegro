# Storage-only scope and evidence

## Decision

Use the `int` environment's existing opt-in, reduced to the private
storage account name. Retain the existing private endpoint module, DNS
zone, subnet and Cosmos account only where isolation is established.
Reject a new flag or stage-name conditional: absence must be safe, and
the approved environment file already provides the selection. Reject
leaving role, workload and lifecycle code behind a missing digest: that
would retain an activation path and non-routine effects.

## Mock comparison, 2026-12-17

The [previous measurements](https://github.com/PerfectThymeTech/allegro/blob/5d3a3e59bc3b3c46b9487f6f2db550c265f70fed/specs/119-evaluation-foundation/research.md#mock-comparison-2026-12-17)
used pinned Terraform 1.17.2, mocked providers and overridden state.
They describe the mixed implementation, not the requested result:

| Fixture | Prior evaluation-specific addresses | Storage-only expectation |
| --- | ---: | --- |
| Omitted | 5 | 0: no three evaluation containers or two role definitions |
| `int` | 10 | 7: exclude both role definitions and the lifecycle policy |
| Digest or management binding | 37 | Refuse stale inputs; no workload path |

No data-plane access, deployment or live cost is established. Change
the input and tests together: the old `int` object contains application
fields and must not remain a valid activation recipe.

## Removal and handoff

The combined code at `5d3a3e59` still contains service, identity, ingestion,
retention and deployment paths. Its permission-aware test reproduces a
failed cleanup, not a successful purge. Preserve it in history rather
than broadening permissions or retaining a dormant implementation.

- [#119](https://github.com/PerfectThymeTech/allegro/issues/119): the
  parent retains the original application contract, entity/version
  behavior, ratings and client journeys, including draft pagination and
  transaction bounds. No previously approved task is silently waived.
- [#273](https://github.com/PerfectThymeTech/allegro/issues/273): Option A
  isolates mutable cleanup manifests from immutable bodies and ratings
  and separates restricted tagging from content authority. Preserve
  no-uploads, append-only audit, day-89 cutoff, verified removal and
  reference cleanup by day 90 from first storage, retries, alerts and
  recovery. Require independent platform, security and privacy decisions
  before approval of that scope. Never admit data until safeguards are proven.
- [#252](https://github.com/PerfectThymeTech/allegro/issues/252): separate
  model qualification and future real-data activation. No live check is
  claimed. The protected runner is not a prerequisite for empty storage.

## Unresolved operational facts

The owner reported no previous installation, including storage-only, and
no inventory or pending duties. This is not a live check. Shared-account
inheritance, exposure through private routes, state isolation, actual name
availability, cost bound and rollback safety require evidence before any
operation. An unsafe or uncertain transition cannot be treated as routine.
