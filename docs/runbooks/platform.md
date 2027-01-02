# Platform

What the `bootstrap` and `app_environment` deployments build for one environment, which service each module
owns, and which inputs are reviewed. The picture of the whole environment is in
[Environments](../environments.md); the security view is in [Platform security](platform-security.md).

## Services

| Service | Module | Root | Notes |
|---------|--------|------|-------|
| Virtual network, Container Apps subnet, private endpoint subnet, default network security group, route table | `network` | `bootstrap` | The only network resources in the repository (FR-005) |
| Private DNS zones for Cosmos, Key Vault, the Foundry account and their links | `private-dns` | `bootstrap` | Bootstrap owns the zones so a customer network can supply its own |
| Container Apps environment | `container-app-environment` | `app_environment` | Workload profiles, Consumption plan, in the delegated subnet, logging to the workspace; external so the public access flag flips in place |
| Runtime and management apps | `container-app` | `app_environment` | Single revision, exactly one replica, user-assigned identity, Key Vault secret references, health probes (runtime port 8000, management port 3000) |
| Data store | `data-store` | `app_environment` | Serverless Cosmos DB for NoSQL, one database, five containers, identity-only roles scoped per container |
| Secret store | `secret-store` | `app_environment` | Key Vault with RBAC authorization, purge protection and no public access |
| Secrets | `key-vault-secret` | `app_environment` | Written through the management API so a GitHub-hosted runner needs no network path to the vault |
| Permit signing key | `permit-key` | `app_environment` | RSA 2048 key pair for test-conversation start permits |
| Private endpoints | `private-endpoint` | `app_environment` | One each for the data store, the vault and the Foundry account |
| Management identity | `workload-identity` | `app_environment` | User-assigned identity with its role assignments |
| Foundry account and models | `model-access` | `app_environment` | `AIServices` account in `application.live_region` with key access and public network access off, the text deployment, one or two realtime deployments for the [voice model](#voice-model) and an optional [speech model](#speech-model) (versions pinned), and the runtime's least model role |
| Monitoring | `monitoring` | `app_environment` | Log Analytics workspace, Application Insights, action group, alerts and an optional [budget for the models](monitoring.md#cost-warning-for-the-models) |
| State storage | `state-backend` | `state` | See [Terraform state](terraform-state.md) |

The data store's containers are `configuration`, `configuration-audit`, `call-sessions`, `call-audit` and
`text-conversations`. Time to live comes from the environment file: audit and session containers expire after the
configured period, text history is governed per item by the runtime, and configuration never expires.

## Text model

Every text model use (the working agents, greetings, goodbyes and condensing) runs on the
`app_environment.model.text` deployment. In `int` (feature 008) it is:

```json
"text": { "deployment": "gpt-6.2-sol", "model": "gpt-6.2-sol", "version": "2026-11-17", "sku": "DataZoneStandard", "capacity": 50 }
```

- **DataZoneStandard**, not GlobalStandard: the subscription's GlobalStandard quota for `gpt-6.2-sol` is used up
  by the deployment `reference` in the account `ais-axzl2jktdnrbe`, which this project does not manage.
  DataZoneStandard processes requests inside the EU data zone. Capacity 50 keeps the earlier 50,000 tokens and
  50 requests per minute. The reasoning setting and the output limits are unchanged.
- **Deprecation**: `gpt-6.2-sol` version `2026-11-17` is deprecated on **2027-11-17**, earlier than
  `gpt-6.1-sol` (2028-03-11). Plan the next model change before that date.

### Switching the text model back

1. Set `app_environment.model.text` in `code/infra/environments/<env>/<env>.tfvars.json` back to
   `{ "deployment": "gpt-6.1-sol", "model": "gpt-6.1-sol", "version": "2026-09-29", "sku": "GlobalStandard", "capacity": 50 }`.
   The module tests keep these values valid.
2. Merge the change and rerun the infrastructure deployment (`terraform-deploy.yml`, see
   [Terraform delivery](terraform-delivery.md)). The plan replaces the text deployment and changes the runtime's
   `CALLER_TEXT_DEPLOYMENT`, which starts a new runtime revision.
3. Check the Status page: the text model is reachable. Run a short text and voice conversation.

## Voice model

Calls, simulated callers and the voice check of the Status page use one voice deployment. The environment file
has two equal places for one, so a new model can exist next to the old one:

| Value in `app_environment.model` | Meaning |
|---|---|
| `live` | A voice deployment, with the same fields as `text`. Every environment has it today |
| `live_alternate` | A second one with the same fields. Optional |
| `live_in_use` | Name of the deployment that the runtime uses. Optional: without it, `live` is used |

At least one place must be filled. The model is `gpt-live-1`, `gpt-live-1.1` or `gpt-live-1.2`, and the region must
offer it. Each deployment needs its own name, and only a voice deployment can be called `gpt-live-1`. For example,
with a version and a capacity that you check first:

```json
"live_alternate": { "deployment": "gpt-live-1.1", "model": "gpt-live-1.1", "version": "2026-11-19", "sku": "GlobalStandard", "capacity": 10 },
"live_in_use": "gpt-live-1.1"
```

The runtime gets `CALLER_LIVE_DEPLOYMENT` and `CALLER_LIVE_MODEL`, unless both would be `gpt-live-1`. The model
decides the [words of the instructions](../configuration-guide.md#explicit-browser-test-runtime).

### Switching the voice model

1. Before a second voice deployment in any environment: its platform review is recorded in
   [#273](https://github.com/PerfectThymeTech/allegro/issues/273), by a reviewer whom principle X of the
   [constitution](../../.specify/memory/constitution.md) allows. It covers the cost, the quota and the deletion.
2. Update the runtime to an image that contains #586. An older one doesn't read the two settings and stays on
   `gpt-live-1`.
3. **Add** the new model as `live_alternate`, without `live_in_use`. Merge the change and rerun the infrastructure
   deployment (see [Terraform delivery](terraform-delivery.md)). The plan adds one deployment and the two
   settings `CALLER_LIVE_OTHER_*`, which start a new runtime revision. From then on, a call that the voice in use
   refuses twice starts with the new one.
4. **Switch**: set `live_in_use` to the new name, merge and deploy. The plan changes only the settings of the two
   voices, which starts a new runtime revision. Choose a time without calls.
5. The check after the deployment compares the settings and finds both deployments. The Status page then shows the
   new name and that the voice model is reachable.
6. Before a release, hold a voice conversation in the Test Lab: numbers and letters that are read aloud, an
   interruption, a question that needs a working agent, and the goodbye. Then repeat the 20 calls of the
   simulated callers with the same callers as in the last round (the two rounds before the first switch are in
   [#596](https://github.com/PerfectThymeTech/allegro/issues/596)). Compare the figures, and link the result in the
   issue of the switch. If it is worse than before, switch back as below and don't release.

### Switching the voice model back

Set `live_in_use` to the earlier name, or remove it if that one is in `live`. Merge and deploy. The plan changes
only the settings of the two voices, and nothing stored needs a repair. This works as long as the earlier deployment exists, so
keep it until the new model has proven itself.

### Taking a voice model out

1. Switch to the other deployment and check it, as above. This needs a deployment of its own, because the
   [delivery](terraform-delivery.md) only accepts deleting a voice deployment that is in use neither before nor after
   the plan.
2. Remove the unused place from the file. If it is `live`, keep `live_in_use`, which is then required. Merge and
   deploy. The plan deletes this deployment, which holds no data, and the two settings `CALLER_LIVE_OTHER_*`.
3. The free place can take the next model. Going back to a model that was taken out means adding it again.

**Changing the name, model or type of a voice deployment** can replace it, and a replacement stays blocked. Add the
new one in the free place instead, then switch.

### Going back to a release before #586

First remove `live_alternate` and `live_in_use` from the file, with the voice deployment in `live`. That release has
no count for it. Terraform 1.17.2 moves the deployment back in the state by itself, and this block in the module
`model-access` makes it explicit. The plan must show the move and nothing to delete or replace:

```hcl
moved {
  from = azurerm_cognitive_deployment.live[0]
  to   = azurerm_cognitive_deployment.live
}
```

## Speech model

`app_environment.model.audio` adds a model that speaks and listens. It has the same fields as `text` and `live`.
Without it there is no deployment and no setting. Only `int` has it, since 2026-12-29, with made-up data.
[Generated speech for datasets](../management-frontend.md#generate-speech-and-variants) and the
[judge for speech and tone](../architecture.md#how-the-agent-sounds-in-a-call) use it. In `int` it is:

```json
"audio": { "deployment": "gpt-audio-1.5", "model": "gpt-audio-1.5", "version": "2026-02-23", "sku": "GlobalStandard", "capacity": 10 }
```

- **Capacity 10** allows about 10,000 tokens a minute. The judge sends a whole call in one request, and a call of
  10 minutes needs about 6,000. Capacity 1 allows only about 1,000, so the model would refuse long calls. The
  model is billed by use, not by this number.
- **GlobalStandard** can process requests outside the EU. That is fine in `int`, because only made-up text and
  generated voices are sent. Choose again before real data is used.
- **Retirement**: version `2026-02-23` retires on **2027-08-24**. Plan its successor before that date.

### Switching the speech model on

1. Before any environment: the platform review of the deployment is recorded in
   [#273](https://github.com/PerfectThymeTech/allegro/issues/273), by a reviewer whom principle X of the
   [constitution](../../.specify/memory/constitution.md) allows.
2. Update the console and the runtime to images that contain #520, the console first. An older console refuses a
   status with the new entry and shows the runtime as unreachable.
3. Add the value to `code/infra/environments/<env>/<env>.tfvars.json`, merge it and rerun the infrastructure
   deployment. The plan adds one deployment in the existing account, after the others, and gives the runtime
   `CALLER_AUDIO_DEPLOYMENT`. There is no new account, network or role.
4. The check after the deployment finds the deployment and the setting. `GET /v1/status` of the runtime then
   [names the model](../conversation-endpoints.md#speech-model-in-the-status).
5. First check with the real model: in a dataset with two or three made-up text cases, one with a number, choose
   **Generate speech**, then **Make synthetic variants** with two speeds, an accent and a noise. Listen to every new
   clip. If a job fails because of other words, the kind of difference is in the
   [log](evaluation.md#generated-speech).

**Taking it out**: remove the value, merge and deploy. The plan deletes only this deployment, which holds no data,
and removes the setting. **Changing its deployment name** replaces it, and a replacement stays blocked: take it out,
deploy, then add it with the new name and deploy again.

## Fast text model

`app_environment.model.text_fast` adds a second, faster text model beside `text`, with the same fields. Without it there
is no deployment and no setting, and every agent uses `text`. Only `int` has it. An agent uses it only if its
editor chooses ["Fast"](../configuration-guide.md#text-model-of-an-agent-schema-250) and publishes. An example:

```json
"text_fast": { "deployment": "gpt-6-luna", "model": "gpt-6-luna", "version": "2026-09-22", "sku": "DataZoneStandard", "capacity": 50 }
```

- **Candidates**: `gpt-6-luna` (`2026-09-22`) and `gpt-6.1-terra` (`2026-10-26`). Both can use tools, which Welcome and
  Routing need. Check the region, the version and its retirement date in
  [Microsoft's list](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability)
  on the day you add one.
- **Quota**: the model needs quota of its own under its deployment type. Every greeting and handover of an agent with
  "Fast" counts against it. A request that it refuses isn't sent to the strong model instead.
- **Cost**: billed by use, not by capacity. Requests that move to it no longer cost anything on the strong model.
- **Where data is processed**: DataZoneStandard stays inside the EU data zone, GlobalStandard doesn't.

### Switching the fast text model on

1. Before any environment: the platform review of the deployment (cost, quota and the allowed deletion) is recorded in
   [#273](https://github.com/PerfectThymeTech/allegro/issues/273), by a reviewer whom principle X of the
   [constitution](../../.specify/memory/constitution.md) allows.
2. Update the console and the runtime to images that contain #605, the console first. An older console refuses a
   status with the new entry and shows the runtime as unreachable.
3. Add the value to `code/infra/environments/<env>/<env>.tfvars.json`, merge it and rerun the infrastructure
   deployment. The plan adds one deployment in the existing account, after the others, and gives the runtime
   `CALLER_TEXT_FAST_DEPLOYMENT`. There is no new account, network or role.
4. The check after the deployment finds the deployment and the setting. `GET /v1/status` of the runtime then names it
   as `fastText`, and Agent Studio shows the choice.
5. In a draft, choose "Fast" for Routing and Welcome, and check a greeting and a handover in the Test Lab, in voice and
   in text. Then publish.
6. **Before a release**, hold the same 20 simulated calls twice, with Routing on "Thorough" and on "Fast". With "Fast",
   the median time of a handover must be lower, and no more requests may reach the wrong agent. Link the scenarios and
   the results from the release record, as Principle XVIII of the constitution requires. A worse result stops the
   release.

**Going back**: choose "Thorough" and publish, or restore the earlier version. New conversations use the strong model at
once. This needs no deployment. An image from before #605 refuses a version with "Fast", so publish one without it before
you go back to such an image.

### Taking the fast text model out

1. In Agent Studio, choose "Thorough" for every agent that has "Fast", and publish. New conversations then use only the
   strong model. Wait until the running ones have ended: a request to a model that is deleted fails, so a caller could
   lose an answer.
2. Remove the value, merge and deploy. The plan deletes only this deployment, which holds no data, and removes the
   setting. The [delivery](terraform-delivery.md) accepts that only once the file no longer names the model. The model is
   deleted **before** the runtime gets its new setting. So start no new calls until the deployment has ended: an agent
   that still has "Fast" would ask a model that is gone.

An agent that still has "Fast" uses the strong model afterwards. **Changing the deployment name** replaces the
deployment, and a replacement stays blocked: take it out, deploy, then add it with the new name and deploy again.

## Notifications of the console

One value, `app_environment.data_store.notifications_enabled`, adds the `notifications` container,
the management identity's data access to it and the console's setting
`CALLER_NOTIFICATION_STORAGE`. It is `false` by default. Only `int` turns it on, since
2026-12-28, for tests of the maintainer with made-up data; the reviews below are still open.

**Before switching on in another environment**, record these in
[#297](https://github.com/PerfectThymeTech/allegro/issues/297): the independent privacy review, the
independent security review, and one check of the list and of marking as read against a real
Cosmos DB account with synthetic data. The environment also needs the v2 console.

1. Set the value to `true` in the environment file and calculate the new reviewed fingerprint
   (see [Notification storage](../configuration-guide.md#notification-storage)).
2. Review the plan. It must add one container and one role assignment, and change the
   management app's settings. Stop if it changes other data.
3. After the deployment, publish a revision and check that the bell shows it.

**To switch off**, remove the value and restore the earlier fingerprint. The plan removes the
container with its notifications, the access and the setting. Published revisions aren't affected.
Backups can keep the deleted items for up to the account's backup period.

## Drafts of the console

One value, `app_environment.data_store.drafts_enabled`, adds the console's setting
`CALLER_DRAFT_STORAGE`. It is `false` by default and on in `int` since 2026-12-28, for tests of the maintainer with made-up data. Drafts use the
`configuration` container and the access that the console already has.

For `int`, an independent review agent has read the design and the code, as recorded in
[#298](https://github.com/PerfectThymeTech/allegro/issues/298). The reviews by another person stay due before other people get access or real data is used.

**Before the first activation in another environment, or before other people use `int`**, record the
independent security, privacy and platform decisions against the exact revision in
[#298](https://github.com/PerfectThymeTech/allegro/issues/298). These include independent security
and privacy decisions on the release note and publishing from the card. The environment also needs
the v2 console with tests, and one replica of it.

1. Set the value to `true` in the environment file and calculate the new reviewed fingerprint
   (see [Draft storage](../configuration-guide.md#draft-storage)).
2. Review the plan. It must change only the settings of the management app: this one and the
   fingerprint. Stop if it changes a resource or data.
3. After the deployment, save a small change as a draft, check that the live version is the same,
   and discard the draft.

**What is stored**, all in the partition `default`:

| Item | Deleted |
| --- | --- |
| Draft, with its content and its editor's sign-in name | 30 days after its last change, or when it is published or discarded |
| Published revision, with its publisher's sign-in name | Never |
| Marker of an editor's last write (`draft-owner-v1-`), without content | 30 days and 15 minutes after that write |
| Marker of the live version (`draft-publication-v1`), without content | Never |
| Record of a save, discard or publish, without content | With its audit record (`CALLER_AUDIT_RETENTION_SECONDS`) |
| Frozen copy for a test | After the test, at the latest after 15 minutes; for a run after one day |

Backups can keep deleted items for up to the account's backup period.

**Before switching off**, check that no audit record waits for its delivery. Run this query on
`configuration` in the partition `default`:

```sql
SELECT VALUE COUNT(1) FROM c
WHERE STARTSWITH(c.id, "draft-command-v1-") AND NOT IS_DEFINED(c.acknowledged)
```

The console attempts delivery every five minutes, at most 24 records per pass. It prioritizes
records that may expire before the next pass can deliver them. A backlog can take several passes
to clear even when the audit container answers. Wait until the result is 0. A record that still
waits when drafts are switched off is delivered only if they are switched on again before it expires.

**To switch off**, remove the value and restore the earlier fingerprint. The live version isn't
affected. Stored drafts are neither shown nor used, and expire by themselves.

## Release gate of the console

One value, `app_environment.application.quality_gate_required`, adds the console's setting
`CALLER_QUALITY_GATE=required`. Then only a draft that passed its run on **Quality** with exactly
its current content can be published. Nothing can be published without a draft any more, also not
with an access token or the default prompts command: make the change in a draft instead. The value is
`false` by default, and no environment selects it yet.

**Before the first activation**, record the independent security and privacy reviews in
[#273](https://github.com/PerfectThymeTech/allegro/issues/273). The security review covers the gate
in the real console, which works since
[#520](https://github.com/PerfectThymeTech/allegro/issues/520). Principle X of the
[constitution](../../.specify/memory/constitution.md) says who may do them. A person reviews before
anybody else gets access.

The gate also needs:

- `app_environment.evaluation.enabled` and `app_environment.data_store.drafts_enabled` set to
  `true`, and the v2 console. The validation names each value that is missing.
- A console image that contains #520. An older one refuses to start with the setting.
- Test cases or callers with at least one judge that blocks a release, and one draft that has already
  passed on **Quality**. Otherwise no draft may be able to pass, so nothing could be published.

1. Set the value to `true` in the environment file and calculate the new reviewed fingerprint
   (see [Quality Result before Publishing](../configuration-guide.md#quality-result-before-publishing)).
2. Review the plan. It must change only the settings of the management app: this one and the
   fingerprint. Stop if it changes a resource or data.
3. After the deployment, save a small change as a draft and check that it can't be published before
   it passed its run.

**To switch it off**, remove the value and restore the earlier fingerprint, or calculate it again if
another reviewed setting has changed since. Drafts, runs and the live version stay as they are.

**If no draft can pass**, for example because the model of the judges is down, a bad live version can't
be replaced in the console either: going back to an earlier version is a draft as well and needs its
own run. Switch the gate off, publish, and switch it on again afterwards.

## What is not built here

The sign-in registration, its roles and the runtime identity are not created by Terraform. The identity script
(or, until it is delivered, a directory administrator)
creates the directory objects. Terraform reads the runtime identity and fails with a message that names the
setting when it is missing. Model quota is not created either: it belongs to the subscription, and a missing
quota fails the apply of a model deployment with the provider's reason.

## Reviewed inputs

The inputs are the `environment` object (name, location, subscription, tenant, deployment identity, tags and
public access) and the four deployment objects in `<env>.tfvars.json`. The validator checks their shape and the
rules in the [environment files contract](../../specs/004-int-environment-setup/contracts/environment-files.md),
and rejects any secret. Every module's inputs have descriptions; read a module's README for its inputs, outputs,
failure behavior and security assumptions.

## Cost boundaries

An idle environment costs little: one replica per app, a serverless data store, a pay-as-you-go workspace and
private endpoints. There is no firewall, NAT gateway, registry or cluster. The log workspace has a daily cap and
a retention period in the environment file. Review the plan's change list before approving anything that creates
a paid resource.

## Verification

`verify_terraform.py check` runs the native tests of every module and root with mocked providers; the structure
check keeps one service module call per service file. Neither needs an Azure credential.
