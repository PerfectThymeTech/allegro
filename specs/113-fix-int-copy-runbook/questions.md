---
feature: 113-fix-int-copy-runbook
gate: implement
round: 3
status: open
---

# Workstation verification: issue #113

## Q1: Maintainer confirmation for T014

**Question:** For SC-001 step 3, did both pinned int images (runtime and management) pull anonymously
on a clean Docker engine with no cached layers, and did each digest match its preview source digest?

When a separate clean engine is available, complete step 3 of the
[workstation check](quickstart.md#sc-001-maintainer-only-required-before-merge) using the
[anonymous pull procedure](../../docs/runbooks/image-publishing.md#anonymous-pulls). Clean up the
temporary session afterward. Do not prune the shared cache, run `--apply`, deploy or roll back.

Reply on [PR #190](https://github.com/PerfectThymeTech/allegro/pull/190) without credentials,
settings or raw diagnostics. **Only if every step passed**, you can use:

> @copilot Q1: SC-001 step 3 passed. Both pinned int images pulled anonymously on a clean engine
> with no cached layers, both digests matched the preview, and cleanup succeeded.

Otherwise reply `@copilot Q1: blocked` with the step and a sanitized description of what happened.
T014 stays open until the maintainer confirms success.

## Round 2 result: preview passed; step 3 blocked

[The maintainer confirmed](https://github.com/PerfectThymeTech/allegro/pull/190#issuecomment-7742635528)
that at `09da4c7` the prepared mirror environment was restored. Buildx succeeded, the context and
endpoint stayed unchanged, and the signed-in preview reported `skip` for both pinned int destinations.
Logout, cleanup and shell restoration succeeded.

The available contexts shared an engine with cached images. The maintainer did not prune the cache
or attempt anonymous pulls, so both clean-engine digest matches remain unverified. No copy, push,
deployment or rollback occurred.

## Round 1 result: blocked at GHCR sign-in

[The maintainer reported](https://github.com/PerfectThymeTech/allegro/pull/190#issuecomment-7735960018)
that mirror preparation passed on Windows at `74567bb` with unchanged locks. The context, endpoint
and Buildx checks did not stop the run, but GHCR denied sign-in. Preview never ran, so neither the
two skips nor the anonymous pulls on a clean engine and digest matches were verified.

Logout ran. No temporary Docker directory or GHCR entry in Windows Credential Manager remained.
Original-shell restoration and warning-free Buildx output were not independently confirmed.
The rollback instructions use the anonymous procedure with their own references. No registry
writes, copy, deployment or rollback occurred.

## Prior approval

@marvinbuss approved implementation on 2026-12-15 in
[PR #190 comment 7727584682](https://github.com/PerfectThymeTech/allegro/pull/190#issuecomment-7727584682).
That approval did not verify SC-001.
