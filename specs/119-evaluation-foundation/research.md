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
133.3 MiB of text (2,000 × 69,888 bytes). Cosmos
[limits](https://learn.microsoft.com/en-us/azure/cosmos-db/concepts-limits)
include 2 MB per item/request, 100 operations per batch and 20 GB per logical
partition. A [transactional batch](https://learn.microsoft.com/en-us/azure/cosmos-db/transactional-batch)
only covers one partition in one container. Use that boundary for publication
and audit intent; never claim Blob participates. See [data model](data-model.md).

**Decision.** Put *all* erasable case text (including name and expected result)
and audio in private Blob objects, even when initially synthetic. Keep structured
metadata and references in Cosmos. Otherwise deletion could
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
on failure. Prove removal by day 90 and safe recovery using seeded
synthetic records, never an exception allowing real ingestion.

## Scope and downstream handoff

**Decision (2026-12-16).** [The maintainer](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7788079656)
separated the data foundation from model-assisted processing. Reject a
default-off switch or inert image: the former permits use with configuration
alone and the latter still builds and ships a provider path. Preserve history
in Git rather than leaving a runnable copy. Reject deferring all of US5 or
the application deployment: neither deletion nor serving eligible private
audio needs an AI provider.

| Baseline at [c9164011](https://github.com/PerfectThymeTech/allegro/tree/c9164011956250c31f67825916481eeb94354298/specs/119-evaluation-foundation) | #119 after renewed approval | [#252](https://github.com/PerfectThymeTech/allegro/issues/252) only |
| --- | --- | --- |
| T028 / T031, original FR-031 | Remove the model fixture suite, transformer, provider bindings and generated fields. Keep hostile-input and byte-limit coverage. | Reassess fixtures, pinned generator, independent per-field checks, languages, output limits and failure handling. |
| T032 / FR-017 | Keep restartable expiry and independent scheduled purge including drafts, copies and orphan cleanup. | Separate fenced enrichment scheduling; no lease can extend deletion. |
| T049 / T033, original FR-033 and SC-014 | Replace the inert target and its CI wiring with application-only build, scan and smoke coverage. No live prerequisite. | Reassess target packaging. T033 was never passed. Require independent source/digest review and real private synthetic qualification; no mocks or smoke substitution. |
| T043–T048 / FR-023 | Only service, application identity, private storage, purge, access, audit, operational evidence and documentation. | AI grants, configuration, capacity, private connectivity, protected workflow and verified live evidence. No access to app data from qualification. |

The [original research and sizing](https://github.com/PerfectThymeTech/allegro/blob/c9164011956250c31f67825916481eeb94354298/specs/119-evaluation-foundation/research.md)
and [qualification protocol](https://github.com/PerfectThymeTech/allegro/blob/c9164011956250c31f67825916481eeb94354298/specs/119-evaluation-foundation/quickstart.md#protected-verification)
remain historical inputs, not validated capacity or delivery evidence.
#119 and #192 can proceed independently. #252 requires both, the reviewed
#193 delivery path and applicable #250/#251 controls. It owns provider and
jurisdictional review, live privacy and fidelity criteria, recovery evidence
and separate authorization before any real-data use. No credentials,
provider outputs, permissions or results flow back into #119.

## Inactivity and purge evidence

Baseline `260bc5e7`, compared with main `04be7209`. These are local
observations, not assertions about a deployed environment.

| Observation | Consequence for the proposed design |
| --- | --- |
| `int.tfvars.json` includes `evaluation` without a digest. `app_environment/evaluation.tf` creates storage when the object exists. `storage_before_image_publication` expects an endpoint. `evaluation-storage/main.tf` enables the lifecycle rule. | `bind_management=false` and a missing image do not mean off. Remove the checked-in block and gate the entire graph. |
| `modules/data-store/main.tf` includes three evaluation containers and two role definitions even with no principals. Its tests currently expect eight containers. | Gate definitions and storage as well as assignments. Compare the five existing keys, TTLs and addresses; do not recreate the shared account. |
| `retention.py` calls `protect` and commits modified chunks. `store.py` shares `records` between chunks and version bodies, and `recover()` ignores the boolean result of `_sweep`. | Denial of tagging or conditional replacement is intentional evidence of the current gap. Wider replacement, application-only filters and treating the audit event as success are rejected. Require isolated metadata, fault propagation and verification. |
| Management reads optional settings, `Initialize-Identity.ps1` has an explicit evaluation phase and the normal image workflow targets runtime and management only. | Gate settings, secret names, fingerprint, directory operations and shipped client behavior independently of Terraform. No evaluation image publication is implied. |

**Feasibility limits.** A Cosmos container is an authorization boundary;
an item name or ETag is not. The proposed storage boundary must separately
prove tag scope, tag-value restrictions and the ability to verify removal
without granting payload access. A mock can reject forbidden combinations
but cannot certify Azure enforcement. Any unproven combination remains
unavailable, not a reason to broaden access. No in-place migration,
deployment inventory, active policy change or existing deletion duty is
included in the proposed deferral. See [#273](https://github.com/PerfectThymeTech/allegro/issues/273).
