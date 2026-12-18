# Implementation plan: immutable release tags (#102)

**Branch**: `copilot/fix-publish-images-release-tag` | **Revised**: 2026-12-17 | **Spec**: [Release tags](spec.md)

**Input**: Issue #102, [earlier decisions](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7742596503),
[four round-12 decisions](spec.md#session-2026-12-17) and the [round-13 access and cutover decisions](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7799683748). **Enhanced, design only.**
This revision supersedes the assumption that run-local evidence is enough.
Keep the review threads open. Treat affected releases, retries, repairs and
other registry writes as prohibited; this plan does not enforce a hold.
No code, workflow, access, registry, infrastructure or activation
authorization follows from this plan.

## Proposed independent increment

**Decision requested:** accept only the [O1–O3 boundary](spec.md#offline-increment-boundary)
for a separate release-tooling sub-issue of [#102](https://github.com/PerfectThymeTech/allegro/issues/102).
Keep #196 blocked. After a human endorses this boundary, cite that exact
parent revision and decision in the child's own issue, branch from current
`main` (not this PR), PR and ledger. No cherry-pick of publisher changes.
Run the child's clarification, analysis and explicit design/task approval
before coding. Acceptance of the split is not approval of T038 or of code.

**Child track: Standard**, conditional on the [caller audit](research.md#inactive-boundary).
This is a new executable example, not a Compact bug fix. In one pytest
module under `code/tools/tests`, compare two synthetic attempt histories
with explicit expected events. No change to a real trust boundary, data,
infrastructure or write path; no new dependency, service, live cost or
job. Keep the finite cases inside the existing tools test budget. No
Enhanced review is deferred. Stop and reassess as Enhanced if isolation,
cost or reversibility is uncertain. No exception is requested for #196.

```mermaid
flowchart LR
    P[Existing pytest discovery] --> A[In-memory attempt A]
    A --> B[Replay B against retained claims]
    B --> C[Assert simulated dispatch counts]
    C --> D[Discard all state]
```

**Independent value:** catch a model that trusts a 404, keys versions by
commit or admits half a pair. This is not evidence for a real writer.
Use only test-local data and helpers, no imports from or by production
code, no settings or activation hook. Delete the module to undo it; no
state migration. The [proof matrix](quickstart.md#offline-child-only)
is required on the child's exact revision. No application, Azure, call
target, interface or runbook changes apply; document test use in the
child's quickstart. No parent implementation prerequisite for the replay.

**Merge is a different decision.** `main` pushes even for test-only diffs
can invoke publication. Before merging the child or a revert, CI and release
owners must independently demonstrate the FR-019 hold, including the actual
merge trigger, with no unapproved publication or live effects. Do not rely
on a path convention, a failed job or a new switch. Missing evidence blocks
merge, not preparation on an isolated branch after child approval. Require
all existing checks, scans, independent code and spec reviews, convergence,
`SDD gates` and human merge. No route from the replay to activation.

**Remaining owner:** release engineering coordinates any later activation
under #102. All four domain reviews below, protected transfer, platform
qualification, T038–T048 and separate human authorization remain required.
Any operational reuse needs a newly reviewed scope, not an import from tests.

## Parent summary

Keep independent builds on `main`. Both paths must prove destination absence
and apply the same redacted scan policy: every secret blocks publication,
but only HIGH or CRITICAL vulnerabilities do. For an exact release ref, promote
the published runtime and management manifests together, without building.
Hold the commit group for every run and a second version group through
preflight, writes and verification for releases. A failed preflight writes
nothing; a failed write or verification needs evidence of the registry state,
not a blind retry. The four changes work together: a durable claim covers
the interval before dispatch through settlement, group cleanup stops local
writers, content verification distinguishes a write from a usable image,
and a real isolated round trip tests the tools used to produce that image.

## Technical context

- **Platform:** GitHub Actions on `ubuntu-24.04`, Bash ref classification,
  Python 3.14 in the locked `code/tools` environment. Existing HTTPX,
  Docker Buildx and digest-pinned Trivy. Reuse Python's bounded streaming
  facilities and the existing process and HTTP tooling.
- **State:** two public GHCR packages, filtered provenance and summaries,
  plus a proposed private Azure Table Storage write journal. No application,
  customer or media data. Storage, identity and activation are separate
  platform work, not part of this design-only change.
- **Bounds:** preserve the 30-minute build jobs. Allow five minutes for
  classification and 45 for a release, including two ten-minute scans.
  Bound registry reads and subprocesses and reserve time for reporting.
  No automatic write retries. Unrelated publications do not share a group.
- **Testing:** pytest with HTTPX mock transport, a subprocess recorder,
  captured step summaries and PyYAML workflow contracts. In addition, require
  the existing Linux smoke job to prove both actual exports in a disposable
  loopback registry. No real publication as a test.

## Constitution check

| Principles | Before research and after design |
| --- | --- |
| I, IV–VIII, XVII–XVIII | Retain the public GHCR exception in [Security](../../docs/security.md). Delivery metadata only; no call path, frontend, new application service, model or agent behavior. Azure platform owner must separately review provision, quotas, cost and recovery. |
| II, XV | Keep repository-ID guards, action SHAs, pinned scanner, job-scoped package writes and no deletion. Validate refs, digest and registry answers; redact command output. Test invalid input, authorization, scan failures and anonymous verification. OIDC and journal access remain disabled until the protected hold is proven and separately approved. |
| III | Record boundaries and sequence below, update the publishing runbook with operations, failure and recovery in the implementation change, validate Markdown and render Mermaid. |
| IX, X, XII | Restore immutable tags under #102. Reproduce both defects first; run new and existing contracts in `ci.py check`. No skipped tests, release or merge on missing evidence. |
| XI, XIII, XIV | Implementation, convergence and approval reopened. Only feature artifacts now. Infrastructure and any new shared YAML each require dedicated work. No automated merge, activation, clearance or review disposition. |
| XVI | Use a conditional insert, not a new lock service or scheduler. Summaries and registry checks cannot fence an in-flight write after runner loss. See [research](research.md). |

**Pre/post design gate:** the [constitution](../../.specify/memory/constitution.md)
requires independent release/registry, CI, security/identity and Azure platform
owner review of this revision before renewed implementation approval. All four
reviews remain outstanding; record each reviewer, decision and evidence before
approval. Privilege, resource and cost decisions are not inherited. No
parent implementation while any review or gate is open. Under Constitution
5.0.0 X/XIII the active workflow and manual routes also rule out treating
the current branch as a disabled increment. These are blocking gaps both
before and after this design review.

## Project structure

See [research](research.md), [run state](data-model.md),
[publication contract](contracts/publication.md) and [validation guide](quickstart.md).

| Implementation target | Responsibility |
| --- | --- |
| `.github/workflows/images.yml` | The existing shared workflow diff must move to a dedicated CI-owner PR only after FR-019's protected hold is established and proved. Future trusted publisher jobs may receive `contents: read`, `packages: write` and `id-token: write` only behind that hold and activation; classifier, PR and smoke jobs stay unprivileged. |
| `code/tools/scripts/verify_published_images.py` | Share one read-only absence check between `tag-free` on `main` and release preflight. Require a readable package and explicit missing manifest; never infer absence from denial or an arbitrary 404. |
| `code/tools/scripts/scan_publication.py` | One scan policy for the local build and public release digest. Evaluate unfiltered Trivy JSON in memory; return only safe categories, never raw output. |
| `code/tools/scripts/publish_release.py` | One testable Python entry point; use `verify_published_images.py` for reads and anonymous verification, Docker for scans and exact manifest copies. Keep the verifier read-only. |
| `code/tools/scripts/copy_process.py`, `code/tools/tests/test_copy_process.py` | Bound cleanup for a signalled leader, retain ownership until shutdown is proven, and never infer remote absence from local exit. |
| Proposed `code/tools/scripts/publication_state.py` and matching tools tests | One narrow journal adapter shared by commit, pair and repair writers, with a fake for offline replay. Do not let anonymous verification write state. |
| `code/tools/scripts/test_images.py`, `commit_provenance.py`, `code/tools/tests/publication_fixtures.py` | Real Linux export and local promotion; offline valid and matching-hash invalid images. Preserve actual smoke and audit jobs. |
| `code/tools/tests/test_verify_published_images.py` | Test commit lookup, actual ref selection, both groups, local scan policy, redaction and retained build steps. The separately owned CI PR must prove exact permissions and fail-closed hold behavior for both writers, including old refs, historical reruns, missing/invalid activation and manual copies; retain path, repository ID, pin, no-delete and unrelated checks. |
| `code/tools/tests/test_publish_release.py` | Exercise both destinations and synthetic scan results against a fake registry and Docker recorder; assert write history, ordering, redaction, summary and exit status. |
| `docs/runbooks/image-publishing.md` | Replace automatic bootstrap of unreadable packages with separate maintainer setup. Document both gates, displacement and partial recovery; preserve int copy, rollback and retention guidance. |

## Round 12 design and ownership

| Decision | Owner and proposed change | Failure and proof |
| --- | --- | --- |
| Signal termination (FR-014) | Release tooling owner: distinguish POSIX signal death from an ordinary positive exit. Retain the owned session identity before reaping the leader; stop and wait for the remaining group within the existing cleanup slice. Never signal an unverified/reused group. | A surviving child, shutdown failure or expired budget leaves an unresolved claim. No readback before confirmed stop. After stop only a matching validated digest settles a signal or timeout. Test a real local launcher/child, late marker and 404. |
| Content (FR-015) | Image owner: extend the shared anonymous verifier, not a second Docker pull. Validate configuration first, then stream descriptor bytes and decode each layer against its corresponding DiffID under one clock. | [Verification contract](contracts/publication.md#content-proof) defines limits and malformed inputs. Reuse in historical verification without allowing new indexes. |
| Integration (FR-016) | CI owner: extend `test_images.py` invoked by the existing 30-minute Linux `images` job. Both contexts use the publication build flags, labels, filtered evidence and promotion operation. No additional lane. | [Smoke proof](quickstart.md#isolated-linux-round-trip) must pass before merge; synthetic outputs cannot replace it. If the time budget fails, stop and return measurements to the owner. |
| Durable hold (FR-017–018) | Release engineering owns recovery. Azure platform owns journal storage and restore. Security reviews identity separation and audit. | [Journal contract](contracts/publication.md#destination-journal) and [state transitions](data-model.md) are mandatory for normal, manual and repair writers. Recovery never depends on an expiring run artifact. |

## Round 13 access and cutover

| Decision | Owner and approved design direction | Required evidence |
| --- | --- | --- |
| Journal ownership and access (FR-010, SC-004, FR-017–018) | Azure platform owns journal storage and restore; release engineering owns recovery; security reviews short-lived, table-scoped federation for trusted publisher jobs. | Publishers may read and insert claims and read decisions only; they cannot clear or mutate uncertainty. An independently authenticated maintainer may append an audited decision only with independent registry-owner evidence. PR, classifier and smoke identities remain unprivileged. Verify allowed and denied operations in role tests. |
| Protected hold and legacy cutover (FR-009–010, FR-019) | CI and release owners establish and prove the repository/package hold for both writers before transferring existing workflow changes to a dedicated CI-owner PR. Until then interim recovery is read-only. | Evidence must show old refs, historical reruns, missing or invalid activation and direct manual copies cannot bypass the hold. A later missing-only repair requires audited clearance, fresh checks and a new exclusive claim. The hold is not currently proven or enforced by this feature design. |

### Storage and access proposal

Use one dedicated Azure storage account with two small tables for create-only
claims and separately controlled decisions. No application or Terraform-state
account, queue, daemon, timer or distributed lease. Access the primary endpoint
only. Use table-scoped read and add permissions, never replace, upsert, delete,
key access or role management. Azure platform owns storage and restore.
Trusted publishers may read/insert claims and read decisions, never clear their
own uncertainty. Only a separately authenticated release maintainer can
append a clearance, with independent registry-owner evidence. Platform
operators administer the account but do not routinely hold data roles.

**Identity is design direction, not a grant.** Use short-lived, table-scoped
federation for trusted publishing jobs only, after security review and the
protected hold. Restrict the exact workflow identity and approved source
revisions; PR/fork, classifier, smoke and unreviewed refs receive no OIDC
permission. An environment name alone is not a trust boundary. Do not use
long-lived secrets or silently weaken FR-010. A denied or invalid activation
setting fails closed.

### Failure, cost and delivery boundaries

- **Fail closed:** a lost worker, state denial, malformed/partial read, uncertain
  insert or conflicting evidence leaves the tag blocked. Never retry a registry
  write. A confirmed first write plus any second failure stays partial.
  Logs contain only validated image/tag, run, attempt, digest, phase,
  decision reference and fixed outcome. Alert release engineering on any
  unresolved claim, store outage or cleanup failure. No raw HTTP, credentials,
  configuration, paths from archives, decompressed data or scanner findings.
- **Budget:** retain 30-minute commit, 45-minute release (43 minutes work,
  two reserved), five-minute verification and 30-second reconciliation
  ceilings. Journal calls use at most five seconds apiece within the remaining
  work deadline, without automatic retries. A failed journal call cannot
  consume the reporting reserve. Existing limits always take precedence.
- **Cost:** per destination, normal operation needs bounded reads and one
  small claim insert, not polling. Budget at most 8 KiB per claim and
  decision each, no automatic expiry; 10,000 attempts with one decision
  each mean at most 156.25 MiB payload before replication, backups and logs.
  Include retained storage, transactions, audit export, network and additional
  Linux runner minutes in platform review. No region, spend or quota approved.
- **Delivery:** first, CI and release owners establish and prove the protected
  hold covering both current workflows, legacy refs/reruns and direct manual
  copies. Only after that proof may the existing workflow diff transfer to a
  dedicated CI-owner issue/PR/ledger. Separately owned platform work covers
  Terraform storage, restore, identity and audit. Each PR cites this design,
  proves safe defaults and obtains its own approval. No new lane or duplicated
  exporter. No shared YAML or permission changes in this revision. Missing,
  invalid or absent activation settings deny every write; there is no legacy
  fallback. Until separately activated, all recovery remains read-only.
- **Cutover and rollback:** before enabling, inventory and quiesce older
  publishers, old refs, historical reruns, manual repair owners and direct
  copies. Prove missing/invalid activation denies writes. Seed taken and
  uncertain destinations from prior evidence; freeze coverage gaps. Test
  restore with denied writes, ledger integrity and late settlement before
  granting activation for this repository. On incident disable writers,
  preserve the journal and evidence, investigate and reconcile. Never roll
  back to an unguarded writer, delete a claim or move a tag. Re-enable only
  with separate human approval. Terraform plan, apply, live qualification,
  activation and production release are distinct decisions.

### Independent reviews and current status

All reviews below are required before renewed implementation approval and
remain pending; no reviewer decision is inferred from this plan.

| Independent owner | Review scope | Status |
| --- | --- | --- |
| Release engineering / registry owner | GHCR immutability, journal ownership, recovery and registry evidence | Pending |
| CI owner | Protected hold, legacy writer cutover, workflow job permissions and historical reruns | Pending |
| Security / identity owner | OIDC trust conditions, table-scoped role separation, audit and denied-operation tests | Pending |
| Azure platform owner | Journal availability, restore, quotas, cost and platform operations | Pending |

## Boundaries and sequence

```mermaid
sequenceDiagram
    participant A as Actions (commit group)
    participant M as Main matrix
    participant R as Release job (version group)
    participant J as Durable destination journal
    participant G as GHCR
    participant S as Pinned Trivy
    A->>A: Classify full ref without registry access
    alt Commit publication
        A->>M: Runtime and management independently
        M->>J: Require unheld commit destination
        M->>G: Prove package access and commit tag absence
        alt Existing tag or inconclusive lookup
            M-->>A: Stop this image before build
        else Confirmed absent
            M->>S: Scan local build under shared policy
            S-->>M: Redacted result
            opt Scan passed and budget remains
                M->>J: Claim exact commit destination before dispatch
                opt Claim acknowledged
                    M->>G: Push once and verify image content
                end
            end
        end
    else Release
        A->>R: Acquire version group
        R->>J: Check both destinations including earlier runs
        R->>G: Read both sources and check both destinations
        R->>S: Scan both eligible digests under shared policy
        S-->>R: Redacted results
        alt Blocked or inconclusive
            R-->>A: Report blockers without writing
        else Both eligible
            R->>J: Reserve both exact version destinations
            opt Both claims acknowledged
                loop Runtime then management until failure
                    R->>G: Copy digest to version only
                    R->>G: Verify config, layers and both tags
                end
            end
            R-->>A: Report both outcomes and retain unresolved claims
        end
    end
```

Keep every registry operation inside the corresponding groups. For a release,
use the existing checkout and uv pins, disable persisted checkout credentials
and use the job token only for GHCR. Do not forward it to the scanner or
anonymous checks. Limit the coordinator to fixed package names and pass
validated arguments without shell interpolation. Treat even a successful
copy as unverified until the public content and digest checks pass.

## Trade-offs

An unreadable package is not a safe bootstrap signal. Keep first-time setup
outside ordinary publishing rather than grant wider permissions or bypass
checks. A single severity filter hides lower-severity secrets; separate
scan commands would double the scan budget. Evaluate both categories from
one private report per image instead.

A single global group would delay unrelated commits; a single composite key
would miss collisions. Separate release matrix jobs could publish half a
blocked pair. Rebuilding or pushing a local retag risks digest drift. A
duplicate-tolerant rerun would contradict the release policy, so repair
is a distinct, documented maintainer action. The registry cannot atomically
commit both tags. No lock protects against unrelated external writers or
historical workflow revisions; document the cutover to the new workflow.

Do not infer settlement from a second 404 or a delay. Expiring artifacts
and runner-local files lose the hold; an independent lock service adds
operations without settling registry writes. A self-hosted managed-identity
runner avoids a token-permission change but creates a privileged execution
fleet and isolation burden. A separate CI job duplicates setup and cost.
An unrestricted decompressor or extracting layers to disk breaks the
existing limits. See [research](research.md) for feasibility and alternatives.
