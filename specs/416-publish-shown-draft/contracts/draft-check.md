# Contract: check and publish the shown draft — #416

Compatibility: the two private requests below need new fields. Their only caller is the console's own server-side page state, which is deployed together with them, and drafts exist only in the synthetic host. The names in a refused update are additive. All other requests stay as they are.

Session, origin, role and ownership checks are those of
[#129](../../129-per-user-drafts/contracts/drafts.md). Responses are `no-store`.

## `GET /draft/v1/review?draftId=…&version=…`

`draftId` is the ID of the draft that the page shows, `version` the one that
`GET /draft/v1` returned for it.

| Status | Meaning |
| --- | --- |
| 200 | The check of exactly this draft, as before |
| 409 | The open draft is another one, there is none, or the version is old or expired |
| 403 | An unknown field, as before, or no access |
| 422 | A field is missing |

## `PUT /draft/v1` with `publish`

```json
{"action": "publish", "draftId": "…", "operation": "…", "version": "…", "liveEtag": "…", "note": "…"}
```

`draftId` is new and required; `note` stays optional. 409 also if the open draft has
another ID. 422 if `draftId` is missing. A refusal publishes nothing.

## `PUT /draft/v1` with `update`

A 422 or 413 answer adds `name` to an error if its item has a name in the refused
configuration and that name wasn't refused, as for a refused load:

```json
{"errors": [{"path": "agents[1].instructions", "rule_id": "…", "name": "Billing desk"}]}
```
