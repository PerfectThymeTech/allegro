---
feature: 113-fix-int-copy-runbook
gate: implement
round: 2
status: open
---

# Workstation verification: issue #113

## Q1: Maintainer confirmation for T014

**Question:** GHCR denied sign-in on Windows. Can you confirm a successful read-only SC-001
recheck on a mirror workstation, including both anonymous pulls and digest matches? Do not run `--apply`.

Once sign-in is available, repeat the full [workstation check](quickstart.md#sc-001-maintainer-only-required-before-merge)
with read access. Use the [updated runbook](../../docs/runbooks/image-publishing.md#one-time-copy-of-the-int-tags).
Stop on a discrepancy. Do not copy, deploy or roll back.

Reply on [PR #190](https://github.com/PerfectThymeTech/allegro/pull/190) without credentials,
settings or raw diagnostics. **Only if every step passed**, you can use:

> @copilot Q1: SC-001 passed as written on a mirror workstation. Preparation, temporary sign-in,
> context and Buildx checks passed. Preview only showed two skips. Logout, cleanup and restoration
> succeeded. Both anonymous int pulls on a clean engine matched the preview digests.

Otherwise reply `@copilot Q1: blocked` with the step and a sanitized description of what happened.
T014 stays open until the maintainer confirms success.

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
