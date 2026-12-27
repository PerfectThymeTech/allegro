# Contract: notifications — #146

Compatibility: additive. The requests, the session field and the setting exist only when the storage is enabled in the v2 console. Without it every existing answer stays the same. `/releases` keeps working without the new parameter.

## Send, for other features

`notifications.send(event)` returns nothing, never raises and never waits. The
caller passes the type, its values, the roles and the subject for the ID. A new
type needs its values in the model and one template.

## `GET /v2/notifications`

Needs a browser sign-in with the editor or tester role. No parameters.

```json
{
  "notifications": [
    {
      "id": "revision-published:revision-0f3c",
      "title": "R13 published",
      "detail": "Published by Kim Lee",
      "icon": "i-release",
      "at": "2026-12-27T09:30:00Z",
      "href": "/releases?revision=13",
      "unread": true
    }
  ],
  "unread": 1
}
```

Newest first, at most 100. `unread` counts the same rows.

## `PUT /v2/notifications/read`

Same sign-in, plus the origin and CSRF checks of the other changes. The body is
`{"ids": ["…"]}` with 1 to 100 IDs and no other field. One row sends its ID, **Mark
all read** sends the unread rows on the screen. IDs that the person can't see are
ignored. The answer is the new list in the form above. Repeating it changes nothing.

## Answers for both

`Cache-Control: no-store` and a correlation ID. Errors are
`application/problem+json` with a fixed code:

| Status | When |
| --- | --- |
| 401 | No or ended browser sign-in; access tokens aren't accepted |
| 403 | No console role, or a failed origin or CSRF check |
| 422 | Unknown parameter, field or form |
| 503 | The storage failed, was too slow, or five tries met other changes |
| 404 | The storage is switched off, or the older console |

## Session answer

`GET /auth/session` has `"notifications": true` only when the storage is enabled
and the person has a console role.

## Setting

`CALLER_NOTIFICATION_STORAGE`: absent or `enabled`. Any other value stops the start.
Terraform sets it only with `data_store.notifications_enabled = true`.

## Log

One event `notification` with the outcome and duration, for a failed write or read.
Never an ID, name, revision or text.
