# Implementation Plan: The pages in the image match the running console

**Branch**: `copilot/fix-update-notice-and-drafts` | **Date**: 2026-12-28 | **Spec**: [#497](spec.md)

## Summary

The notice has two causes. In v2 the pages and the console have the same
version, but the server compares a connection with the states of another app: the
one that Python builds when it imports the module. In the legacy look the
versions really differ, because the export loads fewer states than the console.
The fix handles every request with the states of the running console, and lets the
export load the same modules as the console. The image also gets a third set of
pages, with drafts.

Rationale: The two causes are separate, so each needs its own small correction: one place through which every request passes, and one import in the export. Both keep Reflex's check and the notice as they are.

Checks: The regression in quickstart.md fails on the unfixed image for the legacy look and v2 and passes for all three selections after the fix, a wrong version is still reported, the existing management and image tests pass, and the repository check and Project checks pass.

Evidence: {"track":"standard","reason":"No proven internal repair","required":["spec","ledger","scope","expected outcome","requirement link","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15, Reflex 0.11, FastAPI and Granian in `code/management`; pytest and
Docker in `code/tools`. No new dependency, setting, stored field, page, event or
log entry. Language, framework, hosting and storage stay as they are. The third
set of pages takes 8 MB in an image of about 210 MB.

Drafts need the setting and the guard of
[#483](https://github.com/PerfectThymeTech/allegro/pull/483), which isn't on `main`
at the time of this plan. The first part (legacy and v2) doesn't depend on it.

## Design

**States of the running console (FR-001, FR-002).** `ProtectedReflexBoundary`
already sees every request of the console. It gets the app's registration context
as a required argument and sets it at the start of each call. `editor_asgi`
passes it. Reflex then compares a connection with the console that answers it.

**Same modules in the export (FR-001).** `export_app` imports
`management_app.live` before it builds the app. The console loads the same module,
so both register the same states. Nothing from it is started.

**Pages with drafts (FR-003).** `export_editor` and `export_app` get
`drafts: bool = False`. With `drafts=True` the build-only stub uses a
`DraftEventGuard`, which is what makes `create_app` build the pages with drafts.
`CALLER_FRONTEND_EXPORT=v2-drafts` selects it. The Dockerfile gets a third stage
beside the one for v2, and the `build` stage copies its result.

**Choice and checks (FR-003, FR-004).** `start.py` has the name of a selection in
three places. One helper returns it: `legacy`, `v2`, or `v2-drafts` for v2 with
drafts on. `package_frontend`, `prepare_frontend` and `require_frontend` take
`drafts: bool = False`; `main` and the factory pass whether the validated setting
`draft_storage` is `enabled`. The name is part of the checked file list, so pages
of another selection stop the start with the existing errors.

**Regression test (FR-005).** The probe of the released image in
`test_management_image.py` already signs in to the live console with synthetic
services. After the sign-in it:

1. reads the `stateSchema` from the served files,
2. connects with that value, and expects no `state_mismatch`,
3. connects with a value of zeros, and expects `state_mismatch`,
4. compares the value with the live app's `_to_frontend_schema()`,
5. looks for **Save draft** in the script of the Studio page: present in
   `v2-drafts`, absent in `v2`.

The new test runs the probe for each selection. A start with drafts on for only
one of the two steps is refused, like the existing `mixed` case.

**Documentation (FR-007).** `docs/containers.md` describes the three selections
and why the states must match. `docs/runbooks/application-live-mode.md` no longer
says "both exports".

The [research](research.md) has the measurements and rejected alternatives, and
the [data model](data-model.md) lists the selections.

## Constitution Check

Checked before and after the design; no violations.

- **II**: sign-in, roles and the checks of each connection don't change. The stub
  for drafts holds placeholders only, like the existing one. The packaged pages
  are verified before they are served.
- **III**: the two documents change with the code. No diagram, because no
  boundary or flow changes.
- **IX**: the regression is committed and seen to fail before the fix, and it runs
  on the real image in CI.
- **X, XI, XIII, XIV**: approval comes before any test or code. No shared asset
  changes. Separate agents review it, and a person merges it.
- **XV**: the third stage starts from the same pinned stage as the others.
- **XVI**: no new module, and one helper replaces three copies of a name.
- Not affected: I, IV to VIII, XVII, XVIII. No page changes.

## Project Structure

```text
code/management/management_app/reflex_security.py    # sets the console's states per request
code/management/management_app/management_app.py     # passes them, same modules, v2-drafts
code/management/management_app/frontend_export.py    # stub with a draft guard
code/management/management_app/start.py              # name of the selection, checks
code/management/Dockerfile                           # third export
code/management/tests/unit/test_security.py          # new argument in one test
code/management/tests/unit/test_start.py             # choice of the pages with drafts
code/tools/tests/test_management_image.py            # regression, third selection
docs/containers.md
docs/runbooks/application-live-mode.md
```

## Rollback

Deploy the previous image with its settings. No data needs to be restored; the
notice returns, and drafts must be off.
