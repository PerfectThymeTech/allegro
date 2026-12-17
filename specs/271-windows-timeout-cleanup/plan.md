# Implementation Plan: Preserve timeouts during Windows process cleanup

**Branch**: `marvinbuss-windows-timeout-cleanup` | **Date**: 2026-12-17 | **Spec**: [#271](spec.md)

## Summary

In `owned_process`, handle `psutil.NoSuchProcess` and `ProcessLookupError`
only around the fallback `process.kill()` after a live poll. Both mean the
target is gone. Continue into the existing `wait(timeout=5)` and output
finalization. Do not return from the finalizer or catch exceptions from
the surrounding block. This lets the original timeout propagate naturally.

## Technical Context

Python 3.14, existing psutil and pytest, offline Windows and Linux tooling.
No new state, logging, dependencies, retries, limits or process discovery.
The shared fallback acts only on the owned process; Windows job termination
and POSIX group handling stay intact. See [evidence](research.md),
[lifecycle](data-model.md) and [cleanup contract](contracts/cleanup.md).

## Constitution Check

Compact (IX-XI, XIII, XVI): restore #227 FR-007, not a new behavior or
trust decision. Require explicit approval before the failing regression,
then [verify](quickstart.md) and retain CI and independent reviews (XIV-XV).
Overbroad handling could hide a failed termination or leak private output;
test both failure paths without changing filtering (II, V, VII).

Before and after design: no change to caller data, Azure, Terraform,
runtime, UI, models, material cost or live operations. The existing
[disposal flow](../227-package-origin-guard/plan.md) and
[test guide](../../docs/testing.md) still apply: no sequence, interface,
setup or runbook change requiring a new diagram or operational procedure
(III). Roll back by reverting the localized correction, which reopens the race.

## Project Structure

One sequential test-first change: `code/tools/tests/test_smoke.py` exercises
the real context manager with controlled process, job and reader behavior,
then `code/tools/scripts/ci.py` receives the narrow correction. No edits to
profiling, workflow policy, workspace copying or other features.
