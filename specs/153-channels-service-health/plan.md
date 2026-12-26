# Implementation Plan: Console v2 Channels service health and text explainer

**Branch**: `copilot/feature-console-v2-channels-service-health` | **Date**: 2026-12-26 | **Spec**: [#153](spec.md)

## Summary

Show the shared Service health card in the Service section, with the Status
details that Overview omits. Add an explainer to Text from the parts Voice
already uses. In the v2 shell, make `/status` an old address of Overview and
keep the legacy Status page. See [decisions](research.md),
[state](data-model.md) and [checks](quickstart.md).

Rationale: Standard track. Editors see new content and an address changes, but the status contract, cache, roles and stored data don't. Reusing the Overview card and its state keeps the wording in both places the same without a copy.

Evidence: {"track": "standard", "reason": "intentChanged, interaction", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "tasks", "current scope"]}

## Technical Context

Existing Python 3.15 and Reflex management app, hosted as today. No new
dependency, endpoint, setting, timer, stored data or shared helper. Tests use
pytest and the Playwright browser host; lint and types use Ruff and mypy through
`ci.py check`. CI runs the same checks and all suites. The v2 shell is off by
default, so users see nothing until #297 activates it.

## Constitution Check

Before and after design: pass, no exception. The server still decides access to
every status read (II). Docs change with the behavior (III). Tests come first in
each task (IX). No shared asset changes (XIII). One optional argument on an
existing component, no new one (XVI). WCAG 2.2 AA is checked by keyboard, name,
state and contrast in both themes (XVII). No prompt, tool or routing value
changes (XVIII).

## Interaction design

Flow: Choosing **Service** in the section menu opens the section and loads health from today's cached answer. **Refresh** asks for a new check within the server's limit. A failure replaces the rows with an explanation and **Retry**, which runs a new check. Neither touches unpublished settings. In the v2 shell `/status` replaces itself with Overview, after sign-in if needed.

Layout: Service is one card, "Service health", with **Refresh** in its header and a row per service. Under each row its details are a label and value list: host, region, deployment, last check, last success and last call, as far as today's Status page shows them. Text gets the card "How a text turn is built" as a third column, as in Voice; below 1180 px it stacks under the settings.

Reading order: Header, notices, section menu, open section, explainer. In the health card: title, Refresh, then each service's row followed by its details. The document order is the same at every width.

Accessible use: Each state is a word in a chip as well as a colour and an icon. The card announces a finished check, and focus moves to the result when Retry disappears, as on Overview. Details are a description list. The explainer is an ordered list under a heading. All of it uses existing theme tokens.

Checks: Unit tests for the page registry in both shells; browser tests for one service down, a failed check with Retry and unpublished settings, no secret or full URL, `/status` by role and shell, and one keyboard journey in both themes. The existing Overview, Settings and legacy Status tests stay unchanged and pass.

## Project Structure

- `code/management/management_app/components/service_health.py`: optional
  details; the default stays as Overview shows it.
- `code/management/management_app/pages/channels.py`: Service and Text sections.
- `code/management/management_app/page_registry.py`: `/status` in the v2 shell.
- `code/management/tests/unit/test_frame_components.py`,
  `code/management/tests/unit/test_security.py`,
  `code/management/tests/browser/test_frame.py` and
  `code/management/tests/browser/test_channels_page.py`.
- `docs/management-frontend.md`, `docs/configuration-guide.md` and `docs/testing.md`.

Other open work touches the same files: #360 (Channels page), #357 and #358
(`page_registry.py`). Merge `main` before the first code change and before the
last push.
