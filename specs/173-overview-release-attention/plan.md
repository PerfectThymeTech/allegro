# Implementation Plan: Console v2 Overview: Release and Needs attention

**Branch**: `copilot/feature-console-v2-overview-release-needs-attentio` | **Date**: 2026-12-27 | **Spec**: [#173](spec.md)

## Summary

Place two cards after Service health. Both are filled from reads that exist: the live revision
of the header, the drafts and the review of Releases, and the status of Service health.

Rationale: every value is already read or calculated somewhere in the console, so no endpoint,
setting, permission or storage is added. The server chooses the items by role and sends the
browser finished texts only; [rejected alternatives](research.md).

## Technical Context

Existing Python management app with Reflex, pytest and Playwright. No new dependency. The
backend, its contract and Terraform stay as they are.

Flow: open `/` → `StatusState` and `OverviewState` read in parallel → each card shows its result
as soon as it has it, Needs attention after two seconds at the latest → every 60 seconds an open,
visible page reads the live revision and the draft again → a button opens Releases, Agent Studio
or the Test Lab.

Layout: Service health keeps two columns of the last row; Release takes the third and Needs
attention the fourth. Texts wrap instead of being cut off. The grid's own breakpoints apply on
narrow screens.

Reading order: in Release the title, the live revision, the draft with its number of changes, the
check result, colleagues' drafts, the button. In Needs attention the title, the number of items,
then per item what is wrong, its detail and its button, and last the note about unavailable checks.

Accessible use: icons and colors only repeat the words. Each button names its target, for example
"Fix: open Agent Studio". After a load or **Retry** a polite status reads the items; the automatic
refresh says nothing. When a focused control disappears, its card takes the focus (`keep_focus` of
#161). **Retry** moves the focus to its card.

Checks: unit tests for the items, the roles and the time limit, state tests for both cards, and the
keyboard journey of the Overview in both themes, extended. See [validation](quickstart.md).

Evidence: {"track": "standard", "reason": "intentChanged, interaction", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "tasks", "current scope"]}

## Decisions left to the plan

- **Two new modules.** `components/release_attention.py` draws both cards.
  `services/attention.py` holds the items: an ordered tuple of functions, each with the page it
  opens. A function returns an item, nothing, or fails when its data is missing. A later issue adds
  one function (FR-012).
- **The server runs only the functions whose page the person may open**, by the page registry, with
  the roles of the current session (FR-007). The button of the Release card follows the same rule.
- **One live read for the header and both cards.** `LiveRevision` also gets the names of the
  communities that can't be reached, for editors only. The 60-second refresh therefore renews the
  header too, so that header and card never name different revisions.
- **The live read and the draft reads start together**, and each result is shown as soon as it
  arrives, so a slow live read never delays the draft and its check.
- **The draft is read as Releases does it**, through `EditorServices.request`: the list of drafts
  once, and the review only if one of them is the person's own. Only the number of the other
  drafts leaves the server. Without per-user drafts (`personal_drafts`) neither is read.
- **One check result.** The choice between "Passed", problems and warnings moves out of
  `ReleaseCardState._show` into a function that both pages call.
- **Reachability** comes from the review of the own draft, or from the live revision when there is
  no draft. If the drafts can't be read, the check is unavailable.
- **The voice item uses the answer of `StatusState`**, which hands over the last voice call and the
  time of the check. 72 hours are counted up to that time, with `IDLE_DAYS` as Service health does.
- **`StatusState` reads in the background.** Today its events hold the lock of the page state during
  the read, up to 10 seconds, so a slow status would hold up every other card. The newest read wins.
  Its rows, texts and other uses (Status, Channels) stay the same.
- **Two seconds count once for each check, from its first request**, also on a refresh. The list of
  drafts and the review are one check and share them. Then the card shows what has answered and says
  "Some checks are unavailable." A late answer replaces the note. The reads themselves end after
  10 seconds, as today. If no permitted check answered, the card shows an error with **Retry**.
- **Refresh keeps the values** until the new ones arrive, as the cards of #148 do.
- **Retry of a failed voice check forces a new status check**, as Service health does
  ([details](data-model.md#checks)).

## Risks

| Risk | Control |
| --- | --- |
| A tester gets a draft, a name or an item for editors | Role checked on the server before and after each read; the item functions run only for permitted pages |
| A colleague's name or content leaks | Only the number of other drafts is kept in the page state |
| Old values appear after a newer load | Each load has a number; only the newest writes |
| "Nothing needs attention." while a check is missing | Shown only when every permitted check answered |
| Names in logs | No new log event; failures are shown on the page only |

## Constitution Check

Passes before and after design, without an exception.

- The role is checked on the server and least data leaves it (II). Nobody gets new access, so no
  security review is deferred. Docs change with the code (III). Tests come first (IX), approval
  precedes code (XI), nothing new is stored or served (XVI), and the journey meets WCAG 2.2 AA in
  both themes (XVII).

## Project Structure

All paths are under `code/management/` unless they start with `docs/`.

- `management_app/services/attention.py` (new): the items and the time limit.
- `management_app/components/release_attention.py` (new): both cards and their timer.
- `management_app/state/overview.py`: the shared live read, the draft read, the page state.
- `management_app/state/status.py`: background reads, and the hand-over of the last voice call.
- `management_app/state/release_card.py`: the shared check result.
- `management_app/pages/overview.py`: only the lines that place the cards and the order of the loads.
- `tests/unit/test_attention.py` (new), `tests/unit/test_overview_state.py`,
  `tests/unit/test_status_state.py`, `tests/browser/test_overview.py`, `tests/editor_app.py`.
- `docs/management-frontend.md`, `docs/security.md`, `docs/testing.md`.

## Other changes in flight

Merge `main` before the first code change and before the last push.

- **#431** returns `None` as the number when nothing was ever published. The card shows "Nothing
  live" for it. If #431 isn't in `main` yet, make the same two-line change here; the merge is then
  empty.
- **#436** changes how the page shows times. The time of the last call uses
  `components/time_display.py`, so nothing else depends on it.
- **#435** (approval, #355): if it is in `main` before the last push, add its line as one more item
  function; otherwise #355 adds it, and the pull request says so. The same holds for #169.
