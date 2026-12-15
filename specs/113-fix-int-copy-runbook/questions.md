---
feature: 113-fix-int-copy-runbook
gate: implement
round: 1
status: open
---

# Workstation verification: issue #113

## Q1: Maintainer confirmation for T014

**Question:** Did all SC-001 read-only steps succeed as written on a mirror workstation, including
both anonymous pulls and digest matches? Do not run `--apply`.

Follow the [workstation check](quickstart.md#sc-001-maintainer-only-required-before-merge) once
with read access. Use the [updated runbook](../../docs/runbooks/image-publishing.md#one-time-copy-of-the-int-tags).
Stop on a discrepancy. Do not copy, deploy or roll back.

Reply on [PR #190](https://github.com/PerfectThymeTech/allegro/pull/190) without credentials,
settings or raw diagnostics. **Only if every step passed**, you can use:

> @copilot Q1: SC-001 passed as written on a mirror workstation. Preparation, temporary sign-in,
> context and Buildx checks passed. Preview only showed two skips. Logout, cleanup and restoration
> succeeded. Both anonymous int pulls on a clean engine matched the preview digests.

Otherwise reply `@copilot Q1: blocked` with the step and a sanitized description of what happened.
T014 stays open until the maintainer confirms success.

## Prior approval

@marvinbuss approved implementation on 2026-12-15 in
[PR #190 comment 7727584682](https://github.com/PerfectThymeTech/allegro/pull/190#issuecomment-7727584682).
That approval did not verify SC-001.
