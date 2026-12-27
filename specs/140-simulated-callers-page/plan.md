# Implementation Plan: Console v2 · Simulated callers library and editor

**Branch**: `copilot/feature-console-v2-simulated-callers` | **Date**: 2026-12-27 | **Spec**: [#140](spec.md)

## Summary

Add the page `/callers` to the v2 console. It follows the Judges page (#131) and calls
the evaluation service of #119 directly. The parts that are the same move into two small
shared modules. The service gets two more checks for callers. See
[decisions](research.md), [state](data-model.md) and [checks](quickstart.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because this page is the first way to store an editor's name and ID with a caller. It adds no role, grant, endpoint, setting, storage, dependency or infrastructure. It is off everywhere: no environment selects the v2 console or sets `CALLER_EVALUATION_STORAGE`.

## Technical Context

Existing Python and Reflex management app, one instance, on the existing host and Cosmos
containers. Tests use pytest, the in-memory containers of #119 and the Playwright browser
host. Ruff and mypy run through `ci.py check`.

**#418 lands first.** It changes the Judges page and the service, and adds
`EvaluationService.wrote`, which this plan uses. The code starts from a `main` that
contains it.

## Constitution Check

Checked before and after design; one exception, listed under X.

- **I, IV, VIII**: existing app, containers and host. No Terraform change.
- **II**: every read and change checks the session and the role on the server. The
  service refuses secrets and never repeats the text. Only made-up content.
- **III**: the documentation changes in the same tasks as the page.
- **VII**: storage failures count in the existing metric. No instructions, criteria or
  names in logs.
- **IX**: tests come first in each task.
- **X**: disabled-increment exception, see *Deferred review*. It needs a person's grant.
- **XI**: implementation waits for approval.
- **XVI**: two shared modules replace a second copy. Nothing is built for later issues.
- **XVII**: WCAG 2.2 AA in both themes and at 320 px.
- **XVIII**: callers aren't run, so no agent behavior changes.

## Interaction design

Flow: Open Simulated callers → the first caller or the one in the link is selected → edit → **Save** stores the next version and names it. **New caller** opens an unsaved caller with defaults; its first save stores version 1. **Archive** is in the caller's menu and asks first. Anything that would discard typed text asks first.

Layout: Header with title, description and **New caller**. Below it the strip with its steps in one row, which wraps on a narrow screen. Below that two cards as on Judges: the list (260 to 340 px) and the editor (the rest). Below 1180 px the cards stack, list first. The editor sits in its own grid, so #156 can add **Try it** beside it. The navigation entry is in the TEST group after Test Lab.

Reading order: Header, strip, notices, list, then the editor: name, channel and version; summary; instructions with their size; language and accent, background, mood, interruptions; minutes and turns; success criteria; **Scored by**; the note about the next version; **Save**.

Accessible use: The strip is an ordered list. The caller list uses native buttons with a selected state. Suggestions belong to normal text fields, so typing always works. After a criterion is added or removed, the focus is on a criterion that exists. "Blocks a release" and "Doesn't fit" are words, not only icons. Dialogs trap and return focus. Results are announced as status, refusals as alerts. Testers get text instead of disabled controls.

## Design

1. **Shared with Judges**: `state/evaluation_page.py` takes the helpers of `state/judges.py`
   that name no judge: the app state, the actor of a session, the service, "may edit",
   sending a change once with its check afterwards, and "is outdated".
   `components/evaluation_page.py` takes the leave question, the count probe and the
   dialog that asks. Judges imports them back under its own names. Its behavior and
   its tests stay as they are.
2. **Rules in one place**: `models/evaluation.py` gets one function that says whether a
   judge fits a caller. The page uses it with the existing `parse` to mark fields. The
   service uses both again on every save.
3. **Server checks**: for a caller, `EvaluationService` also refuses the channel `both` and
   a judge that doesn't fit. The second check extends `_check_judges`, which already reads
   the judges while other changes wait. Only new versions are refused; stored callers stay
   readable.
4. **Links**: `/callers?caller=<id>`. Selecting a caller changes the address, and the
   page's load event reads it. **New caller** opens `/callers?caller=new`, so it takes the
   same path. After the first save the address names the stored caller.
5. **New caller**: its ID is made when it opens. A save that gets no answer can be sent
   again and never stores a second caller.
6. **Unclear save**: `wrote` says whether the expected version has this content and comes
   from this person. The page compares the parsed content, because the service trims short
   texts. If it matches, it counts as saved, with its record pending. If nobody can
   tell, the text stays and **Load current version** is offered.
7. **Unsaved changes**: selecting, **New caller**, another link and **Load current version**
   ask first. Leaving for another page uses the shared question. Closing or reloading uses
   the existing `ConfigurationLeaveGuard`. The archive question says that unsaved changes
   are lost.
8. **Strip**: the live revision comes from the call that Overview uses. A background
   event reads it after the page, so a slow or failed answer changes only its own step and
   blocks nothing. The reads of the page itself run in order, so the last selection wins.
9. **Count**: like Judges, the entry's `badge_provider` shows the number at the last read.

Impact: Nobody on merge. Once both switches are on, editors can store made-up callers, and editors and testers see them. The editor's name stays with each version, as #119 decided. Callers for both channels can no longer be saved; none are stored in an environment, and #121 is deferred.

Threats and cost: The main threats are a tester changing a caller, a request that bypasses the page's checks, private text in logs or addresses, and one editor overwriting another. The service checks the role and the values on every call, refuses secrets, logs no content, and every save names the version it started from. Only a caller's ID enters the address. No new resource or running cost: each action makes a few small reads, and no model is called.

Rollout: None here. #297 switches the v2 console on, and #273 switches the evaluation setting on after its privacy review. With only the console on, the page says that simulated callers aren't set up here, and nothing is read or stored.

Success and failure checks: editors save and testers can't; a refused, conflicting or unclear save loses no text and never adds a second caller; a judge that doesn't fit is refused on the server; without the setting nothing is read; the existing Judges tests pass unchanged.

Recovery: revert the pull request or unset the evaluation setting. The page or its data disappears, and stored versions stay readable for a later release.

Checks: state and service tests with the in-memory containers, one browser journey, the existing page-list and Judges tests, then `ci.py check` and the required CI jobs. See [quickstart](quickstart.md).

## Deferred review

Proposed with the approval: the independent privacy review of the editor's name and ID
goes to #273, as for #130 and #131. @marvinbuss owns it and names someone else as reviewer.

- **Inactive**: no environment selects v2 (`management_shell` is `legacy`) or sets
  `CALLER_EVALUATION_STORAGE`, and no app identity may use the evaluation containers.
- **Undo**: see *Recovery*.
- **Until the review is recorded**: nobody switches the setting on, grants access or
  stores callers in an environment.

## Project structure

Under `code/management/`:

- New: `management_app/pages/callers.py` (page, strip, list, dialogs),
  `management_app/components/caller_editor.py`, `management_app/state/callers.py`,
  `management_app/components/evaluation_page.py`,
  `management_app/state/evaluation_page.py`, `tests/unit/test_callers_state.py`,
  `tests/browser/test_callers.py`.
- Changed: `management_app/page_registry.py`, `management_app/services/evaluation.py`,
  `management_app/models/evaluation.py`; only the moved helpers in
  `management_app/state/judges.py` and `management_app/pages/judges.py`;
  `tests/integration/test_evaluation.py`, the browser host `tests/editor_app.py`, and the
  tests that list every page.
- Docs: `docs/management-frontend.md`, `docs/architecture.md`,
  `docs/configuration-guide.md`, `docs/testing.md`.
- Not changed: `evaluation_store.py`, `state/datasets.py`, app startup and sign-in data.

The issue limits shared edits to `page_registry.py` and the docs. The newer
[instructions](https://github.com/PerfectThymeTech/allegro/pull/431#issuecomment-8113568322)
ask for shared functions and a server check, so this plan adds those (agent decision Q5).
