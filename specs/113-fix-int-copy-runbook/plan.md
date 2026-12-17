# Implementation Plan: int image copy on maintainer workstations

**Branch**: `copilot/fix-98260977-1430241032-64228750-a7e1-4b2e-99f2-553958d9fdc1` | **Date**: 2026-12-15
| **Input**: [Spec for #113](spec.md), restoring FR-010 of feature 098

## Summary

Fix the workstation instructions, not the completed migration. Keep the copy algorithm.
Add one local Buildx check before any lookup and distinguish its failure from an inconclusive inspection.
Neither implementing nor verifying this fix requires a real copy.

## Technical Context

- Python 3.14 administrative CLI, locked `code/tools` environment, existing `httpx`, Docker CLI/Buildx
  and GHCR. Two fixed references, one bounded probe per invocation. No new dependencies.
- PowerShell on Windows and Bash on Linux, WSL and macOS. Short-lived client state only; see
  [session lifecycle](data-model.md) and [research](research.md) for platform limits.
- Existing pytest suite, injected runner and `httpx.MockTransport`; [validation guide](quickstart.md).

## Constitution Check

| Principles | Before research and after design |
| --- | --- |
| I, IV–VI, XVII–XVIII | Existing administrative path only. No new service, Azure dependency, quota, call path, UI or agent behavior. |
| II, VII, XV | Isolate registry sign-in, validate storage and clean up on failure. Suppress subprocess output; test redaction. Keep lock hashes, secret and dependency checks. |
| III, VIII | Retain the owner, rights, exclusive control, preview, retry and rollback instructions. No Terraform resources, state or deployment changes. The design sequence below supplements the runbooks without changing their diagrams. |
| IX, X, XIII, XVI | Regression first, CI tools tests for every FR, maintainer evidence for SC-001. One issue and feature directory. No harness changes. |
| XI, XIV | Implementation requires explicit approval. Separate reviews, green checks and convergence precede human merge. |

No exception requested. These are design checks, not evidence of successful execution.

## Project Structure

| File | Change after approval |
| --- | --- |
| `docs/runbooks/image-publishing.md` | One source of commands for environment selection, temporary Docker sessions, copy and rollback. |
| `docs/runbooks/terraform-delivery.md` | Point the administrative row at those prerequisites; distinguish verification from copy rights. |
| `code/tools/scripts/copy_int_images.py` | Align usage and add the [probe contract](contracts/copy-cli.md), not credential handling. |
| `code/tools/tests/test_copy_int_images.py` | Probe, ordering, failure and redaction tests with the existing doubles. |
| `code/tools/tests/test_static_checks.py` | Scoped runbook command, cross-reference and usage assertions. |

## Workstation sequence

```mermaid
flowchart TD
    Prep["Prepare locked tools for the selected feed"] --> Sign["Temporary sign-in with original context and plugins"]
    Sign --> Check["Check Buildx before preview"]
    Check -->|ready| Probe["Script checks Buildx before any lookup"]
    Probe -->|ready| Preview["Preview both references against GHCR"]
    Check -->|failed| Cleanup["Sign out and discard signed configuration"]
    Probe -->|unavailable: exit 2| Cleanup
    Preview --> Cleanup
    Cleanup -->|successful preview and cleanup| Clean["Fresh credential-free client"]
    Rollback["Rollback: select known-good references"] --> Clean
    Clean --> Pull["Pull both references and verify digests"]
```

The diagram shows read-only verification, not authorization to deploy. For a future actual copy only,
the authorized maintainer may add `--apply` after successful preview and before logout, subject to the
existing exclusivity and publication guards. Preserve digest comparisons, skip/recheck semantics and
partial failure recovery. Never add `--apply` to SC-001.

1. **Tools (FR-001/002):** Link the mirror bootstrap; show distinct preview and apply commands
   for prepared mirror and public/CI environments. Stop on preparation failure. Do not repeat a package pin.
2. **Session (FR-003/004/006):** Provide copyable PowerShell and Bash blocks for the
   [session lifecycle](data-model.md), including failure cleanup. Generate JSON with native serialization
   (PowerShell UTF-8 without BOM, Python standard library for Bash). Preserve paths with spaces.
   Run `docker buildx version` in the temporary environment before preview. On failure fix plugin discovery
   or install Buildx and repeat the check, not the registry operation. Use the same anonymous procedure
   from final verification and rollback; retain the clean-engine requirement for final pulls.
3. **Script (FR-005/007/008):** Probe inside `main`'s existing `try` before the image loop. Keep
   argument parsing and client cleanup. Change only the probe's failures to the fixed reason. In tests,
   distinguish the probe from image commands so it cannot trigger the verification-failure fixture too
   early or turn an inspection test into a probe test. Link the CLI usage and administrative row back
   to the canonical runbook.

## Rejected alternatives

No extra installer or pinned `--with` command (dependency drift), copy of the normal Docker profile
(credential exposure), empty client directory (lost context and implicit helpers), or stderr matching
(ambiguous, locale-dependent). No new wrapper or workflow: the existing CLI and two runbooks own these steps.
