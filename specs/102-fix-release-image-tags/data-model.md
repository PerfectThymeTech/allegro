# Publication state

Only GHCR tags persist as publication state. The job holds the following
values in memory and writes non-sensitive evidence to the job summary.

| Entity | Fields and invariants |
| --- | --- |
| Run | Full event ref and 40 lowercase hex commit; `commit` or `release` mode. A release has exactly one `v[0-9]+\.[0-9]+\.[0-9]+` version. Group keys use the same commit and version as the tags. |
| Image | Exactly one `runtime` and one `management` under `ghcr.io/perfectthymetech/allegro/`. Each has its own `sha-<commit>` and, for release, the same version text in its own repository. |
| Release candidate | Image, source tag, source digest (`sha256:` and 64 lowercase hex digits), destination tag, destination lookup result, scan result and blocking reasons. Freeze each digest at preflight. Never substitute the other image's digest. |
| Pair | Two candidates for the same run. Ready only if both sources are resolved, both versions absent and both scans clean. An unknown value never counts as a pass. |
| Outcome per image | Expected digest, write status (`not attempted`, `absent`, `written`, `unknown`), verification status and observed digest when available. A matching digest alone does not establish anonymous pullability. |

## Transitions

1. Waiting → admitted under commit group → classified. A displaced waiter
   exits without touching tags. Commit mode runs each build independently.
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
