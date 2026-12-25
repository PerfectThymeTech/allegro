# Implementation Plan: Console v2 Channels page

**Branch**: `marvinbuss-console-v2-channels-page` | **Date**: 2026-12-25 | **Spec**: [#137](spec.md)

## Summary

Add one page module for the v2 shell on top of the existing settings state. The
state gains a few display values; loading, validating and publishing stay as
they are. See [decisions](research.md), [state](data-model.md) and
[checks](quickstart.md).

Rationale: Standard track. The page changes what editors see and how they operate it, but not the settings contract, storage or access. Reusing the state and the shared controls keeps one publishing path for both pages.

Evidence: {"track": "standard", "reason": "intentChanged, interaction", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "tasks", "current scope"]}

## Technical Context

Existing Python 3.15 and Reflex management app. No new dependency, endpoint,
store or environment setting. Tests use pytest and the Playwright browser host;
lint and types use Ruff and mypy through `ci.py check`. The v2 shell stays off
by default, so nothing changes for users until it is activated separately.

## Constitution Check

Before and after design: pass, no exception. Existing editor role and server
validation still decide every publication (II). Docs change with the page (III).
Tests come first in each task (IX). One new module, no new shared component (XVI).
WCAG 2.2 AA is checked by keyboard, name, state and contrast in both themes
(XVII). No prompt, tool or routing value changes (XVIII).

## Interaction design

Flow: Open Channels at Voice, choose a section, edit, see the change mark, then select **Publish settings** in the header. Changed platform rules or voice instructions ask for confirmation. A refused value opens its section. Success, conflict and newer-revision notices show above the sections.

Layout: Header with title, description, status and **Publish settings**. Below it the notices, then three columns: section menu, settings cards, and the explainer (Voice only; other sections use the space). Below 1180 px the columns stack.

Reading order: Header, notices, section menu, settings of the open section, explainer. The document order is the same at every width.

Accessible use: Section buttons expose the current section and name any unpublished change. Voices are a native radio group, so arrow keys move and select. The language filter uses pressed buttons. Slider, switches, text fields and byte counters are the shared controls. Change marks and errors are text, not colour alone, and errors are announced.

Checks: Unit tests for the new state functions; one browser journey file covering voice, sections, publishing, refusal, unreachable service, keyboard use, both themes and narrow widths; the existing legacy Settings tests unchanged.

## Project Structure

- `code/management/management_app/pages/channels.py` (new): the page.
- `code/management/management_app/state/settings.py`: display values and the open section.
- `code/management/management_app/page_registry.py`: `_channels` picks the new content for v2.
- `code/management/tests/unit/test_settings_state.py`,
  `code/management/tests/browser/test_channels_page.py` (new) and the Channels
  heading in `tests/browser/test_frame.py`.
- `docs/management-frontend.md`, `docs/configuration-guide.md`, `docs/testing.md`.
