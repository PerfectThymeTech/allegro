# Tasks: Protect the console from framing, loaded images and browser text in logs

**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md), [data-model.md](data-model.md)

Each task is one pushed commit with its tests first and its documents. The stories don't depend on each other,
but the tasks share documents and a test file, so they run in this order. Results go into the ledger history
(`gates.py log`), never into this file.

## Phase 1: User Story 1 — The console only at its own address (P1)

**Goal**: No other page can show the console in a frame. **Independent test**: request each kind of response and read its headers.

- [X] T001 [US1] Add the wrapper of the plan's section "Headers" in the new `code/management/management_app/frame_protection.py` and put it around both results of `create_app_from_environment()` in `code/management/management_app/management_app.py`, in live mode inside the wrapper for the proxy headers. Describe it in `docs/security.md` and `docs/management-frontend.md`.
  - Tests first in the new `code/management/tests/integration/test_console_protections.py`: one test through `create_app_from_environment()` with five rows (a page, an API answer, a static file, an error, a redirect), which all have both headers. The error is the refusal that the app sends before it has started; the image test below covers the others. One more case sends a response with its own policy and another `X-Frame-Options` through the wrapper: the policy is still there, the rule is added and the value is `DENY`.
  - `code/management/tests/contract/test_entrypoint.py` and `code/management/tests/integration/test_live_composition.py` look inside the started app, so they look one layer deeper. What they expect of the console stays the same, as SC-004 asks.
  - Extend the check of the released image in `code/tools/tests/test_management_image.py`: its pages, files, errors and the redirect of the sign-in have both headers.
  - Check: `uv run --locked pytest -q tests/integration/test_console_protections.py tests/integration/test_live_composition.py tests/contract/test_entrypoint.py` ([quickstart.md](quickstart.md)) passes in `code/management`. The image job of CI passes.

## Phase 2: User Story 2 — I decide what my browser opens (P1)

**Goal**: An image in a reply is a link that loads nothing by itself. **Independent test**: show a reply with images in both consoles and record the requests.

- [X] T002 [US2] Turn an image into a link in `code/management/management_app/services/formatted_text.py` by the table of `ReplyNode` in [data-model.md](data-model.md), with `ReplyNode.type` and `ReplyNode.href` as defined there, and remove the image element from `format()` in `code/management/management_app/components/live_audio_js.py`. Update the comments at both places, `docs/security.md`, `docs/management-frontend.md` and `docs/conversation-endpoints.md`.
  - Tests first in `code/management/tests/unit/test_formatted_text.py`: one table with an image with and without a description, one with only spaces, and an image inside a link with and without a description and with text beside it. A link without text and without an image stays as it is.
  - Tests first in `code/management/tests/browser/test_test_console_formatting.py`: the tree that the formatter gives for a reply with images is shown in both consoles. There is a link with the right text and the attributes of the other links, no image element and no request to any address, and an address that isn't https can't be opened. At a width of 320 px a long address wraps inside the reply. An old `img` node keeps the plain-text row. This replaces the parts of this file and of `code/management/tests/unit/test_test_console.py` that expect an image.
  - Check: `uv run --locked pytest -q tests/unit/test_formatted_text.py tests/unit/test_test_console.py tests/browser/test_test_console_formatting.py` ([quickstart.md](quickstart.md)) passes in `code/management`.

## Phase 3: User Story 3 — A log I can rely on (P1), and proof

**Goal**: A browser error leaves one fixed event. **Independent test**: report an error with line breaks and read the log.

- [ ] T003 [US3] Hand Reflex the handler of the plan's section "Browser errors" in `create_app` in `code/management/management_app/management_app.py`, and add the event with `BrowserErrorEvent.event` and `BrowserErrorEvent.outcome` of [data-model.md](data-model.md) to `UI_EVENTS` in `code/management/management_app/observability.py`. Describe it in `docs/security.md`, `docs/management-frontend.md` and the table of events in `docs/runbooks/monitoring.md`.
  - Tests first in `code/management/tests/integration/test_console_protections.py`: a report with line breaks and a made-up log line, sent through the app's real socket handler as the event and as the `client_error` message. Each leaves exactly one `browser_error_reported`, and no logger, at any level, has a piece of the text.
  - Add the event to the samples in `code/management/tests/unit/test_observability.py`.
  - Check: `uv run --locked pytest -q tests/integration/test_console_protections.py tests/unit/test_observability.py` ([quickstart.md](quickstart.md)) passes in `code/management`. Then `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `ci.py test` (`docs/testing.md`) pass from the repository root.

## Requirement coverage

| Requirements | Tasks |
| --- | --- |
| FR-001, FR-002, SC-001 | T001 |
| FR-003, FR-004, FR-005, SC-002 | T002 |
| FR-006, SC-003 | T003 |
| FR-007, SC-004 | T001, T002, T003 |
| FR-008 | T001, T002, T003 |
