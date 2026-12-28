# Implementation Plan: Protect the console from framing, loaded images and browser text in logs

**Branch**: `copilot/feature-three-small-protections` | **Date**: 2026-12-28 | **Spec**: [spec.md](spec.md)

## Summary

One small wrapper around the whole management app adds the two headers to every response. The formatter of
replies gives a link where it gave an image, and the page no longer knows an image element. Reflex gets our
own handler for browser errors, which records one fixed event. The reasons are in [research.md](research.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: Three small changes in `code/management` with what is there already: an ASGI wrapper as for the proxy headers, the node tree of replies, Reflex's own handler and the telemetry with closed values. No new dependency, setting, service, storage or hosting, and no change of the runtime.

Checks: pytest and Playwright for the tests in [quickstart.md](quickstart.md), then `ci.py check` (Ruff, types and the module check through pre-commit) and `ci.py test`. In CI the application jobs behind `Project checks` run the same, and the image job checks the released frontend.

Impact: Active for everyone with the next deployment of the management app. People see a link instead of an image in replies. A page that frames the console stops working; the repository has none. The log loses the text of browser errors, so an error has to be reproduced in a browser to learn more.

Rollout: With the normal deployment of the management app, in any order with the runtime. An old open page builds the new links correctly. A new page that meets an image node from an old server keeps the plain-text row.

Success and failure checks: The five kinds of response carry both headers, a page with an image in a reply sends no request to its address, and a browser error with line breaks leaves one event. After a deployment, `curl -I` on the console shows both headers. Many `browser_error_reported` events mean that a page is broken.

Recovery: Deploy the previous image, or revert the commits. No stored data changes, so there is nothing to restore.

## Technical Context

Python 3.15, Reflex 0.11.0, FastAPI and Starlette, granian as the server, markdown-it-py for replies, all in
use already. The page part is JavaScript in `components/live_audio_js.py`. Tests use pytest and Playwright.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: the existing app and image. No Terraform and no new service.
- **II, XV**: text of a model and of a browser is untrusted. It can no longer cause a request or a log line, and
  tests use hostile input.
- **III**: the documents change in the same commits as the code.
- **IX**: tests come first in each task and fail without the change.
- **X**: Standard. The change only refuses more. It gives nobody more access, handles no new data and can be
  reverted, so it isn't Enhanced, although the harness asks for high-risk evidence because of the security and
  privacy facts in the spec. It is active on merge, so nothing is deferred.
- **XI**: Copilot decided the clarify answer under the maintainer's standing instruction, and it is marked so.
  Implementation waits for approval.
- **XVI**: one wrapper of a few lines, one changed rule, one handler.
- **XVII**: a native link with visible text, like the other links in a reply.

## Design

### Headers (US1)

A small ASGI class in the new `management_app/frame_protection.py`. `create_app_from_environment()` is the only
way the container starts the app, so both of its results are wrapped there:

- **Local mode**: around `app()`.
- **Live mode**: directly around `LiveManagementApplication`, inside the wrapper for the proxy headers. That one
  sends nothing itself. So the 503 before the app is ready and the 403 of the Reflex guard are covered as well.

For `http` it changes the start of the response only: it adds one more `Content-Security-Policy` header with
`frame-ancestors 'none'` and sets `X-Frame-Options` to `DENY`, replacing another value. Websockets and lifespan
pass through untouched. An existing policy stays as it is: a browser enforces all policies of a response, while
a second `frame-ancestors` inside one policy would be ignored.

In the image the app itself serves the exported frontend, so its pages and files get the headers too.

### Images in replies (US2)

- **Formatter** (`services/formatted_text.py`): the rules are in [data-model.md](data-model.md). `img` leaves the
  list of allowed nodes.
- **Page** (`components/live_audio_js.py`, `format()`): the branch that builds an image goes away, together with
  its tag and keys. An `img` node is then unknown, and the plain-text row stays.

Both consoles and the replay of a test use this one builder, and no other page builds replies in its own way.

### Browser errors (US3)

`create_app` hands Reflex a named `frontend_exception_handler`. It ignores the exception and calls
`telemetry.record("browser_error_reported", outcome="failure")`. The event joins the closed list `UI_EVENTS`.
Reflex has two ways to report an error, and both end in this handler. Neither logs the text before it.

## Page

Flow: Open the Test page → send a message → the reply shows a link where it has an image → nothing is loaded → open the link → the image opens in a new tab, and the console stays as it is.

Layout: The link stands in the flow of the text where the image stood and looks like the other links in a reply. No box, icon or label. A long address wraps inside the reply, also at 320 px.

Reading order: As in the reply: text before the image, the link, text after it. Nothing moves, and the announcement of a new reply stays as today.

Accessible use: A native link with visible text, which is also its name, reached with Tab and opened with Enter. The text is never empty: it falls back to the address. An address that isn't https is plain text and gets no focus.

## Risks

| Risk | Answer |
| --- | --- |
| A response goes around the wrapper | It is at the only entry of the container. The image test asks the released image itself |
| Reflex logs the text in a later version | The test sends real reports and reads all loggers, so an update that changes this fails |
| The description of a link hides its address | True for every link in a reply today. The browser shows the address, and nothing opens by itself |
| The server answers before it reaches the app, for example for a request that isn't valid HTTP | Such an answer has no page of the console. Out of reach of the app |

## Project Structure

```text
code/management/management_app/
├── frame_protection.py                 new: the wrapper
├── management_app.py                   wraps both results, hands over the handler
├── observability.py                    the new event
├── services/formatted_text.py          image becomes a link
└── components/live_audio_js.py         no image element
code/management/tests/                  see tasks.md
code/tools/tests/test_management_image.py   headers of the released image
docs/                                   security.md, management-frontend.md, conversation-endpoints.md, runbooks/monitoring.md
```
