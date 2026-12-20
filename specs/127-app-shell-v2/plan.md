# Implementation Plan: Allegro Console v2 app shell

**Branch**: `copilot/feature-console-v2-app-shell-v2` | **Date**: 2026-12-18 | **Spec**: [#127](spec.md)

**Input**: [Maintainer decisions](spec.md#clarifications) for wave 3 of #176
(2026-12-15). Shell owner: #127. No activation in this PR.

## Summary

Build and test the five-page shell without changing the deployed experience.
Select one page registry projection for the frontend export, server and
session. Keep the shipped selection on legacy; exercise v2 with synthetic
labels and the existing owned host. Keep label values out of static assets.
The environment owner supplies the reviewed tenant name in a separate
activation change. The original five page bodies stay in place.

## Technical Context

- **Platform**: existing Azure management web app, Python 3.15, Reflex,
  FastAPI and Terraform. No new dependency, service, data store or migration.
- **Scope**: five destinations, five legacy bookmark patterns, four role
  combinations. Theme #117, controls #123 and icons #124 are present. Later
  pages, real badges and header actions remain with their owners in #176.
- **Budget**: reuse the session request, no badge network calls. Preserve
  the existing under-five-second sign-in check over 20 fixture attempts.
- **Testing**: pytest unit, contract and integration suites, Playwright on
  owned hosts and native Terraform mock tests. See [validation](quickstart.md).

## Constitution Check

**Before research — Standard (X).** This spans UI, routing, session and
configuration contracts, not a small copy change. No new trust, permissions,
sensitive data handling, call paths, paid resources or irreversible effects.
No Enhanced exception requested. Stop for reassessment if those bounds change.

**After design — within the same bounds.** Server checks, controlled event
values and authenticated labels address direct access, spoofed returns and
disclosure (II, VII). Use existing Reflex components and management-only
Terraform settings (I, V, VIII, XVI). Test both themes and keyboard journeys
to WCAG 2.2 AA (XVII). No model behavior or realtime capacity change.

Before implementation, obtain explicit intent approval on this revision (XI).
Before merge, prove inactive defaults, upgrade, rollback and functional
coverage; update applicable docs and contracts, pass required checks and
independent reviews, and verify publication controls and holds (III, IX,
XIII–XV). Human merge does not authorize deployment. No plan/apply or live
validation here. After separate authorization, the shell owner checks visual
fit in `int` before release; only spacing, icon and copy polish may wait.

## Project Structure

### Documentation (this feature)

[Decisions](research.md) · [Data model](data-model.md) ·
[Shell and session contract](contracts/shell.md) · [Validation](quickstart.md)

### Source Code (repository root)

Within `code/management/management_app/`:

1. Add `page_registry.py` with immutable entries and version projections.
   Bind existing content and load handlers in `management_app.py`, preserving
   state registration before the Reflex context fork and health-only behavior.
2. Use the same selection in `composition.py`, `security.py` and
   `observability.py`. Derive session pages, exact return targets and event
   IDs, retaining all existing HTTP, socket, CSRF and operation checks.
3. Read optional labels via `settings.py` and bind them through `live.py`
   and the existing fingerprint CLI. In `code/infra/terraform/app_environment/`
   declare optional inputs and merge only a complete opted-in group into
   management settings. No checked-in environment opts in.
4. Reuse session gates in `components/frame.py` and profile and logout
   behavior in `components/profile.py`. Render registry links and
   `pages/dashboard.py` cards, preserving existing page content and styles.
   Keep form state, notices and the theme toggle mounted when layout changes.
5. Extend `code/management/tests/` and the owned editor host, not production
   routes, for fixture selection. Update affected `docs/` flows and runbooks.

**Recovery.** If selection, routes or the reviewed manifest disagree, stop
promotion. Restore the previous matched frontend/server image and reviewed
settings together and repeat the legacy checks in the validation guide.
