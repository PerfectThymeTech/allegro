# Implementation Plan: Console v2 Overview

**Branch**: `marvinbuss-console-v2-overview-page` | **Date**: 2026-12-25 | **Spec**: [#135](spec.md)

## Summary

Shape the existing status answer into three health rows, show them in a reusable
Service health card, and bind an Overview page to `/` when `registry.v2` is true.
The header reads the live revision through a small server-side reader that checks
the role and returns two values.

Rationale: the status answer holds everything the card shows. Testers' browsers are
refused the configuration on purpose, so the page asks for the two values it needs
instead of opening it; [rejected alternatives](research.md).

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

Checks: unit tests for every state and its precedence, and for the reader with each
role; browser tests for both roles, no role, a failed revision read, and one
keyboard journey in both themes. The existing tests that refuse testers the
configuration stay unchanged.
See [validation](quickstart.md).

## Access change

Impact: in the v2 shell, testers can see the live revision number and whether a
community is enabled. No role, endpoint or contract changes, and prompts, agents
and settings stay closed to them. Editors see nothing new.

Rollout: the change ships with the v2 shell, which is off by default everywhere.
An environment gets it only with the explicit `int` setting; nothing here turns it on.

Success and failure checks: a tester sees "Live on revision"; a session with
neither role is refused; the reader's result holds exactly two values. If the read
is refused, fails or takes ten seconds, the header says so and shows no old value.

Recovery: turn the v2 shell off to return to the legacy Dashboard, or revert the
commit. Nothing is stored, so there is no data to restore.

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, access", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

## Constitution Check

Passes before and after design, with no exception or deferral. The
reader checks the role on the server for every read and returns the least it can;
safe error copy stays (II). Docs change with the code
(III). Tests come first (IX), approval precedes code (XI), and the page meets
WCAG 2.2 AA in both themes (XVII). One card, no metrics placeholders (XVI).

## Project Structure

All paths are under `code/management/`.

- `management_app/state/status.py`: add `health_rows` and keep its result in
  `StatusState` beside the cards of the Status page, which stay as they are.
- `management_app/components/service_health.py` (new): the card, reusable by #153.
- `management_app/state/overview.py` and `management_app/pages/overview.py` (new):
  the live revision with its reader, and the page.
- `management_app/composition.py`: give the reader the repository and tester role;
  `tests/editor_app.py` does the same for the browser fixture.
- `management_app/page_registry.py`: `_overview` returns the page only for v2.
- `management_app/components/display.py` and `time_display.py`: a one-column
  step for four-column grids, and a mode showing the time today, otherwise the date.
- `docs/management-frontend.md` and `docs/testing.md`: describe the page and tests;
  `docs/security.md`: the threat and its control.
