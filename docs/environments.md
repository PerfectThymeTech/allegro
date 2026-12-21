# Environments

Allegro runs in named environments. The first one is `int`, an internal test environment on Azure
Container Apps. This guide explains how an environment is described, deployed and checked, what it
deliberately does not do, and which parts the project operates by hand. Step-by-step operation is in the
[environment bring-up runbook](runbooks/environment-bring-up.md).

## What an environment is

An environment is one Azure subscription that holds the state storage, the network, the two container
apps, the data store, the secret store, monitoring and a Microsoft Foundry account with a text and a realtime
model deployment. Terraform builds everything except the sign-in registration and the runtime
identity. The identity script creates those directory-side objects.

| Part | Where it lives | Built by |
|------|----------------|----------|
| State storage and saved plans | One storage account per environment, identity-only access | The one-time `state-create` run, then the `state` root |
| Network, route table, network security group, private DNS | `bootstrap` root | Protected GitHub workflow |
| Runtime and management apps, data store, vault, signing key, monitoring | `app_environment` root | Protected GitHub workflow |
| Sign-in registration, roles, runtime identity, tester role of the deployment identity | Directory and one resource group | The identity script, run by a directory administrator |
| Container images | GitHub container registry, public packages | The `images` workflow |

## Convention

Each environment has its own folder under `code/infra/environments/`. The
folder name is one of `int`, `dev`, `tst` or `prd`, and it holds exactly four files:

| File | Content |
|------|---------|
| `<env>.tfvars.json` | The reviewed, nonsecret values of the four objects `environment`, `state`, `bootstrap` and `app_environment` |
| `state.azurerm.tfbackend.json` | The state location of the `state` root |
| `bootstrap.azurerm.tfbackend.json` | The state location of the `bootstrap` root |
| `app_environment.azurerm.tfbackend.json` | The state location of the `app_environment` root |

No file holds a secret. The validator `validate_environment.py` stops on a secret-like key or value, on
names that collide with another environment, and on a missing or unknown file. The delivery script gives each
root only the `environment` object and its own object, written to a temporary file outside the repository.
A second environment is a copy of the folder with different names and a different subscription; no
module, script or workflow changes.

### Synthetic evaluation inputs

Leave `app_environment.synthetic_evaluation` absent (or set only `"mode": "off"`).
The offline validator recognizes two other record shapes in `int` in Sweden Central:
`enabled` requires dedicated names, a Language tier, model capacity, a pinned release,
sizing and evidence; `retire` takes only the mode and the previous release. Neither
record authorizes delivery. The validator rejects unknown fields, duplicate keys and
categories, and reports only fixed field names and problem codes; an unknown workload
name is reported at `sizing.workloads`. Only a hash, commit, digest, name or reference
that passes its own check at its declared field is exempt from the secret-like value
check; lookalike fields and invalid values are scanned as usual. Use opaque references
of up to 39 letters, digits, hyphens or underscores starting with a letter or digit,
not URLs, credentials or sample content. See the [record definitions](../specs/192-azure-synthetic-evaluation/data-model.md).

Both release records pin this repository, full source and control commits, the dedicated
workflow and image, first build attempt, artifact and review IDs, successful scan, fixture
hash, expected counts and model version. The archive checksum and registry manifest digest
are distinct `sha256:` values. A valid shape proves neither provenance nor review.

Protected delivery of either shape also needs the separate, closed
`app_environment.synthetic_controller` object: `source_sha` (trusted main),
`digest` (the independent `synthetic-control` image), `api_client_id`
(dedicated tenant API), `owner_id` (immutable GitHub owner ID as decimal text)
and `reviewers` (positive numeric platform-owner user IDs). Omit it when off.
These are bindings, not permissions. See the [delivery checks](runbooks/terraform-delivery.md#protected-evaluation-delivery).

`synthetic_evidence.evidence_errors` checks an enabled record against the target subscription
and the current UTC date. The sizing fingerprint is SHA-256 of the compact, sorted JSON object
`{"record": …, "subscription_id": …}` excluding only `record.sizing.fingerprint`.
Recalculate it with `sizing_fingerprint` after changing inputs and obtain fresh review.
It detects mismatches, not approval. Validate again before applying a saved plan: observations
are valid through day 30 or the earlier expiry, inclusive.

Record each workload's peak model requests (`r`), charged tokens per request (`k`),
detection (`d`) and PII (`p`) requests per minute. Include retries in the application peaks;
CI never retries. Supply a conservative one-second burst bound for each operation and
separate reserves for both windows. Both workloads must fit together, including the model
capacity units and independent Language limits. The schedule must accommodate all calls,
review, queuing, startup, verification and cancellation margin in **less than 1,800 seconds**.
Price all permitted calls even if abandoned. Include control and telemetry in the run estimate,
and ongoing services in the hourly estimate alongside residual compute. Alerts do not cap costs.
These offline checks do not replace protected delivery checks, independent controller review or
owner confirmation. No live evaluation is enabled by this configuration validator.

## Deployments

Three Terraform roots deliver an environment. Each root keeps one file per service and one module call per
service file. Thirteen reusable modules hold the resources; each has a README and automated tests.

```mermaid
sequenceDiagram
    autonumber
    actor Eng as Platform engineer
    actor Adm as Directory administrator
    participant GH as GitHub Actions
    participant Az as Azure
    participant GHCR as GitHub container registry

    Eng->>Az: One-time state creation with temporary local state
    Az-->>Eng: State storage created, state migrated, local copy removed
    Eng->>GH: Run bootstrap, review plan, approve apply
    GH->>Az: Network, route table, NSG with default rules, private DNS
    Adm->>Az: Run identity script, preview then apply
    Az-->>Adm: Registration, roles, runtime identity, secret in an ignored local file
    Adm->>GH: Store the secret once as a GitHub environment secret, delete the file
    GH->>GHCR: Build, scan, publish both images, verify anonymous pull
    Eng->>Eng: Review the nonsecret settings and record their fingerprint
    Eng->>GH: Run app environment, review plan, approve apply
    GH->>Az: Container apps, data store, vault, signing key, secrets via management API
    GH->>Az: Environment check, pass or fail by service
    GH->>Az: Functional journey as the deployment identity holding the tester role
```

Network and service boundaries in `int` while public access is enabled:

```mermaid
flowchart LR
    subgraph Internet
        Tester["Tester from an allowed range"]
        Other["Any other source"]
        GHCRN["ghcr.io, public images"]
    end
    subgraph Sub["Environment subscription"]
        subgraph VNet["Virtual network from bootstrap, default NSG and route table"]
            subgraph CaeNet["Container Apps subnet"]
                RT["Runtime container app, 1 replica"]
                MG["Management container app, 1 replica"]
            end
            subgraph PeNet["Private endpoint subnet"]
                PEC["Cosmos DB"]
                PEK["Key Vault"]
                PEA["Foundry account endpoint"]
            end
        end
        Model["Foundry account, text and gpt-live-1 deployments"]
        Entra["Entra ID"]
        State["State storage, identity-only"]
    end
    Tester -->|"allow-list, sign-in"| MG
    Tester -->|"allow-list, health probes"| RT
    Other -.->|"refused"| MG
    Other -.->|"refused"| RT
    GHCRN -->|"image pull"| RT
    GHCRN -->|"image pull"| MG
    MG -->|"sign-in with client secret"| Entra
    MG -->|"workload token and role, signed permit"| RT
    RT -->|"identity token and role, configuration"| MG
    RT --> PEC
    MG --> PEC
    RT --> PEK
    MG --> PEK
    RT --> PEA
    PEA --> Model
```

Test console journey:

```mermaid
sequenceDiagram
    autonumber
    actor T as Tester browser
    participant M as Management app
    participant E as Entra ID
    participant R as Runtime app
    participant C as Cosmos DB
    participant AI as AI model

    T->>M: Open the app
    M->>E: Authorization-code sign-in with the client secret from the vault
    E-->>M: Identity token with roles
    M-->>T: Session cookie, editor loads configuration
    M->>C: Read and write configuration and audit entries
    T->>M: Request a console ticket
    M-->>T: Ticket and signed start permit, private key from the vault
    T->>M: Open the console socket with the ticket
    M->>R: Text turn or voice socket with the permit and a workload token for the runtime registration
    R->>M: Fetch active configuration with an identity token and role
    R->>AI: Text or realtime session through the private endpoint
    AI-->>R: Reply
    R->>C: Store text conversation history
    R-->>M: Reply or audio
    M-->>T: Reply or audio
```

The pipeline checks the deployed environment after every `app_environment` apply. The
[check tool](../code/tools/scripts/check_environment.py) reports one result per check and fails the job
when any check fails. The first deployment is expected to fail once at `signin-redirect-matches`, because
the management callback address exists only after the apps exist; the identity script's redirect phase
registers it and a rerun passes.

If an app read times out, the checker still evaluates the other app and returns a complete report.
`images-running` identifies the unavailable app with `app_unreadable`. An unreadable app is not
evidence that its public ingress is disabled.

### Image rollout checks

After the apply, `revisions-healthy` starts a single five-minute rollout window and checks the health of
each app's latest revision. A healthy latest revision does not prove that traffic has moved to it.

For both runtime and management, `images-running` compares the full image reference from `<env>.tfvars.json`
(registry, repository and tag or digest) with the app template and every revision receiving traffic.
Even a revision serving 1% of traffic must be active, healthy and running the expected image.
Serving weights must total 100% across all revision pages; an inconsistent total fails verification.

If the template matches but traffic still goes to a different image, `images-running` retries that app
only for the time left in the window. If `revisions-healthy` failed or the window has expired,
it checks each app once without waiting.
This window limits only the rollout wait, not the duration of the Terraform apply or the CI job.

`images-running` fails an app immediately if the template is wrong, it cannot read the app or revision
data, or no revision receives traffic. If the list is unreadable, shows no traffic, or a serving
revision's image cannot be read, the report labels the observed template reference `configured`,
not `served`, alongside the expected reference.
If a revision list and a follow-up read report different images for the same revision, the check
reports both references and fails without retrying. A follow-up can omit fields the list supplied,
but an explicitly malformed template or image (including `null`) fails with `revisions_unreadable`.
If only one read supplies a valid image and the other is malformed, the report labels the valid
reference `list image` or `named image` and adds `image_mismatch` if it differs from the expected
pin. The check still fails without retrying. It also fails
immediately if a revision serving the expected image is inactive or unhealthy.
If a failed revision lacks a recognized reason in the list, the check looks it up by name.
If the named read reveals a failure but supplies no recognized reason, the check keeps a known
code such as `ImagePullBackOff` from the list. Only when neither read supplies a recognized code
does it fall back to known states or `unknown`.
When verification fails, the report also includes the newest unhealthy revision's reason, even
at zero traffic. If the named read fails or supplies no recognized code, the check keeps the
recognized code from the complete list. If neither read supplies a recognized code and the named
read does not show a healthy revision, the check uses known list states such as `Unhealthy/Stopped`.
A zero-weight revision is not a traffic recipient and cannot by itself make `images-running` fail or retry.

If either check fails, investigate the reported app and reason or roll back. When both pass, record every
serving revision and full reference from the `images-running` pass detail as described in
[Verify the deployment](runbooks/image-publishing.md#verify-the-deployment).

### Offline rollout report for `int`

Use the [report command](../code/tools/scripts/rollout_report.py) to practice interpreting a
rollout **without Azure access**. From the repository root, with the
[prepared tools environment](development-setup.md#locked-python-preparation), run:

```sh
uv run --project code/tools --no-sync python code/tools/scripts/rollout_report.py --case stale
```

The command accepts one built-in case, not a file, target or image override. It prints Markdown.
The `stale` example deliberately exits 1: runtime R2 still receives 1% on `v1.0.0` instead of
`v2.0.0` at the shared five-minute deadline. Compare the **full** references side by side,
including the repository and tag or digest. Each row represents one recipient. R1, R2 and M1
are local labels, not Azure names. An unavailable serving image is not the configured image.

| Case | Exit | What to look for |
| --- | --- | --- |
| `healthy`, `recovered` | 0 | Both apps match. Recovery shows only the final split, not earlier stale rows. |
| `no-history` | 0 | Current traffic matches. History is unknown; only an explicit zero-weight row establishes 0% for that revision. |
| `stale`, `pull-failed` | 1 | Find `image_mismatch` on the affected share or `pull_failed` on a revision. |
| `partial`, `denied` | 1 | `incomplete` or `denied` means the affected app has no usable comparison. |
| `wrong-run` | 1 | `binding_invalid` withholds attribution. Do not cite this as a candidate result. |
| `later-failure` | 1 | `later_failure` overrides matching images. Investigate the later check. |

The replay compares each app template with its pin on every read, including during the health
wait. A wrong template fails with `image_mismatch` and no recipient rows for that app, even if a
later sample matches. It is never treated as rollout lag.

Missing, unknown or extra arguments return 2 and print fixed usage on stderr. For a failed
observation, use the report's reason codes and next steps. For `inactive` or `unhealthy`, check
the simulated activity and health; for `invalid_evidence`, check the fixture for conflicting
reads, bad weights or pagination errors. Correct the fixture and rerun offline. If output is
misleading or exposes unexpected data, stop sharing it and revert the report and capture changes.
No environment rollback or permission change is needed.

When citing a result, include **synthetic**, the case, candidate, run and attempt, UTC observation
time, headline and any later failure. Keep the affected app, local label, traffic share and reason
together. The clock and control-plane observations are simulated. Functional and private probes
are **not run**. A pass proves neither a live deployment nor a working user journey or private
connection. It does not replace the deployment checks above.

## Empty evaluation storage

Only `int` selects `app_environment.evaluation` in Sweden Central. Its sole
field is `storage_account`, a name of 3–24 lowercase letters or digits
distinct from every configured state and recording account. The selection
adds seven empty storage and networking resources on first introduction.
Omit the object or set it to null for zero additions. Do not
remove a provisioned selection as a rollback shortcut. See the
[storage boundary and recovery procedure](runbooks/evaluation.md).
This does not enable recording, grant access or deploy a service.

## Console v2 display settings

Legacy remains the default everywhere, including `int`. Leave both
`app_environment.application.management_shell` and `app_environment.application.shell_v2`
unset in the checked-in environments. The selector is separate from the display group:

| `management_shell` | Management release |
| --- | --- |
| Omitted or `legacy` | No selector binding. Legacy frontend, server registry and fingerprint. |
| `v2` | Only for `environment.name = "int"` with the full display group. Terraform sets `CALLER_MANAGEMENT_SHELL=v2` on management only. |

Other selections are invalid. Labels alone never activate v2. Validation rejects malformed
proposed display groups even for legacy; an existing legacy process ignores stray display
values and retains its review. The [management image](containers.md) verifies the selected
export before startup and checks the prepared files against the server selection before
readiness. Local mode cannot select v2. Do not use a build switch or browser override.

For a separately authorized release, the environment owner must supply the
entire `shell_v2` object in the environment variable file. Use nonempty,
trimmed, printable text. Do not infer a tenant name from an ID, domain, account or sample.
Terraform passes the following nonsecret settings only to management:

| Source | Setting |
| --- | --- |
| Uppercase `environment.name` | `CALLER_ENVIRONMENT_CODE` |
| `shell_v2.environment_name` | `CALLER_ENVIRONMENT_NAME` |
| `shell_v2.environment_description` | `CALLER_ENVIRONMENT_DESCRIPTION` |
| `shell_v2.tenant_display_name` | `CALLER_TENANT_DISPLAY_NAME` |

Follow the [owner checkpoints for review, rollout and rollback](runbooks/application-live-mode.md#console-v2-preview-in-int).
To review without activating, add all four settings to the management fingerprint
input and pass `--shell-v2` before `--settings FILE` to the fingerprint tool. Each
value affects the hash. The selector does not replace the explicit review flag.
Never use the candidate hash with a legacy image or registry. Keep the
[rollout handoff](https://github.com/PerfectThymeTech/allegro/issues/297) open for separate
audience and rollout authorization and verification; merging code is not activation.
Stop on invalid inputs, a fingerprint mismatch or `settings-complete` drift.
Keep the last working release serving, or restore the previous matching
frontend/server image, selector, display settings and reviewed fingerprint together. Recheck
the deployed settings and legacy sign-in routes before resuming.

## Test recording binding

The disabled increment keeps every environment, including `int`, unbound. Preserve both
image references and the reviewed fingerprint. No recording resources, grants, settings
or alerts are added. Reject invalid inputs before rollout and retain the working pair.
The first binding is separate work under [#267](https://github.com/PerfectThymeTech/allegro/issues/267).

`app_environment.recordings` is optional. Omit it for unbound environments. Binding
`account_name` provisions dedicated private regional storage, endpoint, grants, deletion
policy, diagnostics and alerts even when `enabled` is false (the default). Only `int` may
enable new test recordings. Never use the state account. Disabling capture is not permission
to destroy the store. The binding changes management's [reviewed fingerprint](runbooks/application-live-mode.md#compute-the-management-fingerprint):
use the runtime managed identity client ID from the protected plan, **not** the app registration
or principal ID. Check both reviewed image versions before applying new settings.

Compare the deployment manifest, both apps' settings and `recording-storage` with the
reviewed inputs after deployment. Stop rollout on drift, unexpected replacement, incorrect
residency, public access, retained copies or failed DNS, permissions or alerts. Follow
[recording operations](runbooks/recordings.md) for rollout order, deletion and rollback.

## Conversation tuning

Three runtime settings tune the shared conversation history (feature 007). Each comes from
`app_environment.application.tuning` in the environment file; an absent (`null`) value leaves the
variable empty, and the runtime then uses its default. A value outside the range stops the
runtime at start with `settings_invalid`.

| Variable | Tuning key | Default | Allowed values | Effect |
|----------|------------|---------|----------------|--------|
| `CALLER_TRANSCRIPTION_WAIT_SECONDS` | `transcription_wait_seconds` | `0.5` | `0` to `2` seconds | How long a voice delegation waits for the caller's transcript to catch up before the agents start. Raise it when the P4 query in [monitoring](runbooks/monitoring.md#handover-delegation-and-history-events) shows more than 10 % untranscribed delegations and some waits end early; int uses `0`, because no wait there ever caught up |
| `CALLER_REASONING_EFFORT` | `reasoning_effort` | `low` | `minimal`, `low`, `medium` | The reasoning effort of every working agent, the clarity check, the greeting and condensing. `minimal` is refused by some deployments when function tools are present |
| `CALLER_VOICE_DELEGATION_UPDATES` | `voice_delegation_updates` | `false` | `true`, `false` | `true` sends the voice assistant a delegation update after the start and whenever the communities it may delegate for change; `false` puts the same list once into its start instructions |

## Limitations

| Limitation | Meaning |
|------------|---------|
| One replica per app | Each app runs exactly one replica and does not scale out. A restart or a revision change interrupts active sessions. The test console is a test tool, not a call-handling feature, so no capacity target is claimed. |
| Public exposure | With `environment.public_access.enabled` true, both apps have external ingress. The allow-list decides who may connect. `int` uses the explicit open range `0.0.0.0/0`, so sign-in, roles and permits are the only access control; the health endpoints and the sign-in page are reachable by anyone. |
| Default network rules | The network has only the platform's default security rules and no routes, NAT gateway or firewall. Outbound policy belongs to the network owner, not to this deployment. |
| Open tenant sign-in | Anyone in the tenant can reach the sign-in; only members of the configured group receive the editor and tester roles. |
| No capacity target | `int` has no throughput or availability goal. See [capacity](capacity.md). |
| Public images | The application images are public packages so the apps pull without a credential. Nothing environment-specific is built into an image. |

## Components the project operates by hand

| Component | Why it is self-operated | Justification |
|-----------|-------------------------|---------------|
| Identity script | Directory objects and the sign-in secret cannot be created by a deployment identity without granting it directory rights | A directory administrator runs it once per environment, with a preview first; it writes the secret only to an ignored local file (Constitution Principle VIII) |
| GitHub's container registry | The apps pull public images; no registry resource is deployed | Only public, scanned images are published; tags are never overwritten or deleted (Constitution Principle I) |
| One-time local-state creation | The state storage cannot hold its own first state | `state-create` is the only operation allowed to use local state; it migrates the state and removes the local copy |
| Model quota | Quota for each model and deployment type belongs to the subscription and cannot be created by a deployment | The owner requests quota before the first apply; a missing quota fails the apply with the provider's reason |

## Related guides

- [Environment bring-up](runbooks/environment-bring-up.md)
- [Public access](runbooks/public-access.md)
- [Image publishing](runbooks/image-publishing.md)
- [Application live mode](runbooks/application-live-mode.md)
- [Terraform state](runbooks/terraform-state.md) and [Terraform delivery](runbooks/terraform-delivery.md)
- [Security](security.md)
