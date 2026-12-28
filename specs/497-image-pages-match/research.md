# Research: The pages in the image match the running console

Measured on 2026-12-28 with the image of `main` at `1c8f62e6` and with scratch
copies outside the repository. Each run signed in to the live console inside the
image, without a network and with synthetic services. Nothing was measured in `int`.

## Cause

When a page connects, Reflex compares its `stateSchema` with a hash of all states
in the current registration context.

| Look | Version in the page | Version of the live app | Version the server compares with | Result |
| --- | --- | --- | --- | --- |
| Legacy | `216c8669` (12 states) | `943ce702` (14) | `943ce702` | Notice |
| v2 | `e81c56f7` (40 states) | `e81c56f7` | `10f752e4` (38) | Notice |

- **v2**: importing `management_app.management_app` builds a first app, and its
  context stays the current one. The live app is composed later, in the task that
  starts the server. `editor_asgi` sets the live app's context there, but requests
  and connections run in other tasks and never see it. The first app has two
  states less: the command palette and the notifications.
- **Legacy**: the console loads `composition.py`, which imports
  `state.conversations` and `state.test_session`. The export doesn't.

The issue suspects extra states in the server's app. For the legacy look that is
right. For v2 the two apps are equal, and only the comparison uses the wrong one.
A test that compares only the two versions would pass for v2 and miss the reported
bug.

## Decision: set the context for each request, and load the same modules

| Selection | Own page, before | Own page, after | Wrong version, after |
| --- | --- | --- | --- |
| Legacy | Notice | Connects | Notice |
| v2 | Notice | Connects | Notice |
| v2 with drafts, on the queued commit of #483 | No such pages | Connects (`7f270115`) | Notice |

The same results came from the real server and from an in-process client. The
regression uses the in-process client, because the existing probe already has one.
It needs the headers `Origin`, `Upgrade: websocket`, `X-Forwarded-Proto` and
`X-Forwarded-For`. Without the last one the server doesn't treat the connection as
secure, and the draft guard refuses it.

Alternatives considered:

- **Don't build an app on import.** Reflex's command line and the offline checks
  expect `app` in that module.
- **Build the live app on import.** It needs credentials and network at import, and
  the settings are checked first today.
- **Import only the two missing state modules in the export.** It works today, and
  breaks again when the console imports another state.
- **Write the server's version into the pages at the start.** It hides real
  differences between the pages and the server.
- **Switch off the check or hide the bar.** The issue excludes it.

## Decision: a third set of pages

**Save draft** is in the script of the Studio page with drafts and nowhere in the
pages of v2. The set takes 8 MB in the image, and its stage can build beside the
one for v2.

Alternative: one set of pages that switches at run time. It changes the pages,
which the issue excludes.
