# Publication state

Only GHCR tags persist as publication state. The job holds the following
values in memory and writes non-sensitive evidence to the job summary.

| Entity | Fields and invariants |
| --- | --- |
| Run | `ref` is the full event ref, `commit` is 40 lowercase hex digits, `mode` is `commit` or `release`. A release has exactly one `version` matching `v[0-9]+\.[0-9]+\.[0-9]+`. Group keys use the same commit and version as the tags. |
| Image | `name` is `runtime` or `management`, `repository` is `ghcr.io/perfectthymetech/allegro/` plus that name. |
| Candidate | One `image`, `source` tag `sha-<commit>`, `digest` (`sha256:` and 64 lowercase hex digits), `destination` tag equal to the run version, `lookup` result, `scan` result and `blockers`. Freeze each digest at preflight. Never substitute the other image's digest. |
| Pair | `candidates` contains both images exactly once for the same run. `ready` only if both sources are resolved, both versions absent and both scans clean. An unknown value never counts as a pass. |
| Outcome | Per image: `expected` digest, `write` status (`not attempted`, `absent`, `written`, `unknown`), `verified` status and `observed` digest when available. A matching digest alone does not establish anonymous pullability. |

## Transitions

Both modes use the [same checks](contracts/publication.md#shared-publication-checks).
Only a conclusive absence counts as free. For a release, `Candidate.lookup`
distinguishes absent, present and inconclusive. `Candidate.scan` distinguishes
clean, blocked, incomplete and not run. Store only safe categories in
`Candidate.blockers`, never matched values or raw reports.

1. Waiting → admitted under commit group → classified. A displaced waiter
   exits without touching tags. Each commit job independently requires
   absence before building and a clean local scan before pushing.
2. Release mode → admitted under version group → resolving → scanning →
   ready or blocked. Blocked is terminal, with zero writes. Store both
   expected digests before leaving ready.
3. Ready → writing → verifying for each image. Verified means anonymous
   access and `observed version = current commit digest = preflight digest`.
   Only two verified outcomes constitute success.
4. On error stop writing, reconcile attempted writes by reading the registry
   and record both outcomes. A timeout may leave state unknown, not absent.
   A known write followed by any failure is partial, even if both tags exist.
   No transition from failure back to writing in this run.
5. A new release starts from fresh reads. An existing version blocks it.
   [Repair](contracts/publication.md#partial-publication) uses the failed
   run's evidence, not the current target of a moved Git tag.
