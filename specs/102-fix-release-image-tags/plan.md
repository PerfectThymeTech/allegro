# Implementation plan: immutable release tags (#102)

**Branch**: `copilot/fix-publish-images-release-tag` | **Date**: 2026-12-15 | **Spec**: [Release tags](spec.md)

**Input**: Issue #102, both clarification rounds and [analysis pass 1 decisions](https://github.com/PerfectThymeTech/allegro/pull/196#issuecomment-7742596503).

## Summary

Keep independent builds on `main`. Both paths must prove destination absence
and apply the same redacted scan policy: every secret blocks publication,
but only HIGH or CRITICAL vulnerabilities do. For an exact release ref, promote
the published runtime and management manifests together, without building.
Hold the commit group for every run and a second version group through
preflight, writes and verification for releases. A failed preflight writes
nothing; a failed write or verification needs evidence of the registry state,
not a blind retry.

## Technical context

- **Platform:** GitHub Actions on `ubuntu-24.04`, Bash ref classification,
  Python 3.14 in the locked `code/tools` environment. Existing HTTPX,
  Docker Buildx and digest-pinned Trivy; no new dependencies.
- **State:** two public GHCR packages and the Actions job summary. No
  application data, Terraform, deployment, Azure resource or quota changes.
- **Bounds:** preserve the 30-minute build jobs. Allow five minutes for
  classification and 45 for a release, including two ten-minute scans.
  Bound registry reads and subprocesses and reserve time for reporting.
  No automatic write retries. Unrelated publications do not share a group.
- **Testing:** pytest with HTTPX mock transport, a subprocess recorder,
  captured step summaries and PyYAML workflow contracts. No live publication.

## Constitution check

| Principles | Before research and after design |
| --- | --- |
| I, IV–VIII, XVII–XVIII | Reuse the existing public GHCR exception in [Security](../../docs/security.md); no new platform, call path, service, telemetry, frontend, model or infrastructure. Repair is package publication, not Terraform administration. |
| II, XV | Keep repository-ID guards, action SHAs, pinned scanner, job-scoped package writes and no deletion. Validate refs, digest and registry answers; redact command output. Test invalid input, authorization, scan failures and anonymous verification. |
| III | Record boundaries and sequence below, update the publishing runbook with operations, failure and recovery in the implementation change, validate Markdown and render Mermaid. |
| IX, X, XII | Restore immutable tags under #102. Reproduce both defects first; run new and existing contracts in `ci.py check`. No skipped tests, release or merge on missing evidence. |
| XI, XIII, XIV | Only this feature's artifacts now. After approval, #102 specifically targets the publication workflow, not shared harness configuration. Separate reviews, CI, convergence and maintainer merge remain required. |
| XVI | One release coordinator, no external lock service or new registry client. Record alternatives below; commit with `Refs #102`. |

Post-design check: no new exception requested. The analysis and approval gates
remain separate from this design check.

## Project structure

See [research](research.md), [run state](data-model.md),
[publication contract](contracts/publication.md) and [validation guide](quickstart.md).

| Implementation target | Responsibility |
| --- | --- |
| `.github/workflows/images.yml` | Commit group, `contents: read` only for workflow and classifier. Both repository-ID-guarded publishers (independent `publish` matrix and version-locked `release`) add only `packages: write`. Share the scanner pin and policy. |
| `code/tools/scripts/verify_published_images.py` | Share one read-only absence check between `tag-free` on `main` and release preflight. Require a readable package and explicit missing manifest; never infer absence from denial or an arbitrary 404. |
| `code/tools/scripts/scan_publication.py` | One scan policy for the local build and public release digest. Evaluate unfiltered Trivy JSON in memory; return only safe categories, never raw output. |
| `code/tools/scripts/publish_release.py` | One testable Python entry point; use `verify_published_images.py` for reads and anonymous verification, Docker for scans and exact manifest copies. Keep the verifier read-only. |
| `code/tools/tests/test_verify_published_images.py` | Test commit lookup, actual ref selection, both groups, local scan policy, redaction and retained build steps. Replace only obsolete job-layout assumptions with exact per-role permissions and guards; retain path, repository ID, pin, no-delete and unrelated checks. |
| `code/tools/tests/test_publish_release.py` | Exercise both destinations and synthetic scan results against a fake registry and Docker recorder; assert write history, ordering, redaction, summary and exit status. |
| `docs/runbooks/image-publishing.md` | Replace automatic bootstrap of unreadable packages with separate maintainer setup. Document both gates, displacement and partial recovery; preserve int copy, rollback and retention guidance. |

## Boundaries and sequence

```mermaid
sequenceDiagram
    participant A as Actions (commit group)
    participant M as Main matrix
    participant R as Release job (version group)
    participant G as GHCR
    participant S as Pinned Trivy
    A->>A: Classify full ref without registry access
    alt Commit publication
        A->>M: Runtime and management independently
        M->>G: Prove package access and commit tag absence
        alt Existing tag or inconclusive lookup
            M-->>A: Stop this image before build
        else Confirmed absent
            M->>S: Scan local build under shared policy
            S-->>M: Redacted result
            opt Scan passed
                M->>G: Push commit tag and verify anonymously
            end
        end
    else Release
        A->>R: Acquire version group
        R->>G: Read both sources and check both destinations
        R->>S: Scan both eligible digests under shared policy
        S-->>R: Redacted results
        alt Blocked or inconclusive
            R-->>A: Report blockers without writing
        else Both ready
            loop Runtime then management until failure
                R->>G: Copy digest to version only
                R->>G: Verify public pull and both digests
            end
            R-->>A: Report each write and verification
        end
    end
```

Keep every registry operation inside the corresponding groups. For a release,
use the existing checkout and uv pins, disable persisted checkout credentials
and use the job token only for GHCR. Do not forward it to the scanner or
anonymous checks. Limit the coordinator to fixed package names and pass
validated arguments without shell interpolation. Treat even a successful
copy as unverified until the public digest checks pass.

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
