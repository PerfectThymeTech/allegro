# Implementation Plan: Console v2 · Datasets: import text cases

**Branch**: `copilot/feature-import-text-cases` | **Date**: 2026-12-27 | [Spec #145](spec.md)

## Summary

Add an **Import** button and dialog to the Datasets page. The browser sends the file in
pieces over the page's existing connection. One module checks it with the rules that saving
uses, and the page's existing save adds the good cases as one version. See
[decisions](research.md), [data](data-model.md), [file format](contracts/import-file.md)
and [validation](quickstart.md).

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, interface, security","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","impact","rollout","success and failure checks","recovery","tasks","current scope"]}

## Technical Context

Existing Python 3.15 and Reflex 0.11 management application on the existing Azure Container
Apps host. Datasets stay in the Cosmos containers of #119. No new dependency, endpoint,
setting, stored field or resource.

Rationale: The existing connection already checks origin and session, so the file needs no
new way in. Reflex's upload route, a single large message and a new endpoint were rejected
([decisions](research.md)).

## The file's way to the server

| Step | What protects it | Proof |
| --- | --- | --- |
| Connect | Origin and session cookie | `test_reflex_guard_strips_credentials_and_denies_cross_actor_state_reuse` (exists) |
| Every piece arrives | Session and owner of the connection | `test_actual_reflex_namespace_redacts_headers_before_enqueue_and_rechecks_revocation` (exists) |
| Before Reflex sees a piece | A known event name and values of the right type | `test_the_guard_accepts_every_registered_event_and_no_other` (new) |
| Before a piece is decoded | Editor role, evaluation setting, order and size | `test_only_an_editors_pieces_are_decoded` (new) |
| Before saving | Editor role again, all rules of saving | `test_an_import_by_someone_who_lost_the_role_saves_nothing` (new) |
| Reflex's upload route | Stays blocked with 403 | `test_protected_reflex_boundary_denies_uploads_without_dispatching` (exists) |

- The connection refuses a message of more than 1,000,000 characters, and base64 turns a file
  of 1 MB into 1.33 million. So a piece has at most 240,000 bytes, which is 320,000
  characters, and a file has at most 5 pieces.
- The browser compares the file's size with the limit before it reads the file. That is only
  the quick answer. The server refuses a piece that is too long or passes 1 MB in total before
  decoding it.
- The bytes exist only in the memory of the page's state, up to 1 MB per open page. They are
  dropped after the check, when another file is chosen and when the dialog closes. The browser
  never sends the file's name.

## Design

Flow: **Import** → choose the dataset and the file → the check runs → read the number of ready
cases and the problems → fix the file and choose it again, or **Import 48 cases** → "Version 5
is saved." and the page shows that dataset. After a conflict the result is shown again for the
latest version, and the editor confirms once more.

Layout: **Import** is a secondary button to the left of **New dataset**. The dialog has one
column and the width of the other form dialogs. The list of problems scrolls inside the dialog,
so the buttons stay in reach. At 320 px everything wraps, and nothing scrolls sideways.

Reading order: Title and the note about made-up data, dataset, file and template, number of
ready cases, problems, warnings, **Cancel** and **Import**. The number of ready cases stands
out first.

Accessible use: Native file field and link with labels, in tab order. Checking and the result
are announced as a status, and a refused file is an alert. Problems and warnings are lists with
a heading each, so they don't depend on color. Focus returns to **Import** when the dialog closes.

The guard: `reflex_security.py` gets one check that refuses an event before Reflex sees it. It
looks the name up in Reflex's own registry, converts the arguments as Reflex would and compares
them with the types of the handler, so there is no list to maintain. A refusal logs only the
code `reflex_event_refused`. If the first event of a new connection is refused, the guard drops
only that event and still lets the page connect, because Reflex then tells a page from before
an update to reload.

1. `services/evaluation.py`: `check()` applies what `save()` applies before it reads or writes:
   editor, format, secrets and size. The size is that of the whole stored version, not only
   of its cases. Both use the same private function.
2. `services/evaluation_import.py` (new): bytes to lines, then lines to a result for one
   dataset version. It knows neither the page nor Reflex, and calls `check()` for every rule
   that saving has. It also holds the template.
3. `state/datasets_import.py` (new): a mixin, like the one for coverage, that takes the pieces,
   runs the check in a thread and keeps the result.
4. `components/datasets_import.py` (new): the button, the dialog and the few lines of browser
   code that read the file. That code catches its own errors and reports only that reading
   failed, so no report of a browser error can hold a piece.
5. `state/datasets.py` and `pages/datasets.py`: a few lines each. Import is one more `dialog`
   value, so saving, conflicts, unclear saves and the message stay in one place. #318 changes
   these files next.
6. `reflex_security.py`: the guard's check, for every event of the app.
7. Docs: `configuration-guide.md`, `management-frontend.md`, `security.md` and `testing.md`. A
   Mermaid diagram in `management-frontend.md` shows the file's way and its checks.

The import saves exactly the content that was checked. After an unclear save, the same content
is sent again and compared with the stored version as in #130, so it never adds two versions.
Merge `main` before the first code change and before the last push.

Checks: `pytest` for the module, the service and the state with the existing test doubles; the
existing Playwright setup with axe and contrast checks for one keyboard journey; the browser
tests of the frame and the Test Lab for the guard; Ruff, mypy and docs checks through
`ci.py quick` and `ci.py check`; CI runs the full suites and CodeQL.

## Risk

Impact: Only someone with an editor's session can send a file, and nobody can while the
evaluation setting is off. The guard's check is the one part that works for every signed-in
person from the merge on. The table lists what can go wrong.

| Risk | Answer |
| --- | --- |
| A file built to stall or crash the app | Limits on size and number of cases before parsing; deep nesting, huge numbers and broken text are problems of one line; the check runs in a thread. Checking 200 cases of 4,000 characters took less than 0.1 s |
| A tester or an ended session sends pieces | Refused before decoding, on every piece |
| Text leaks through messages or logs | Messages name line, field and reason only. Nothing from the file is logged, and the guard refuses events that Reflex would log with their values |
| The guard refuses an event the app needs | One test sends every registered event through it, and the browser tests of the frame and the Test Lab cover loading, theme and browser storage. A new one there drops the connection. A unit test covers a page from before an update |
| Real personal data is imported | The dialog and the docs forbid it. #273 owns the reviews of the evaluation setting |
| A partial or double import | One save with one expected version, and the comparison after an unclear save |

It adds no notable cost: a check reads the latest version of one dataset, and an import writes
the same documents as adding one case.

Rollout: Nothing changes for users on merge, because the guard refuses only events that no page
of the app sends. The page needs the v2 shell (#297) and the
evaluation setting (#273), and no environment sets either. The existing tests in
[quickstart](quickstart.md#stays-off) prove this before merge.

Success and failure checks: The journey imports a file of nearly 1 MB over the real connection
as one version. The refusals in [quickstart](quickstart.md) leave the dataset unchanged and log
no text.

Recovery: Revert the pull request, but keep the guard's check in `reflex_security.py`. Nothing
needs a migration, because imported cases are ordinary cases in ordinary versions. A wrong
import is undone by removing its cases, and the earlier version stays readable.
A page that is still open and sends a file then sends events that the app no longer knows. The
kept check refuses them without a trace.

Limit: An image from before this change doesn't have the check. Going back to one while a page
is sending a file can put pieces of it into the log, even with the evaluation setting off,
because the page may have pieces waiting. So once the setting has been switched on, don't go
back to such an image. Until then nobody can send a file, and going back is safe.

## Review deferral

Constitution X lets a person defer the independent security review of the design. The approval
asks for it.

- **Why it's safe**: no environment can reach the import, and it can be reverted. The guard's
  check does work from the merge on, but it only refuses more than today, and the reviews of
  this pull request cover it.
- **Owner and time**: the security owner, in #273, before the evaluation setting is first
  switched on.
- **Not deferred**: the code and spec reviews of this pull request, and CodeQL.

## Constitution Check

Before and after design: no violations. Existing host, identity, store and role check (I, II,
IV). The file is untrusted, limited and never stored or logged (II, VII, XV). Parsing runs off
the event loop (V). No infrastructure change (VIII). Tests come first (IX), docs change with
the code (III), and the dialog meets WCAG 2.2 AA (XVII). The new modules are the ones the issue
asks for (XVI). Merging activates only the stricter
guard, and only a person may defer the review (X). A person
approves before code (XI). Shared assets stay unchanged (XIII).
