# Implementation Plan: Console v2 Overview

**Branch**: `marvinbuss-console-v2-overview-page` | **Date**: 2026-12-25 | **Spec**: [#135](spec.md)

## Summary

Shape the existing status answer into three health rows, show them in a reusable
Service health card, and bind an Overview page to `/` when `registry.v2` is true.
The header reads the live revision from the existing configuration answer.

Rationale: both answers already hold everything shown, so no backend, contract or
permission changes; [rejected alternatives](research.md).

## Technical Context

Existing Python 3.15 management app with Reflex, pytest and Playwright. No new
dependency, storage or endpoint. The v2 shell stays off by default.

Flow: sign in → `/` → the revision and the health load independently → **Refresh**
runs one fresh check → on failure **Retry** runs it again.

Layout: page header, then a four-column `card_grid` holding one Service health
card that spans two columns; two columns at 1180 px, one at 768 px and below.

Reading order: header, card heading, Refresh, conversation service, text model,
voice model.

Accessible use: native buttons and list; each state is a word, never only a
colour. Refresh keeps focus and is busy while running, a polite status announces
the three results, failure is an alert, and Retry moves focus to the card.

Checks: unit tests for every state and its precedence; browser tests for both
roles, no role, a failed revision read, and one keyboard journey in both themes.
See [validation](quickstart.md).

Evidence: {"track": "standard", "reason": "intentChanged, interaction", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "tasks", "current scope"]}

## Constitution Check

Passes before and after design, with no exception or deferral. Existing
server-side role checks and safe error copy stay (II). Docs change with the code
(III). Tests come first (IX), approval precedes code (XI), and the page meets
WCAG 2.2 AA in both themes (XVII). One card, no metrics placeholders (XVI).

## Project Structure

All paths are under `code/management/`.

- `management_app/state/status.py`: add `health_rows` and keep its result in
  `StatusState` beside the cards of the Status page, which stay as they are.
- `management_app/components/service_health.py` (new): the card, reusable by #153.
- `management_app/state/overview.py` and `management_app/pages/overview.py` (new):
  the live revision and the page.
- `management_app/page_registry.py`: `_overview` returns the page only for v2.
- `management_app/components/display.py` and `time_display.py`: a one-column
  step for four-column grids, and a mode showing the time today, otherwise the date.
- `docs/management-frontend.md` and `docs/testing.md`: describe the page and tests.
