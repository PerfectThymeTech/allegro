# Design decisions for #129

Evidence: existing management application and infrastructure at `4dea47d`;
[clarifications](spec.md#clarifications). These are proposed designs, not live results.

## Persistence and races

**Decision:** Model the management `configuration` partition `default` using
synthetic local storage and the container double only. The live container is
a future design candidate, not a target of this increment. Use distinct IDs,
not revision documents. Check tenant, actor and environment on every item.

**Why:** [Container definitions](../../code/infra/terraform/modules/data-store/main.tf)
enable item TTL without default expiry. [Grants](../../code/infra/terraform/app_environment/data_store.tf)
exclude the runtime. [Publication](../../code/management/management_app/adapters/configuration_repository.py)
already conditionally writes revision, pointer and security authority together.
The same batch can delete exactly the reviewed draft. No new account, role,
container, public endpoint, Terraform change or library is proposed. Enforce a
revision-only ID guard *before* lookups including runtime-originated pinned reads.

**Rejected:** An API-only version check misses [default prompt maintenance](../../code/management/management_app/services/apply_default_prompts.py),
which builds its own repository. Enforce coordination at the store boundary
without probing disabled stores. Tab state cannot resume across devices. A separate draft container
would need new grants and a cross-container recovery protocol for concurrent
save and publication. Storing drafts as revisions risks accidental runtime exposure.

## Identity and lifetime

**Decision:** Require both the current manager session and a trusted, current
editor entitlement on every operation. Reject stale, missing or unverifiable
authority. Inject a revocable authority and clock in the owned test application
only. Production remains disconnected. The live authority source and immediate
revocation proof remain subject to the [review checkpoints](plan.md#isolation-and-review-checkpoints).

**Why:** [Session checks](../../code/management/management_app/security.py) and
[socket binding](../../code/management/management_app/reflex_security.py) protect
requests but session role claims alone cannot prove a role is still held. Neither
shortening sessions nor checking only on sign-in meets FR-002. No new directory
read permissions or polling are assumed.

**Decision:** Require an approved absolute deadline for each draft. Enforce it
at access time as well as by expiring storage, including overlap metadata.
No configured, applicable policy means no draft service. A synthetic deadline
tests the boundary without picking a live duration. Review backup/residency
handling with the data owner. Do not reuse audit TTL, refresh lifetime on saves,
or interpret role removal as deletion.

## Shared editing and accountability

**Decision:** Reuse current editor validation and publish rules, saving only the
edited section on explicit save. [EditorDraft](../../code/management/management_app/state/editor_draft.py)
omits conversation settings; [Settings](../../code/management/management_app/state/settings.py)
preserves overrides and defaults. Replacing the complete graph from either page
could erase accepted edits. Never treat a keystroke as durable or publish on save.

Use stable configuration IDs and field comparisons, not array indices, free text
matching or generated summaries. An advisory overlap is coarser than a conflict:
two fields of one agent can warn and still merge automatically. Ignore layout
and revision stamps as [publication](../../code/management/management_app/services/configuration_publication.py)
does. Use metadata receipts and [idempotent audit append](../../code/management/management_app/adapters/audit_repository.py)
instead of a best-effort second write: a crash must not lose attribution or
invite a duplicate publication.

## Attribution without readers

**Decision:** In the synthetic host only, a bounded host task delivers
committed receipts from metadata ([FR-009](spec.md#functional-requirements);
[plan](plan.md#fr-009-synthetic-attribution-recovery)). It runs at start,
every 300 s and at teardown. Pending receipts are capped at 24, globally.

**Why:** Owner recovery runs only on the owner's authorized reads. A revoked
or absent owner, together with an audit outage, therefore loses attribution at
the deadline ([r4998881802](https://github.com/PerfectThymeTech/allegro/pull/290#discussion_r4998881802)).
The receipt already holds everything the audit record needs, so delivery
needs neither a session nor a draft. A fixed cap and a fixed per-attempt
timeout bound each pass, overhead included, at 60 s. Within the 3600 s
retention minimum, every receipt is attempted at least nine times.

**Rejected:**

- **Cross-owner delivery on user reads (first revision of this proposal):**
  it puts privileged cross-owner work on a user request and couples one
  user's latency to another's backlog.
- **A live worker:** it needs live composition, grants and operations
  approvals that this increment excludes.
- **Extending retention or renewing a TTL:** it changes the approved audit
  retention.
- **Reviving or extending a session:** it would contradict FR-002 revocation.
- **A per-owner cap:** it does not bound a pass across owners.
- **Accepting the gap:** the owner rejected it.

**Accepted risk:** the cap is global, so one owner's backlog during an outage
refuses everyone's new mutations. The refusal reveals only that the store is
at capacity. The owner accepted this risk for the synthetic host. No proof of
delivery or loss exists once storage deletes a receipt; `at_risk` and
`unavailable` alerts are the final evidence.
