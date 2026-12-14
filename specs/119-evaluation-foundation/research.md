# Evaluation foundation: design decisions

Evidence checked 2026-12-14 for [#119](https://github.com/PerfectThymeTech/allegro/issues/119).
These are design proposals, not evidence of a deployment or permission to process recordings.

## Ownership and identity

**Decision.** A separate internal Container App owns evaluation. Follow the Python
baseline in `code/backend/pyproject.toml` and the server-side principal and signed
permit pattern in `code/management/management_app/security.py`. Use a distinct
evaluation signing key, token type, audience and verifier. Only management signs
on behalf of its authenticated human session; evaluation enforces its own policy.
The deployment tester application is not a person. Management has no storage grant.

**Why not a management module?** The existing app handles editing, browser sessions
and configuration. Sharing its process, data permissions and failure domain with
recordings and future #126 load would give it unnecessary access and tie scaling
and deployments together. A plain actor header or forwarded browser cookie is
not a verifiable contract. Proxy media rather than issuing SAS URLs: authorization,
expiry and audit must apply to each read.

## Publication and deletion

**Decision.** Extend the private Cosmos DB account's per-container role map
(`code/infra/terraform/app_environment/data_store.tf`). Use small control documents,
immutable staged manifests and a conditional commit, not an embedded dataset or
a transaction per case. Even without audio, 2,000 × 64 KiB = 125 MiB. Cosmos
[limits](https://learn.microsoft.com/en-us/azure/cosmos-db/concepts-limits)
include 2 MB per item/request, 100 operations per batch and 20 GB per logical
partition. A [transactional batch](https://learn.microsoft.com/en-us/azure/cosmos-db/transactional-batch)
only covers one partition in one container. Use that boundary for publication
and audit intent; never claim Blob participates. See [data model](data-model.md).

**Decision.** Put *all* erasable case text (including name and expected result)
and audio in private Blob objects, even when initially synthetic. Keep structured
metadata and references in Cosmos. Otherwise a later classification raise could
leave originals in [continuous backups](https://learn.microsoft.com/en-us/azure/cosmos-db/online-backup-and-restore)
(`Continuous7Days` in `code/infra/environments/int/int.tfvars.json`). Do not
enable Blob versions, snapshots, backup, immutable retention or soft delete for
these objects. No reliance on [Cosmos TTL](https://learn.microsoft.com/en-us/azure/cosmos-db/time-to-live):
it follows last modification and physically deletes in the background.

**Why not just expire blobs at day 90?** The
[lifecycle service](https://learn.microsoft.com/en-us/azure/storage/blobs/lifecycle-management-performance-characteristics)
can take multiple days. Creation age also misses older sources. Use an absolute
deadline, direct deletes with verification and an independent storage rule on
real objects. Never count hiding an object as deleting it. Day 89 is visible
expiry and the start of deletion; the last 24 hours are for verification and
recovery, not access. An independently scheduled purge covers an unavailable
service. Neither schedule guarantees storage availability. Escalate immediately
on failure and keep real ingestion disabled until outage drills demonstrate
removal by day 90 and safe recovery.

## One regional transformation, no conversation

**Design target only (C1, unverified):** GPT-6.2, regional Standard,
Sweden Central, with independent English Azure AI Language text PII and
service-local checks. No exact variant, version or deployment ID is assumed.
Do not substitute a model or fall back to another region or deployment type.
No reuse of `int`'s DataZoneStandard text or GlobalStandard realtime deployments:
neither restricts processing to that region. No judge deployment.

- The Microsoft [regional catalogue](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability)
  distinguishes processing location from storage geography. It does not
  establish that this subscription can deploy the target. Require a reviewed
  re-evaluation before any version change, not an automatic upgrade.
- Support **English only** initially per [PII language support](https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/language-support).
  [Regional support](https://learn.microsoft.com/en-us/azure/ai-services/language-service/concepts/regional-support)
  describes in-region processing, not subscription availability. Language detection,
  PII and independent local rules must all succeed. Uncertain/mixed language or
  unsupported categories cannot be treated as clean. The generator cannot attest
  its own output. Do not send audio, account identifiers from the session or traces.
- Use stateless inference with storage disabled and Language logging opt-out.
  [Provider handling](https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/openai/data-privacy)
  includes abuse monitoring; stateless does not prove no retention. Require
  documented regional processing, provider access and deletion terms (including
  any necessary modified monitoring approval) consistent with the **remaining**
  lifetime, not 90 more days. Otherwise keep real data disabled.

**Approval blocker (FR-023).** No dated platform-owner evidence is available.
Require a non-sensitive reference confirming exact deployable GPT-6.2 variant,
version and Standard SKU in Sweden Central, usable [TPM and RPM](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/quota),
context and maximum output, English detection and PII throughput and document
limits, private endpoints and managed identity access for both services,
processing and storage residency and provider retention terms. Check both
workload and isolated CI allocations. If unavailable, approval stays blocked.

### GPT-6.2 sizing pending verification

Estimate **demand**, not available capacity. One 2,000-case change needs
2,000 transformations and up to 6,000 independent field checks before retries.
For comparison, draining that batch in 24 hours would require 1.39 cases/minute
on average. Budgeting two cases/minute gives 16 h 40 min at sustained rate,
2 model RPM and 6 PII field documents/minute plus language detection. This
is an illustrative load, not an expiry guarantee or a service target.

For the exact GPT-6.2 version measure input `I` on the largest serialized
64 KiB turns plus name, result, framing and prompt. Let `O` include the
completion budget for all three fields, formatting and any reasoning tokens.
Verify `I + O` fits context and `O` fits output. Let `K` be the Azure rate
estimator's token charge per request including the configured output allowance,
not the byte count. Two cases/minute need `2 × K` usable TPM. For example,
**if** `K = 70,000`, demand is 140,000 TPM; this is not a GPT-6.2 limit.

With usable model rates `T` TPM and `R` RPM, effective Language capacity
`P` field documents/minute after detection, and measured serial processing
time `s` seconds/case, sustained cases/minute cannot exceed
`min(R, T/K, P/3, 60/s)` for three fields. Drain time is at least 2,000
divided by that rate in minutes. Recompute with measured burst windows,
retries, concurrent backlog and provider limits before approval. Missing
evidence means no verified throughput. Never truncate, reroute or delay expiry.

## Delivery boundary

**Decision.** Extend the existing `code/tools/scripts/ci.py` project lists,
contract checks, image checks and dependency inventory for the new service.
The current `.github/workflows/ci.yml` delegates to these scripts but does not
provide a trusted private model evaluation path. Before T033 a separate
prerequisite PR must deliver an isolated protected VNet runner and synthetic
model environment, independent of T046, and any required publishing changes
(XIII). Run only reviewed revisions with a restricted identity; never
give ordinary PR jobs production data access. Offline doubles alone cannot
establish FR-033. Missing live results block release.
