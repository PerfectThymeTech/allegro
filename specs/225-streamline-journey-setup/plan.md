# Implementation Plan: Streamline the in-process journey

**Branch**: `copilot/remove-repeated-source-checks` | **Date**: 2026-12-18 | [Spec](spec.md) | #225

## Summary

Remove Node setup and `ci.py prepare` only from Foundation CI's `e2e` job.
Keep checkout, pinned uv and the existing locked `ci.py e2e` command unchanged.
That command prepares both required environments on a clean runner, as
shown in the [call trace and experiment](research.md).

## Technical Context

GitHub Actions on Ubuntu, Python 3.14 (tools) and 3.15 (journey),
existing uv locks, pytest and YAML workflow tests. No new dependencies,
cache, command, service or data store. See [inputs](data-model.md) and
the [job contract](contracts/journey.md).

## Constitution Check

**Compact (X)**: a reversible setup deletion in a dedicated CI PR (XIII).
Before and after design: no change to trust, permissions, secrets, data,
deployment, infrastructure, pins or scan policy (II, VIII, XV). Cover the
risk of implicit dependencies with clean and negative tests (IX). Reuse
the existing command (XVI). Require intent approval before implementation,
required CI and independent code and spec reviews before merge (XI, XIV).
No deferrals.

## Project Structure

1. `code/tools/tests/test_static_checks.py`: first assert the minimal job
   and blocking failure behavior (FR-001–003). Keep common pin and command
   checks for all jobs; require pinned Node for the other three and its
   absence for `e2e`. Test locked dispatch and subprocess failures without
   duplicating the journey in the native suite.
2. `.github/workflows/ci.yml`: delete the two steps. Compare all other jobs
   and run the unchanged journey and [failure probes](quickstart.md).
3. `docs/testing.md`: update the journey instructions and rollback (III).
   Restore both removed steps and the matching test expectation together if
   an undeclared prerequisite appears.
