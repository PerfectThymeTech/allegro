# Protected evaluation v1

Proposed contract between the platform owner, trusted hosted workflow,
`app_environment` root, isolated synthetic application and #183. All
paths fail closed. No real caller data, provider payloads, service secrets,
Azure access for PR checks or new runner labels. Field constraints and state
transitions are in the [record definitions](../data-model.md).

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
   target selected by the reviewed manifest (independent smoke or #183
   synthetic application, never a dispatch-supplied path or command)
   from that SHA with a reviewed digest-pinned base and
   bounded context. No Azure/OIDC, secrets, writable repository or packages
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
   proof. No trust in a mutable tag or candidate-authored metadata.
5. Submit the [binding](../data-model.md#reviewed-revision) and evidence for
   separate review in the existing `int` configuration. The publisher cannot
   edit main or deploy. `run` accepts **only** the currently promoted tuple;
   changing the target means new review, build, promotion and run approval.

## Plan, apply and outputs

Use existing protected `int` Terraform delivery only. With the feature off,
leave current resources and deployment behavior unchanged. With it on:

- Validate all [evidence](../data-model.md#evaluation-environment-and-evidence),
  recompute [sizing](../data-model.md#capacity-and-cost) and verify the published
  binding before plan and immediately before applying the same private saved
  plan. Require an independently reviewed main record and platform-owner
  confirmation tied to review of this plan and release, not merely presence of
  any reviewer rule. Restrict approving reviewers to the owner group and prohibit
  self-approval or bypass. Fail closed if proof cannot be established.
- Require an existing healthy foundation. Enabling or rotating the evaluation
  must not create, update, replace or delete unrelated resources. Reject
  mixed drift. Preserve existing manifest SHA, run, inputs and expiry checks.
  On refusal emit fixed field/category codes only, never values or plan text.
  No replan at apply, direct apply, separate state or `-target`.
- Return a non-secret `evaluation_services` output (absent/null when off):
  model account ID, endpoint, deployment name and version, Language account ID
  and endpoint. Compose T046 in the same root via the same local value, not a
  read of its own remote state. Only T046 grants its distinct application
  principal access. No runtime quota, application credentials or CI store roles.
- `retire` needs a reviewed input tied to the old tuple, no active starts,
  stopped executions and no dependent T046 consumer. Compare both plan and
  apply change lists to explicit owned addresses and resource IDs. Permit
  deletes only for these resources plus removal of their outputs, no
  replacement or creation. Never relax general delete protection, run a root
  destroy for this purpose, or use retirement to evade evidence checks on writes.

## Run control

**Required semantics, not existing ARM endpoints.** The [joint comparison](../research.md#pass-2-joint-arm-and-cutoff-comparison)
found no qualifying host and ARM mapping. The watchdog below is rejected
as sole enforcement. No execution until both gaps are resolved. Check the protected
`int-evaluation` environment, required independent reviewers, no bypass and
main-only deployment policy before requesting short-lived OIDC. Reviewers must
see the exact source SHA, verified digest, model version and linked evidence.
Verify the actual GitHub issuer, immutable owner/repository subject with that
environment, and Azure token-exchange audience. No wildcard federation or
access from the build, publisher, other refs or PR event. The deployment
identity is never a run credential.

| Principal | Allowed scope | Explicit exclusions |
| --- | --- | --- |
| Federated `int-evaluation` identity | Only submit, read summary and cancel the exact request for one synthetic application via ARM | No resource writes, raw app/job start, exec, IAM, secrets, workspace, control state or provider access |
| Candidate watchdog identity, subject to review | Read the one synthetic app, revisions and replicas; stop only that app as last resort. Read and conditionally update only its private admission record. Authenticate to its fixed internal supervisor. | No start/restart, template writes, role grants, store keys, Terraform state, application stores, model, Language or GitHub access |
| Synthetic app managed identity | Inference and English detection/PII on the dedicated accounts only; authenticate the fixed control exchange | No control store, deployment, registry write, application identities, vault, Graph or GitHub token |

Use custom role allowlists at the narrowest individual resource scopes, not wildcard roles.
Check effective inherited access and deny qualification if broader rights are
required. Do not expose the raw start token to GitHub.

### Request, admission and observation

1. Serialize with `terraform-int-app_environment` as defense in depth.
   Immediately before submission verify the current review, exact promoted
   digest, entry point, fixture, identity, revision, model and limits against
   the deployed template. Refuse drift, extra containers, commands, mounts,
   environment changes, reruns, stale refs or retiring state. No promotion or
   retirement while a request is outstanding, even if GitHub releases its lock.
2. **Submit once via ARM.** Require an authenticated, tamper-evident grant
   from the protected approval path covering the release, audience, original
   request time (before queueing), immutable deadline, dispatch and unique
   nonce. No caller-defined clock, provider, template or overrides. Require
   independent validation of issuer, audience, approved tuple and freshness
   in Azure; an Azure login alone is not this grant. Acknowledge only with
   a unique opaque execution reference bound to that request. A 202 or lost
   response cannot authorize a retry. Reconcile by request ID or quarantine.
3. **Observe and cancel via ARM** by that reference only. Require a one-to-one
   dispatch → grant → execution → terminal receipt mapping. Authenticate the
   response and match the projected tuple and reference with the submitted
   request. Only allowlisted summary fields leave Azure. Unknown, stale,
   multiple or incomplete matches fail. Never infer a result from “latest”,
   a generic resource status or a successful HTTP response. Bound read polling
   by the original deadline. A missing terminal response is failure.

### Candidate guard protocol — not adopted

Historical assessment only. The admission and receipt checks remain necessary;
the stop procedure cannot replace host-enforced termination and confirmation.

1. One independent, continuously available Azure watchdog in Sweden Central
   owns one private, encrypted, locally redundant synthetic-only control blob,
   never application or Terraform storage. Use [conditional writes](https://learn.microsoft.com/en-us/azure/storage/blobs/concurrency-manage)
   on one version for slot, consumed nonce, deadline and increasing fence.
   Persist consumption **before** dispatch. A rival write, uncertain commit,
   queued overlap, expired or previously consumed grant fails without work.
   Keep replay markers through the full grant validity plus clock uncertainty.
   Missing or rolled-back state locks admission; do not recreate on restart.
2. Boot only an idle supervisor. No sweep, pending work replay or provider
   call. After verifying the exact active revision and arming expiry, the
   watchdog offers one request to its fixed internal authenticated TLS route.
   Require a single atomic claim for that fence and process before spawning
   a single child. No other replica or restarted process may reclaim it.
   Reject duplicate delivery, old fences and late starts. Never forward
   caller input into the image, command, fixture or model selection.
3. Use the original deadline and [shutdown reserve](../research.md#minimum-guard-for-review-only).
   Map remaining time conservatively to a monotonic cutoff. Check fence,
   cancellation and remaining budget before admission and each call. Count
   actual model transmissions at the sole provider boundary, reserving the
   next ordinal atomically **before** send. Refuse 501; never refund an
   uncertain send. Disable automatic retries at transport, SDK, suite and
   dispatch layers. Enforce separate Language, retention, token and rate limits.
4. Cancellation or lost observation permanently invalidates the GitHub
   outcome. Serialize cancellation with claim and completion. Persist a
   cancellation marker even before claim so late delivery cannot run.
   Revoke the grant and fence further calls; do not depend on a
   runner cleanup step. Azure watches for loss of liveness and enforces the
   original cutoff even without a cancellation message. Terminate the child
   process group, reap and confirm no descendants or outstanding work.
   If unresponsive, the independent watchdog must intervene early enough
   to stop the isolated app and verify shutdown across all revisions.
   Never stop a different run or a shared service.
5. Require authenticated, timestamped proof of child termination bound to
   the claim, or confirmed app stop with no live replicas or delayed admission
   possible. Check against the original deadline. A stop request, expiring
   lease, missing heartbeat or timeout verdict proves nothing. On uncertainty
   quarantine the slot across restart, rotation and teardown until owner
   reconciliation. Late evidence cannot convert failure to success. A
   watchdog restart may reconcile or stop only, never restart evaluation.

## Result v1

The reviewed synthetic supervisor validates the bounded evaluator. Require
one explicit in-memory result with the execution reference, fence, exact release tuple, fixture hash, model
version, expected and observed counts, required checks and all-pass verdict.
Verify the model/deployment mapping and actual response identity; fail if
unverifiable. No implicit success on an empty stream, early normal exit,
exception, duplicate, dropped case, truncation or unknown check. Only the
supervisor can attest completion after validation and process exit. Require
independent verification of the matching claim, complete receipt, no prior
failure/cancellation and timely termination before projecting a pass via ARM.
An idle supervisor may remain; the evaluation process must be gone. Prove
the mapping with negative image tests and ARM evidence at qualification.

GitHub summary fields only: `status` (pass/fail), `commit_sha`, `image_digest`,
`model_version`, `execution_ref` (opaque non-sensitive identifier) and
`counts` (aggregate passed/failed runs). Derive run counts from verified
completion, not expected case counts. Omit unknown identifiers on refusal.
Render from validated values only. Never print response bodies, Azure logs,
exceptions, fixture content or field results, even on failure.
