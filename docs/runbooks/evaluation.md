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

## Audio clips

This part applies only after [#273](https://github.com/PerfectThymeTech/allegro/issues/273) is done
and the [setting](../configuration-guide.md#evaluation-storage) has a storage address. Every step
below needs its approval, and access that ends with the work.

Each clip is one blob, `clips/<clip ID>`, in the `evaluation` container. The management app cleans up
at its start and then every hour:

1. It lists the clips that are older than 22 hours.
2. It asks the stored versions of all datasets, also archived ones, which clips they use.
3. It deletes the others.

Each pass logs `evaluation.clip_cleanup` with `success` or `failure`. If the list or the query fails,
nothing is deleted and the next pass tries again. A clip can be saved with a case only in its first
20 hours, so the clean-up never deletes a clip that is just being saved. Look into it when two passes
in a row fail: unused clips then stay longer than 24 hours.

### Remove a clip that must go

Delete its blob. The case keeps its text, and the clip can't be played any more. Stored versions
don't change, so all versions with this clip lose it. The clip is also in the browser's memory of
anyone who has it open.

### After switching audio off

With `enabled` or without the setting, the clean-up doesn't run. Do this within 24 hours:

1. Wait until no copy of the app runs with the address any more.
2. List the clips, from a host that reaches the private endpoint:

   ```bash
   az storage blob list --auth-mode login --account-name <account> \
     --container-name evaluation --prefix clips/ --num-results '*' --query '[].name' --output tsv
   ```

3. Look for damaged versions with this query on the Cosmos container `evaluation-control`. If it
   returns anything, delete nothing: such a version could use a clip that step 4 can't see.

   ```sql
   SELECT VALUE c.id FROM c
   WHERE c.recordType = 'evaluation-version-v1' AND STARTSWITH(c.id, 'dataset-')
   AND NOT (IS_NUMBER(c.cases) AND IS_ARRAY(c.content.cases)
   AND ARRAY_LENGTH(c.content.cases) = c.cases)
   ```

4. List the used clips with this query on the same container. Delete nothing unless every entry in
   the result is complete: an `id` of `clip-` and 32 hexadecimal digits (`0`–`9`, `a`–`f`), a
   `durationMs` and a `digest`.

   ```sql
   SELECT DISTINCT VALUE s.clip FROM c JOIN s IN c.content.cases
   WHERE c.recordType = 'evaluation-version-v1' AND IS_DEFINED(s.clip)
   ```

5. Read all pages of the list and of both queries. If one of them fails or is incomplete, delete
   nothing and start again.
6. Delete each clip from step 2 whose ID isn't in step 4:

   ```bash
   az storage blob delete --auth-mode login --account-name <account> \
     --container-name evaluation --name clips/<clip ID>
   ```

Don't go back to an image from before audio clips once a version has one: that image can't read the
version.
