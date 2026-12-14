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
real objects. Never count hiding an object as deleting it. An outage spanning the
deadline remains a compliance risk; the safety margin and handling of such
outages need agreement before approval. No real data until demonstrated.

## One regional transformation, no conversation

**Decision.** Propose a dedicated regional Standard `gpt-5.1` deployment
(`2025-11-13`) in Sweden Central for `int`, plus Azure AI Language text PII and
service-local deterministic checks. No reuse of `int`'s DataZoneStandard text or
GlobalStandard realtime deployments: neither restricts processing to that region,
and evaluation must not consume runtime allocations. No judge deployment.

- The Microsoft [Standard/Regional catalogue](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability)
  lists this model in Sweden Central. The [retirement schedule](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirement-schedule)
  lists 2027-07-13; require a reviewed re-evaluation before replacement, not an
  automatic upgrade. Reject deprecated alternatives such as `gpt-4.1-mini` for
  new environments.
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

**Evidence needed before approval (FR-023).** No subscription session was
available (`az account show` required sign-in). The catalogue does not prove
[free quota](https://learn.microsoft.com/en-us/azure/foundry-classic/openai/how-to/quota).
For each target, the platform owner must record date, region, deployable model
version/SKU, context and output bounds, available TPM/RPM, Language feature and
request limits, private endpoint and managed identity support. Use Foundry
quota and regional usage plus a private synthetic probe on reviewed resources.
Budget initially one transformation/minute, ≤80,000 input and 2,048 output
tokens/request, ≥83,000 TPM and ≥1 RPM, plus language detection and independent
checks for all three fields. Verify actual estimator, burst limits and worst-case
turn encoding; never silently truncate. At this rate a full 2,000-case change
takes at least 33 h 20 min to drain. No cross-region fallback or inferred quota.

## Delivery boundary

**Decision.** Extend the existing `code/tools/scripts/ci.py` project lists,
contract checks, image checks and dependency inventory for the new service.
The current `.github/workflows/ci.yml` delegates to these scripts but does not
provide a trusted private model evaluation path. A dedicated shared-assets PR
must provide that path and any required image publishing changes (XIII). Run
only reviewed changes with a restricted identity and synthetic fixtures; never
give ordinary PR jobs production data access. Offline doubles alone cannot
establish FR-033. Missing live results block release.
