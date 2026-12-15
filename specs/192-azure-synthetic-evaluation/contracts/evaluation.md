# Protected evaluation v1

Contract between the platform owner, a **separately delivered** trusted
workflow, the `app_environment` root, the synthetic worker and #183. All
paths fail closed. No real caller data, provider payloads, service secrets,
Azure access for PR checks or new runner labels. Field constraints and state
transitions are in the [record definitions](../data-model.md).

## Dispatch and publication

1. Manual `workflow_dispatch` from protected `refs/heads/main`, repository ID
   `1430241032`, current authorized maintainer. Only `operation` (`prepare`
   or `run`), positive PR number and full target SHA are accepted. The trusted
   workflow and controller come from main, never the target. Use fresh hosted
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
   evaluation target from that SHA with a reviewed digest-pinned base and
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

**Proposed split start authority, subject to analysis.** Check the protected
`int-evaluation` environment, required independent reviewers, no bypass and
main-only deployment policy before requesting short-lived OIDC. Reviewers must
see the exact source SHA, verified digest, model version and linked evidence.
Verify the actual GitHub issuer, immutable owner/repository subject with that
environment, and Azure token-exchange audience. No wildcard federation or
access from the build, publisher, other refs or PR event. The deployment
identity is never a run credential.

| Principal | Allowed scope | Explicit exclusions |
| --- | --- | --- |
| Federated run controller | ARM invocation of one fixed start trigger, read one job and its executions, stop a named execution | No direct raw start, write, secret listing, template change, trigger editing, IAM, workspace, state or service access |
| Azure start gate identity | Read/check one job and its executions, raw start on that job only | No caller-supplied target, body, template, callback, run retry or application access |
| Worker managed identity | Inference on the dedicated model account and detection/PII on the regional Language account only | No deployment, registry write, app identity, vault, state, storage, Graph or GitHub token |

Use custom role allowlists and job-level assignments, not wildcard action roles.
Check effective inherited access and deny qualification if broader rights are
required. Do not expose the raw start token to GitHub.

1. Serialize against `terraform-int-app_environment` and other runs. Reject
   overlapping dispatches, including queued ones whose request time overlaps an
   execution. Reject reruns, stale control refs, disabled, retiring, busy or
   indeterminate state. Verify the complete saved job template (including no
   extra containers, environment, volumes or identities), release and limits.
   Snapshot all existing execution IDs. Fail on incomplete history.
2. Invoke the single ARM trigger once. Gate rejects input, has no external
   callback route, serializes admission and rechecks the pinned job, active
   executions and expiry. Issue one **bodyless** ARM start on the fixed job,
   no automatic retries. Hold admission through terminal observation. A
   trigger acknowledgement or HTTP 202 is not a result. An uncertain start
   closes admission pending reconciliation, never a second POST.
3. Require exactly one new execution after dispatch with matching time window,
   resource parent and full template under exclusive admission. Never take
   “latest”. If uniqueness or causal binding cannot be demonstrated, fail and
   quarantine further starts. For ARM asynchronous responses honor bounded
   `Retry-After` only for read polling; validate authority, operation and scope
   before following any location. Do not grant broader reads to resolve it.
4. Observe that execution only with ARM `2026-07-01`. Bound every call by the
   remaining 1,800-second deadline from start request. Only `Processing` and
   `Running` continue polling. Require terminal `Succeeded`, start/end times,
   matching template, exactly one expected replica/container with successful
   status and explicit zero exit, and the result contract below. Reject unknown,
   failed, stopped, degraded, missing, malformed, partial or mismatched evidence.
5. Cancellation, timeout or observation loss permanently invalidates the run.
   Stop the exact known active execution via ARM on cleanup; verify termination.
   If the runner disappears, the Azure timeout still applies. Block further
   runs and retirement on uncertainty; platform owner reconciles in Azure.
   A cancelled GitHub run never counts as a release pass.

## Result v1

The reviewed, fixed worker entry point supervises the bounded evaluator. Require
one explicit in-memory result with the exact release tuple, fixture hash, model
version, expected and observed counts, required checks and all-pass verdict.
Verify the model/deployment mapping and actual response identity; fail if
unverifiable. No implicit success on an empty stream, early normal exit,
exception, duplicate, dropped case, truncation or unknown check. Only the
supervisor can return zero, after validation. No shell wrapper that masks exit.
Prove this mapping with negative image tests and actual ARM completion evidence
before qualification. If Azure omits required fields, block; never infer success
from HTTP status, logs or `Succeeded` alone.

GitHub summary fields only: `status` (pass/fail), `commit_sha`, `image_digest`,
`model_version`, `execution_ref` (opaque non-sensitive identifier) and
`counts` (aggregate passed/failed runs). Derive run counts from verified
completion, not expected case counts. Omit unknown identifiers on refusal.
Render from validated values only. Never print response bodies, Azure logs,
exceptions, fixture content or field results, even on failure.
