# Protected evaluation v1

Proposed contract between the platform owner, trusted hosted workflow,
`app_environment` root, isolated synthetic application and [#252](https://github.com/PerfectThymeTech/allegro/issues/252).
Under the [consumer decision](https://github.com/PerfectThymeTech/allegro/issues/192#issuecomment-7788079552),
T046 here refers only to its model integration, not #183's foundation. All
paths fail closed. No real caller data, provider payloads, service secrets,
Azure access for PR checks or new runner labels. Field constraints and state
transitions are in the [record definitions](../data-model.md).

**Inactive increment boundary.** No live effects are part of this revision.
The following live interfaces are conditional on all independent domain
reviews being complete on the resulting revision, findings resolved and
the specific action separately authorized. This applies before the first
affected publication or live plan, not just before unfreeze. A human-approved
[review deferral](../gates.md#proposed-review-deferral) covers only disabled
implementation and merge timing; it never grants access or permits an action.

## Dispatch and publication

**Workflow gap for separate Principle XIII review only.** Add only the
following manual path, never to push/tag or PR triggers. Trusted dispatch
and review need read-only repository, PR and Actions metadata; build gets
read-only source and scoped artifact upload; publication alone gets package
write; only protected `run` gets Azure OIDC. No changes proposed to the
hosted Terraform caller, normal image publishing or ordinary PR CI.

1. Manual `workflow_dispatch` from protected `refs/heads/main`, repository ID
   `1430241032`, current authorized maintainer. Only `operation` (`prepare`
   or `run`), positive PR number and full target SHA are accepted. The trusted
   workflow and control helpers come from main, never the target. Use fresh hosted
   jobs, minimal per-job permissions, finite timeouts, full action SHAs and
   version comments. No `pull_request_target`, arbitrary refs or user commands.
2. Resolve the same-repository PR, its exact head commit and latest effective
   reviews through authenticated GitHub APIs with pagination. Require a current
   independent human reviewer with write authority, neither PR nor commit
   author, approving that exact commit. Reject ambiguous attribution, dismissed
   or superseded approvals, changes requested, forks, stale heads and incomplete
   API results. For merged sources require the reviewed PR head, not an
   unreviewed merge SHA. Recheck before build, publication and start, including
   after waiting for reviewers. Do not trust PR labels or comment text.
3. `prepare`: verify checkout HEAD, no persisted credentials. Build the fixed
   smoke target selected by the reviewed manifest (never a
   dispatch-supplied path or command)
   from that SHA with a reviewed digest-pinned base and
   bounded context. The #192 smoke target must reject `suite`; never infer
   support from profile labels, a hash or an accepted mock receipt. Only
   the separately reviewed #252 suite target could satisfy `suite`. Without
   independent evidence binding target, profile, revision, fixture, calls
   and artifact digest, refuse publication and promotion. No live proof
   adapter or suite image is supplied here. Require `smoke` at configuration,
   Terraform plan and saved-plan apply, archive validation, promotion and
   before dispatch/Start, even for a correctly signed suite manifest.
   No Azure/OIDC, secrets, writable repository or packages
   permissions, privileged cache reuse or host mounts for candidate code. Pass a
   single bounded immutable OCI artifact to a clean publisher by exact workflow
   run, attempt, artifact ID and checksum. Never source files from the archive.
4. Publisher on trusted main: revalidate provenance and single Linux/amd64
   manifest, verify layer/config hashes, reject extra images and external
   references. Scan for secrets and HIGH/CRITICAL findings before publishing.
   Only this job has package write; no Azure permissions, no running the image.
   Publish solely to `ghcr.io/perfectthymetech/allegro/synthetic-evaluation`
   after approval for public distribution. Re-read manifest bytes by digest,
   compare with the prepared descriptor and verify anonymous pull. Preserve
   run-bound provenance for independent verification; fail on missing/expired
   proof. The OCI profile and fixture labels must match the independently
   reviewed release; they do not choose it. No trust in a mutable tag or
   candidate-authored metadata.
5. Submit the [binding](../data-model.md#reviewed-revision) and evidence for
   separate review in the existing `int` configuration. The publisher cannot
   edit main or deploy. `run` accepts **only** the currently promoted tuple;
   changing the target means new review, build, promotion and run approval.
   Bind the publishing workflow run and artifact to `Release.control_sha`,
   never to the later dispatch SHA. Independently approve the exact main
   `Promotion.run_control_sha` at promotion, outside the commit it names.
   Recheck it against the actual dispatch, workflow, OIDC claims, grant and
   deployed controller. Reject later main commits until explicitly promoted.
   This is not build proof: archive self-description cannot attest the checkout.

## Plan, apply and outputs

Use existing protected `int` Terraform delivery only. With the feature off,
leave current resources and deployment behavior unchanged. Offline tests use
synthetic records and mocked APIs, never a live promotion or approval.
For a deployment:

- Build and scan the controller separately from trusted main. Require a
  second authorized reviewer independent of the author to review its code,
  provenance and digest promotion, fixed launch path, exposure and effective
  rights. Bind that review to the exact deployed configuration. Changes need
  fresh review. Initial deployment and updates leave admission frozen.
  Only protected delivery may enable it after checking owner review of
  the [cost controls](../data-model.md#capacity-and-cost) and alert routing.
- Validate both [account labels](../data-model.md#evaluation-environment-and-evidence)
  before plan and apply. A valid 63-character label passes this check only;
  a 64-character label returns `invalid_format` on `names.model` or
  `names.language`, never the submitted value. Do not truncate or substitute.
- Validate all [evidence](../data-model.md#evaluation-environment-and-evidence),
  recompute [sizing](../data-model.md#capacity-and-cost) and verify the published
  binding before plan and immediately before applying the same private saved
  plan. Require an independently reviewed main record and platform-owner
  confirmation tied to review of this plan and release, not merely presence of
  any reviewer rule. Restrict approving reviewers to the owner group and prohibit
  self-approval or bypass. Fail closed if proof cannot be established.
- Apply [started-record pricing](../data-model.md#capacity-and-cost) to
  both workloads with newly reviewed evidence at plan and immediately before
  apply. Reject old billing fingerprints and insufficient exposure with
  fixed field/category codes only. Neither the saved plan nor successful
  smoke overrides underpricing. Do not alter the provider-call budget.
- Require an existing healthy foundation. Enabling or rotating the evaluation
  must not create, update, replace or delete unrelated resources. Reject
  mixed drift. Preserve existing manifest SHA, run, inputs and expiry checks.
  On refusal emit fixed field/category codes only, never values or plan text.
  No replan at apply, direct apply, separate state or `-target`.
- Return a non-secret `evaluation_services` output (absent/null when off):
  model account ID, endpoint, deployment name and version, Language account ID
  and endpoint. Compose #252 in the same root via the same local value, not a
  read of its own remote state. Any grant to its distinct principal requires
  separate review. No runtime quota, application credentials or CI store roles.
- `retire` needs a reviewed input tied to the old tuple, no active starts,
  stopped executions and no dependent model consumer. Compare both plan and
  apply change lists to explicit owned addresses and resource IDs. Permit
  deletes only for these resources plus removal of their outputs, no
  replacement or creation. Never relax general delete protection, run a root
  destroy for this purpose, or use retirement to evade evidence checks on writes.

### Configuration validation

Validate `app_environment.synthetic_evaluation` and `synthetic_controller`
against closed schemas. Inspect unknown names and their entire values,
including nested objects and lists, even after a shape error. Exempt only
individually validated references, digests and counts at exact known paths,
never lookalikes under another key. Reject unknowns even if benign. Report
fixed problem codes at the nearest known field only; do not emit arbitrary
keys, values, excerpts or raw exceptions in any output.

### Preservation-only saved plans

**Proposed offline contract, not a new deployment input.** Trusted delivery
derives the class, never the caller. If off with no prior allocation, retain
ordinary delivery. Off with prior evaluation resources (including moved or
removed addresses) is not retirement. Only an enabled, complete, frozen and
positively idle existing allocation can qualify for preservation. Creation,
rotation and reviewed delete-only retirement keep their own gates. A failed
preservation proof cannot fall back to a permissive class.

1. Compare the complete prior state, refreshed plan baseline, planned values,
   resource and output changes, and current independently authenticated
   [boundary evidence](../data-model.md#preservation-proof). Require a complete,
   non-errored, drift-free plan. Reject missing or duplicate entries, unknown
   values or actions, deferred work, imports, moves, deposed objects,
   replacements, deletes, creates, changed data dependencies and mixed changes.
   Unknown effective access is a refusal even if every resource says `no-op`.
   At both gates require authenticated `Plan.root_data` for the applicable
   bootstrap remote state, runtime identity lookup and runtime identity
   resource data reads. Compare the exact set and type-preserving values
   against fresh independent evidence, both plan views and every corresponding
   read/no-op before and after value. Refuse unknown, missing, duplicate,
   added or deferred reads. Do this **before** computing the boundary from
   the verified snapshot. Never authenticate a value by hashing the plan
   twice. Reject legacy unbound proofs, including at saved-plan apply.
2. Allow a proven no-op, or only in-place `update` at
   `module.runtime_app.azurerm_container_app.this` and/or
   `module.management_app.azurerm_container_app.this`. For each, require the
   same exact resource ID, one existing container and an unchanged repository;
   only `template[0].container[0].image` may move from one immutable digest
   to another independently reviewed digest matching that app's input. No
   tags, commands, settings, secret references, identity or ingress changes.
   Only the corresponding `environment_manifest.container_apps.<app>.image`
   leaf may change, to that digest. No other resource or output difference.
   A mock #252 consumer may read the six service fields but cannot add
   resources, grants, outputs or new effective access.
3. In particular, require the exact evaluation address-to-ID set, release,
   images, limits, service output and every protective dependency before and
   after. Compare against the reviewed baseline, not two copies supplied by
   the proposed plan. Keep the existing whole-configuration fingerprint,
   independent approval of that configuration, owner checks, evidence,
   sizing, promotion, freeze, positive idle and ordinary application checks.
4. Bind the derived class and boundary digest into the private saved-plan
   manifest and review alongside the exact plan checksum. At apply verify
   the same source, run, attempt, inputs, backend, manifest, checksum and
   one-day expiry. Reacquire current proof and repeat classification on the
   downloaded bytes immediately before locked apply. Require identical class,
   baseline and allowed diff, unchanged state and continued exclusive freeze.
   Refuse stale or uncertain evidence, lost serialization or state change;
   never replan, unfreeze, apply a subset or grant access. No-op means no
   writes. A failed or uncertain apply stays frozen for reconciliation.
5. The positive proof source and apply are doubles in #193. Real boundary
   coverage and continuity through apply require separate #251 verification.
   Missing live proof blocks this class. Neither a new flag nor any mock
   may select a permissive production path.

## Run control

**Designed v1 HTTPS routes, not Azure APIs.** Check the protected
`int-evaluation` environment, required independent reviewers, no bypass and
main-only deployment policy before requesting short-lived OIDC. Reviewers must
see the exact source SHA, verified digest, model version and linked evidence.
Verify the actual GitHub issuer, immutable owner/repository subject with that
environment, and Azure token-exchange audience. No wildcard federation or
access from the build, publisher, other refs or PR event. The deployment
identity is never a run credential.

| Principal | Allowed scope | Explicit exclusions |
| --- | --- | --- |
| Federated `int-evaluation` identity | Controller API: submit, observe and cancel only its bound request | No direct ARM roles, writes to infrastructure, exec, IAM, secrets, workspace, control state or provider access |
| Controller managed identity | [Job-specific actions](https://learn.microsoft.com/en-us/azure/container-apps/jobs#permissions) under `Microsoft.App/jobs/`: `read`, `start/action`, `execution/read` (verify effective named GET permission) and `stop/execution/action`; read and conditionally write the single dedicated private Blob container | No stop-all, template write, list secrets, role grants, store keys, Terraform state, application stores, provider or GitHub access |
| Synthetic job managed identity | Inference and English detection/PII on the dedicated accounts only; authenticate claim, budget, settlement and receipt for its own execution | No control store, job management, deployment, registry write, application identities, vault, Graph or GitHub token |

Use custom role allowlists at the narrowest individual resource scopes, not wildcard roles.
Check effective inherited access and deny activation if broader rights are
required. For each HTTPS call validate Entra signature, issuer, audience,
tenant, lifetime, app-only caller and pinned principal for that route. No
redirects, arbitrary destinations, unbounded bodies, unknown fields, payload
logs or error echoes. Reject cross-route tokens. Only the existing deployment
principal may freeze or unfreeze admission via `POST /v1/maintenance` for
its reviewed release. Default frozen; refuse changes while occupied. Unfreeze
only after verification, never after an uncertain apply or during retirement.

### Request, admission and observation

**Before credentials.** Obtain the [current promotion](../data-model.md#protected-promotion)
from independent protected deployment state, not dispatch arguments or the
manifest transport. Require authenticated provenance, the current deployment
version and matching scope. Compare SHA-256 over bounded original manifest
bytes before parsing, deriving the exact controller origin or requesting
OIDC. Refuse altered bytes, stale promotion, cross-release replay and a
replacement manifest with its own matching hash. Only simulate the trusted
source offline; absent an independently verified source, refuse dispatch.

**Deployment only.** On explicit first initialization of a new, unused
container, conditionally create the frozen slot (`If-None-Match: *`), then
acquire an infinite lease (`-1`) under `If-Match` with the proposed UUIDv5
of the exact slot URL, `#` and quoted creation ETag, URL namespace. Require
confirmed acquisition and leased readback of the same version before use.
Follow the [initialization and rotation procedure](../../../docs/runbooks/terraform-delivery.md#protected-evaluation-delivery).
On conflict, lost acknowledgment or missing lease, keep admission closed.
No boot acquisition, reset, break, repair by reacquisition or automatic retry.

1. **Grant.** Trusted main reads the original `run` dispatch creation time
   from GitHub, not runner input. Show the exact promoted release and unique
   dispatch before review; recheck effective source and environment approvals
   afterwards. Construct a fixed-order, length-prefixed UTF-8 statement over
   protocol, controller audience, method, path, repository, control SHA,
   run ID/attempt, fresh opaque reference and nonce, request body hash, release hash (including
   target SHA, digest and fixture), evidence fingerprint, request UTC and
   deadline. For each request require a second GitHub OIDC token with
   audience `allegro:int-evaluation:v1:` plus SHA-256 of the statement,
   distinct from Azure token exchange. Verify GitHub signature, issuer,
   time, exact audience, environment, immutable repository/owner IDs, main
   ref, trusted workflow path/SHA, dispatch event, run ID and first attempt.
   Reject reruns. Trust only this pinned workflow for review and original
   time, not a caller-supplied approval flag or a reusable build attestation.
2. **Reserve.** `POST /v1/runs` accepts only this binding. Compare to the
   independently promoted record and ARM job configuration, including digest,
   command, arguments, environment, identity, fixture, model, limits, no
   sidecars, init containers or mounts. No execution options. Use one private
   encrypted Sweden Central control blob, not application or Terraform storage.
   In one `If-Match` update consume dispatch and nonce, reserve the global
   slot, advance its fence and durably schedule unconditional revocation at
   `D` (including stop intent for unfinished work). Reject replay, rivals, expired or insufficient
   budget and retiring state. Serialize promotion/retirement with this same
   slot via a deployment-only freeze; GitHub concurrency alone is insufficient.
   A missing, rolled-back or uncertain record closes admission across restarts.
3. **Launch once.** Only the trusted controller calls [ARM Start](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/jobs/start?view=rest-resource-manager-containerapps-2026-07-01)
   with no body on that fixed job. Bind the returned execution ID once,
   resolving async responses only through that operation. No retry, restart,
   guessing “latest” or passing request data to the container. An unresolved
   202 after the observation budget, lost reply or ambiguous write means
   failure and quarantine. Follow [original operation resolution](#original-operation-resolution).
   Check
   the [named execution](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/job-execution/job-execution?view=rest-resource-manager-containerapps-2026-07-01)
   and configured template against the reservation before authorizing any work.
4. **Claim.** An idle supervisor uses outbound HTTPS `POST /v1/claim` with
   its execution name and fresh process public key. Authenticate the dedicated
   job-only managed identity, match the exact ARM ID and pinned template and
   verify possession by signing a fresh controller challenge over the ID,
   binding, key and fence. Use a conditional write to consume the challenge
   and register one claimant. Reject wrong principals, competing claims,
   replay, stale fences and mismatches. Return the fixed binding and
   deadline only to the winner. No second claim, resume or boot-triggered
   suite. Subsequent budget, settlement and receipt messages require that principal and
   signatures covering operation, binding, fence, sequence and body. The key
   gives continuity, not runtime attestation. Trust Azure to run the pinned
   configuration. Reject identity reuse by other workloads, template drift
   or alternate launch rights; a runtime name alone authenticates nothing.
5. **Observe.** `GET /v1/runs/{ref}` only for the authenticated dispatch.
   The controller joins exact ARM observations to the signed application
   receipt. Return pending **without** a passing projection until the exact
   execution is `Succeeded` with consistent start/end times and one matching
   replica and expected container reporting success and integer exit code 0.
   Recheck that same terminal evidence before confirming; reject changed,
   contradictory or expired proof. Failure or stop cannot pass. A successful
   exit without the signed receipt cannot pass or free an undecided slot.
   Bounded polling returns pending status or the allowlisted summary
   over authenticated TLS with caching disabled. The workflow checks schema,
   status, reference, SHA, digest, model version and aggregate counts against
   its own binding. A complete projection is still **pending**, not a pass.
   Confirm its exact hash once with `POST /v1/runs/{ref}/confirm`. The
   controller must commit that joint decision before expiry against the
   unchanged receipt and unrevoked fence. GitHub requires the matching
   authenticated final summary before expiry too. Unknown, duplicate or
   inconsistent proof, observation loss or cancellation never yields a
   passing workflow. A lost final response cannot be recovered as a CI pass.

### Original operation resolution

This is a **controller interface**, not a claim about an ARM terminal
payload. A transport bound to the one authenticated, bodyless Start returns
either direct named evidence, a validated single-operation handle, or
uncertainty. Only an explicitly injected offline adapter can exercise the
new positive handle path until #250 establishes a reviewed Azure mapping.
No parsing of a guessed execution field, additional route or permission.

1. Accept a handle only from that Start response for the configured job,
   never from the caller or supervisor. Bind to the immutable job, dispatch,
   release and fence in one conditional write. Require an authenticated
   approved HTTPS origin and operation scope; deny redirects, cross-origin
   or substituted handles, credential-bearing or malformed references,
   duplicate metadata and ambiguous results before sending credentials.
   Do not log or export the handle. No list, new Start, operation hopping or
   retry of a failed request.
2. For the offline protocol, accept only `pending`, `bound` with one
   corroborated job/execution pair, or `uncertain`. Observe only that same
   operation with authenticated bounded reads (64 KiB, at most five seconds
   each, further clipped to remaining time). At most 12 reads, at least one
   second apart; respect a valid longer wait instruction or stop if it
   exceeds the remaining window. No polling after the earlier of 60 seconds
   from first acceptance and D + 60 seconds. Persist limits across restart.
   These conservative testable bounds do not extend startup or D and are
   not Azure guarantees. Invalid waits, failed reads, ambiguous responses
   and exhausted bounds fail closed. Only a verified `pending` advances polling.
3. Persist each attempt before I/O. On return, re-read the record and
   conditionally bind the exact named child of the configured job once for
   the same operation, fence and binding. Stale workers cannot overwrite a
   newer state. A repeated identical result is inert; conflicts quarantine.
   A live result still needs named GET, matching template, single challenge
   and authenticated claim. No work or success from operation status alone.
4. Cancellation, startup failure or D makes unfinished work irrevocably
   failed even during observation. A previously accepted operation may
   finish within the same bounds for cleanup only. Persist named stop intent
   immediately on identification; use the existing fenced Stop and exit checks.
   On recovery, pending resolution becomes failed/quarantined. Only with
   independent current-state proof, an intact handle, remaining budget and
   no uncertain in-flight read may the original operation be observed for
   cleanup. Without proof, no lookup to discover a new name. Never resume
   work. Missing state, lost replies, ambiguous
   writes or permanent uncertainty keep the slot across restart, maintenance,
   rotation and retirement. No automatic unlock when the budget expires.

### Restart admission and cleanup

This is an offline logical interface, **not** a claim that Blob supplies
an independent witness. Preserve the deployment-only first lease. Every
process start is untrusted until proven otherwise, including an apparently
fresh or idle slot. The verifier must independently authenticate the exact
[scope, version, state digest and freshness](../data-model.md#restart-continuity).
The caller, replayable record, proposed deployment and controller high-water
value cannot attest their own currency.

1. Read the slot under its existing lease. Match an authoritative latest
   observation to the exact stored bytes, ETag, lease, deployment, job and
   fence. Verify issuer, intended verifier, one-use challenge and expiry at
   the decision. Reject missing, stale, replayed or conflicting evidence,
   even when fence and lease agree. Recheck at the conditional transition;
   a version change or lost acknowledgement invalidates the proof. Require
   fresh evidence on recovery and after any continuity loss. No fallback.
2. Current proof of **idle** permits ordinary checks only, not automatic
   unfreeze or slot release. An occupied reservation never transfers its
   original process owner. A process-local acknowledgement protects the
   original writer while the write is visible but not yet acknowledged.
   Never reconstruct work authority from visible data. A recovered,
   independently verified named binding is retained for cleanup only.
3. Missing or uncertain proof denies new admission, unfreeze, claim,
   polling for an unknown host, sends, pass and reuse. Preserve the occupied
   slot, cancellation markers, spending and pending operations. A controller
   unable to persist a refusal must still deny locally. Never overwrite a
   suspect snapshot to repair it. The only exception is cleanup of a target
   already authenticated before loss, with independently verifiable binding,
   current fence and safe Stop-delivery state. If those checks cannot be
   made, send nothing and escalate. No Stop from a replayed name alone.
4. For a late conflicting completion, compare job, binding, fence, owner,
   handle and exact read attempt. Only that attempt's matching completion
   may retire its in-flight marker, recompute the operation digest and
   persist quarantine and Stop intent for the original verified name in
   one conditional transition. Never clear another read's marker. Identical
   duplicates are inert; stale results cannot touch a replacement. A conflict
   does not establish a second target or prove shutdown. Recheck before Stop,
   retain the existing no-resend rule and require owner reconciliation for
   unresolved conflict. Preserve any already final verdict.
5. Only original-process proof of a definitely unsent Start can bypass
   execution exit checks. No host, an idle-looking restore or a restart
   cannot establish non-launch. No lease acquisition, repair, enumeration,
   new access, persisted credentials or automatic retries.
6. For an eligible named Stop, persist unsent intent before handing off
   to transport. Atomically recheck the exact attempt, owner, target and
   fence and record possible delivery **before** the first possible byte.
   Only the writer with confirmed success may send. A terminal pre-write
   failure may conditionally restore unsent status only when transport
   positively proves no bytes escaped and that sender cannot continue.
   A trace event, timeout, lost write acknowledgement or missing response
   alone proves nothing. Crashes in the handoff window, partial writes and
   ambiguous outcomes remain quarantined without resend. On recovery only
   independently current unsent evidence for the same verified target can
   authorize one fenced send. No rival, no Start or work retry, no release
   from Stop acknowledgement. Retain exit and pending-work checks.

### Work cutoff and cleanup

- `D = original run dispatch UTC + 1,800 s`. Queueing, reviewer wait, pull,
  startup, work and verification all consume this budget. Controller and
  supervisor independently arm conservative monotonic deadlines accounting
  for clock error; refuse unsafe clocks or inadequate margin. Recheck before
  launch, claim, each work unit, send and completion. Expired delivery exits
  idle. Recovery may reconcile or stop, never resume. The stored deadline
  revokes every grant and reservation at `D` even if a timer or status write
  is delayed. Apply it on every read, write and recovery. Unavailable state
  denies work; neither a restart nor a fresh token extends the deadline.
- The only provider client must obtain a signed-claim-bound reservation via
  `POST /v1/reserve` for each call. The controller checks time, fence, live
  claim, cancellation, rate, token and independent Language limits and
  atomically reserves each model ordinal **before** transmission. No refund
  on uncertainty; refuse 501 and fail. Record the operation as pending
  before permission to send. At final transport write, after any wait,
  check cancellation, current fence and remaining time again. No queued
  writes after expiry. `POST /v1/settle` accepts one signed, content-free
  outcome per pending operation ID on the same claim and fence: unsent,
  completed or confirmed remotely cancelled. Reject duplicates, unknown
  IDs and mismatches. After revocation allow settlement for cleanup only:
  no refund, work, result or verdict update. Local socket closure is not
  remote cancellation. Unknown delivery stays pending.
  Disable automatic retries at every layer including SDK and transport.
- `POST /v1/runs/{ref}/cancel` revokes only the matching dispatch. Serialize
  revocation, claim, reservations and completion by record version. Persist
  cancellation even before claim. Invalidate further work, abort outstanding
  I/O, terminate the child group and request [Stop Execution](https://learn.microsoft.com/en-us/rest/api/resource-manager/containerapps/jobs/stop-execution?view=rest-resource-manager-containerapps-2026-07-01)
  only by its stored job and execution name. If still resolving, deny claim
  and stop that exact execution once identified. Never stop a replacement.
- On lost observation fail closed; Azure must enforce expiry even without
  a cancellation message. Use the supervisor's independent deadline to
  interrupt hung scoring, cancel locally and enforce revocation by `D`.
  Request named stop immediately on cancellation or expiry if identified,
  otherwise upon identification. At `now >= D` unfinished means irrevocably failed, even if the
  persistence callback has not run. Fence all sends and scoring, cancel
  in-flight waits, discard late responses, never reissue them. Only cleanup
  and reconciliation may continue. Aborting a connection does not prove
  remote cancellation or avoid charges. No provider-side time guarantee.
- **Every outcome retains the slot.** Require the exact ARM execution GET
  to show `Succeeded`, `Failed` or `Stopped`, a consistent end time and
  matching expected replica/container exits. Require no pending launch,
  delayed work or unresolved provider operations. Only definitive non-launch
  skips the exit check. Missing or conflicting data means quarantine across
  promotion, restart and teardown. Stop acknowledgement, silence, lease
  expiry or missing records cannot release it. Platform owner reconciles
  exact evidence, residual cost and alerts; no manual unlock by assumption.
  Confirmation may follow `D` and cannot change a verdict.

## Result v1

The reviewed synthetic supervisor validates the bounded evaluator. Require
one explicit in-memory result with the execution reference, fence, exact release tuple, fixture hash, model
version, expected and observed counts, required checks and all-pass verdict.
Verify the model/deployment mapping and actual response identity; fail if
unverifiable. No implicit success on an empty stream, early normal exit,
exception, duplicate, dropped case, truncation or unknown check. Only the
supervisor can submit `POST /v1/receipt` after validation and cessation of
evaluation work. The controller checks signature, claim, counts, execution,
time and absence of cancellation or failure before accepting one receipt.
The binding includes the profile and exact fixture hash. Smoke requires one
case, three checks and one completed call to each operation. A separately
reviewed suite must report its own case and check totals, and the controller
must tally the exact independently bound model, detection and PII call totals
from signed settlements. Both profiles retain the joint confirmation gate.
Neither ARM start, ID, health nor clean exit substitutes for this proof.
The protected workflow must verify the projection before `D`; delayed
reporting cannot create a missing verdict. Cleanup after failure may outlast
the deadline but cannot create a pass.

GitHub summary fields only: `status` (pass/fail; pending only during polling), `commit_sha`, `image_digest`,
`model_version`, `execution_ref` (opaque non-sensitive identifier) and
`counts` (aggregate passed/failed runs). Derive run counts from verified
completion, not expected case counts. Omit unknown identifiers on refusal.
Render from validated values only. Never print response bodies, Azure logs,
exceptions, fixture content or field results, even on failure.
