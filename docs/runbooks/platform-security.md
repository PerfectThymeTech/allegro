# Platform security

Identities, roles, network boundaries and secrets of one environment. The threats and the approvals behind them
are in [Security](../security.md).

## Identities

| Identity | Created by | Used for |
|----------|------------|----------|
| Deployment identity | The owner, federated to this repository's GitHub environments | Runs the Terraform workflows and the environment check through OIDC; holds the tester role on the management registration (FR-053) and the Graph permission `Application.Read.All` |
| Runtime identity | The identity script (a user-assigned identity) | Runs the runtime app |
| Management identity | The `workload-identity` module | Runs the management app |
| Management sign-in registration | The identity script | The management app's own Entra sign-in; a confidential client with a client secret valid for at most 90 days |

No other client secret, certificate or key exists. Federated credentials and managed identities are used
wherever the platform supports them.

The deployment identity, a user-assigned managed identity, trusts one federated credential per GitHub
environment: issuer `https://token.actions.githubusercontent.com`, subject
`repo:PerfectThymeTech@98260977/allegro@1430241032:environment:<env>` (GitHub adds the owner and repository IDs),
audience `api://AzureADTokenExchange`, named `PerfectThymeTech-allegro-environment-<env>`. Only a workflow job that
runs in that protected environment of this repository gets a token. `Set-DeploymentFederation.ps1` adds and
removes it (Managed Identity Contributor on the identity); during a repository rename or move the credentials of the old
and the new address exist side by side for a short time (see
[Renaming the repository](terraform-delivery.md#renaming-the-repository)).

## Roles

```mermaid
flowchart LR
    MI["Management identity"] -->|"Key Vault Secrets User"| Vault["Key Vault"]
    MI -.->|"Own role, only if set up"| Tools["Key Vault for keys of tools"]
    MI -->|"Data Contributor, three containers"| Cosmos["Cosmos DB"]
    MI -->|"Management app role"| RReg["Runtime registration"]
    RI["Runtime identity"] -->|"Data Contributor, two containers"| Cosmos
    RI -->|"Conversation records: read, create, replace"| Cosmos
    RI -->|"Create and extend"| Rec["Recordings"]
    MI -->|"List, read and delete"| Rec
    RI -->|"Cognitive Services OpenAI User"| Model["Foundry account"]
    Dep["Deployment identity"] -->|"Storage Blob Data Contributor"| State["State storage"]
    Dep -->|"Tester app role"| Reg["Management registration"]
```

| Identity | Holds | Does not hold |
|----------|-------|----------------|
| Management | Read of the two vault secrets; data access to `configuration`, `configuration-audit` and `call-audit`; the `management` application role on the runtime registration; where recordings are set up, list, read and delete in the container `recordings` | Any model role, any access to `text-conversations`; any direct access to conversation records |
| Runtime | Data access to `call-sessions` and `text-conversations`; the least model role on the account; the `runtime` application role on the management registration; where recordings are set up, create and extend them in the container `recordings`; where conversation records are stored, read, create and replace them | Any vault access; any secret; read, replace or delete of recordings; delete of conversation records |

With [notifications](platform.md#notifications-of-the-console) switched on, the management identity
also gets data access to `notifications`. No other identity does.

With [evaluation](evaluation.md#switch-it-on) switched on, the management identity also gets data access
to `evaluation-control`, `evaluation-records` and `evaluation-audit`, and `Storage Blob Data
Contributor` on the Blob container `evaluation` only. No other identity does.

Where the [Key Vault for keys of tools](#the-key-vault-for-keys-of-tools) is set up, the management identity also
gets a role of its own on this vault. No other identity does.

Data roles are scoped to single containers, and the data store has no key or connection string in use.

## Network

Both apps run in a Container Apps environment inside the virtual network from bootstrap. The data store, the vault
and the Foundry account are reached through private endpoints in the private endpoint subnet, resolved through the
bootstrap private DNS zones. Their public access is off, and the Foundry account also refuses key-based access.

The network has one network security group with only the platform's default rules and one route table without
routes. No NAT gateway or firewall exists; outbound policy belongs to the network owner. The environment check
(`no-custom-outbound`) fails if a custom rule, a route, a NAT gateway or a firewall appears, and the structure
check fails if the configuration declares one.

Ingress is governed by the [public access](public-access.md) setting.

## Secrets

| Secret | Holder | Notes |
|--------|--------|-------|
| Sign-in client secret | The vault (secret `management-signin-secret`), read by the management app through a Key Vault reference | Created by the identity script, stored once as `MANAGEMENT_SIGNIN_SECRET` in the protected GitHub environment and passed only to the `app_environment` root |
| Permit private key | The vault (secret `permit-private-key`), read only by the management app | Generated by Terraform; the remote state holds it, so the state is protected like a secret store |

Both are approved exceptions to the no-secret rule and are recorded in [Security](../security.md). Neither
appears in plan output, deployment outputs, logs, the environment files or an app setting value.

### The Key Vault for keys of tools

Off in every environment, see [environments](../environments.md#key-vault-for-keys-of-tools). Terraform creates the
vault, but never sees a key: editors enter the keys in the console, and nobody can read them there again.

- **Right:** only the management identity, with a role of its own. It may read, write, list, disable, delete and
  recover secrets in this vault. Backup, restore and purge aren't included.
- **Network:** only the private endpoint. Unlike the first vault, it has no exception for Azure services.
- **Who can still get at a key:** code in the process of the console; whoever may deploy the console or run commands
  in it, which includes the identity that runs Terraform; whoever inherits a right to Key Vault data from a higher
  level; and whoever may assign roles there.
- **Log:** every access goes to the Log Analytics workspace with the identity and the name of the secret, never with
  its value. The console reads often, so look for everybody else:

```kusto
let console = "<principal ID of the management identity>";
AzureDiagnostics
| where ResourceProvider == "MICROSOFT.KEYVAULT" and Resource =~ "<name of the vault>"
| where OperationName startswith "Secret"
| where column_ifexists("identity_claim_oid_g", "") != console
| project TimeGenerated, OperationName, ResultSignature, column_ifexists("identity_claim_oid_g", ""), CallerIPAddress
```

Before you enable it, check that nobody inherits a right to Key Vault data, and that the identity of a preview place
can't use the management identity. After a key was deleted or replaced, also make the old one invalid in the
customer's system: the vault keeps it for 30 days for an administrator.

## Failure behavior

A missing runtime identity stops the plan with a message that names the setting. A pending private endpoint
connection is reported by the check. An app with an unusable setting refuses to start with one fixed reason code
(see [Application live mode](application-live-mode.md)).
