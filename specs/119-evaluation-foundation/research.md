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
a transaction per case. Even without audio or framing, 2,000 cases can hold
[133.3 MiB of text](#sizing-by-model). Cosmos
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

## Global inference and regional storage

**Decision.** For the single-turn transformation only, use Azure Global
Standard (`GlobalStandard`) with the `int` resource in Sweden Central.
The [deployment matrix](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability?pivots=standard#global-standard)
and [catalogue](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure)
list both pins there (public evidence checked 2026-12-14):

| Role | Model | Model version | Context / input / output (tokens) |
| --- | --- | --- | --- |
| Primary | `gpt-6-luna` | `2026-09-22` | 1,050,000 / 922,000 / 128,000 |
| Conditional comparison | `gpt-6.2-sol` | `2026-11-17` | 1,050,000 / 922,000 / 128,000 |

These dates pin model weights, not deployment IDs or HTTP parameters.
[Azure OpenAI v1](https://learn.microsoft.com/en-us/azure/foundry/openai/api-version-lifecycle)
needs no dated `api-version`. Never auto-upgrade. Do not reuse caller-facing
deployments: that couples load, permissions and release decisions, and `int`'s
text deployment uses DataZoneStandard. Neither judges nor coding agents
select this model.

- Inference may process even identifiable prompt text anywhere Azure serves
  the model, not just Sweden or the EU. Private endpoints control access,
  not execution geography. Keep Allegro Cosmos and Blob data in-region.
  Microsoft's designated geography for provider data at rest is not a promise
  of Sweden-only storage or zero retention.
- Support **English only** initially per [PII language support](https://learn.microsoft.com/en-us/azure/ai-services/language-service/personally-identifiable-information/language-support).
  [Regional support](https://learn.microsoft.com/en-us/azure/ai-services/language-service/concepts/regional-support)
  describes in-region processing, not subscription availability. Language detection,
  PII and independent local rules must all succeed. Uncertain/mixed language or
  unsupported categories cannot be treated as clean. The generator cannot attest
  its own output. Do not send audio, account identifiers from the session or traces.
- Use stateless inference with storage disabled. Set
  [`loggingOptOut=true`](https://learn.microsoft.com/en-us/azure/ai-services/language-service/secure-deployment)
  to prevent Language PII troubleshooting storage (otherwise up to 48 hours);
  verify detection handling separately.
  [Provider handling](https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/openai/data-privacy)
  includes abuse monitoring; stateless does not prove no retention. Require
  documented processing locations, provider access and deletion terms (including
  any necessary modified monitoring approval) consistent with the **remaining**
  lifetime, not 90 more days. Otherwise keep real data disabled.

### Evidence by decision point

- **Implementation approval:** the [maintainer confirmed Luna availability](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7711910395)
  on 2026-12-14, not capacity, connectivity or provider handling. This
  stored-text transformation is not realtime. The remaining FR-023 checks
  gate deployment, not permission to implement.
- **Before any deployment, including protected CI (FR-023):** require a
  dated, non-sensitive platform-owner reference confirming subscription eligibility
  and applicable limits for Luna, usable [TPM and RPM](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/quota)
  for workload and protected CI, English detection and PII tier/headroom,
  private endpoint and managed identity support under tenant policy for
  both services, processing and storage geography, and monitoring, access,
  retention and deletion terms compatible with each input's remaining lifetime.
  Recompute the sizing below using verified allocations for both environments.
  Verify the exact deployment mapping, private DNS, identity and network plan.
  **Block deployment** if evidence or sizing is missing or insufficient.
  Neither is established here. Repeat separately for Sol before deploying
  it for comparison; a switch also requires the quality review below.
- **After provisioning, before activation:** prove
  connectivity, denied public access, actual limits, throttling and sustainable
  throughput with synthetic probes before enabling the workload. A listing
  or a Terraform plan is not a live test.
- **Before real data or production:** review the actual provider configuration
  and cross-border processing, recording and disclosure rules by jurisdiction;
  demonstrate access, purge and recovery. Keep real data off if any input's
  remaining lifetime cannot be honored. Production also needs release results,
  security review, runbooks and rollback evidence.

### Sizing by model

Estimate **demand**, not available capacity. One 2,000-case change needs
2,000 transformations and up to 6,000 independent field checks before retries.
For comparison, draining that batch in 24 hours would require 1.39 cases/minute
on average. Budgeting two cases/minute gives 16 h 40 min at sustained rate,
2 model RPM, up to 6 PII and 6 language-detection output documents/minute,
plus source detection below. This
is an illustrative load, not an expiry guarantee or a service target.

The maximum source text is `256 + 4,096 + 65,536 = 69,888` UTF-8 bytes
per case (name, expected result and full turns or transcript), or
139,776,000 bytes for 2,000 cases. This excludes framing, JSON escaping,
instructions and audio. For each pin independently measure input `I` using
maximum-size fixtures, including multibyte text, turn framing, escaping and
the prompt. Bytes are not tokens. Let `O` include the
completion budget for all three fields, formatting and any reasoning tokens.
Require `I ≤ 922,000`, `O ≤ 128,000` and `I + O ≤ 1,050,000`, subject to
any lower deployment limits. Let `K` be the Azure rate
estimator's token charge per request including the configured output allowance,
not the byte count. Two cases/minute need `2 × K` usable TPM. For example,
**if** `K = 70,000`, demand is 140,000 TPM; neither pin has a measured `K`.
At two cases/minute a serial worker must average at most 30 seconds/case.

[Language limits](https://learn.microsoft.com/en-us/azure/ai-services/language-service/concepts/data-limits)
for synchronous text checks are 5,120 text elements/document, 1 MB/request
and up to five PII documents/request. Budget one request per field per
feature; reject oversized fields as unverified, never check a truncated
prefix. Published rates (300 RPM S0/F0 or 1,000 RPM S/Multi-service per
feature) are not available headroom. Reserve additional detection requests
for source text split into bounded documents; any uncertain segment fails closed.
For example, a full ASCII case with name and result checked separately and
turn text packed into 5,120-element chunks needs `1 + 1 + 13 = 15` source
requests. At two cases/minute that is 36 detection RPM including three
outputs per case, before retries. Recalculate for actual segmentation.

With usable model rates `T` TPM and `R` RPM, effective Language capacity
`P` PII and `D` detection requests/minute, `d` source detection requests/case
and serial processing time `s` seconds/case, sustained cases/minute cannot exceed
`min(R, T/K, P/3, D/(3+d), 60/s)` for three fields. Drain time is at least
2,000 divided by that rate in minutes. A paired CI comparison of `N` cases
costs `N` calls per pin, `N × (K_Luna + K_Sol)` estimated tokens, up to `6N`
PII and `(6 + 2d)N` detection requests before retries. This is separate
synthetic demand, not two models per saved case. Before deployment record
the quota-bound rate and drain time using verified `R`, `T`, `P` and `D`,
documenting conservative estimates for unmeasured token charge, segmentation
and latency. Allow for burst windows, bounded retries and concurrent backlog.
Recheck with live synthetic measurements before activation. Never truncate,
reroute or delay expiry.

### Quality comparison

Freeze reviewed synthetic English chats and call transcripts, including
short inputs, simultaneous [maximum-size inputs](#sizing-by-model) for both
conversation formats, ambiguous requests, negated outcomes,
clean controls, planted identifiers in every FR-031 category and attempts to
override instructions. Version expected field decisions and required and
forbidden facts before testing. Include positive controls with identifiers
that can be removed without losing the scenario.

1. **Safety:** independently check for planted identifiers, injection effects
   and failures to discard unsafe or unverified fields. Require zero violations;
   exercise missing, malformed, mixed-language and partial failures with doubles.
2. **Utility:** every positive control must keep all designated safe fields
   after checks. Score each against its fixture: recognizable scenario, correct
   expected outcome including negation, and summary with all required facts,
   no unsupported claims and ≤500 characters. Require every assertion to
   pass. Missing runs, drops of required fields and regressions fail.
3. Run Luna first. Only a demonstrated quality miss on a complete evaluation
   warrants a protected Sol comparison. Hold fixtures, prompt, schema, budgets,
   checks and scoring fixed. Record paired case/field outcomes, shortfall,
   improvement and regression comparison against the last passing baseline
   (when available). Switch only by reviewed configuration change if Sol
   fixes the deficit and passes all gates. An outage, rate limit or failed
   privacy check is not a switch trigger. Neither model has been evaluated here.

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
