# Contract: request, decide and publish with approval — #355

Compatibility: additive. New actions, answer fields and event types are optional for callers. Without the settings, every answer and stored record stays as it is, except that the publish record of a draft names the draft. An older console skips the new event types. Where approval is required, a publish that worked before is refused with 422; no deployed console accepts that setting yet.

Session, origin and editor role checks are those of
[#129](../../129-per-user-drafts/contracts/drafts.md). Responses are `no-store`.

## `PUT /draft/v1` with `request-review` (owner)

The body has the four fields of every draft command:

```json
{"action": "request-review", "operation": "…", "version": "…", "liveEtag": "…"}
```

200 returns the status below. 409 if the draft or live changed. 422 if the draft has
no changes, has errors or isn't based on live, or if approval isn't required.

## `PUT /draft/v1/drafts/{id}/decision` (approver)

```json
{"decision": "reject", "operation": "…", "request": "…", "reason": "The desk needs a tool."}
```

`decision` is `approve` or `reject`. `reason` is optional and only allowed with `reject`.

| Status | Meaning |
| --- | --- |
| 200 | Decided. The same operation sent twice is one decision |
| 401, 403 | Not signed in, not editor and approver at that moment, or the caller's own draft |
| 409 | The request was decided or ended, or the draft is gone; the caller reads the draft and shows the result |
| 422 | Refused text or body, never with the text in the answer; also if approval isn't required |
| 503, 504 or no answer | Unknown; the caller reads the draft and doesn't send again |

## Status in `GET /draft/v1/review` and `GET /draft/v1/drafts/{id}`

```json
{"approval": {"required": true, "state": "rejected", "requestedAt": "…",
  "decidedBy": "Mara Lind", "decidedAt": "…", "reason": "…"}}
```

`state` is `none` without a request. `ended` says what ended and why. An approver
who may decide also gets `request` and `operation`. The list of drafts has `state`
for each draft. Only editors can read any of this.

## Publishing where approval is required

`PUT /draft/v1` with `publish` needs an approval of exactly this content. Every other
publish, by session or access token, is refused. Both answer 422 with the code
`approval_required`. The default prompts command prints `configuration_rejected`, as
for every refused configuration, exits with 1 and changes nothing. The first
configuration of a new environment needs no approval.

## Settings

| Setting | Value |
| --- | --- |
| `CALLER_APPROVER_ROLE` | App role value, different from the other roles. Optional |
| `CALLER_DRAFT_APPROVAL` | Absent, or `required` |

The start is refused with `settings_invalid` for any other value, and if approval is
required with `approval_needs_role` without a role or `approval_needs_drafts` while
drafts are off. The code says what is missing, and no value is printed.

## Notifications

`GET /v2/notifications` gains rows for the new events. They link to
`/releases?draft=<id>`, which selects the draft or says that it is no longer open.
