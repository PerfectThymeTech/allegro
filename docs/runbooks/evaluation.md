# Evaluation storage

The evaluation team owns [this storage increment](https://github.com/PerfectThymeTech/allegro/issues/281).
`app_environment.evaluation` in
[the int configuration](../../code/infra/environments/int/int.tfvars.json) selects
`storage_account: callerintevaluation` in Sweden Central. Omission or null
means no storage. The storage alone has no application, identity, access grant, lifecycle rule, TTL,
job, image or secret. It is [switched on](#switch-it-on) in `int` since 2026-12-28, for tests of the
maintainer with made-up data. In an environment where it is off,
do not upload or generate any data, even synthetic samples. Storage readiness is not
permission to use it. The [architecture](../architecture.md#evaluation-storage) shows both states.

## Verify the boundary

These checks describe storage with the switch off. [Switch it on](#switch-it-on)
lists the only additions allowed with `"enabled": true`.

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

This allowlist describes storage with the switch off. [Switch it on](#switch-it-on)
lists the only additions allowed with `"enabled": true`; isolation and approval still apply.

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

## Switch it on

`"enabled": true` beside `storage_account` lets the console use the storage, so that Datasets, Judges,
Simulated callers and Quality work. It adds only this:

- the setting [`CALLER_EVALUATION_STORAGE`](../configuration-guide.md#evaluation-storage) with the
  address of the account,
- data access for the management identity to `evaluation-control`, `evaluation-records` and
  `evaluation-audit`, and `Storage Blob Data Contributor` on the Blob container `evaluation`,
- an expiry of 30 days on `evaluation-records` and `evaluation-audit`.

The runtime gets nothing. Use made-up data only.

**Before you set the value:**

1. The privacy and the security review in
   [#273](https://github.com/PerfectThymeTech/allegro/issues/273) are recorded. For `int`, an independent
   review agent did both. The reviews by another person stay due before other people get access or real data is used.
2. The deployed management image contains
   [#480](https://github.com/PerfectThymeTech/allegro/issues/480). An older one lets the counter of the
   runs expire, and can't start a run once a newer one has marked the counter.
3. The deployed runtime image accepts the `origin` field and has the
   [judge endpoint](../configuration-guide.md#evaluation-storage).
4. A cost ceiling is agreed. In `int` it is 50 EUR a month for models and storage of evaluation: look at
   the cost in Azure after the first larger run, and switch it off when it gets near. A run has at most 200 conversations, and at most 6 runs are open and
   3 conversations go on at once. That limits the pace, not the cost of a month.

**Switch on:**

1. In one reviewed change, add `"enabled": true` and the new
   [reviewed fingerprint](application-live-mode.md#compute-the-management-fingerprint) to
   `int.tfvars.json`. With the old fingerprint, the console doesn't start. The same change adapts the
   tests that expect this file without the value: `test_application_settings_contract.py`,
   `test_validate_environment.py` and two runs in `evaluation.tftest.hcl`.
2. Have the plan independently reviewed as in [Terraform delivery](terraform-delivery.md). With the
   storage in place, verify four grants for the console, each scoped to one container as listed above,
   the console setting and expiry on the two listed containers, and no change to the runtime. Expect
   4 to create, 3 to change and 0 to destroy. Stop on any other change or replacement.
3. After the apply, create a dataset, a judge and a simulated caller, run them and open **Quality**.
   New access can take some minutes. If a page reports an error at first, wait and try again.

## What expires

| Container | Content | Kept |
| --- | --- | --- |
| `evaluation-control` | Datasets, judges, simulated callers | No expiry |
| `evaluation-records` | Runs, tries, their conversations and results | 30 days after the last change |
| `evaluation-records` | The counter that numbers the runs | No expiry, by its own `ttl` of `-1` |
| `evaluation-audit` | Who changed what, without content | 30 days |
| `evaluation` (Blob) | Audio clips | Until [no dataset uses them](#audio-clips) |

- The conversations of a run can go shortly before the run itself, because they were written earlier.
- An expired audit record can come back: before each change of a dataset, judge or caller, the console
  writes the record of the previous change again if it is missing. It then stays for another 30 days.
- The continuous backup of the Cosmos DB account still contains expired records for as long as it goes back.

## Switch it off

1. Remove `enabled` and restore the earlier fingerprint in one change. Keep `storage_account`:
   without it, the plan proposes deleting the storage.
2. The plan shows 3 to change and 4 to destroy, and all four are the access of the console. The
   [delivery check](terraform-delivery.md#what-a-run-does) allows exactly these without `destroy`.
3. After the apply, the pages say that they aren't set up. Delete the
   [unused audio clips](#after-switching-audio-off) within 24 hours.

Everything stored stays, and nothing expires while it is off. Switched on again, the pages show it
again, and whatever is older than 30 days is then deleted.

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

The former service release checks do not apply to this storage. The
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
