# Empty evaluation storage

The evaluation team owns [this storage increment](https://github.com/PerfectThymeTech/allegro/issues/281).
`app_environment.evaluation` in
[the int configuration](../../code/infra/environments/int/int.tfvars.json) selects
only `storage_account: callerintevaluation` in Sweden Central. Omission or null
means off. No application, identity, access grant, lifecycle rule, TTL, job,
image or secret is part of this selection. Do not upload or generate any data,
even synthetic samples. Storage readiness is not permission to use it.

## Verify the boundary

Follow the [offline checks and proof matrix](../../specs/281-evaluation-storage/quickstart.md)
with mocked providers. Expect exactly [seven additions](../../specs/281-evaluation-storage/data-model.md)
on first introduction: one account, its Blob service, one private Blob
container, one private endpoint and three Cosmos containers. Omitted and
null selections must match the original configuration; repeated selections
must produce identical mocked changes. These comparisons do not prove
the state of deployed resources. The manifest appends only the Blob
endpoint. Reject obsolete fields, malformed or shared names and
changes to existing applications, recording, access, backups or expiry.

The account uses locally redundant storage, HTTPS, TLS 1.2 or higher,
identity-only access and default-deny networking. Azure encrypts both stores
at rest. The new Blob service has no versions, soft delete, change feed or
restore policy. The three empty containers share the existing private
Cosmos account, not its five application containers' role assignments.
Neither an empty resource nor a private endpoint proves isolation.

## Before any operation

@marvinbuss coordinates any later deployment through the existing
[protected main-only process](terraform-delivery.md#protection). No live
action is authorized by this document. Require evidence for the exact
revision, reviewed inputs and target:

- Verify locked, encrypted, access-controlled isolated state, no prior
  resources or cleanup duties, the unique name, subnet capacity and existing
  DNS zone. Check inherited permissions, routes and DNS audiences. No new
  effective access or shared workload impact is acceptable.
- Record owner, duration, cleanup date and a cost ceiling with currency.
  Bound endpoint hours and traffic, Blob capacity and transactions, and
  shared Cosmos storage and request charges. Seven resources do not cap cost.
- Compare the entire proposed change with the allowlist. Stop on missing
  evidence, drift, mixed effects, replacement, destruction, uncertain
  isolation or unbounded cost. Return affected decisions for independent
  review and renewed approval. Never use a targeted operation to hide drift.

## Failure and rollback

Revert unapplied configuration only. After partial or completed provisioning,
stop, preserve state and keep storage private. Record affected addresses and
non-sensitive outcomes, never raw plans, state, credentials or contents.
Do not grant diagnostic access. Omission after provisioning may propose
destruction. Retain the resources unless separate review establishes exclusive
ownership, emptiness, no dependencies or pending duties and authorizes exact
cleanup. Escalate unexpected data or uncertainty without resetting clocks
or weakening existing safeguards.

## Separately authorized release checks

The former service release checks do not apply to empty storage. The
[parent](https://github.com/PerfectThymeTech/allegro/issues/119) remains
open for application work. [Controls](https://github.com/PerfectThymeTech/allegro/issues/273)
including restricted tagging, isolated cleanup metadata, permissions, retention
and verified deletion require separate approval before intake.
[Model qualification](https://github.com/PerfectThymeTech/allegro/issues/252)
and any future real-data activation remain separate.
