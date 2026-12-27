# Contract: publish with a release note — #166

Compatibility: additive for callers. `note` is optional in the publish action, and a request without it works as before. Revision answers gain `note` only when there is one. The stored field is breaking for older consoles, which refuse a revision that has it. Every deployed composition keeps serving none of the draft routes, and `PUT /v2/configuration` doesn't accept a note.

Session, origin and role checks are those of
[#129](../../129-per-user-drafts/contracts/drafts.md). Responses are `no-store`.

## `PUT /draft/v1` with `publish`

`If-Match` and `liveEtag` name the live revision of the check, `version` the draft.
Changed voice instructions or platform rules need today's confirmation header.

```json
{"action": "publish", "operation": "…", "version": "…", "liveEtag": "…",
  "note": "Clearer billing answers\nThe desk now asks for the invoice number."}
```

| Status | Meaning |
| --- | --- |
| 200 | `publishedRevision` and, if known, `liveEtag`; `X-Audit-Status` is `recorded` or `pending` |
| 401, 403 | Not signed in, or not an editor at that moment; nothing published, unless the role was lost after the write |
| 409 | Draft or live changed; the caller reads both and checks again |
| 413, 422 | Refused, with `errors` where a rule names the reason; nothing published |
| 503, 504 or no answer | Unknown; the caller reads and doesn't send again |

A refused note has one error per rule at `path` `releaseNote`: `text_limit` for
more than 1,000 characters, or the rule of the secret detection. An error never
contains the note. A `note` that isn't text, or any other extra key, is refused
with 422. Other actions don't accept `note`.

## After an unknown result

`GET /draft/v1/drafts/{id}` of a published draft also has `revision`, the number
of the revision that this draft became, if it can be read. That can differ from
the live one: `{"state": "published", "revision": 4}`.

## Refused `load`

An error of a refused `load` also has `name`, the display name of its item in the
revision that was asked for, if there is one and it wasn't refused itself. The
answer contains no other content of that revision.

## Revision answers

- `GET /v2/revisions`: `title` is the note's first line when there is a note.
- `GET /v2/revisions/{id}/changes`: `revision` also has `note` when there is one.
- `GET /v2/configuration`: editors get `publication.releaseNote` with the rest of
  the record. Other callers get no `publication`, as today.
- The runtime's configuration never contains the note.
