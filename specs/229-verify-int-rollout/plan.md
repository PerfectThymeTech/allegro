# Implementation Plan: Offline rollout evidence for `int`

**Branch**: `copilot/automate-azure-verification` | **Date**: 2026-12-20 | **Spec**: [#229](spec.md)

## Summary

Replay a named synthetic deployment through the existing rollout checks. Show
final observations in the [confirmed comparison layout](spec.md#clarifications).
No new path runs in deployment or accepts live inputs.

## Technical Context

Python 3.14, existing `code/tools` environment and pytest. Local command,
in-memory fixtures, no new dependencies or storage. See [decisions](research.md),
[model](data-model.md), [interface](contracts/report.md) and [validation](quickstart.md).

## Constitution Check

**Compact, before and after design** (X, XI, XIII, XVI): reversible, two
synthetic apps, no new trust, real data, services, shared assets or live cost.
The layout answer is not intent approval. No implementation until approval.
Protected invocation, identity, live history and pilot remain outside this merge.

**Controls** (II, III, IX, XIV, XV): fail closed on false matches; project only
safe fields. Test negative cases and unchanged delivery behavior before merge;
require normal CI, scans and independent reviews. Document limits and removal.
If unsafe, stop using the command and revert the report and capture changes.

## Project Structure

1. `code/tools/scripts/rollout_report.py`: validate a fixed case and bind its
   records. Supply an in-memory `Access`, clock and sleep to one `Context`.
   Call only `revisions_healthy` then `images_running`, even on health failure.
   Never invoke `run_checks`, real access, environment loading or functional probes.
2. `code/tools/scripts/check_environment.py`: add optional structured capture
   at the existing snapshot, health and recipient decisions. Preserve the sole
   `serving_revisions` selector, deadline, request sequence and `Check` output.
   Replace the retried app's previous observation, including on failure. No
   extra reads, secondary comparison logic or parsing of `detail` strings.
3. `rollout_report.py` combines the two check results with binding, completeness
   and later failure status, then renders a safe Markdown report. Exercise the
   command in `code/tools/tests/test_rollout_report.py` and preserve existing
   checker and delivery tests. Add usage and interpretation to `docs/environments.md`.
