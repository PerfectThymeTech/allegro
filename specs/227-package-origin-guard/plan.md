# Implementation Plan: Package origin guard

**Branch**: `copilot/ci-prevent-local-package-origins` | **Date**: 2026-12-16 | **Issue**: #227

**Input**: [Specification and human decisions](spec.md) · Proposed, not approved for implementation.

## Summary

Check what Git is about to commit or send. Isolate private generation rather
than cleaning up tracked files. Require complete candidate history in CI
without making unrelated branches part of a PR's verdict.

```mermaid
flowchart LR
    S[Staged content] --> C{Commit hook}
    C -->|Clean| O[Outgoing commits]
    O --> P{Push hook}
    P -->|Clean| H{PR history}
    H -->|Clean| M{Full merge candidate}
    M -->|Clean| R[Review]
    L[Tracked lock] -->|Read only copy| W[Ignored disposable workspace]
    D[Private downloads] --> W
    W --> G[Generation and tests]
    G --> X[Discard generated lock]
```

Each diamond blocks on contamination or an incomplete check. The candidate
guard sees only complete base, head and merge ancestry. A separate all-ref
report fails on contamination anywhere in its repository checkout.

## Technical Context

- Python 3.14 tools, Git, uv and existing pinned management (Python 3.15),
  Reflex and browser environments. No new dependencies. Native Windows and
  Linux pytest; Git fixtures use local disposable repositories only.
- One index per commit; all ref updates per push. Batch blob reads and
  deduplicate object IDs only within one run. Bound subprocesses, keep the
  existing 30-second guard timeout and generation budgets. No network in
  hooks, persistent pass cache, credential or endpoint output.
- Storage: Git objects, workspace-local hooks, unique ignored directories.
  No application data, service, Azure quota or Terraform resource changes.

## Constitution Check

Before research and after design: no exception requested. II, VII and XV:
read-only CI, pinned actions, no persisted credentials or raw subprocess
diagnostics; treat refs, paths, generated files and settings as untrusted.
III, IX and XVI: document boundaries, recovery and choices, and test each
failure before its fix. X–XIV: one feature, explicit shared integration
files below per [process](../../docs/process.md), human approval before
implementation, independent review and human merge. No caller, model,
runtime, infrastructure or product UI change.

## Project Structure

### Documentation (this feature)

[Decisions and alternatives](research.md) · [State and ownership](data-model.md)
· [CLI and hook contract](contracts/publication.md) · [Validation](quickstart.md).
Update `docs/development-setup.md`, `docs/repository-layout.md`, `docs/testing.md`
and `docs/security.md` alongside the behavior, including the diagram above.

### Source Code (repository root)

1. **Pre-publication.** Extend `code/tools/scripts/check_publication.py` with
   focused modes without narrowing `check` or changing relocation. Keep
   `code/.pre-commit-config.yaml`'s always-run full check. Add an idempotent
   installer in `code/tools/scripts/publication_hooks.py` using the prepared
   tools interpreter. Run in `.github/workflows/copilot-setup-steps.yml`
   and recheck the active hook directory after redirection via a dedicated
   `.github/hooks/publication.json` cloud session-start command. Leave
   generated Spec Kit hooks alone. Document the same installer for developers.
2. **Isolation.** In `code/tools/scripts/ci.py` run frontend init/export
   together in one temporary project; run management test/quick commands
   in fresh projects, initializing each that needs web assets. In
   `code/tools/scripts/smoke.py` apply the boundary to direct hosts too.
   Stop owned children before disposal. Preserve process-local ports and
   prepared interpreters, including `code/management/tests/editor_app.py`'s
   backend fixture. No changes to app behavior, package sources or locks.
3. **Detection.** Add an early independent history job to `.github/workflows/ci.yml`,
   required by `Project checks` on all existing events, including draft PRs.
   Use pinned checkout with `persist-credentials: false`, no tags, the exact
   merge SHA for PRs and Git's maximum positive depth (`2147483647`) for single-ref
   full ancestry. Verify actual refs, non-shallow state, complete objects and
   event SHAs; never infer completeness from the depth setting. Scan the PR
   range first so the all-ref guard cannot obscure the introducing SHA. Run
   the unchanged full guard against the checked-out merge result as well.
   For dispatch, follow the existing unique open-PR lookup for the dispatched
   head and resolve its test merge before checkout. On main and merge groups
   use the event SHA. Use an independent full-ref checkout on manual dispatch
   for repository-wide reporting, outside the PR aggregate. No trigger/path
   exclusions.
4. **Evidence.** Extend `code/tools/tests/test_static_checks.py` and
   `test_smoke.py` and add `code/tools/tests/test_publication.py` for real
   Git boundaries. Exercise both native jobs and the hosted checkpoint chain;
   if a checkpoint skips the hooks, stop and report the integration gap.
