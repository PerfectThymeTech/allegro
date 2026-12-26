# Contract: voice samples

`GET /v2/voices/{voice}/sample` on the management app, for the signed-in browser.
It is mounted only when the v2 console is on.

| Status | When | Body |
|---|---|---|
| 200 | The voice has a clip | `audio/wav`. Browsers may ask for a byte range and then get 206. |
| 401 | No valid session | Problem document |
| 403 | No editor role | Problem document |
| 404 | Unknown voice, or a voice without a clip | Problem document. Both cases look the same. |
| 503 | The role or the clip can't be checked or read | Problem document |

- The role is checked before the voice name is looked at. A 401 or 403 is
  audited like the other refused requests. Playing a sample isn't audited.
- Every answer has `Cache-Control: no-store`, so each request is checked again.
- Problem documents have the same shape as those of `/v2/revisions`.

Compatibility: Additive. No existing route, message, setting or stored value changes, and the runtime's contracts aren't touched. With v2 off the route doesn't exist.
