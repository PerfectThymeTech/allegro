# Research: Three protections of the console

Read and tried in the installed Reflex 0.11.0 and the current code. No open question is left.

## Where the headers are added

- **Decision**: a wrapper around the result of `create_app_from_environment()`, with a separate
  `Content-Security-Policy` header.
- **Rationale**: a request to each kind of response shows neither header today, and they come from different
  places: `LiveManagementApplication` (503 before the app is ready), `ProtectedReflexBoundary` (403), FastAPI,
  Reflex and the mounted static files. Only the outermost place sees all of them. Browsers enforce every policy
  of a response, so a second header adds a rule without reading the first one.
- **Alternatives considered**: a middleware of FastAPI or Reflex misses the first two places. The ingress would
  need infrastructure and leaves local runs out. Adding the rule to the text of an existing policy fails if that
  policy has `frame-ancestors` already, because browsers use only the first one.

## How an image becomes a link

- **Decision**: the server gives an `a` node, and the page loses the `img` node.
- **Rationale**: the link then has the rules of all links without a second copy: https only, new tab, no
  referrer. Without an image element, nothing can load even if a wrong tree arrives.
- **Alternatives considered**: building the link in the page from an `img` node keeps two kinds of node for one
  thing. Hiding the image or loading it late is excluded by the issue.
- An image inside a link has only text in it today, and none if the image has no description. An address that
  isn't https is shown as text by the page, as for links.

## What Reflex does with a browser error

- **Decision**: `rx.App(frontend_exception_handler=...)` with a named function that takes `exception: Exception`.
  Reflex checks this signature at the start.
- **Rationale**: two reports reach it: the event `handle_frontend_exception` in `reflex/state.py` and the socket
  message `client_error` in `reflex/app.py`. Only Reflex's default handler logs the text. `client_error` is
  limited for each session and time window; beyond that Reflex logs a fixed warning with a number.
- Before the handler, Reflex could log the values of an event that it can't run. The check of socket events
  (`SecureEventNamespace`) refuses those first and logs `reflex_event_refused` without values. The local shell
  without sign-in doesn't have this check; it is for development only.
- **Alternatives considered**: a filter on the logger would have to know Reflex's texts. A shortened or escaped
  text is still text from the browser.
