# Implementation Plan: Keep test voice audio for playback

**Branch**: `copilot/feature-keep-test-voice-audio` | **Date**: 2026-12-15 | **Spec**: [#122](spec.md)

**Input**: [Issue #122](https://github.com/PerfectThymeTech/allegro/issues/122)
and the clarification and analysis answers. Design only; no deployment authorized.

## Summary

The central voice backend can record eligible test legs, not the browser or
management relay. The backend flag stays off in every environment. Only
`int` may be activated later, and the Test page requires opt-in before each
microphone start. Management authorizes and audits each read and deletion.
Production, telephony, customer calls, transcript storage and downloads stay
out of scope.

### Disabled increment and review boundary

**Enhanced track** (Constitution X–XIV): sensitive voice data, irreversible
erasure and optional infrastructure. The [2026-12-17 scope decision](https://github.com/PerfectThymeTech/allegro/pull/194#issuecomment-7804567314)
revises the [parent design at 2174d79](https://github.com/PerfectThymeTech/allegro/tree/2174d79/specs/122-test-voice-recordings).
@marvinbuss owns this increment's scope; the recording PR owner delivers
FR-002/SC-001 and the synthetic capability checks in #194. The revised
design needs independent privacy/security, application and infrastructure/
operations owner review before renewed implementation approval. Earlier
results support unchanged behavior, not the new rollout decision.

[#122](https://github.com/PerfectThymeTech/allegro/issues/122) stays open.
[#267](https://github.com/PerfectThymeTech/allegro/issues/267) owns corrected
images, binding and live qualification; release owners must clear
[#196](https://github.com/PerfectThymeTech/allegro/pull/196) before separately
authorized publication. The `int` environment owner decides activation
after qualification. Neither publication nor activation is a prerequisite
for this disabled increment. No new switch, store, permission or service
is needed to keep it off.

## Technical Context

- Python 3.15, FastAPI, Reflex 0.11 and its existing audio engine, strict
  Pydantic models, PyJWT, Azure Identity, async Azure Blob SDK and zlib.
  Independent uv locks and Linux Container Apps builds; no new service.
- Regional StorageV2 LRS, management Cosmos `call-audit` for action metadata.
  Terraform 1.17.2, AzureRM 5.15.0 and AzAPI 2.14.0 as locked.
- pytest, Playwright, shared contract vectors, mock Terraform plans and
  authorized live qualification. One test per actor, five shared slots;
  see [verification guide](quickstart.md).

## Boundary and sequence

```mermaid
sequenceDiagram
    participant T as Authorized test client
    participant M as Management
    participant V as Voice backend
    participant W as Session worker
    participant B as Private recording container
    participant A as Management audit
    M->>V: Workload status
    M-->>T: Availability only
    T->>M: Speech ticket with explicit choice
    M->>V: Workload and signed start via relay
    V->>V: Admit call then check test policy
    V-->>M: ready and requested decision
    M-->>T: Start status
    opt Recording accepted
        V-)W: Timestamped received and sent PCM
        W->>B: Create once and append aligned windows
        V-)W: End without waiting for storage
        W->>B: Final state and index
    end
    T->>M: Range, peaks or deletion
    M->>B: Read scoped metadata
    M->>M: Check identity, owner, role and expiry
    M->>A: Record decision including refusals
    opt Allowed
        M->>B: Read selected windows or delete
        M->>A: Complete outcome
        M-->>T: Inline audio, peaks or empty response
    end
```

The diagram shows a bound synthetic test or a future authorized deployment.
Unbound startup never creates the recorder or recording clients, mounts
playback/deletion routes, or starts expiry and pending-run checks. The
availability probe reports false and the disclosure and switch stay hidden.
All authorized clients face the same
backend decision. The voice recording capability owns one published exchange
format, not shared access to either app's private tables. Management owns
playback, erasure and audit. The voice process owns admission, capture and
finalization. The existing slot, routing, GPT-Live connection, handoffs and
recovery remain authoritative. No model or agent can control recording.

## Operations and limits

1. Bind the [permit decision](contracts/admission.md) to one session.
   The wire only timestamps and offers immutable PCM to a bounded queue.
   A consumer batches [media windows](contracts/media.md); use a dedicated
   bounded executor for compression and peaks, async I/O for appends and
   a separate management executor for decode/mix. Limit to five recording
   workers per replica **including** finalizers. Pool full refuses recording,
   not the call. No storage wait on admission, wire or slot cleanup.
2. Limit Blob operations to 2 s each, no SDK mutation retries. Retry a
   transient read once within budget. Never replay an ambiguous append.
   On saturation, timeout or codec error stop collecting and seal the
   prefix if position is known. End once on every path, including cancellation,
   model failure and drain. Reap detached finalizers within 15 s, clear
   buffers and never resume media on another replica. See [states](data-model.md).
   Target zero extra call failures or stranded slots under injected faults.
3. Limit [management](contracts/management.md) to five streams per replica,
   one read window each, 10 s stalled writes, 2 s audit operations and
   30 s per delete **request**, not per run. Audit and return `429` on authorized overload.
   Recheck every range. Record allowed streams before first byte and finalize
   outcomes on completion or disconnect. No raw paths, request values,
   exception bodies or storage credentials in access logs.
   Individual deletion requires stopped, finalized capture (including failed
   and incomplete objects); otherwise return the audited missing-object `404`.
   For a drained run, use the [management API](contracts/management.md#deletion-and-audit)
   to advance one durable owner audit in bounded batches. Checkpoint ownership
   verification before deletion, then remove conditionally from the head of
   the shrinking prefix. Reserve time to persist progress and return empty
   `202` for retries, `204` only after confirming the prefix is empty. Restarting
   verification on every request could starve large runs. Include checkpoint
   writes in audit RU estimates and alert Operations after 5 minutes without
   progress on a pending deletion.
4. When storage is bound, sweep at startup and hourly even with capture off. List 256 objects per
   page with metadata, cap each pass at 50 minutes and resume continuation
   next pass. Use conditional deletes and idempotent expiry audit IDs.
   Deny reads at day 30; zero objects remaining by day 31. Alert on overdue
   objects older than another 2 hours, two missed passes, unresolved audit
   writes after 5 minutes or any recording failure in 5 minutes. Operations
   owns investigation and recovery via the recordings runbook.
5. Both apps use the structured UTC, service, environment, correlation and
   trace envelope with FR-020 names, fixed reasons/outcomes and bounded
   IDs, durations, sizes and counts only. Measure refusal/failure rates,
   active workers, saturation, first playback byte, dependency latency, sweep
   lag and audit errors without per-user metric labels. First byte is diagnostic
   only: [SC-003](quickstart.md) times client rendering at silent and audible
   offsets and audible output at audible starts. Keep call health
   independent of recording availability.

### Azure and rollout

- **#194:** Restore `code/infra/environments/int/int.tfvars.json` byte for
  byte from the reviewed `main` base, rechecking upstream drift before merge.
  Omit `app_environment.recordings`; a binding with `enabled=false` still
  provisions resources and changes the fingerprint. Do not replace the
  existing application pins or recompute the unbound fingerprint. Block
  merge on unexpected configuration, resource, grant, alert or cost changes.
  Exercise unbound upgrades, invalid settings and enabled synthetic fixtures
  per [quickstart](quickstart.md). No real plan, apply, recording or rollout.
- **#267 only:** Obtain independent review and separate authorization for
  publication, infrastructure, deployment, qualification and activation.
  Require the corrected runtime and management images from the same reviewed
  green revision, verified digests, scans and anonymous pulls. The earlier
  `83a3b845` pair and bound fingerprint are not activation evidence.
  The following describes optional infrastructure, not current `int` state.
- Optional `app_environment.recordings` binding: account name and `enabled`
  default false. Permit explicit true in `int` only; reject enabling elsewhere.
  Provision from binding presence, **not** flag value. Bind
  `CALLER_RECORDING_ACCOUNT` and `CALLER_RECORDING_ENVIRONMENT` in both apps,
  `CALLER_TEST_RECORDING_ENABLED` only in backend. Validate account syntax,
  derive HTTPS Blob host, disallow custom URLs. Include management inputs in
  its reviewed fingerprint. Preserve existing unbound and local startup.
- Use ARM resources (AzAPI where data-plane provisioning would require public
  ingress). Same subscription and region, hot LRS, encryption, TLS ≥1.2,
  no public network, anonymous access, cross-tenant replication, shared keys
  or recovery copies. Private `recordings` container; reuse
  `modules/private-endpoint`, `blob` subresource and `local.zones["blob"]`.
  Container-scoped custom roles for user-assigned identities: runtime blob
  write/add only, management read/list/delete only. No account administration
  or delegation keys. Check role-definition privileges and propagation.
- Apply a 30-day creation-age delete rule to all append blobs, no soft delete
  or versioning. Verify system delete diagnostics and alert delivery. Include
  account and endpoint in manifest and drift checks. Review plans for
  destructive changes, regional Storage, endpoint and custom-role quotas.
  Five continuous calls average one paired append per second plus starts
  and ends, ≤122 writes per full call, <96 MiB per object including headers.
  Estimate cost from observed bytes × retained calls, transactions, audit RU,
  logs, private endpoint and CPU. No extra model calls or telephony quota.
- Before enablement deliver FR-025 rules and threat model. Verify image
  pins, reviewed settings fingerprint, DNS, effective roles and compatibility
  order in [admission](contracts/admission.md). Protected manual deployment
  only. Roll back by disabling capture and draining, not replacing storage.
  Retain readers, sweep and audit until empty. Never restore deleted data.
  No separate jurisdictional review for non-production `int`; production
  still requires review. #198 is not a dependency.

## Constitution Check

Pre-design: the [constitution](../../.specify/memory/constitution.md) permits
the clarified test-only boundary. Post-design: no exception proposed. These
are required checks, not claims of implemented controls or measured results.

| Principles | Design and evidence |
| --- | --- |
| I, II, IV | Regional identity-only exchange; test provenance, opt-in, unauthorized playback, foreign run, exfiltration and erasure tests. No new write tool. |
| III, V, XVII | Contracts, Mermaid, operating docs; Python/Reflex builds, keyboard, wrapping and contrast in both themes to WCAG 2.2 AA. |
| VI, VII | Bounded failure isolation, recovery and costs above. SC-003 ≤2 s, SC-004 p95 within 10% and loss within 0.1 percentage points; check redaction and alerts. |
| VIII, XV | Locked providers, reviewed plans, mocked tests and security scans; verify new dependency pins and images. |
| IX (includes XII), X, XI, XIII–XVI | One folder and PR; tests first, coverage analysis, human approval before implementation, independent reviews, green gates and convergence. |
| XVIII | No changes to prompts, tools, model requests, decisions or routing; prove unchanged handovers and failure behavior. |

## Project Structure

### Documentation (this feature)

```text
specs/122-test-voice-recordings/
├── spec.md, gates.md, questions.md, checklists/
├── plan.md, research.md, data-model.md, quickstart.md
├── contracts/{admission,media,management}.md
└── tasks.md
```

### Source Code (repository root)
```text
code/
├── backend/src/caller_runtime/      api, domain, services, adapters, composition
├── management/management_app/       api, models, services, adapters, components, pages
├── contracts/                       common fixtures, not runtime imports
├── infra/terraform/app_environment/ storage, roles, settings and checks
├── infra/environments/int/          unchanged from main; no recording binding
├── tools/                           environment and contract checks
└── e2e/tests/                       local two-app journey
docs/                                maintained guides and runbooks
```

**Structure decision and alternatives.** Extend existing ports without
cross-app imports. Browser/model capture misses wire semantics. Single-object
append avoids orphan sidecars; compressed windows avoid a native codec and
full-call transcoding. Lifecycle alone lacks a deadline. See [research](research.md).
