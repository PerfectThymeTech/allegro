# Protected synthetic evaluation in Azure

**Planned operating path for `int` only.** Deployment leaves the job idle and admission frozen.

```mermaid
flowchart LR
    subgraph GitHub
        Build[Reviewed SHA] --> Publish[Separate GHCR publisher]
        Publish --> TF[Review evidence, plan and apply]
        Run[Protected int-evaluation]
    end
    subgraph ARM[Azure control plane]
        Deploy[Resource deployment]
        Control[ARM job lifecycle]
    end
    Gate[Regional HTTPS controller]
    subgraph Private[Private workload in Sweden Central]
        StateRecord[Private control record]
        Worker[Manual Container Apps Job]
        Worker -->|private endpoint| Model[Evaluation model]
        Worker -->|private endpoint| Language[English detection and PII]
        Worker --> Logs[Regional diagnostics]
    end
    TF --> Deploy
    TF <-->|authenticated Blob| State[State and saved plans]
    Deploy -->|pin image - idle boot| Worker
    Deploy -->|deploy frozen| Gate
    Run <-->|authenticated grant, cancel and summary only| Gate
    Gate <-->|start, named GET and stop| Control
    Control -->|manual execution| Worker
    Gate <-->|conditional writes| StateRecord
    Worker <-->|outbound claim, reservations and receipt| Gate
    Publish -.->|pull by digest| Worker
    Model -->|inference only| Global[Global processing]
```

```mermaid
sequenceDiagram
    actor Owner as Reviewer
    participant GH as Protected workflow
    participant Guard as Azure controller
    participant ARM as ARM job lifecycle
    participant App as Private job
    Owner->>GH: Approve exact source SHA
    GH->>GH: Build without Azure, publish separately, verify digest
    Owner->>GH: Independently review controller, rights, release and sizing
    GH->>ARM: Plan via existing root and save privately
    Owner->>GH: Review plan and confirm evidence at apply
    GH->>ARM: Revalidate and apply exact saved plan frozen
    Owner->>GH: Review cost controls and alert routing
    GH->>Guard: Protected delivery enables reviewed release
    Owner->>GH: Dispatch run, start clock before queue and approval
    Owner->>GH: Approve unique run, SHA and digest
    GH->>Guard: Submit verified grant once if budget remains
    Guard->>Guard: Reserve global slot with durable expiry
    Guard->>ARM: Start fixed job once, bind exact execution
    App->>Guard: Authenticate and claim once before work
    Guard->>ARM: Check named execution and template
    Guard-->>App: Permit only current claim within budget
    GH->>Guard: Observe exact reference
    alt Complete joint verification before deadline
        App-->>Guard: Signed receipt for verified checks
        Guard->>ARM: Verify named success, end time and zero exit
        Guard-->>GH: Authenticated projection
        GH->>Guard: Confirm verified binding and counts
        Guard->>ARM: Recheck the same successful exit before committing
        Guard-->>GH: Final status
        GH-->>Owner: Content-free summary only
    else Failure, timeout or cancellation
        App->>App: Stop work and abort calls independently of runner
        Guard->>Guard: Revoke grant by deadline without GitHub
        Guard->>ARM: Stop exact execution as soon as identified
        GH-->>Owner: No passing result
    end
    Guard->>ARM: Match terminal state, end time and expected exits
    Guard->>Guard: Keep slot while launch, exit or remote work uncertain
```

## Before you start

This is a **default-off** procedure, not authorization. No live result is recorded here.
Leave the [optional inputs](../environments.md#synthetic-evaluation-inputs) absent for
[offline checks](../../specs/192-azure-synthetic-evaluation/quickstart.md#offline-after-implementation).
These checks use doubles. They do not establish hosted access, private connectivity,
independent review of the deployed controller or authorization to activate it.
Before use, require merged helpers and separately reviewed, merged workflow wiring for
publication, promotion, activation and run control. If a step is unavailable, stop;
do not substitute a manual Azure start. Obtain separate authorization for publication,
provisioning, activation and live tests. Never use caller data, application stores or
production credentials.

## Prepare a release on hosted runners

1. **Maintainer:** from protected `main` in `PerfectThymeTech/allegro` (ID `1430241032`),
   dispatch `prepare` with only the PR number and full reviewed head SHA. Use the first
   attempt on GitHub-hosted `ubuntu-24.04`; leave `TF_RUNNER_LABELS` unset. Verify GitHub
   API access, immutable owner and repository IDs, same-repository head and current
   independent human approval with write authority, including for a bot-authored revision.
   Exclude the PR and commit authors by account ID. Recheck before build, publication
   and execution. A changed SHA needs fresh review, build and promotion.
2. **Build job:** verify checkout HEAD without persisted credentials. Use the fixed
   synthetic target selected by the independently reviewed manifest (`smoke`),
   pinned bases and bounded context. No Azure, package write, secrets
   or shared writable cache. Transfer one immutable Linux/amd64 OCI archive by run,
   attempt, artifact ID and checksum to a clean trusted publisher.
3. **Publisher:** require distribution approval. Verify provenance, manifest and layers
   without running the image. Match the OCI profile and fixture labels to the
   independently verified release; the image labels cannot select a profile.
   Only the reviewed smoke profile is admissible: its fixture hash, one case,
   three checks and one call per operation. Publication review, image
   verification, Terraform delivery at plan and apply, Terraform validation,
   dispatch and the controller each refuse a suite, a missing profile or a
   substituted fixture, count or call total. A suite receipt exists only in
   isolated protocol doubles; #252's suite needs its own separately reviewed
   target. These checks do not prove
   the source checkout. Publication remains blocked without independent provenance.
   Verify Trivy database access; block on secrets, HIGH or
   CRITICAL findings or incomplete scans. Both JSON reports must match the image
   configuration digest and fit within 4 MiB each. Require an Alpine OS package
   result from the vulnerability scan. Never log the reports.
   Only the publisher may write packages. Verify
   GHCR push to `ghcr.io/perfectthymetech/allegro/synthetic-evaluation` and anonymous pull
   by digest. Compare manifest bytes and registry digest, not a tag or archive checksum.
   Retain the [release binding](../../specs/192-azure-synthetic-evaluation/data-model.md#reviewed-revision).

Before wiring the trusted jobs, verify read access to the protected branch and commits,
PR head and paginated reviews, collaborator permissions, Actions attempts, jobs,
artifacts and environment approvals. The run caller also reads environment rules and
branch policies. Check these reads in both Terraform jobs where publication proof is
required; `contents: read` and `actions: read` alone do not declare PR review access.
If any lookup is unavailable, stop and address permissions in the separate workflow
review. Do not grant the candidate build these permissions or use a personal token.

## Plan and apply without starting work

The **platform owner** uses the existing healthy `int` foundation and `app_environment`
root. Follow [protected Terraform delivery](terraform-delivery.md#protected-evaluation-delivery)
for the exact environment review comments, fingerprints and build inputs.

- Before provisioning, including synthetic CI, verify #119 FR-023 against the actual
  subscription. Require owner, UTC date and non-sensitive value or reference for each
  item. Check `GlobalStandard` eligibility for `gpt-6-luna` version `2026-09-22` in
  Sweden Central, limits, no automatic upgrades or fallback, independent English Language
  detection and text PII capacity, private access, identity, handling, geography, retention
  and deletion. Catalogue entries alone do not qualify.
- [Recalculate joint sizing](../../specs/192-azure-synthetic-evaluation/data-model.md#capacity-and-cost)
  for CI plus #252's model consumer, separate from runtime: peak RPM/TPM, both Language
  rates, request and document maxima, bursts, reserves, backlog and time budget. At plan
  and again immediately before apply reject missing or insufficient evidence, age over
  30 days, earlier expiry or changed terms, capacity or assumptions. The final UTC-date
  check happens after preflight and saved-plan inspection; a rollover can invalidate the plan.
- Require **independent controller review** by a second authorized user: actual code,
  separate main build and pinned promotion, external HTTPS exposure and effective rights.
  Check the [tenant and private state prerequisites](terraform-delivery.md#synthetic-control-api-prerequisite).
  Only the controller may issue bodyless ARM Start, read the named execution and stop it.
  RBAC alone does not prevent overrides. Check inherited permissions too.
- Verify hosted OIDC exchange with Entra, locked provider downloads and authenticated
  [Blob state](terraform-state.md) initialization, bootstrap read, lock and release.
  Verify private saved plan upload and retrieval from `tfplans` by hash. ARM does not
  proxy Blob or inference. Preserve existing Graph, application and WebSocket checks.
  Reject mixed drift, public provider access or unrelated changes. Review the private
  plan and reconfirm evidence, sizing and release at protected apply. Apply that exact
  plan only; on any mismatch start a new review. **Stay frozen even on success.**

## Check isolation and authorize activation

The Terraform root checks all five evidence payloads, the dedicated controller
API identity and both workloads' peak, reserve, schedule and price assumptions.
Keep the source references and alert contacts out of the containers. The
protected delivery checks still bind the full reviewed record and fingerprint.
For preservation, only fully known, unchanged bootstrap and runtime identity
reads can sit outside managed inventory; their values must match again at apply.

For dispatch, supply the existing `environment_manifest` only from the
protected, verified deployment. Both deployed app hosts must identify the same
Container Apps environment domain. The controller name from the promoted
record and that domain determine the only permitted HTTPS origin. A missing
manifest, a different origin or a workflow SHA other than the promoted
`run_control_sha` blocks dispatch before token exchange. `release.control_sha`
identifies only the earlier publisher workflow and artifact, not the run.
The reviewed evaluation `source_sha` is separate. Never take a manifest or
promotion from dispatch inputs.

The owner names the exact protected main revision in the deployment review
after that commit exists. Delivery injects it into the frozen controller as
`RUN_CONTROL_SHA`; it is not checked into the configuration it names. Compare
it to the actual dispatch, workflow, OIDC claims and grant. Later main commits
need new promotion, even with fresh run approval. These offline checks do not
establish trusted build provenance or authorize publication.

**Stop before activation.** This revision refuses unfreeze and new admissions,
even with a previously open slot. Freeze, cancellation and reconciliation remain
available. Removing the holds requires reviewed code and evidence for both
[#250](https://github.com/PerfectThymeTech/allegro/issues/250) (authenticated
Start resolution and minimum effective permission) and
[#251](https://github.com/PerfectThymeTech/allegro/issues/251) (a protected
saved plan proving the allocation, outputs and protective dependencies remain
unchanged and drift-free). Issue closure, a mock or a configuration flag is
not evidence. Keep rejecting unreviewed changes and consumer grants.

1. Verify Azure image pulls by digest, fixed job template, no ingress, no work on boot
   and dedicated identities. Verify the controller's fixed HTTPS origin, TLS, app-only
   audience and route-specific permissions. Reject wrong principals and cross-route
   tokens. The dispatch identity has no ARM, provider or storage role. Initialize the
   private control record only for a new, unused container per the tenant procedure.
   Verify that the model hostname resolves inside the job network to exactly the
   private address published for that account in `privatelink.openai.azure.com`.
   Terraform pins this endpoint-managed A record, not the first NIC address.
   Missing, ambiguous or mismatched records block use. Check zone links and
   connection approval; never substitute another private address. Mock plans
   demonstrate record selection, not Azure DNS resolution.
2. From a separately approved Azure network outside the VNet without application access,
   require explicit **network-policy refusal** at both public service endpoints. Use
   content-free connectivity checks, never inference or text analysis. A timeout, DNS
   failure or missing credential alone is inconclusive. Never probe from GitHub.
3. The platform owner reviews CPU, memory, replica and timeout limits, dated prices,
   and capped token and Language charges. Price CI model calls and application
   backlog cases separately using each workload's token, operation and document
   maxima, including abandoned requests. Sum both estimates and add the active
   replica, control and telemetry costs once. Reject a lower planned amount at
   plan and apply. Do not rely on a one-document price for inputs over
   1,000 characters. The platform owner must reconcile the reviewed unit
   rate and rounded text records before any affected plan or operation.
   Separately account for residual hourly compute until exit,
   always-on controller, endpoints, storage and monitoring. Set currency,
   period, thresholds, recipients and escalation. Verify regional ingestion and action
   group delivery for failure, latency over 25 minutes from dispatch, dependency failure
   or throttling, saturation, cost, quarantine and missing controller completion.
   The controller's `admitted` event carries `deadline_unix` in UTC epoch seconds:
   original dispatch plus 1,800 seconds, not admission or log ingestion plus 1,800.
   The five-minute alert check flags a missing completion at or after that deadline.
   Only the controller's `completed` event for the same `execution_ref` counts.
   If a heartbeat first detects a threshold breach, the controller conditionally
   persists the freeze with the existing charge record. A failed write is not
   a confirmed freeze. Check the heartbeat and supervisor's provider-call samples:
   `cpu_percent` is the change in CPU usage divided by elapsed quota; `memory_percent`
   is current usage relative to the container limit. Verify cgroup v2 samples and the
   configured percentage thresholds in the regional workspace; absent metrics are not
   zero. Missing controls or breached thresholds block new runs.
   Protected delivery checks that all seven enabled rules route to the existing
   action group in applied state. Both distinct reviewed email addresses must
   appear there and be enabled in the authenticated Azure Monitor group read.
   On mismatch, stay frozen. Ask the monitoring owner to restore the intended
   routing through its own reviewed Terraform change or correct the reviewed
   cost controls and sizing. Verify actual delivery to both recipients, then
   obtain fresh plan, apply and enablement reviews. Never bypass the check by
   changing the private slot or sharing a single recipient.
4. Only protected delivery may unfreeze the idle, verified release through
   `POST /v1/maintenance` after separate cost and alert approval. Neither Terraform
   apply nor a run approval enables it. If initialization, routing or review cannot be
   confirmed, keep admission closed.

Protected delivery streams freeze and unfreeze replies with a 16 KiB limit before
decoding them. An oversized or compressed reply is not confirmation of the operation.

Both services log UTC `timestamp`, `severity`, `service`, `environment`, `event`,
`outcome`, `correlation_id` (the opaque `execution_ref`) and empty `trace_id` and
`span_id` when no trace exists. `control` and `job` identify unbound events only.
Check `health`, `dependency_failure`, `throttled` and `quarantine` alongside the
[controller events](terraform-delivery.md#synthetic-control-api-prerequisite).
Never export the events or add provider diagnostics to them.

## Run and verify the independent smoke

The maintainer dispatches `run` on `main` with the promoted PR and SHA. In `int-evaluation`
an independent reviewer checks the displayed dispatch, SHA, digest, model and evidence
and approves the matching `synthetic-run <hash>` environment review. Require main-only
protection, no self-review or bypass. Recheck after waiting. The caller presents Entra
authorization and a request-specific GitHub OIDC grant to the controller, never ARM.

- Allow one run across all revisions, zero retries and at most 500 model requests.
  Count **1,800 seconds from original dispatch**, including queue, approval and startup.
  Refuse insufficient time, overrides, replay or mismatched approval before launch.
- Only the job may call providers after one authenticated claim. Check private DNS
  against both endpoint addresses and require the fixed synthetic fixture to complete
  one private inference, English detection and PII check. Verify the response model,
  expected counts and signed receipt. The planted email must match and every PII
  entity must have a nonblank string category and text, even after a match.
  Only inference may process globally. Check
  diagnostics, underlying results, retention and deletion in Sweden Central.
- While the job is running, report pending without a projection, even with a
  signed receipt. Require the exact named job and template, `Succeeded`, one
  matching replica and container, integer exit code zero, and consistent start
  and end times bracketing the receipt. Use the observed receipt time, not
  the one-second early expiry margin, for ordering. Keep that margin on
  deadline checks. Recheck the same proof at confirmation.
  Missing, changed or late proof cannot pass. A restart cannot resume unfinished
  work. Keep the slot until independent cleanup verifies the exit and no calls remain.
- Require the caller to verify and confirm the matching projection and receive final
  status before expiry. Start, health, an execution ID or a clean exit is not proof.
  Treat missing, late or inconsistent results as failure. Reject duplicate JSON
  fields, including nested checks and counts, before accepting any proof.
  Verify refusal of changed
  inputs and cancellation under separate authorization before relying on this path.
- Report only `status`, `commit_sha`, `image_digest`, `model_version`, `execution_ref`
  and aggregate `counts` on GitHub. Omit unknown identifiers. Never copy fixtures,
  response bodies, plan contents, logs or exceptions. Smoke is not #252's T033 suite.

## Hand off to #252

The [dependency decision](https://github.com/PerfectThymeTech/allegro/issues/192#issuecomment-7788079552)
moves live T033 and the AI consumer portion of T046 to
[#252](https://github.com/PerfectThymeTech/allegro/issues/252), which depends on
both #119 and #192. The synthetic-only #183 foundation needs neither AI grants
nor evaluation outputs, workflow access or live qualification.

Keep T033 blocked until the [handoff checklist](../testing.md#protected-synthetic-evaluation-handoff-to-252)
has non-sensitive references for the prerequisite merges, reviews and actual deployment
checks. The smoke receipt covers one case and three checks only. Do not reuse it or its
approval for #252. Its maintainer must obtain fresh review and promotion of the exact
suite SHA and digest and run the actual transformation on the reviewed fixtures before
integrating the model consumer and before #252 merges. Real-data activation
requires separate approval, privacy and jurisdictional review, and deletion
and recovery evidence even after qualification.

## Cancel, reconcile and recover

Cancel the bound run through the protected caller (`POST /v1/runs/{ref}/cancel`).
The caller sends the original binding with a fresh grant covering the cancellation
path and body. Even before submission arrives, the controller consumes that dispatch,
nonce and reference through expiry in the same conditional record as admission.
Only a rejected conditional write can be retried; missing confirmation is uncertain.
Never select the latest execution or stop all jobs. On failure close admission.
If another dispatch is cancelled during launch or a claim, the controller preserves
its cancellation markers and retries only a rejected conditional write against the
unchanged active run. It never retries Start or overwrites a same-run cancellation.
If a claim or reservation commits first, cancellation rereads the matching binding
and fence and revokes the updated run, retaining pending calls and any decision.
The controller persists one unsent Stop attempt for the verified execution, run,
owner and fence before preparing the ARM request. At the header write it
conditionally records that delivery may have started; only the writer whose
checkpoint commits sends. A rejected checkpoint sends nothing and leaves the
attempt unsent. A restarted or racing controller consumes a persisted unsent
attempt once, after verifying Blob continuity and the matching binding, fence,
owner and execution name. Only transport proof that no byte left after that
checkpoint restores a fresh unsent attempt. A lost checkpoint or response,
timeout, partial write or crash leaves delivery possibly sent and the slot
quarantined, with no resend. Restart, duplicate cancellation and late binding
never reset delivery, and a Stop acknowledgement never proves shutdown.
After acquiring the ARM identity and preparing the bodyless Start, the controller
rechecks the exact reservation, fence and deadline, including at the HTTP/1.1
header write after connection setup. A refusal before transmission
records failure and definitive non-launch without inventing an exit time.
Only the original owner with an intact reservation and no possibly sent
request can attest to non-launch. Missing names alone prove nothing. Once
dispatched, even a lost response must keep the slot closed.
If the supervisor arrives before the controller records the Start execution ID,
it can poll only for readiness within the reviewed startup budget. The controller
returns no grant while waiting and checks the original deadline on every request.
For direct and asynchronous starts, only the original controller process can
authorize work after it receives the conditional write acknowledgement for that
exact name, binding and fence. A visible record alone is not an acknowledgement.
After restart, fail unfinished runs and use a verified name only for cleanup.
Each observation completes only the read it reserved; a stale or duplicate reply
changes nothing. A conflicting or lost reply quarantines the run and stops only
the stored verified name.
The monitor defers a tick during local binding publication. This never grants
work while a write is unacknowledged. A verified, intact binding still permits
named Stop and exit checks when the original observer is unavailable. A missing
name or a mismatched operation, job, release or fence keeps the slot quarantined.
The supervisor still submits the signed claim only once; it never restarts the job.
If the runner disappears, do not assume GitHub cancellation reached Azure. The stored
deadline revokes authority independently; stop local work and sends by expiry, discard
late results and request named stop as soon as the exact execution is known.
If the name arrives after expiry, request Stop before another observation.
Even after a timely pass, missing or conflicting exit evidence at the deadline
requires named Stop and quarantine. This does not reverse the verdict or
release the slot.
Timer setup and scoring process startup consume the same budget. The supervisor
withholds input until it can stop and reap the child, which checks the deadline
again before scoring. Signing and acknowledging the receipt use only the time
left before the original dispatch deadline. The supervisor checks the cutoff
after identity lookup, at both HTTP writes and after acknowledgement. If the
reply blocks or arrives at or after expiry, the job fails without retrying,
even if the controller already stored the receipt. Reconcile independently.
The supervisor rechecks time and the controller fence after writing HTTP headers,
immediately before sending the payload. A failed check or lost response never
triggers another reservation, retry or assumed settlement.
If the final send check refused the payload, the original signer can settle
`unsent`. A complete reply received too late can settle `completed` for
cleanup only. The supervisor allows one signed cleanup attempt of at most
five seconds, without refunding quota or returning a result. A lost response
after the payload was authorized remains pending; socket closure proves nothing.
Each private provider or Blob exchange has one five-second monotonic budget
from connection setup through the last response byte. TLS negotiation, partial
writes, headers, chunk framing and body reads all consume it. Progress never
resets the budget or extends the original work deadline.
For ARM and Blob requests the same budget starts before managed identity
acquisition. It includes the final-send fence, response headers and every
body chunk. A timeout is not evidence of remote completion or cancellation.
Private provider and Blob replies must fit within 64 KiB and match a single
declared length or a complete chunked response. HEAD returns metadata only.
Truncated or ambiguous replies cannot settle a call or establish a decision,
even if the bytes received form valid JSON.
Control and identity responses (including token exchange) are limited to 16 KiB,
ARM to 64 KiB and GitHub review metadata to 4 MiB per response. Clients request
uncompressed bytes and close oversized streams without logging their contents.
An unreadable Start response still counts as an uncertain launch.

**Async Start release blocker ([#250](https://github.com/PerfectThymeTech/allegro/issues/250)):**
The live adapter makes no operation request. A `202` without a verified named execution
quarantines the start and blocks new admission. Do not retry Start, list
executions or infer an ID. Before qualifying this path, the platform owner
must document the exact operation URL and terminal response, show how it binds
to the single Start and its named execution, and demonstrate the minimum read
permission under the approved job scope. Review any wider permission separately.
Require offline tests for resolvable and unresolved responses, including named
cleanup if cancellation or expiry happens before the operation resolves. Mock
responses do not qualify the platform path.

The offline adapter uses only in-memory replies, not an Azure response schema.
The monitor reserves each read in private state before I/O and checks the
operation, dispatch, release and fence again afterward. Allow at most 12 reads
of 64 KiB and five seconds each, clipped to the earlier of first acceptance
plus 60 seconds and dispatch deadline plus 60 seconds. Wait at least one second
or the longer verified interval. Never extend startup or the original deadline.
The caller sees only pending and its execution reference until identification;
the supervisor still needs a matching named GET, template, challenge and claim.

On restart, fail pending resolution and keep the slot. Only an intact original
operation with remaining budget and no uncertain read may continue, for cleanup
alone. A verified name learned after cancellation, expiry, recovery or the
read cutoff permits only fenced named Stop and exit checks. Keep the verdict
failed and the slot quarantined until exit is proven. Missing state, conflicting names, lost replies,
ambiguous writes or exhausted limits require quarantine, not a fresh poll budget,
manual unlock or a second Start. Never copy a handle, URL or credential into a
report. Keep the independent #251 hold and leave live T033 to #252.

**Every verdict retains the slot until cleanup is confirmed.** Require matching ARM
terminal state, consistent end time, expected exits and no pending calls, uncertain
launch or delayed work. A 202, silence or local socket closure proves neither shutdown
nor remote cancellation. If uncertain, quarantine across revisions, promotion and
retirement. Never reset the record or retry to discover what ran. The platform owner
must escalate unresolved evidence to Azure support and track residual charges until
reconciled. Neither the deadline nor alerts cap the bill. Cleanup cannot change a verdict.

- **Rollback:** once idle, freeze admission through protected delivery. Re-promote a
  still-approved release with current evidence and a fresh reviewed plan, repeat checks
  and obtain separate activation approval, or remain frozen.
- **Teardown:** detach #252 model consumers and grants first. With verified zero consumers
  and idle frozen state, retain the controller binding and request `retire` for the exact
  prior release. Review delete-only plan and apply against owned IDs. Never destroy the
  root or edit state. Verify removal of dedicated grants, DNS records, endpoints and
  output; preserve shared resources and enforce retention/deletion. Only then remove
  optional inputs and have the directory owner retire dedicated access.
