# Implementation Plan: Distinct stacked chart names

**Branch**: `copilot/console-v2-distinguish-duplicate-series` | **Date**: 2026-12-20 | **Spec**: [#288](spec.md)

## Summary

After `legend` checks the pair's shape, validate both names with `_label`
and compare their `strip()` results for equality. Reject duplicates with a
value-free `ValueError` before building either view. Render original names
for valid inputs. [Why this single check suffices](research.md).

## Technical Context

Use the management app's existing Python 3.15, Reflex, pytest and Playwright.
Compare only the two [series names](data-model.md), not the observations.
No new dependency, state, data source or product integration.

## Constitution Check

Compact before and after design (v7, X): local and reversible, with no
changed trust boundary or live effects. Write failing tests first (IX), never
expose rejected input (II), and protect the confirmed accessible reading
order (XVII). Follow the [rollback and adoption limits](spec.md#scope-and-rollback).
No deferrals. Explicit intent approval (XI) is still required.

## Project Structure

- FR-001: add regressions in `code/management/tests/unit/test_charts.py`,
  change `code/management/management_app/components/charts.py`, and document
  the [contract](contracts/chart.md) in `docs/management-frontend.md` (III).
- FR-002 and FR-003: reuse the peak and tie tests and `test_traffic_gallery` in
  `code/management/tests/browser/test_display.py` without changing the fixture.
  See [validation](quickstart.md).
