# Implementation Plan: Console v2 · Judges library and editor

**Branch**: `copilot/add-judges-page` | **Date**: 2026-12-26 | **Spec**: [#131](spec.md)

## Summary

Add one page module and one state module for `/judges` in the v2 console. The state
calls the evaluation service of #119 directly. The only shared code that changes is
the page's entry in `page_registry.py`. See [decisions](research.md),
[state](data-model.md) and [checks](quickstart.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because this page is the first way to store an editor's name and ID with a judge. It adds no role, grant, endpoint, setting or infrastructure, and it is off everywhere: no environment selects the v2 console or sets `CALLER_EVALUATION_STORAGE`. Calling the service in process, like Overview reads the live revision, avoids a new API.

## Technical Context

Existing Python 3.15 and Reflex management app, one instance, on the existing host and
Cosmos containers. No new dependency. Tests use pytest, the in-memory containers of
#119 and the Playwright browser host. Ruff and mypy run through `ci.py check`.

## Constitution Check

Checked before and after design; one exception, listed under X.

- **I, IV, VIII**: existing app, containers and host. No Terraform change.
- **II**: every read and change checks the session and the role on the server. The
  service refuses secrets and never repeats the text. Only made-up content.
- **III**: the documentation changes in the same tasks as the page.
- **VII**: storage failures count in the existing metric. No instructions in logs.
- **IX**: tests come first in each task.
- **X**: disabled-increment exception, see *Deferred review*. It needs a person's grant.
- **XI**: implementation waits for approval.
- **XVI**: one page, one state module, no shared helper, setting or API.
- **XVII**: WCAG 2.2 AA in both themes and at 320 px.
- **XVIII**: judges aren't run, so no agent behavior changes.

## Interaction design

Flow: Open Judges → the first judge or the one in the link is selected → edit → **Save** stores the next version and names it. **New judge** asks for a type and a name and selects the result. An empty list offers **Add starter set**. **Archive** is in the judge's menu and asks first. Anything that would discard typed text asks first.

Layout: Header with title, description and **New judge**. Below it two cards: the list (260 to 340 px) and the editor (the rest). Below 1180 px the cards stack, list first. The navigation entry is in the TEST group after Test Lab.

Reading order: Header, notices, list, then the editor: name, version and gate switch; instructions or rule; model, scale, inputs, use and channels; threshold and its sentence; the note about the next version; **Save**.

Accessible use: The list uses native buttons with a selected state, and "Gate" and "Advisory" are words. A refused gate switch is described by its reason. Dialogs trap and return focus. Results are announced as status, refusals as alerts next to the field they name. Testers get text instead of disabled controls.

## Design

1. **Access** (`state/judges.py`): each event builds a request from the session, as
   `state/overview.py` does, reads the principal and calls `actor_for`. Changes use the
   stricter check for mutations. The guard and the tester role come from the services
   that the v2 console already provides. The service then refuses other roles.
2. **Links**: `/judges?judge=<id>`. Selecting a judge changes the address, and the page's
   load event reads it. So links and clicks share one path.
3. **Gate rule**: the save function refuses the gate for a judge that asks a model,
   before it calls the service. #157 can relax that one condition.
4. **Unsaved changes**: the typed text stays in the page state. Selecting, **New judge**,
   another link and **Load current version** open a question first. Closing or reloading
   uses the existing `ConfigurationLeaveGuard`. Leaving for another page of the console asks
   through React Router's blocker, a few lines in the page module.
5. **Creating**: the ID is made when the dialog opens or the starter set begins, so a
   retry can't add a second judge. The starter set reads the model name first, checks
   again that the list is empty and adds one judge at a time. Missing ones stay in the
   page state for **Add the missing ones**.
6. **Model name**: read from the app's own `/v1/status` answer, only when a judge that asks
   a model is created.
7. **Count**: `state/judges.py` keeps the last number it read. The entry's `badge_provider`
   returns it. A changed number makes the page read the session again, without a page
   view, so the navigation follows at once.

A judge can't be renamed on this page; the issue and the spec don't ask for it.

Impact: Nobody on merge. Once both switches are on, editors can store made-up judges, and editors and testers see them. The editor's name stays with each version, as #119 decided.

Rollout: None here. #297 switches the v2 console on, and #273 switches the evaluation setting on after its privacy review. With only the console on, the page says that judges aren't set up here, and nothing is read or stored.

Success and failure checks: editors save and testers can't; a refused or conflicting save stores nothing and keeps the text; a judge that asks a model never gates; without the setting nothing is read.

Recovery: revert the pull request or unset the evaluation setting. The page or its data disappears, and stored versions stay readable for a later release.

Checks: state tests with the in-memory containers, one browser journey, the existing route tests, then `ci.py check` and the required CI jobs. See [quickstart](quickstart.md).

## Deferred review

Proposed with the approval: the independent privacy review of the editor's name and ID
goes to #273, as #119 did. @marvinbuss owns it and names someone else as reviewer.

- **Inactive**: no environment selects v2 (`management_shell` is `legacy`) or sets
  `CALLER_EVALUATION_STORAGE`, and no app identity may use the evaluation containers.
- **Undo**: see *Recovery*.
- **Until the review is recorded**: nobody switches the setting on, grants access or
  stores judges in an environment.

## Project structure

- New: `code/management/management_app/pages/judges.py`,
  `code/management/management_app/state/judges.py`,
  `code/management/tests/unit/test_judges_state.py`,
  `code/management/tests/browser/test_judges.py`.
- Changed: `code/management/management_app/page_registry.py`, the browser host
  `code/management/tests/editor_app.py`, and the tests that list every page.
- Docs: `docs/management-frontend.md`, `docs/architecture.md`,
  `docs/configuration-guide.md`, `docs/testing.md`.
- Not changed: `evaluation_store.py` (#352 changes its read level), `services/evaluation.py`,
  `models/evaluation.py`, app startup and sign-in data.
- #358 changes `page_registry.py` and the docs too. Merge `main` before coding and before
  the last push.
