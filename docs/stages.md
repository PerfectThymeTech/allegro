# Stages

A stage is an [environment](environments.md) with its own file. Today there is one: `int`. This document says
what further stages share, why, what each one costs and what fails together. **No other stage exists**, and
nothing here creates one. [Create a stage](#create-a-stage) is the checklist for the day when one is needed.

Two prices decide what is worth sharing:

| Shared | List price | What one more stage pays alone |
| --- | --- | --- |
| Private DNS zones | 0.50 USD per zone and month | 10 zones, so **5 USD a month** |
| Storage for the Terraform state | 0.0392 USD per GB and month, stored in two regions | **Less than 0.10 USD a month**, because a state is small |

So sharing saves little money. It saves work: a stage that shares creates no state account and no zones.

- **Test stages** (`dev`, `tst`) share both with `int`.
- **Production** (`prd`) shares neither. Terraform and the checks refuse it.
- Everything that holds data, keys or quota belongs to one stage alone.

```mermaid
flowchart LR
    accTitle: What int, a test stage and production share
    accDescr: From left to right, int, tst and production each have their own network, apps, data, vault, models and logs. tst uses the state account and the private DNS zones of int. Production has its own state account and zones. All three run the same images.
    subgraph INT["int, exists today"]
        IA["Network, apps, data,<br/>vault, models, logs"]
        IS["State account<br/>one pair of containers for each stage"]
        IZ["10 private DNS zones"]
    end
    subgraph TST["tst, not created"]
        TA["Network, apps, data,<br/>vault, models, logs"]
    end
    subgraph PRD["Production, not created"]
        PA["Network, apps, data,<br/>vault, models, logs"]
        PS["State account"]
        PZ["10 private DNS zones"]
    end
    IMG["Images on GitHub"]
    IA --- IS
    IA --- IZ
    IS ---|"own containers"| TA
    IZ ---|"own network link"| TA
    PA --- PS
    PA --- PZ
    TA ~~~ PA
    IMG -.->|"same tag"| IA
    IMG -.->|"same tag"| TA
    IMG -.->|"same tag"| PA
```

## What is shared

The costs are for one more stage with the sizes of the [example](../code/infra/examples/tst/tst.tfvars.json).
[How they were calculated](#prices) is below.

| Resource | Shared? | Why | USD per month for each stage | If it fails |
| --- | --- | --- | --- | --- |
| State account with its containers, lock and rights | Test stages: yes, with `int`. Production: no | One account less to set up. Each stage reaches only its own two containers | Less than 0.10, alone or shared | No sharing stage can be deployed. Running stages go on |
| Private DNS zones | Test stages: yes, with `int`. Production: no | The names are the same in every stage, and one set can serve many networks | 5 alone, 0 shared | New connections to database, vault, storage and models fail in **every** sharing stage and in `int` |
| Links from the zones to the network | No | A link belongs to one network | 0 | Only its stage loses the names |
| Network with subnets, security group and route table | No | Production must never reach test | 0 | The others go on |
| Private endpoints | No | Each one leads to the data of one stage | 22 for three, 37 for five as in `int` | The others go on |
| Images | Yes, all stages | Every stage runs exactly what was tested | 0, the packages are public | Running apps go on. No stage can start a new copy while GitHub's registry is down |
| Container Apps environment and both apps | No | Each stage has its own version, settings and access | 24 when idle to 79 when always busy, and up to 22 for load balancer and address | The others go on |
| Models in Microsoft Foundry | One account for each stage | Tests must never use up the quota of production. Quota counts for each subscription and region, so **production needs its own subscription**. Two stages in one subscription share it even with two accounts | Only what is used. A deployment alone costs nothing | The others go on, unless the region or the model itself fails |
| Database (Cosmos DB) | No | It holds conversations and settings | Only what is used: 0.305 for a million request units, 0.25 for each GB | The others go on |
| Storage for recordings and quality checks | No, and only `int` has them today | They hold voices and test results | 0 while they are off | The others go on |
| Key Vault with the signing key and the sign-in secret | No | A key of test must never open production | Less than 0.10 | The others go on |
| Identities, roles and rights, app registrations | No | Each identity may reach one stage only | 0 | The others go on |
| Logs, metrics and alerts | No | Logs can name people and need their own access | 0 to 90 for logs, at most 1 GB a day. Up to 13 for alerts | The others go on, and only this stage is blind |
| Resource groups | No | They are the border for rights and for taking a stage down | 0 | The others go on |

**One more test stage costs about 70 to 135 USD a month**, before logs, calls and data. Most of it is for
apps that always run. Sharing lowers this by 5 USD.

## The proposal, point by point

| Proposal of [#747](https://github.com/PerfectThymeTech/allegro/issues/747) | Result | Constitution and security |
| --- | --- | --- |
| Share one state account | Only among test stages | Principle VIII asks for an access-controlled, encrypted and locked state. A state can hold secrets, so production stays apart, and nobody gets rights on the whole account |
| Share one set of zones | Only among test stages | Principle II asks for the least rights. A deployment that links its network could disturb the names of `int`. That is acceptable for made-up data, not for production |
| One network for each stage | Yes | Principle II, isolation. Shared zones connect no networks: they only translate names |
| Share the images | Yes, as today | Images are public, scanned and hold no settings. Each stage names them by a tag that never changes |
| One model account for each stage | Yes, with its own subscription for production | Principle I asks to check the real quota before use |
| Database, storage, vault and identities for each stage | Yes | Principle II, data and keys |
| Logs for each stage | Yes | Principle II, least rights on logs |

## Risks of sharing

| Risk | What limits it | What remains |
| --- | --- | --- |
| The deployment of `tst` disturbs the names of `int` | Only test stages share, `int` has made-up data, and the deployment gets its own role that can't change records | The role can remove the link of `int`. Then `int` loses its database, vault and models until `bootstrap` is applied again. Whether the role is enough is proven only when `tst` is created |
| The deployment of `tst` reads the state of `int`, which can hold two secrets | It has rights on its own two containers only, and the checks refuse one identity in two stages | Whoever manages the account of `int` can reach all states |
| Somebody changes a setting of the shared account by hand | `int` checks the settings before each of its own plans | `tst` doesn't notice it. Only the next plan of `int` does |
| The account or the zones are deleted | A lock protects the account. Azure deletes no zone while a network is linked | Without the account, no sharing stage can be deployed |
| A stage gets a private connection for Azure Monitor | There is none today | Its names are the same in every stage, so the last one would redirect the logs of the others. **That stage needs its own zones first** |

The owner reviews security, access and cost in
[#769](https://github.com/PerfectThymeTech/allegro/issues/769) before the first stage shares.

## Moving a version between stages

An editor can take a published version as a file out of one stage and import it in another
([#720](https://github.com/PerfectThymeTech/allegro/issues/720)).
The workflow [Move a version](runbooks/move-version.md) does the same with checks and an approval
([#721](https://github.com/PerfectThymeTech/allegro/issues/721)). It is off in every stage.

**No stage other than `int` can take a version today.** Export and import are on the page *Releases*, which
only Console v2 has, and Terraform refuses Console v2 outside `int`. That has to be opened first, see below. The
points in [#297](https://github.com/PerfectThymeTech/allegro/issues/297) must be done before that, too.

Stages and versions fit together like this:

| | What | How |
| --- | --- | --- |
| **Moves** | A published version | With the file of #720 or the workflow of #721, once it is switched on. The target checks it first |
| **Moves separately** | The images | A pull request writes their tags into the file of the target. Do this first, so that the target understands the version |
| **Stays** | Conversations, recordings, users, rights, secrets, keys, logs and the Terraform state | Never leaves its stage |
| **Stays** | Names, addresses, model deployments and other values that differ | The target uses its own. The file of a version has only fingerprints of addresses and sign-ins, which tell that something differs |

Sharing changes nothing here: the workflow reaches the apps of a stage, never the state account or the zones.
Before a version can move to a new stage, the stage must run, have Console v2 with drafts, and have every model
and voice that the version uses. The workflow also needs the GitHub environment of the stage, with an approval
if you want one.

**Some features stay off outside `int`.** Terraform refuses Console v2, quality checks (also those with
made-up calls) and recordings in every other stage. So no other stage can require a passed quality check
before publishing either. To open one of them, its open reviews must be done and a feature of its own must
change the rule. A value in the file isn't enough.

## Create a stage

One checklist for every new stage. It uses `tst` as the example. Nobody has created a second stage yet, so the
steps come from `int`, the code and a trial of the files on a computer. Only the steps that `int` has run are
proven in Azure.

**There are two ways.** Choose first, because some steps differ:

| | Shares with `int` | Has its own |
| --- | --- | --- |
| For | `dev` and `tst` | `prd` always, others if you want |
| Files in the folder of the stage | 3 | 4, also `state.azurerm.tfbackend.json` |
| `state` in `<stage>.tfvars.json` | As in the example | Like `int`, with the object ID of the stage's own deployment identity in `writer_principal_ids` |
| `bootstrap.shared_private_dns_resource_group_id` | As in the example | Remove the line |
| `container_name` in the other files | `tfstate-tst` | `tfstate` |
| `TF_PLAN_CONTAINER` in GitHub | `tfplans-tst` | `tfplans` |
| Step 6 | The owner of `int` lets the stage in | You create the state account |

**Who is needed.** One person can have several of these roles:

- **Owner of `int`**: decides about sharing and has *Owner* on the subscription of `int`.
- **Azure administrator**: has *Owner* on the subscription of the new stage.
- **Directory administrator**: *Privileged Role Administrator* or *Global Administrator* in Entra ID, and *Owner* on the
  subscription of the stage for step 8.
- **Engineer**: writes the pull requests and starts the workflows. Needs a computer that is
  [set up](development-setup.md), with PowerShell 7 and the Azure CLI.
- **Reviewer**: another person, who approves the pull requests and each workflow run. As long as one person
  maintains the repository, [that person approves as administrator](runbooks/terraform-delivery.md#protection).

The commands here are for Bash. Those that start with `az` also run in the Azure Cloud Shell. The others need the
computer of the engineer, on Windows with Git Bash or WSL. The commands in the runbooks are for PowerShell.

**How long it takes:** about 6 hours of work, usually spread over two days because of the approvals.

| Step | Who | Time |
| --- | --- | --- |
| [1. Review](#1-review) | Owner of `int` | 1 hour, estimate |
| [2. Subscription and deployment identity](#2-subscription-and-deployment-identity) | Azure administrator | 45 minutes, estimate |
| [3. Group of users](#3-group-of-users) | Directory administrator | 5 minutes, estimate |
| [4. GitHub environment](#4-github-environment) | Administrator of the repository | 15 minutes, estimate |
| [5. Files of the stage](#5-files-of-the-stage) | Engineer, reviewer | 1 hour, estimate |
| [6. State account and rights](#6-state-account-and-rights) | Owner of `int`, or the engineer for an own account | 30 minutes, estimate |
| [7. Network and names](#7-network-and-names) | Engineer, reviewer | 2 and 16 minutes in two runs of `int` |
| [8. Sign-in, fingerprint and images](#8-sign-in-fingerprint-and-images) | Directory administrator, engineer, reviewer | 1 hour, estimate |
| [9. Apps and data](#9-apps-and-data) | Engineer, reviewer | 7, 8 and 25 minutes in three runs of `int` |
| [10. Sign-in address and first community](#10-sign-in-address-and-first-community) | Directory administrator, user, engineer | 45 minutes, estimate |
| [11. Repeat and hand over](#11-repeat-and-hand-over) | Engineer | 20 minutes, estimate |

The times of `int` are from the start to the end of a workflow run, so they include waiting for an approval.

**To run a workflow:** on GitHub, open **Actions**, choose the workflow, then **Run workflow** on `main`. Enter the
stage as `environment` and tick `apply_changes`. The reviewer approves twice: before the plan, and again after
reading its numbers in the job summary. Without `apply_changes`, the run is green but changes nothing.

### 1. Review

**Who:** owner of `int`, or the owner of the stage if it doesn't share. **Needs:** this document and the built code.

- [ ] Open an issue for the stage. For `tst`, it is [#769](https://github.com/PerfectThymeTech/allegro/issues/769).
- [ ] **Only if the stage shares:** review security, access and cost of [sharing](#risks-of-sharing), and finish what
  #769 lists under *Before the first step*. Its other two proofs can only be made while the stage is created; the steps
  below say where. Nobody uses the stage before they are there.
- [ ] **For every stage:** decide who may reach the apps, because step 5 needs it
  ([public access](runbooks/public-access.md)):

  | `public_access` | Who gets in | How you see that the stage works |
  | --- | --- | --- |
  | On, for some addresses. **Best for a stage with few users** | Only these addresses | Two observations together, see below |
  | Off, as in the example | Nobody, because no other computer reaches the apps | You don't: **the checklist ends after step 9.** Before step 10, change the file to one of the other two in a reviewed pull request and repeat step 9 |
  | On, for `0.0.0.0/0`, as in `int` | Everybody reaches the sign-in page. Only sign-in and roles protect the apps | The check after the deployment does everything |

  With some addresses only, GitHub's own machines are refused. So `functional-journey` can't pass, and these two
  observations replace it: **an allowed person** signs in and gets an answer on the page **Test** (step 10), and **the
  refused machine** of GitHub is seen by the check `public-access-matches`, which passes.

**Worked when:** the issue has the decision and, if the stage shares, the results of *Before the first step*. The plan of
`int` is proven in step 6, and the role for the zones in steps 6, 7 and 9.

### 2. Subscription and deployment identity

**Who:** Azure administrator. **Needs:** an Azure subscription of its own for the stage, in the tenant of `int` if it
shares.

- [ ] Register the services that Terraform uses. Terraform doesn't do it:

  ```bash
  az login --tenant <tenant ID>
  az account set --subscription <subscription ID of the stage>
  for service in App CognitiveServices DocumentDB Insights KeyVault ManagedIdentity Network OperationalInsights Storage; do
    az provider register --namespace "Microsoft.$service" --wait
  done
  ```

- [ ] Check the quota for every model in `app_environment.model` of the example. `capacity` is what it needs:
  `az cognitiveservices usage list --location swedencentral --output table`. If it's too low, request more in Azure.
  That can take days.
- [ ] Create the deployment identity. GitHub signs in with it. Choose both names, but not those of the example's
  resource groups:

  ```bash
  az group create --name <group> --location swedencentral
  az identity create --name <identity> --resource-group <group> --query "{clientId:clientId, objectId:principalId}"
  ```

- [ ] Note **both IDs**. They look alike but aren't the same: the **client ID** goes into `environment.client_id` and
  into GitHub, the **object ID** gets the rights and goes into the file of `int`.
- [ ] Give it *Contributor* and *User Access Administrator* on the subscription of the stage, because Terraform also
  grants rights there:

  ```bash
  for role in "Contributor" "User Access Administrator"; do
    az role assignment create --assignee-object-id <object ID> --assignee-principal-type ServicePrincipal \
      --role "$role" --scope /subscriptions/<subscription ID of the stage>
  done
  ```

- [ ] Let GitHub sign in as this identity: run `Set-DeploymentFederation.ps1` with `-Environment tst`. The command is
  under *Azure* in [Prerequisites](runbooks/environment-bring-up.md#prerequisites).

**Worked when:** `az provider list --query "[?registrationState=='Registered'].namespace" --output tsv` lists all nine
services, `az role assignment list --assignee <object ID> --all --output table` lists both roles, and a second run of
`Set-DeploymentFederation.ps1` changes nothing.

### 3. Group of users

**Who:** directory administrator. **Needs:** nothing from the steps before.

- [ ] Create a group in Entra ID, add the people who edit and test on this stage, and note its object ID. **Don't
  take the group of `int`**, unless the same people should get in. No check compares the groups.

**Worked when:** `az ad group show --group <object ID>` shows the new name.

### 4. GitHub environment

**Who:** administrator of the repository. **Needs:** the client ID from step 2.

- [ ] On GitHub, open **Settings > Environments > New environment** and name it exactly like the stage: `tst`.
- [ ] Turn on **Required reviewers** with at least one person, and **Prevent self-review**. Under **Deployment
  branches and tags**, choose **Protected branches only**.
- [ ] Add the secrets `AZURE_CLIENT_ID` (client ID from step 2), `AZURE_TENANT_ID` and `AZURE_SUBSCRIPTION_ID` (of the
  stage). `MANAGEMENT_SIGNIN_SECRET` follows in step 8.
- [ ] Add the **variable** `TF_PLAN_CONTAINER` with `tfplans-tst`, or `tfplans` for an own account. If a stage
  shares, the deployment refuses every other name.

**Worked when:** the page of the environment shows the two rules, three secrets and one variable. Step 7 is the first
real test.

### 5. Files of the stage

**Who:** engineer, then reviewer. **Needs:** the IDs from steps 2 and 3 and the decision from step 1.

- [ ] Copy the example: `cp -r code/infra/examples/tst code/infra/environments/tst`. The folder may only be called
  `dev`, `tst` or `prd`. For another name than `tst`, also rename the variable file and change `tst` inside all
  files. **Don't replace it everywhere at once**: the word `bootstrap` contains it, too.
- [ ] In `tst.tfvars.json`, replace what is made up:

  | Value | What to enter |
  | --- | --- |
  | `environment.tenant_id`, `subscription_id`, `client_id` | From step 2. Here the **client** ID |
  | `environment.tags.owner` | The team that looks after the stage |
  | `environment.public_access` | Your decision from step 1 |
  | `bootstrap`, the three address ranges | A free range. The size of the example is enough |
  | `app_environment.identity.user_group_id` | From step 3 |
  | `app_environment.data_store.name`, `secret_store.name`, `model.account_name` | Names that nobody else in Azure uses. Check them with the commands below, because step 9 stops at a taken name without saying which |
  | `app_environment.monitoring`, the e-mail address and `owner` | Who gets the alerts |
  | Both `image.tag` | The tags that `int` uses now, from `int.tfvars.json` |
  | `management_app_client_id`, `runtime_app_client_id`, `reviewed_fingerprint` | **Leave them.** They follow in step 8 |

- [ ] **Add nothing that only `int` may use.** The example leaves it out, and Terraform refuses it in every other stage:

  | Stays off | Settings in `app_environment` |
  | --- | --- |
  | Console v2, and with it the page *Releases* | `application.management_shell` with `v2` |
  | Quality checks, also those with made-up calls | `evaluation`, `synthetic_evaluation` and `application.quality_gate_required` |
  | Recordings of test calls | `recordings.enabled` |

  To open one of them, its open reviews must be done first, and then a feature of its own must change the rule.
- [ ] Check the three names. They are free if the first command prints `false`, the second one `"nameAvailable": true`,
  and the third one finds no address:

  ```bash
  az cosmosdb check-name-exists --name <data_store.name>
  az keyvault check-name --name <secret_store.name>
  nslookup <model.account_name>.cognitiveservices.azure.com
  ```

- [ ] **If the stage shares:** leave `state`, `shared_private_dns_resource_group_id` and the two other files as they are.
  They already name the resources of `int`. In `code/infra/environments/int/int.tfvars.json`, add the **object ID**
  from step 2 to `state`:

  ```json
  "shared_with": { "tst": ["<object ID of the deployment identity of tst>"] }
  ```

- [ ] **If it has its own account:** change what the [table above](#create-a-stage) says. Take `state` and
  `state.azurerm.tfbackend.json` from `int`, but without `shared_with`, and use new names for the group and the account.
  The account takes 3 to 24 lowercase letters and digits, and `az storage account check-name --name <account>` must
  show `"nameAvailable": true`. Use both names in all three `.azurerm.tfbackend.json` files. `key` starts with the name
  of the stage.
- [ ] Check the files:

  ```bash
  uv run --project code/tools --locked python code/tools/scripts/validate_environment.py
  git grep --untracked -nE '0{8}-0000|sha-0{40}|"0{64}"|example\.com' -- code/infra/environments/tst
  ```

- [ ] Open a pull request and merge it after the review. **Merging deploys nothing.**

**Worked when:** the first command ends with `environment_valid` and lists your stage. A warning `open_range` is normal
if the apps are open to everybody. The second command finds only the three values that follow in step 8.

### 6. State account and rights

**If the stage shares. Who:** owner of `int`, with the engineer and the reviewer for the workflow. **Needs:** step 5 is
merged.

- [ ] Run the workflow **Terraform State** for the environment **`int`**, not for `tst`. Approve only if the plan shows
  **4 to add, 0 to change, 0 to destroy**: the containers `tfstate-tst` and `tfplans-tst` and a right on each.
- [ ] Create the role for the zones, once for all test stages. It can link a network and use the names, but it can't
  change a name. `<zones>` is the value of `shared_private_dns_resource_group_id` in the example:

  ```bash
  az account set --subscription <subscription ID of int>
  az role definition create --role-definition '{
    "Name": "Shared private DNS zones",
    "Description": "Link a network and use the zones, but never change a record",
    "Actions": [
      "Microsoft.Network/privateDnsZones/read",
      "Microsoft.Network/privateDnsZones/join/action",
      "Microsoft.Network/privateDnsZones/virtualNetworkLinks/*"
    ],
    "AssignableScopes": ["<zones>"]
  }'
  ```

- [ ] Give it to the deployment identity of the stage. A new role can take some minutes until Azure finds it:

  ```bash
  az role assignment create --assignee-object-id <object ID> --assignee-principal-type ServicePrincipal \
    --role "Shared private DNS zones" --scope "<zones>"
  ```

**Worked when:** the workflow is green, and this list shows **only** the new role. That also proves that the stage can't
change the names of `int`:

```bash
az role assignment list --assignee <object ID> --scope "<zones>" --include-inherited --include-groups --output table
```

**If the stage has its own account. Who:** engineer, signed in with *Owner* on the subscription of the stage. **Needs:**
step 5 is merged, and a checkout of `main` with its files.

- [ ] Give yourself *Storage Blob Data Contributor* on the subscription and wait about 5 minutes. *Owner* alone can't write
  into the storage, and the command moves the first state there:

  ```bash
  me=$(az ad signed-in-user show --query id --output tsv)
  az role assignment create --assignee "$me" --role "Storage Blob Data Contributor" \
    --scope /subscriptions/<subscription ID of the stage>
  ```

- [ ] Create the account with [`state-create`](runbooks/environment-bring-up.md#3-state) and `--environment <stage>`: first
  without `--confirm-apply`, then with it.
- [ ] Take the right away again: the same command with `delete` instead of `create`.

**Worked when:** the command prints `terraform_state_created`. Look for that before you take the right away.

### 7. Network and names

**Who:** engineer, then reviewer. **Needs:** steps 4 and 6.

- [ ] Run **Terraform Bootstrap** for the stage. For a stage that shares, the plan adds 10 links and **no** zone.
  Otherwise, it adds 10 zones and 10 links. Nothing is changed or destroyed.
- [ ] If it shares: run **Terraform Bootstrap** for `int` with `expect_no_changes` and without `apply_changes`.

**Worked when:** both runs are green. The second one shows that `int` is as before.

If it stops, the log hides the details on purpose. The name of the red step says where to look:

| Red step | Then |
| --- | --- |
| *Verify protected plan environment* | `terraform_delivery_context_invalid`: compare the three secrets with step 2 and the variable file. `terraform_environment_unprotected`: the rules from step 4 are missing |
| *Authenticate to Azure with OIDC* | The name of the environment differs from `-Environment` in step 2 |
| *Plan and store private review artifacts* | The stage can't reach its storage. The right from step 6 is missing or a few minutes old, the file of `int` has the client ID instead of the object ID, or `TF_PLAN_CONTAINER` is wrong |
| *Apply only the reviewed checksum-bound saved plan* | The cause is in the Azure portal under **Activity log** of the subscription, and of `int` if the stage shares. If a link was refused, the role for the zones is missing or too small. `int` isn't affected, and its owner decides about the role |

### 8. Sign-in, fingerprint and images

**Who:** directory administrator for the script, the secret and the runtime's client ID, then engineer and reviewer. If the
directory administrator can't change GitHub, the administrator of the repository enters the secret. **Needs:** step 7, and a
checkout of `main` with the files of step 5.

- [ ] Run `Initialize-Identity.ps1 -Environment tst`, first with `-WhatIf`. The commands and the rights are in
  [Bootstrap, then identity](runbooks/environment-bring-up.md#4-bootstrap-then-identity). It creates **new** app
  registrations called `caller-tst-...`. Never enter those of `int`: no check compares them.
- [ ] Copy the secret from `code/.local/identity/tst/management-signin-secret` into the secret
  `MANAGEMENT_SIGNIN_SECRET` of the GitHub environment, then delete the folder `code/.local/identity/tst`.
- [ ] Get the client ID of the identity that the script created for the runtime, and give it to the engineer:

  ```bash
  az identity show --name id-caller-tst-runtime --resource-group rg-caller-tst-identity --query clientId --output tsv
  ```

- [ ] Enter the two client IDs that the script printed as `management_app_client_id` and `runtime_app_client_id`.
- [ ] Work out the fingerprint. It proves that somebody has looked at the settings: the management app only starts if
  it gets the same result. Save this **outside** the repository, for example as `/tmp/tst-settings.json`. Replace
  everything in `<...>` with the value of `tst.tfvars.json` that it names. The addresses with `example.com` can stay,
  because they don't count:

  ```json
  {
    "CALLER_MODE": "live",
    "AZURE_CLIENT_ID": "00000000-0000-4000-8000-000000000001",
    "CALLER_COSMOS_ENDPOINT": "https://<data_store.name>.documents.azure.com:443/",
    "CALLER_COSMOS_DATABASE": "caller",
    "CALLER_AUDIT_RETENTION_SECONDS": "<data_store.configuration_audit_ttl>",
    "CALLER_TENANT_ID": "<environment.tenant_id>",
    "CALLER_ENTRA_CLIENT_ID": "<identity.management_app_client_id>",
    "CALLER_API_AUDIENCE": "<identity.management_app_client_id>",
    "CALLER_MANAGER_ROLE": "<identity.roles.editor>",
    "CALLER_MANAGER_SCOPE": "api://<identity.management_app_client_id>/.default",
    "CALLER_TEST_ROLE": "<identity.roles.tester>",
    "CALLER_RUNTIME_ROLE": "<identity.roles.runtime>",
    "CALLER_MANAGEMENT_ORIGIN": "https://management.example.com",
    "CALLER_PUBLIC_ORIGIN": "https://management.example.com",
    "CALLER_RUNTIME_ENDPOINT": "https://runtime.example.com",
    "CALLER_RUNTIME_AUDIENCE": "<identity.runtime_app_client_id>",
    "CALLER_RUNTIME_CLIENT_ID": "<client ID of the runtime from the command above>",
    "CALLER_PERMIT_ISSUER": "https://management.example.com",
    "CALLER_PERMIT_AUDIENCE": "https://runtime.example.com",
    "CALLER_SIGNING_KEY_ID": "<signing_key.key_id>"
  }
  ```

  ```bash
  uv run --directory code/management --locked python -m management_app.fingerprint --settings /tmp/tst-settings.json
  ```

- [ ] Enter the 64 characters that it prints as `reviewed_fingerprint`, and a name for your review as
  `review_reference`. If you changed more than the example has, see
  [Application live mode](runbooks/application-live-mode.md#compute-the-management-fingerprint).
- [ ] If you need a newer version than `int` runs, enter its tags. Publishing an image took 6 and 7 minutes in two runs
  of [Images](runbooks/image-publishing.md#use-a-tag-in-an-environment).
- [ ] Run both commands at the end of step 5 again, then open a pull request and merge it after the review.

**Worked when:** a second run of the script changes nothing, and the search of step 5 finds **nothing** any more.

### 9. Apps and data

**Who:** engineer, then reviewer. **Needs:** step 8 is merged.

- [ ] Run **Terraform App Environment** for the stage. The plan only adds.

**Worked when:** the step **Apply** is green. **The job itself ends red the first time**, and that is expected: the check
after it fails at `signin-redirect-matches`, `management-role-assigned` and `functional-journey`. Step 10 repairs all
three, except `functional-journey` if not everybody gets in (step 1). With public access off, that one is skipped. Any other failed check is a real problem, and its text names
the part. If the management app doesn't start and reports `fingerprint_mismatch`, compare the file of step 8 with the variable file.

For a stage that shares, this also proves that the role for the zones is enough. Write that into the issue.

### 10. Sign-in address and first community

**Who:** directory administrator, then a member of the group from step 3, then engineer. **Needs:** step 9, and
a computer of the member that may reach the apps (step 1).

- [ ] Run `Initialize-Identity.ps1 -Environment tst -Phase redirect`, first with `-WhatIf`. It enters the address of
  the app for signing in, prints it, and gives the management app its role.
- [ ] Open that address without `/auth/callback`, sign in, and in the configuration editor add a community with a
  first agent, enable it and publish. Without one, the stage takes no conversation.
- [ ] Run **Terraform App Environment** again. The plan has no changes, and the check runs again.

**Worked when:** the member gets an answer on the page **Test**, and every check in the job summary passes. If not
everybody gets in, `functional-journey` is the only exception, and `public-access-matches` has to pass. Write both
observations into the issue, with the name of the member and the link to the run.

### 11. Repeat and hand over

**Who:** engineer. **Needs:** step 10.

- [ ] Run **Terraform Bootstrap** and **Terraform App Environment** for the stage with `expect_no_changes` and without
  `apply_changes`.
- [ ] Set a reminder for the sign-in secret. It ends after **90 days at most**, and then nobody can sign in. Renew it in
  the last 14 days: [Secret renewal](runbooks/environment-bring-up.md#secret-renewal-and-key-rotation).
- [ ] Write into the issue: the links to the runs, the image tags, who looks after the stage and when the secret ends.

**Worked when:** both runs are green. The stage is ready, but it can't take a version from `int` yet:
[Moving a version between stages](#moving-a-version-between-stages) says what is missing.

## Take a stage down

**Who:** engineer and reviewer, and the owner of `int` if the stage shares. **Time:** about 2 hours, estimate. Nobody has
done this yet, not even for `int`: the steps and the expected plan follow from the code. **All data of the stage is
lost.**

**Before `int` itself is taken down**, take down every stage that shares with it. Without the zones of `int`, such a
stage loses its database, vault and models, and without the state account it can't be deployed or removed any more.

1. Run **Terraform App Environment** with `destroy` and `apply_changes`, then **Terraform Bootstrap** the same way.
   *Worked when* both are green and the resource groups for apps and network are gone. The links to the zones of `int`
   are gone with them. **If the stage stores conversations** (`records_storage_enabled`, off in the example), the first
   run stops, because Terraform protects them with `prevent_destroy`. Then a reviewed pull request has to lift that
   protection first, and somebody has to decide that the conversations may go.
2. **If it shares**, the owner of `int` takes the role *Shared private DNS zones* away from the deployment identity of
   the stage, which step 6 gave by hand. *Worked when* the list command of step 6 shows nothing any more. Then the
   engineer deletes the folder `code/infra/environments/tst` in a pull request.

   **Leave the two containers of the stage and `shared_with` as they are.** They cost almost nothing, and nobody can
   reach them any more when the deployment identity is gone (point 4). Never remove the lock of the state account by
   hand: it protects the state of `int` and of every other stage there. Terraform refuses to delete containers today.
   A reviewed way to do it, with the lock in place, is a point of
   [#769](https://github.com/PerfectThymeTech/allegro/issues/769) before the first stage shares.
3. **If it has its own account**, the Azure administrator removes the lock and deletes the resource group of the state.
   The engineer deletes the folder of the stage in a pull request. *Worked when* `az group exists --name <group>` prints
   `false` and the pull request is merged.
4. The directory administrator deletes the app registrations `caller-tst-management` and `caller-tst-runtime` and the
   group of users. The Azure administrator deletes the groups with the runtime identity and the deployment identity.
   The administrator of the repository deletes the GitHub environment.
   *Worked when* none of these objects is in its list any more. Entra ID keeps deleted app registrations and groups for
   30 days under **Deleted**.

The name of the Key Vault stays taken for 30 days.

## Prices

List prices in USD of 2027-01-02 from the
[Azure price list](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices),
for Sweden Central unless the table says otherwise, with 730 hours a month. They leave out tax, discounts,
traffic, requests to storage and DNS, and calls to models.

| Part | Price | Calculation |
| --- | --- | --- |
| Private DNS zone | 0.50 per zone, all regions | 10 zones = 5 |
| State, geo-redundant hot storage | 0.0392 per GB | Also leaves out old versions of the state |
| Private endpoint | 0.01 per hour, all regions | 3 × 730 × 0.01 = 22, 5 × 730 × 0.01 = 37 |
| Two apps, each 0.5 vCPU and 1 GiB, one copy | vCPU second 0.000003 idle and 0.000024 busy, GiB second 0.000003 | 24 idle, 79 busy, without the free amount of each subscription |
| Load balancer and address | 0.025 and 0.005 per hour. The list has no load balancer for Sweden Central, so this is the price of other regions | 730 × 0.03 = 22 |
| Logs | 2.99 per GB after the first 5 GB | 30 GB × 2.99 = 90, kept for 30 days |
| Alerts | Log alert at most 3.00, the price for a check every minute. Metric alert 0.10 after the first 10, price of other regions | 4 × 3.00 + 10 × 0.10 = 13. Ours check every 5 minutes, which should cost less |
| Key Vault | 0.03 for 10,000 operations | Less than 0.10 |
| Cosmos DB, serverless | 0.305 for a million request units, 0.25 per GB | By use |

The models of `int` weren't in the list for Sweden Central. Look up their price before you plan a stage with
many calls.
