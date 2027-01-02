# Azure: from a pull request to production

This guide is for projects that run in Azure. If yours doesn't, you can ignore it:
nothing starts, and you can [remove it](#remove-azure).

> **What exists today:** the Terraform for all four stages, and a workflow for `int` and one
> preview place. It's **switched off** until you [turn it on](#turn-it-on). Deployments to
> `dev`, `tst` and `prd` follow with [#493](https://github.com/PerfectThymeTech/agentic-engineering/issues/493)
> and are marked with **(later)**.
> Nobody has tried any of this in Azure so far: see [What isn't tested](#what-isnt-tested).

## How a change travels

This is the whole way. Today it ends with `int`; you can already prepare the other stages.

```mermaid
flowchart LR
    PR["Pull request"] --> P["Preview place<br/>tests one pull request"]
    P --> M["main"]
    M --> I["int<br/>newest version"]
    I --> D["dev<br/>(later)"]
    D -->|"a person approves"| T["tst<br/>(later)"]
    T -->|"a person approves"| R["prd<br/>(later)"]
```

| Stage | What it is for |
| --- | --- |
| **`int`** | Your internal test environment. It always runs the newest version, with made-up data |
| **`dev`** | The first target environment, possibly already at the customer |
| **`tst`** | Users test and accept a version here |
| **`prd`** | Production |

A **preview place** is a small separate copy of the app next to `int`. One pull request
at a time is tested there before anybody merges it.

## The words in this guide

| Word | What it means | Name in Azure |
| --- | --- | --- |
| Container environment | The place where your containers run | Container Apps environment |
| Subnet | A range of addresses in a network | Subnet |
| Private endpoint | An address inside your network for a service such as storage. The service is then closed to the internet | Private endpoint |
| Identity | A technical account without a password. An app or a workflow uses it to sign in | Managed identity |
| Resource group | A folder in Azure. Permissions usually apply to a whole folder | Resource group |
| State | A file in which Terraform remembers what it has created | Terraform state |
| Platform team | The people in your company who own networks and subscriptions | - |

## Which network do you have?

Choose one for each stage and enter it as `network.mode`.

| You get | `network.mode` | Terraform creates |
| --- | --- | --- |
| **A network from the platform team.** You may create subnets in it. This is the normal case in large companies | `existing-vnet` (default) | The subnets |
| **Finished subnets from the platform team** | `existing-subnets` | Nothing in the network |
| **Nothing.** You have your own subscription and no platform team | `create` | The network, the subnets and the private DNS zones |

## What to ask the platform team for

**No platform team?** With `create`, you don't need the subnets from the first table, only
free address ranges of these sizes. Somebody who owns the subscription does the rest.

### 1. Subnets

| Stage | Containers | Private endpoints | Preview place | Together |
| --- | --- | --- | --- | --- |
| **`int` with previews** | `/27` | `/28` | `/27` | one `/25` |
| **`int` without previews** | `/27` | `/28` | - | one `/26` |
| **`dev`, `tst`, `prd`**, each | `/27` | `/28` | - | one `/26` |

- A `/27` is a block of 32 addresses, a `/28` has 16. A smaller number means more
  addresses: `/26` has 64 and `/25` has 128.
- The subnets for containers and for previews must be empty and *delegated* to
  `Microsoft.App/environments`. With `existing-vnet`, Terraform does that.
- A `/27` is enough for about 90 running containers, a `/26` for about 250. **You can't
  change the size later.** With a `/26` for the containers, a stage without previews
  needs a `/25`.
- Each further preview place needs one more `/27`.
- With `existing-subnets`, several stages may share one subnet for private endpoints.

### 2. Everything else

| What | Exactly |
| --- | --- |
| **Resource groups** | Per stage: one for shared parts, one for the app. In `int`, one more for each preview place |
| **An identity for each stage** | Managed identity. *Contributor* on these resource groups, and *Storage Blob Data Contributor* on the storage for the state |
| **The right to pass on permissions** | For the same identity: *Role Based Access Control Administrator* with a condition, so that it can only grant the roles of this baseline: [the exact command](#the-right-to-pass-on-permissions) |
| **The right to use the network** | With `existing-vnet`: `Microsoft.Network/virtualNetworks/subnets/*` on the network. With `existing-subnets`: `Microsoft.Network/virtualNetworks/subnets/join/action` on each subnet. If you get a DNS zone, also `Microsoft.Network/privateDnsZones/join/action` on it. If you get a route table, also `Microsoft.Network/routeTables/join/action` on it |
| **Storage for the state** | A storage account in the resource group for shared parts, with sign-in by identity only (*storage account key access* disabled) |
| **Registered services** | `Microsoft.App`, `Microsoft.ContainerRegistry`, `Microsoft.ManagedIdentity`, `Microsoft.Network`, `Microsoft.OperationalInsights`, `Microsoft.Storage` in the subscription |
| **Outgoing traffic** | Port 443 to these *service tags* (names for the addresses of Azure's own services): `MicrosoftContainerRegistry`, `AzureFrontDoor.FirstParty`, `AzureActiveDirectory`, `AzureMonitor`, `AzureContainerRegistry`, `Storage` |
| **Names for private endpoints (DNS)** | Either a rule (*Azure Policy*) registers them by itself, or you get the ID of the zone `privatelink.blob.core.windows.net`, and for a closed registry `privatelink.azurecr.io` |
| **Company standards** | If there are any: the ID of the *route table*, the addresses of the DNS servers, required tags |
| **Exceptions** | Azure creates a resource group `ME_...` with a load balancer and a public address for outgoing traffic. A rule against public addresses would refuse it |

If the platform team doesn't allow a registry that is reachable from the internet, set
`registry_tier` to `Premium`. The registry then gets a private endpoint in the subnet
that you already have. It costs [more](#what-it-costs).

### The right to pass on permissions

The identity of a stage gives the app and the previews their permissions. The condition
in this command limits it to the roles of this baseline. It can't grant any other role,
and it can't give a person or a group anything. In the Azure portal, the same condition is
the template *Constrain roles and principal types*.

```bash
set +H # otherwise, an interactive bash misreads the "!" below

# AcrPull and Storage Blob Data Contributor
roles="7f951dda-4ed3-4680-a7ca-43fe172d538d, ba92f5b4-2d11-453d-a403-e96b0029c9fe"

# Only for int with previews: the other roles from "Who may do what", in the same order.
# The last one is the narrow role from "Prepare a stage", step 3.
roles="$roles, acdd72a7-3385-48ef-bd42-f606fba81ae7, 358470bc-b998-42bd-ab17-a7e34c199c0f, \
4e3d2b60-56ae-4dc6-a233-09c8e5a82e68, 17d1049b-9a84-46fb-8f53-869881c3d3ab, \
f1a07417-d97a-45cb-824c-7a7467783830, 577a9874-89fd-4f24-9dbd-b5034d0ad23a, \
73c42c96-874c-492b-b04d-ab87d138a893, <last part of the ID of the narrow role>"

only() {
  echo "((!(ActionMatches{'Microsoft.Authorization/roleAssignments/$1'})) OR" \
    "(@$2[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {$roles}" \
    "AND @$2[Microsoft.Authorization/roleAssignments:PrincipalType] ForAnyOfAnyValues:StringEqualsIgnoreCase {'ServicePrincipal'}))"
}

az role assignment create --role "Role Based Access Control Administrator" \
  --assignee-object-id "<object ID of the identity>" --assignee-principal-type ServicePrincipal \
  --scope "<ID from the list below>" \
  --condition "$(only write Request) AND $(only delete Resource)" --condition-version "2.0"
```

Run the last command once for each of these:

- **Every stage:** the resource groups for shared parts and for the app.
- **`int` with previews:** also the resource group of each preview place, the DNS zone if
  you got one, and the network. With `existing-subnets`, the subnet for private endpoints
  is enough instead of the network. With `create`, both are already in the resource group
  for shared parts.

### If you get fewer subnets

- **No subnet for previews:** leave `previews` empty. Everything else works. Agents then
  test in their own session, and a change reaches Azure for the first time in `int`,
  after the merge.
- **Only the subnet for containers:** this works for `int`, `dev` and `tst`, without
  previews and with a `Basic` registry. The storage of the app is then reachable from
  the internet, but only with a sign-in. Use it only for made-up data. For `prd`, the
  settings refuse it.

### If you get finished subnets and want previews

With `existing-subnets`, the platform team also sets the rules (*network security group*)
of the preview subnet. Code that nobody has read runs there, so ask for exactly these:

| Direction | Allow or deny | Other side | Port |
| --- | --- | --- | --- |
| Outgoing | Allow | The preview subnet itself | All |
| Outgoing | Allow | `100.100.0.0/17`, `100.100.128.0/19`, `100.100.160.0/19`, `100.100.192.0/19` (used inside the container environment) | All |
| Outgoing | Allow | The subnet for private endpoints | 443 |
| Outgoing | Allow | Your company's DNS servers, if you have any | 53 |
| Outgoing | Deny | `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `100.64.0.0/10` | All |
| Incoming | Allow | The preview subnet itself, the same four ranges, `AzureLoadBalancer` | All |
| Incoming | Deny | Everything else | All |

With the other two kinds of networks, Terraform sets these rules.

## Prepare a stage

**A repository that already exists** gets this guide and the two workflows with an upgrade of
the template, but not the folder `infra/`. After the [upgrade](versioning.md#upgrade-a-repository-created-from-the-template),
bring it in once, for example `git checkout refs/template/tags/v<version> -- infra`. A new
repository has it from the start. If you already have a folder `infra/` with other
content, rename one of the two first.

1. **Fill in the settings** in `infra/stages/<stage>.tfvars.json`. The files contain
   examples for all four stages. They hold no secrets, so they can be public.
2. **The name of your repository for Azure.** This command prints it. You need it to turn the
   deployment on, and with previews also as `github_subject` in the settings. Don't guess it: for newer repositories, it also contains two numbers.

   ```bash
   gh api repos/<owner>/<repository>/actions/oidc/customization/sub --jq .sub_claim_prefix
   ```

3. **Only for previews: a narrow role.** Azure has no role that may only create private
   endpoints. Somebody who may define roles creates it once per subscription:

   ```bash
   az role definition create --role-definition '{
     "Name": "Preview place network",
     "Description": "Create private endpoints and join a subnet or DNS zone, nothing else",
     "Actions": [
       "Microsoft.Network/privateEndpoints/*",
       "Microsoft.Network/networkInterfaces/read",
       "Microsoft.Network/virtualNetworks/subnets/read",
       "Microsoft.Network/virtualNetworks/subnets/join/action",
       "Microsoft.Network/privateDnsZones/read",
       "Microsoft.Network/privateDnsZones/join/action"
     ],
     "AssignableScopes": ["/subscriptions/<subscription ID>"]
   }' --query id --output tsv
   ```

   Enter the ID that it prints as `network.preview_role_id`. Terraform reads the role and
   refuses it if it allows anything else. If the network or the DNS
   zone is in another subscription, add that one to `AssignableScopes`.
4. **Open a pull request.** The check *Azure baseline* tells you if settings don't fit
   together. It names the setting and doesn't sign in to Azure. You can also run it on
   your computer: `bash infra/check.sh`.
5. **For `int`:** [turn it on](#turn-it-on).

### All settings

| Setting | What to enter |
| --- | --- |
| `name` | A short name for the project, 3 to 10 lowercase letters or digits. It becomes part of all names |
| `stage` | `int`, `dev`, `tst` or `prd`, the same as the file name |
| `location` | The Azure region, the same as that of the network |
| `state_account` | The storage account for the state |
| `public` | `true` if the app should be reachable from the internet. Not possible in `int` together with previews, because they could then reach the app over the internet. Decide this early: a later change replaces the container environment |
| `registry_tier` | `Basic`, or `Premium` for a registry that is closed to the internet |
| `resource_groups` | The two resource groups, `base` for shared parts and `app` |
| `previews` | One entry per preview place, with its resource group and its subnet. Only in `int` |
| `github_subject` | Step 2 above |
| `network.mode` | [Which network do you have?](#which-network-do-you-have) |
| `network.vnet_id` | The ID of the given network, only for `existing-vnet` |
| `network.address_space` | The address range of the new network, only for `create`. All subnets must be inside. Never use a public range, also not for a network that exists already: the check of MCP servers would take its addresses for outside ones |
| `network.subnets` | `containers` and `private_endpoints`: address ranges that don't overlap, or IDs for `existing-subnets` |
| `network.route_table_id`, `network.dns_servers` | Only if your company requires them |
| `network.blob_dns_zone_id`, `network.registry_dns_zone_id` | The IDs of the DNS zones. Leave them empty if the platform team registers the names by itself |
| `network.preview_role_id` | Step 3 above |
| `tags` | Labels for every resource, if your company requires them |

## Turn it on

Do this once, in this order. Before you start, the settings of `int` must be on `main`, and the
platform team must have prepared [its part](#what-to-ask-the-platform-team-for). You need
somebody who may read `int` in Azure, the owner of the identity of `int`, and an administrator
of your repository on GitHub. This can be one person.

### In Azure

Open [Azure Cloud Shell](https://shell.azure.com): a command line in your browser that is
already signed in. Copy each command into it, with your own values for the parts in `<…>`.

1. **Look up the four values** that you need below.

   ```bash
   az account show --query '{subscription: id, tenant: tenantId}'
   az identity show --name <identity of int> --resource-group <its resource group> \
     --query '{client: clientId, object: principalId}'
   ```

   *You see* four long IDs. Keep them. They aren't secret.
2. **Get a copy of your repository:** `gh repo clone <owner>/<repository>`, then
   `cd <repository>`.

   *You see* the name of your repository before the cursor.
3. **Check what is missing.**

   ```bash
   python3 infra/check_stage.py int --identity <object ID from step 1>
   ```

   *You see* one line for each thing that `int` needs. A line that starts with
   `MISSING` means: it isn't there, or you can't see it. Ask the platform team, and repeat this
   step until nothing is missing. The command only reads. At the end, it lists what it can't
   see: ask the platform team about these points, too.
4. **Let GitHub sign in as `int`.** The name of the repository is from
   [Prepare a stage](#prepare-a-stage), step 2.

   ```bash
   az identity federated-credential create --name github \
     --identity-name <identity of int> --resource-group <its resource group> \
     --issuer https://token.actions.githubusercontent.com --audiences api://AzureADTokenExchange \
     --subject "<name of the repository>:environment:int"
   ```

   *You see* these values again as the answer. There is no password: from now on, Azure trusts
   the jobs of your repository that use the GitHub environment `int`.

### On GitHub

5. **Create the environment.** In your repository, open **Settings**, then **Environments**.
   Click **New environment**, enter `int` and click **Configure environment**.

   *You see* the page of the environment. If **Environments** is missing, your repository is
   private and needs a paid GitHub plan.
6. **Allow only `main`.** Under **Deployment branches**, choose **Selected branches and tags**.
   Click **Add deployment branch or tag rule**, choose **Branch** and enter `main`.

   *You see* `main` as the only rule. **Don't skip this step:** without it, any pull request
   could sign in to Azure as `int`. The workflow checks the rule and stops without it.
7. **Enter three values.** Under **Environment variables**, click **Add environment variable**
   for each of them.

   | Name | Value from step 1 |
   | --- | --- |
   | `AZURE_CLIENT_ID` | client |
   | `AZURE_TENANT_ID` | tenant |
   | `AZURE_SUBSCRIPTION_ID` | subscription |

   *You see* three variables.
8. **Switch it on.** Open **Settings**, then **Secrets and variables**, **Actions** and the tab
   **Variables**. Click **New repository variable**, enter the name `AZURE` and the value `on`.

   *You see* the variable in the list. From now on, `int` follows `main` after each merge.

   **Is the CI workflow of your project not called `CI`?** The name is in the first lines of
   `.github/workflows/ci.yml`, after `name:`. If it's another one, enter it in
   `.github/workflows/azure.yml` after `workflows:`, in place of `CI`. Otherwise, nothing ever
   starts by itself.
9. **Deploy `int` for the first time.** Open **Actions**, choose **Azure** on the left, click
   **Run workflow**, and click it again in the small window that opens.

   *You see* a new run with the jobs *Decide*, *Image* and *int*. If all are green, `int` runs.
   The summary of the run lists what was created. If one is red, open it: the last lines of its
   log give the reason.

### For previews

Without previews, stop here: nothing of a pull request is then deployed, and it gets no comment.

10. **Create a second environment.** Repeat steps 5 to 7 with the name `preview-1`. Its
    `AZURE_CLIENT_ID` is another one: open the job *int* from step 9 and look for
    `preview_client_ids` in the log of *Deploy and check*. The other two values are the same.

    *You see* the result at the next pull request that changes the app: some minutes after its
    CI is green, it has a comment that starts with **Azure preview**.

**Turn it off again:** change the variable `AZURE` to `off`. What exists in Azure stays there.

**If `int` fails later,** the run is red, and GitHub tells the person who merged. The next merge
or step 9 tries again. A merge that deletes or replaces something in `int` does so without
asking; the summary of the run lists it.

## How the Terraform is built

- **`infra/base`** is the shared part of a stage: subnets, container environment,
  registry, logs, identities and all permissions. It exists once per stage.
- **`infra/app`** is the app itself: the container, its storage and its check. It can
  exist several times on the same base: once as the app, once per preview place. It
  creates no permissions.
- **`infra/example`** is the example app. It stores one value and returns it. The check
  runs as a job in the same container environment, so it also works if the app isn't
  reachable from outside.

**Put your own app in:** replace `infra/example`, and adjust the port, the addresses of
the health check and the storage in `infra/app/main.tf`. Your check ends with exit code
0 if the app works. If the `Dockerfile` is in another folder, enter it as `APP` at the top of
`.github/workflows/azure.yml`.

**Allegro's own environments** are in `code/infra/terraform`, see [environments](environments.md). They can have a second
Key Vault that is only for the keys of tools. It is off everywhere, has only a private connection, and only the
identity of the console may use it, see [who can get at it](runbooks/platform-security.md#the-key-vault-for-keys-of-tools).

**Use another Azure service in the app:** add it in `infra/app`. If previews should be
able to create it, also add its role to the list in `infra/base/previews.tf`. That is a
decision about security, so a person should read it.

## How agents test

1. **In their session,** without Azure: they build the app, run its tests and check the
   Terraform with mocked services.
2. **In a preview place.** The agent pushes its change. After a green CI, a workflow deploys
   it, runs its check and writes the result into the pull request. The agent itself never
   signs in to Azure. Before and after each test, the workflow empties the place.

| Result in the pull request | What it means | Work for the agent |
| --- | --- | --- |
| **passed** | Deployed, and the check of the app passed | No |
| **failed** | The image, the deployment or the check failed. The comment links to the log | **Yes** |
| **not testable here** | Only the shared part or the settings changed. They reach `int` after the merge | No |
| **not run** | The place or the sign-in didn't work, or the place couldn't be emptied afterwards | No, a person looks at the log |

No result blocks the merge. If a pull request also changes the shared part in `infra/base`, the
preview still uses the shared part of `main`.

**Agents need Terraform in their session.** The template doesn't install it. If you use Azure,
add it in two places, with the same version as in `infra/base/versions.tf`:

- **For the agent that implements:** copy the step *Set up Terraform* from
  `.github/workflows/azure-check.yml` into `.github/workflows/copilot-setup-steps.yml`, before
  *Verify toolchain*. Leave out its line `if:`.
- **For review triage:** otherwise, it leaves each fix in the Terraform to you. In
  `.github/workflows/sdd-review-triage.md`, change `network` and `bash`, and add two steps at the
  start of `pre-agent-steps`. Triage runs in a sandbox that doesn't see where the first step puts
  Terraform, so the second one copies it.

  ```yaml
  network:
    allowed: [defaults, terraform, github] # github: one provider comes from there
  tools:
    bash: ["git:*", "python3:*", "python:*", "mktemp:*", "node:*", "jq:*", "shellcheck:*", "terraform:*"]
  pre-agent-steps:
    - name: Set up Terraform
      uses: hashicorp/setup-terraform@dfe3c3f87815947d99a8997f908cb6525fc44e9e # v4.0.1
      with:
        terraform_version: 1.17.3
        terraform_wrapper: false
    - name: Make Terraform visible for triage
      run: sudo cp "$(command -v terraform)" /usr/local/bin/
  ```

  Then run `gh aw compile` and commit both workflow files
  ([more](setup.md#let-review-triage-run-your-checks-and-read-sources)).

Several sessions can work at the same time: the preview place belongs to one pull request at a
time, and the others wait. `int` only changes from `main`.

**Should the agent wait for the result?** By default, it doesn't, and the comment is there for
the next session or for you. Waiting costs time in the session. If your project wants the
result before a pull request is ready, add this line to *This project's working rules* in
`.github/copilot-instructions.md`:

```markdown
- After a push that changes the app and a green CI, wait up to 20 minutes for the comment
  "Azure preview" that names this commit. Repair only "failed".
```

## Who may do what

| Who | May |
| --- | --- |
| **Identity of a stage** | Create everything of its stage and pass on the roles below |
| **Identity of the running app** | Read images (*AcrPull*) and use its own storage (*Storage Blob Data Contributor*) |
| **Identity of a preview place** | Create apps, jobs, storage and private endpoints in its own resource group. Use the shared parts that it needs, and read the logs of `int` |

The roles of a preview place are *Reader*, *Container Apps Contributor*, *Container Apps
Jobs Contributor*, *Storage Account Contributor*, *Managed Identity Operator*,
*Container Registry Data Importer and Data Reader*, *Log Analytics Reader*, and the narrow
role from step 3.

A preview place can't change `int`, the network or a permission. It can't open
connections into the company network. It can reach the internet and read the logs of
`int`, so **use only made-up data in `int`.**

**Code of a pull request runs before anybody has read it.** On GitHub's machines, it runs only
inside containers. There it finds its files and a proof for the sign-in of its place, valid
for a few minutes, but no secret and no right to write to GitHub. A green CI is no protection,
because a pull request can change its own CI. What protects Azure are the borders of the place
and the rule that only `main` may use the GitHub environments.

Stages in the same network aren't separated from each other by this Terraform. If you
need that, ask the platform team for rules between the subnets.

## What it costs

List prices for West Europe in December 2026, without traffic, logs and storage:

| Part | USD per month |
| --- | --- |
| Container environment (load balancer and address) | 22 |
| Registry `Basic` | 5 |
| Private endpoint for storage | 7 |
| **One stage** | **about 34** |
| Each preview place, also while it's empty | 22 |
| Registry `Premium` with its private endpoint, instead of `Basic` | 57 |
| A public app: one more address | 4 |

The containers themselves only cost something while they run.

## Keep it up to date

The template doesn't update the versions in `infra/`, because every repository would get
those pull requests. If you use Azure, add this to `.github/dependabot.yml`:

```yaml
  - package-ecosystem: terraform
    directories:
      - /infra/base
      - /infra/app
    schedule:
      interval: weekly
  - package-ecosystem: docker
    directory: /infra/example
    schedule:
      interval: weekly
```

The version of Terraform itself is in four places: both `versions.tf`,
`.github/workflows/azure-check.yml`, and `infra/deploy.sh` with the digest of the image.
Change them together, also [where you installed it for agents](#how-agents-test).

**Make the check required.** *Azure baseline* runs only when `infra/` changes, and GitHub
can't require such a check. If you use Azure, copy its steps *Set up Terraform* and *Check
the Terraform and the example app* into the job `Project checks` in
`.github/workflows/ci.yml`, before the step *Name the tested code*. That job is required
already.

**Later upgrades of the template** don't change your `infra/`, because it's yours now. To
see what's new there, compare the two versions: `git diff "$from" "$to" -- infra`, with the
names from the upgrade steps.

## What isn't tested

Everything here is checked only on paper and with stand-ins for Azure. These questions need a
real test. They are in the order in which that test meets them:

1. **The check of a stage:** does it find what is missing? Which error comes that it didn't
   announce?
2. **Subnets:** does the platform team's Azure Policy accept them, also with a route to a
   central firewall?
3. **State:** can GitHub's machines reach the storage for it in a company network?
4. **Permissions of a stage:** are the roles enough, and does the condition for passing them on
   accept every one? Is a proof for the sign-in that is valid for a few minutes enough for each
   Terraform command?
5. **Images:** does Azure accept GitHub's short-lived password to copy them, also into a closed
   registry, and can the containers read them there?
6. **Closed storage:** does the app reach it through the private endpoint right after a
   deployment?
7. **Permissions of a preview place:** is the narrow role enough? For entries in a private DNS
   zone, Microsoft names a broader one (*Private DNS Zone Contributor*). That also applies to
   the identity of a stage if you get a DNS zone.
8. **Network rules for previews:** do they let everything through that Container Apps needs?
   And are the rules for the four `100.100.…` ranges needed at all? The first test starts a
   preview without them. If that works, they go.
9. **Emptying a place:** does it always finish, how long does it take, and can the same names be
   used again at once?
10. **Start by an agent:** does the preview start without a click after a push by Copilot? Does
    GitHub name the newest commit of the pull request when CI ends? Without it, no preview starts.
11. **Time:** how long does it take from the push to the comment? A preview starts after each
    green CI, also if the newest commit didn't change the app.
12. **Access from the company network:** an app with `public` set to `false` needs an entry in
    your company's DNS before people can open it. This baseline doesn't create one.
13. **Cost:** the numbers above are list prices, not a bill. Old images stay in both registries
    until you delete them.

## Remove Azure

You don't have to: it's switched off. If you still want to, delete `infra/`, `docs/azure.md`,
`.github/workflows/azure.yml` and `.github/workflows/azure-check.yml`. Then remove the Azure row
in `README.md`, the Azure pointer in [setup](setup.md#deploy-to-azure), and the Azure
instructions in the [upgrade notes](versioning.md#upgrade-notes). If you keep a copy of
`CHANGELOG.md`, keep the entry but remove its link to this guide. At each later
[upgrade](versioning.md#upgrade-a-repository-created-from-the-template), leave out the
guide and the workflows in step 2, and keep their references out of the files above.
